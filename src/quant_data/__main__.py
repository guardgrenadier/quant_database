"""正式入口：显式装配具体对象，保留既有命令及路径参数。"""

import argparse
import json
import os
from pathlib import Path

import duckdb
from dotenv import dotenv_values

from quant_data import db
from quant_data.core import audit, maintenance
from quant_data.core.models import RunOptions, control_data
from quant_data.core.runner import run
from quant_data.datasets.stock_basic import StockBasicDataset
from quant_data.datasets.trade_calendar import TradeCalendarDataset
from quant_data.datasets.suspend_daily import SuspendDailyDataset
from quant_data.datasets.stock_st import StockStDataset
from quant_data.datasets.index_basic import IndexBasicDataset
from quant_data.datasets.stock_daily import StockDailyDataset
from quant_data.datasets.daily_basic import DailyBasicDataset
from quant_data.datasets.adj_factor import AdjFactorDataset
from quant_data.datasets.stk_limit import StkLimitDataset
from quant_data.datasets.index_daily import IndexDailyDataset
from quant_data.datasets.bse_mapping import BseMappingDataset
from quant_data.datasets.index_member_all import IndexMemberAllDataset
from quant_data.datasets.stock_1min import Stock1MinDataset
from quant_data.datasets import stock_1min_storage
from quant_data.datasets import stock_5min
from quant_data.datasets.index_weight import IndexWeightDataset
from quant_data.sources.tushare.client import TushareClient
from quant_data.sources.tushare.stock_basic import TushareStockBasicAdapter
from quant_data.sources.tushare.trade_calendar import TushareTradeCalendarAdapter
from quant_data.sources.tushare.suspend_daily import TushareSuspendDailyAdapter
from quant_data.sources.tushare.stock_st import TushareStockStAdapter
from quant_data.sources.tushare.index_basic import TushareIndexBasicAdapter
from quant_data.sources.tushare.stock_daily import TushareStockDailyAdapter
from quant_data.sources.tushare.daily_basic import TushareDailyBasicAdapter
from quant_data.sources.tushare.adj_factor import TushareAdjFactorAdapter
from quant_data.sources.tushare.stk_limit import TushareStkLimitAdapter
from quant_data.sources.tushare.index_daily import TushareIndexDailyAdapter
from quant_data.sources.tushare.bse_mapping import TushareBseMappingAdapter
from quant_data.sources.tushare.index_member_all import TushareIndexMemberAllAdapter
from quant_data.sources.galaxy.client import GalaxyClient
from quant_data.sources.galaxy.stock_1min import GalaxyStock1MinAdapter
from quant_data.sources.galaxy.index_weight import GalaxyIndexWeightAdapter
from quant_data.sources.local.stock_1min import LocalParquetStock1MinAdapter


def _maintain(args):
    """维护现有库，不加载供应商凭据、不创建业务表，也不自动迁移 Meta。"""
    try:
        # 维护必须指向已有文件，防止路径笔误生成一个空数据库。
        if not args.db.is_file():
            raise ValueError(f"Database does not exist: {args.db}")
        with duckdb.connect(str(args.db)) as con:
            if not db.check_meta(con):
                raise ValueError("Database has no Meta schema")
            con.execute("SET TimeZone = 'Asia/Shanghai'")
            # 独立进程取得写连接后才允许收尾；留存预览不隐式修改遗留 Run。
            if args.meta_command == "reconcile":
                # 冷修复文件与 Meta 尚未闭合时，禁止普通收尾掩盖提交点。
                stock_1min_storage.assert_no_pending_repair(con)
                result = {"reconciled_runs": audit.reconcile(con)}
            else:
                root = args.archive_dir or args.db.resolve().with_suffix(".audit")
                result = maintenance.retain(con, root, apply=args.apply)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, duckdb.Error) as exc:
        print(json.dumps({"status": "FAILED", "error": str(exc)}, ensure_ascii=False))
        return 1


def _minute_storage(args):
    """分钟存储维护；只读命令不写库，recover 先于普通 reconcile，repair 显式注入冷发布器。"""
    secrets = []
    read_only = args.minute_command in ("status", "verify", "plan-promotion")
    try:
        if not args.db.is_file():
            raise ValueError(f"Database does not exist: {args.db}")
        with duckdb.connect(str(args.db), read_only=read_only) as con:
            if not db.check_meta(con):
                raise ValueError("Database has no Meta schema")
            # 审计时间展示与 reconcile 统一采用上海时区；只读查询也保持一致。
            con.execute("SET TimeZone = 'Asia/Shanghai'")
            if args.minute_command == "recover":
                result = stock_1min_storage.recover(con)
                output = result
            elif args.minute_command == "repair":
                params = {"start_date": args.start_date, "end_date": args.end_date}
                db.initialize(con, Stock1MinDataset())
                # 未完成冷修复和跨区请求均在源文件读取或供应商请求之前拒绝。
                stock_1min_storage.assert_no_pending_repair(con)
                stock_1min_storage.assert_cold_request(con, params)
                reconciled = audit.reconcile(con)
                stock_1min_storage.assert_no_active_minute_run(con)
                if args.source_parquet is not None:
                    if args.start_date != args.end_date:
                        raise ValueError("Local Parquet repair requires start_date=end_date")
                    if args.parallel is not None or args.ts_code is not None:
                        raise ValueError("Local Parquet repair does not accept --parallel or --ts-code")
                    if args.source_parquet.name != f"{args.start_date}.parquet":
                        raise ValueError("Local Parquet filename must be YYYYMMDD.parquet and match --start-date")
                    params["source"] = LocalParquetStock1MinAdapter.inspect(args.source_parquet)
                    adapter = LocalParquetStock1MinAdapter(params["source"])
                else:
                    values = dotenv_values(".env")
                    username = (values.get("AD_USERNAME") or os.environ.get("AD_USERNAME", "")).strip()
                    password = (values.get("AD_PASSWORD") or os.environ.get("AD_PASSWORD", "")).strip()
                    if not username or not password:
                        raise ValueError("Set AD_USERNAME and AD_PASSWORD for Galaxy cold repair")
                    secrets = [username, password]
                    os.environ["AD_USERNAME"], os.environ["AD_PASSWORD"] = username, password
                    params["parallel"] = args.parallel or 2
                    if args.ts_code:
                        params["ts_codes"] = args.ts_code
                    # 缺表时不抛原始 CatalogException，交给 Runner 的正式依赖检查记录失败。
                    has_mapping = con.execute("""
                        SELECT count(*) FROM information_schema.tables
                        WHERE table_schema='canonical' AND table_name='bse_mapping'
                    """).fetchone()[0]
                    mapping = dict(con.execute("SELECT n_code,o_code FROM canonical.bse_mapping").fetchall()) if has_mapping else {}
                    adapter = GalaxyStock1MinAdapter(GalaxyClient(parallel=params["parallel"]), mapping)
                result = run(con, Stock1MinDataset(), adapter, params,
                             RunOptions(args.landing_dir, args.keep_artifacts),
                             publish_fn=stock_1min_storage.publish_cold)
                output = control_data(result)
                if reconciled:
                    output["reconciled_runs"] = reconciled
            else:
                if args.minute_command == "promote":
                    db.initialize(con, Stock1MinDataset())
                if args.minute_command == "status":
                    result = stock_1min_storage.status(con)
                elif args.minute_command == "verify":
                    result = stock_1min_storage.verify(con, with_hashes=args.with_hashes)
                elif args.minute_command == "plan-promotion":
                    result = stock_1min_storage.plan_promotion(con, args.cutoff, args.cold_root)
                else:
                    result = stock_1min_storage.promote(con, args.cutoff, args.cold_root)
                output = result
        output = json.dumps(output, ensure_ascii=False)
        for secret in secrets:
            output = output.replace(secret, "<redacted>")
        print(output)
        if args.minute_command == "repair":
            return 0 if result.status == "SUCCESS" else 1
        return 0 if result["status"] == "OK" else 1
    except (ValueError, OSError, duckdb.Error) as exc:
        message = str(exc)
        for secret in secrets:
            message = message.replace(secret, "<redacted>")
        print(json.dumps({"status": "FAILED", "error": message}, ensure_ascii=False))
        return 1


def _minute_5min(args):
    """派生维护只写 storage/serving；只读命令不初始化，也不加载来源凭据。"""
    try:
        if not args.db.is_file():
            raise ValueError(f"Database does not exist: {args.db}")
        with duckdb.connect(str(args.db), read_only=args.five_command != "sync") as con:
            if not db.check_meta(con):
                raise ValueError("Database has no Meta schema")
            con.execute("SET TimeZone = 'Asia/Shanghai'")
            if args.five_command == "sync":
                result = stock_5min.sync(con, root=args.root, start_date=args.start_date, end_date=args.end_date)
            elif args.five_command == "status":
                result = stock_5min.status(con)
            else:
                result = stock_5min.verify(con, with_hashes=args.with_hashes)
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["status"] == "OK" else 1
    except (ValueError, OSError, duckdb.Error) as exc:
        print(json.dumps({"status": "FAILED", "error": str(exc)}, ensure_ascii=False))
        return 1


def _risk(args):
    """风险派生维护独立于 ingestion；只读检查不创建数据库或加载供应商凭据。"""
    from quant_data.risk import storage
    import pyarrow as pa
    try:
        if not args.db.is_file():
            raise ValueError(f'Database does not exist: {args.db}')
        with duckdb.connect(str(args.db),read_only=args.risk_command!='sync') as con:
            if not db.check_meta(con):
                raise ValueError('Database has no Meta schema')
            con.execute("SET TimeZone = 'Asia/Shanghai'")
            if args.risk_command=='sync':
                result=storage.sync(con,root=args.root,start_date=args.start_date,end_date=args.end_date,
                                    with_hashes=args.with_hashes)
            elif args.risk_command=='verify':
                result=storage.verify(con,with_hashes=args.with_hashes)
            else:
                result=storage.status(con)
        print(json.dumps(result,ensure_ascii=False))
        return 0 if result['status']=='OK' else 1
    except (ValueError,OSError,duckdb.Error,pa.ArrowException) as exc:
        print(json.dumps({'status':'FAILED','error':str(exc)},ensure_ascii=False))
        return 1


def main():
    """装配 ingestion、分钟存储维护或独立 Meta 维护；失败返回非零。"""
    parser = argparse.ArgumentParser(description="Personal quantitative database ingestion")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest")
    ingest.add_argument("dataset", choices=["stock_basic", "trade_calendar", "suspend_daily", "stock_st", "index_basic", "stock_daily", "index_daily", "bse_mapping", "stock_1min", "stk_limit", "daily_basic", "adj_factor", "index_member_all", "index_weight"])
    ingest.add_argument("--db", type=Path, default=Path("data/warehouse.duckdb"))
    ingest.add_argument("--landing-dir", type=Path, default=Path("data/landing"))
    ingest.add_argument("--keep-artifacts", action="store_true", help="保留完整阶段产物供 walkthrough")
    ingest.add_argument("--start-date", help="日期型 Dataset 开始日期，YYYYMMDD")
    ingest.add_argument("--end-date", help="日期型 Dataset 结束日期，YYYYMMDD，包含当日")
    ingest.add_argument("--ts-code", action="append", help="index_daily、stock_1min 银河：选择代码，可重复")
    ingest.add_argument("--index-code", action="append", help="仅 index_weight：选择支持的指数，可重复")
    ingest.add_argument("--parallel", type=int, choices=(2, 4), help="仅 stock_1min：银河单会话请求并行度")
    ingest.add_argument("--source-parquet", type=Path, help="仅 stock_1min：使用单日网盘本地 Parquet，不请求银河")
    meta = commands.add_parser("meta", help="独立审计收尾与留存维护")
    maintenance_commands = meta.add_subparsers(dest="meta_command", required=True)
    reconcile = maintenance_commands.add_parser("reconcile", help="收尾遗留 RUNNING，不重新获取或发布")
    reconcile.add_argument("--db", type=Path, required=True)
    retain = maintenance_commands.add_parser("retain", help="预览 60 天归档／365 天过期")
    retain.add_argument("--db", type=Path, required=True)
    retain.add_argument("--archive-dir", type=Path, help="默认使用数据库同目录的 <库名>.audit")
    retain.add_argument("--apply", action="store_true", help="实际执行归档、过期及删除重试")
    minute = commands.add_parser("minute-storage", help="stock_1min 冷热存储维护")
    minute_commands = minute.add_subparsers(dest="minute_command", required=True)
    for name in ("status", "verify"):
        command = minute_commands.add_parser(name)
        command.add_argument("--db", type=Path, required=True)
        if name == "verify":
            command.add_argument("--with-hashes", action="store_true", help="同时计算全部冷文件 SHA-256")
    for name in ("plan-promotion", "promote"):
        command = minute_commands.add_parser(name)
        command.add_argument("--db", type=Path, required=True)
        command.add_argument("--cutoff", required=True, help="新的冷区截止日期，YYYY-MM-DD 或 YYYYMMDD")
        command.add_argument("--cold-root", type=Path, help="首次晋级必须提供；已有状态必须保持一致")
    repair = minute_commands.add_parser("repair", help="停读写窗口内修复全部位于冷区的分钟 Unit")
    repair.add_argument("--db", type=Path, required=True)
    repair.add_argument("--landing-dir", type=Path, default=Path("data/landing"))
    repair.add_argument("--keep-artifacts", action="store_true")
    repair.add_argument("--start-date", required=True)
    repair.add_argument("--end-date", required=True)
    repair.add_argument("--parallel", type=int, choices=(2, 4))
    repair.add_argument("--ts-code", action="append")
    repair.add_argument("--source-parquet", type=Path)
    recover = minute_commands.add_parser("recover", help="只闭合上次冷修复，不获取新数据")
    recover.add_argument("--db", type=Path, required=True)
    five = commands.add_parser("minute-5min", help="已发布分钟行情的五分钟派生维护")
    five_commands = five.add_subparsers(dest="five_command", required=True)
    five_sync = five_commands.add_parser("sync", help="按源版本及文件状态逐日重算派生")
    five_sync.add_argument("--db", type=Path, required=True)
    five_sync.add_argument("--root", type=Path)
    five_sync.add_argument("--start-date")
    five_sync.add_argument("--end-date")
    for name in ("status", "verify"):
        command = five_commands.add_parser(name)
        command.add_argument("--db", type=Path, required=True)
        if name == "verify":
            command.add_argument("--with-hashes", action="store_true")

    risk = commands.add_parser('risk',help='已发布日频事实的风险模型派生维护')
    risk_commands = risk.add_subparsers(dest='risk_command',required=True)
    for name in ('sync','status','verify'):
        command=risk_commands.add_parser(name)
        command.add_argument('--db',type=Path,required=True)
        if name=='sync':
            command.add_argument('--root',type=Path)
            command.add_argument('--start-date')
            command.add_argument('--end-date')
        if name in ('sync','verify'):
            command.add_argument('--with-hashes',action='store_true')

    args = parser.parse_args()
    if args.command=='risk':
        return _risk(args)
    if args.command == "meta":
        return _maintain(args)
    if args.command == "minute-5min":
        return _minute_5min(args)
    if args.command == "minute-storage":
        return _minute_storage(args)
    # CLI 边界：按日期发布的数据必须显式给出完整区间，完整快照不能接受子集日期。
    params = {}
    if args.dataset in ("trade_calendar", "suspend_daily", "stock_st", "stock_daily", "index_daily", "stock_1min", "stk_limit", "daily_basic", "adj_factor", "index_weight"):
        # 业务检查：不猜测任何日集合的目标起止日期，必须同时给出区间两端。
        if args.start_date is None or args.end_date is None:
            parser.error(f"{args.dataset} requires --start-date and --end-date")
        # 业务传递：原样交给 Dataset 校验日期及闭区间顺序，不在入口补默认边界或过滤休市日。
        params = {"start_date": args.start_date, "end_date": args.end_date}
    elif args.start_date is not None or args.end_date is not None:
        # 业务检查：快照只能整表替换，禁止将日期子集误作完整快照。
        parser.error(f"{args.dataset} does not accept date filters")
    # 业务边界：指数/银河分钟子集不能改变其他 Dataset 的完整日/快照政策；成员由 Dataset 核对。
    if args.ts_code is not None:
        if args.dataset not in ("index_daily", "stock_1min"):
            parser.error("--ts-code is only supported for index_daily and Galaxy stock_1min")
        params["ts_codes"] = args.ts_code
    if args.index_code is not None:
        if args.dataset != "index_weight":
            parser.error("--index-code is only supported for index_weight")
        params["index_codes"] = args.index_code
    if args.parallel is not None and args.dataset != "stock_1min":
        parser.error("--parallel is only supported for stock_1min")
    local_minute = args.source_parquet is not None
    if local_minute:
        # 本地契约固定一日一文件；文件名是计划边界，内部日期仍在 prepare 复核。
        if args.dataset != "stock_1min":
            parser.error("--source-parquet is only supported for stock_1min")
        if args.parallel is not None:
            parser.error("--parallel is not supported with --source-parquet")
        if args.ts_code is not None:
            parser.error("--ts-code is not supported with --source-parquet")
        if args.start_date != args.end_date:
            parser.error("--source-parquet requires start_date=end_date")
        if args.source_parquet.name != f"{args.start_date}.parquet":
            parser.error("Local Parquet filename must be YYYYMMDD.parquet and match --start-date")
        try:
            params["source"] = LocalParquetStock1MinAdapter.inspect(args.source_parquet)
        except (ValueError, OSError) as exc:
            print(json.dumps({"status": "FAILED", "error": str(exc)}, ensure_ascii=False))
            return 1
    elif args.dataset == "stock_1min":
        params["parallel"] = args.parallel or 2
    # 凭据优先使用项目 .env，再取环境变量；本地文件 Run 不加载任何供应商凭据要求。
    values = dotenv_values(".env")
    token = (values.get("TUSHARE_TOKEN") or os.environ.get("TUSHARE_TOKEN", "")).strip()
    ad_username = (values.get("AD_USERNAME") or os.environ.get("AD_USERNAME", "")).strip()
    ad_password = (values.get("AD_PASSWORD") or os.environ.get("AD_PASSWORD", "")).strip()
    if local_minute:
        pass
    elif args.dataset in ("stock_1min", "index_weight"):
        if not ad_username or not ad_password:
            parser.error("Set AD_USERNAME and AD_PASSWORD in the project .env or environment")
        os.environ["AD_USERNAME"], os.environ["AD_PASSWORD"] = ad_username, ad_password
    elif not token:
        parser.error("Set TUSHARE_TOKEN in the project .env or environment")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    try:
        # 显式组合业务契约、供应商适配器和通信 Client，再用同一连接执行初始化与完整 Run。
        if args.dataset == "stock_basic":
            dataset = StockBasicDataset()
            adapter = TushareStockBasicAdapter(TushareClient(token))
        elif args.dataset == "trade_calendar":
            # 业务装配：trade_calendar 固定采用 SSE 专属契约与适配器，不由用户参数改成其他市场。
            dataset = TradeCalendarDataset()
            adapter = TushareTradeCalendarAdapter(TushareClient(token))
        elif args.dataset == "suspend_daily":
            # 业务装配：停复牌自行声明 SSE 日历依赖，不自动触发日历获取或借用当前股票表。
            dataset = SuspendDailyDataset()
            adapter = TushareSuspendDailyAdapter(TushareClient(token))
        elif args.dataset == "stock_st":
            # 业务装配：ST 日名单依赖成功 SSE 日历，零行由自身业务验收阻断。
            dataset = StockStDataset()
            adapter = TushareStockStAdapter(TushareClient(token))
        elif args.dataset == "index_basic":
            # 业务装配：指数快照无日历依赖，固定白名单及申万过滤后整表替换。
            dataset = IndexBasicDataset()
            adapter = TushareIndexBasicAdapter(TushareClient(token))
        elif args.dataset == "stock_daily":
            dataset = StockDailyDataset()
            adapter = TushareStockDailyAdapter(TushareClient(token))
        elif args.dataset == "daily_basic":
            # 业务装配：默认十八字段按交易日完整替换，仅由本 Dataset 声明日历依赖。
            dataset = DailyBasicDataset()
            adapter = TushareDailyBasicAdapter(TushareClient(token))
        elif args.dataset == "adj_factor":
            # 业务装配：只保存全市场原始因子，依赖日历，不触发复权计算或上游获取。
            dataset = AdjFactorDataset()
            adapter = TushareAdjFactorAdapter(TushareClient(token))
        elif args.dataset == "stk_limit":
            # 业务装配：全市场价格按日替换，专属分页不改变现有共享接口。
            dataset = StkLimitDataset()
            adapter = TushareStkLimitAdapter(TushareClient(token))
        elif args.dataset == "bse_mapping":
            dataset = BseMappingDataset()
            adapter = TushareBseMappingAdapter(TushareClient(token))
        elif args.dataset == "index_member_all":
            # 业务装配：当前与历史共同构成完整快照，无日历或当前证券名单依赖。
            dataset = IndexMemberAllDataset()
            adapter = TushareIndexMemberAllAdapter(TushareClient(token))
        elif args.dataset == "stock_1min":
            dataset = Stock1MinDataset()
            if local_minute:
                adapter = LocalParquetStock1MinAdapter(params["source"])
            else:
                adapter = None
        elif args.dataset == "index_weight":
            # 业务装配：权重单日响应未验证并发，内部固定串行，不开放分钟并行参数。
            dataset = IndexWeightDataset()
            adapter = GalaxyIndexWeightAdapter(GalaxyClient(parallel=1))
        else:
            dataset = IndexDailyDataset()
            adapter = TushareIndexDailyAdapter(TushareClient(token))
        with duckdb.connect(str(args.db)) as con:
            db.initialize(con, dataset)
            # recover 必须先于任何入口的 audit.reconcile() 闭合文件与 Meta 状态，避免其他 Dataset 提前收尾冷修复 Run。
            stock_1min_storage.assert_no_pending_repair(con)
            if args.dataset == "stock_1min":
                # 供应商请求前执行热区边界门禁，拒绝冷区或跨 cutoff 写入。
                stock_1min_storage.assert_hot_request(con, params)
            # 只在独立 CLI 启动、登记新 Run 前收尾；Runner 的普通调用不扫描活动运行。
            reconciled = audit.reconcile(con)
            if args.dataset == "stock_1min" and not local_minute:
                # 组合根显式读取映射；Runner 随后仍通过正式依赖检查固定并复核其版本。
                has_mapping = con.execute("""
                    SELECT count(*) FROM information_schema.tables
                    WHERE table_schema='canonical' AND table_name='bse_mapping'
                """).fetchone()[0]
                mapping = dict(con.execute("SELECT n_code,o_code FROM canonical.bse_mapping").fetchall()) if has_mapping else {}
                adapter = GalaxyStock1MinAdapter(GalaxyClient(parallel=params["parallel"]), mapping)
            result = run(con, dataset, adapter, params, RunOptions(args.landing_dir, args.keep_artifacts))
    except (ValueError, OSError, duckdb.Error) as exc:
        message = str(exc)
        for secret in (token, ad_password):
            if secret:
                message = message.replace(secret, "<redacted>")
        print(json.dumps({"status": "FAILED", "error": message}, ensure_ascii=False))
        return 1
    output_data = control_data(result)
    if reconciled:
        output_data["reconciled_runs"] = reconciled
    output = json.dumps(output_data, ensure_ascii=False)
    for secret in (token, ad_password):
        if secret:
            output = output.replace(secret, "<redacted>")
    print(output)
    # CLI 结局：仅业务 SUCCESS 返回 0；PARTIAL 也返回非零，诊断状态在结果中独立表达。
    return 0 if result.status == "SUCCESS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
