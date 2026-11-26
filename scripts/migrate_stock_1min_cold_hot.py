"""从只读旧库构建 stock_1min 独立冷热候选产物；显式 --install 才安装到新路径。"""

import argparse
from datetime import date, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from quant_data import db
from quant_data.datasets import stock_1min_storage as storage
from quant_data.datasets.adj_factor import AdjFactorDataset
from quant_data.datasets.bse_mapping import BseMappingDataset
from quant_data.datasets.daily_basic import DailyBasicDataset
from quant_data.datasets.index_basic import IndexBasicDataset
from quant_data.datasets.index_daily import IndexDailyDataset
from quant_data.datasets.index_member_all import IndexMemberAllDataset
from quant_data.datasets.index_weight import IndexWeightDataset
from quant_data.datasets.stock_1min import Stock1MinDataset
from quant_data.datasets.stock_basic import StockBasicDataset
from quant_data.datasets.stock_daily import StockDailyDataset
from quant_data.datasets.stock_st import StockStDataset
from quant_data.datasets.stk_limit import StkLimitDataset
from quant_data.datasets.suspend_daily import SuspendDailyDataset
from quant_data.datasets.trade_calendar import TradeCalendarDataset
from quant_data.db import relation, transaction

DATASETS = (
    StockBasicDataset(), TradeCalendarDataset(), SuspendDailyDataset(), StockStDataset(),
    IndexBasicDataset(), IndexMemberAllDataset(), StockDailyDataset(), DailyBasicDataset(),
    AdjFactorDataset(), IndexDailyDataset(), IndexWeightDataset(), StkLimitDataset(),
    BseMappingDataset(), Stock1MinDataset(),
)
META_TABLES = ("run", "run_unit", "run_dependency", "request_attempt", "validation_check", "publication", "coverage")
FIELDS = ",".join(storage.LOGICAL_COLUMNS)


def file_sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def _identity(path):
    path = Path(path)
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": file_sha256(path)}


def _connect(path, *, read_only=False):
    con = duckdb.connect(str(path), read_only=read_only)
    try:
        # 真实全历史扫描使用受控资源；15 GiB 主机上的默认 32 线程/12.4 GiB 配置已出现分配失败。
        con.execute("SET threads=4")
        con.execute("SET memory_limit='4GB'")
        return con
    except BaseException:
        con.close()
        raise


def _source_preflight(path):
    if not path.is_file():
        raise ValueError(f"source_backup does not exist: {path}")
    if Path(str(path) + ".wal").exists():
        raise ValueError("source_backup has a WAL; provide a closed, verified full backup")
    with _connect(str(path), read_only=True) as con:
        db.check_meta(con)
        kind = con.execute("""
            SELECT table_type FROM information_schema.tables
            WHERE table_schema='canonical' AND table_name='stock_1min'
        """).fetchone()
        if not kind or kind[0] != "BASE TABLE":
            raise ValueError("Migration source must contain the legacy native canonical.stock_1min table")
        running = con.execute("SELECT count(*) FROM meta.run WHERE status='RUNNING'").fetchone()[0]
        if running:
            raise ValueError("source_backup contains active RUNNING runs")


def _copy_sequence(con):
    source = con.execute("""
        SELECT sql FROM duckdb_sequences()
        WHERE database_name='backup' AND schema_name='meta' AND sequence_name='publication_seq'
    """).fetchone()
    if source is None:
        raise ValueError("source_backup has no meta.publication_seq")
    source = source[0]
    current = con.execute("""
        SELECT sql FROM duckdb_sequences()
        WHERE database_name=current_database() AND schema_name='meta' AND sequence_name='publication_seq'
    """).fetchone()[0]
    # 跨连接 last_value/start_value 的展示时点不同；SQL 中 START 才是双方都一致的下一个值。
    def next_value(definition):
        return int(definition.rsplit(" START ", 1)[1].split()[0])
    remaining = next_value(source) - next_value(current)
    if remaining < 0:
        raise ValueError("Candidate publication sequence unexpectedly exceeds source")
    # 当前 DuckDB 不支持 ALTER SEQUENCE RESTART；只推进新候选序列，不产生 Publication。
    # 用聚合消费 nextval，避免千万级 Publication 序列在 Python 侧物化为巨型元组列表。
    if remaining:
        con.execute("SELECT count(nextval('meta.publication_seq')) FROM range(?)", [remaining]).fetchone()
    actual = con.execute("""
        SELECT sql FROM duckdb_sequences()
        WHERE database_name=current_database() AND schema_name='meta' AND sequence_name='publication_seq'
    """).fetchone()[0]
    if actual != source:
        raise ValueError(f"Publication sequence differs after migration: source={source}, candidate={actual}")
    return {"source": source, "candidate": actual}


def _set_difference(con, left, right):
    return con.execute(f"""
        SELECT (SELECT count(*) FROM (SELECT * FROM {left} EXCEPT ALL SELECT * FROM {right})),
               (SELECT count(*) FROM (SELECT * FROM {right} EXCEPT ALL SELECT * FROM {left}))
    """).fetchone()


def _compare_day(con, source_relation, day):
    day = date.fromisoformat(day).isoformat()
    source = f"(SELECT {FIELDS} FROM {relation(source_relation)} WHERE trade_date=DATE '{day}')"
    candidate = f"(SELECT {FIELDS} FROM canonical.stock_1min WHERE trade_date=DATE '{day}')"
    differences = _set_difference(con, source, candidate)
    if differences != (0, 0):
        raise ValueError(f"Migration daily reconciliation failed on {day}: {differences}")
    rows = con.execute(f"SELECT count(*) FROM {source}").fetchone()[0]
    return {"trade_date": day, "rows": rows, "source_only": 0, "candidate_only": 0}


def _dbt_build(path):
    # 使用临时工作目录存放 target/logs，避免在生产库或候选库旁遗留验证目录。
    with TemporaryDirectory(prefix="quant-data-dbt-") as directory:
        work_root = Path(directory)
        env = {**os.environ, "QUANT_DATA_DB": str(path),
               "DBT_TARGET_PATH": str(work_root / "dbt-target"), "DBT_LOG_PATH": str(work_root / "dbt-logs"),
               "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
        started = time.perf_counter()
        result = subprocess.run([str(Path(sys.executable).with_name("dbt")), "build", "--project-dir", str(PROJECT_ROOT / "dbt"),
                                 "--profiles-dir", str(PROJECT_ROOT / "dbt"), "--no-use-colors"],
                                cwd=PROJECT_ROOT, env=env, capture_output=True, text=True, timeout=180)
        if result.returncode:
            raise ValueError("dbt build failed during migration:\n" + result.stdout + result.stderr)
        return {"status": "OK", "elapsed_seconds": round(time.perf_counter() - started, 3)}


def _scanning_files(plan):
    match = re.search(r"Scanning Files:\s*(\d+)\s*/\s*(\d+)", plan)
    return (int(match[1]), int(match[2])) if match else None


def _query_acceptance(path, cutoff):
    result = {}
    with _connect(str(path), read_only=True) as con:
        for name, predicate in (("cold_only", f"trade_date<=DATE '{cutoff}'"),
                                ("hot_only", f"trade_date>DATE '{cutoff}'"),
                                ("cross_storage", "true")):
            started = time.perf_counter()
            rows = con.execute(f"SELECT count(*) FROM canonical.stock_1min WHERE {predicate}").fetchone()[0]
            plan = "\n".join(row[1] for row in con.execute(
                f"EXPLAIN SELECT * FROM canonical.stock_1min WHERE {predicate}").fetchall())
            if name == "cold_only" and "STOCK_1MIN_HOT" in plan.upper():
                raise ValueError("Cold-only query did not prune the hot branch")
            if name == "hot_only" and "READ_PARQUET" in plan.upper():
                raise ValueError("Hot-only query did not prune the cold branch")
            result[name] = {"rows": rows, "elapsed_seconds": round(time.perf_counter() - started, 4)}
        latest_cold = con.execute(
            "SELECT max(trade_date) FROM canonical.stock_1min WHERE trade_date<=?::DATE", [cutoff]
        ).fetchone()[0]
        if latest_cold is not None:
            day = latest_cold.isoformat()
            week_start = (latest_cold - timedelta(days=6)).isoformat()
            for name, predicate in (("single_day_cold", f"trade_date=DATE '{day}'"),
                                    ("single_week_cold", f"trade_date>=DATE '{week_start}' AND trade_date<=DATE '{day}'")):
                started = time.perf_counter()
                rows = con.execute(f"SELECT count(*) FROM canonical.stock_1min WHERE {predicate}").fetchone()[0]
                plan = "\n".join(row[1] for row in con.execute(
                    f"EXPLAIN SELECT * FROM canonical.stock_1min WHERE {predicate}").fetchall())
                if "STOCK_1MIN_HOT" in plan.upper():
                    raise ValueError(f"{name} query did not prune the hot branch")
                scanned = _scanning_files(plan)
                # 单日冷查询必须只扫描 1 个日文件，确认日期范围下推生效。
                if name == "single_day_cold" and scanned is not None and scanned[0] != 1:
                    raise ValueError(f"Single-day cold query did not prune files: {scanned}")
                entry = {"rows": rows, "elapsed_seconds": round(time.perf_counter() - started, 4)}
                if scanned is not None:
                    entry["scanned_files"], entry["total_files"] = scanned
                result[name] = entry
        first = con.execute("SELECT min(ts_code) FROM canonical.stock_1min").fetchone()[0]
        started = time.perf_counter()
        rows = con.execute("SELECT count(*) FROM canonical.stock_1min WHERE ts_code=?", [first]).fetchone()[0]
        result["single_stock_history"] = {"ts_code": first, "rows": rows,
                                                "elapsed_seconds": round(time.perf_counter() - started, 4)}
    return result


def _reuse_day_files(con, cold_days, cold_root, *, ordering_days=None):
    root = Path(cold_root).resolve()
    staging = root / "staging"
    staging_files = sorted(path for path in staging.rglob("*") if path.is_file()) if staging.exists() else []
    if staging_files:
        # 复用只接受已经闭合的日文件集合；任何暂存文件都表示上次导出仍需人工诊断。
        raise ValueError(f"Reused export_root contains unfinished staging files: "
                         f"{[str(path) for path in staging_files[:3]]}")
    expected = {storage.day_file(root, day).resolve(): day for day in cold_days}
    files_root = root / "files"
    actual = {path.resolve() for path in files_root.rglob("*") if path.is_file()} if files_root.exists() else set()
    missing = sorted(set(expected) - actual)
    unexpected = sorted(actual - set(expected))
    if missing or unexpected:
        # 文件集合必须精确匹配源备份的冷日集合，不能把残缺或混入其他批次的目录交给 View。
        raise ValueError(f"Reused cold file set differs: missing={len(missing)}, unexpected={len(unexpected)}, "
                         f"missing_examples={[str(path) for path in missing[:3]]}, "
                         f"unexpected_examples={[str(path) for path in unexpected[:3]]}")
    reports = []
    for path, day in sorted(expected.items(), key=lambda item: item[1]):
        # 完整复用默认检查全部排序；REDUCED 恢复显式只对抽样日做全行排序检查。
        check_ordering = ordering_days is None or day in ordering_days
        report = storage.inspect_day_file(con, path, day, with_hash=True, check_ordering=check_ordering)
        report.update({"final_path": str(path), "reused": True,
                       "ordering_checked": check_ordering})
        reports.append(report)
    return reports


def build_candidate(args):
    _source_preflight(args.source_backup)
    source_identity = _identity(args.source_backup)
    candidate = _connect(str(args.candidate_path))
    try:
        for dataset in DATASETS:
            db.initialize(candidate, dataset)
        source_path = str(args.source_backup).replace("'", "''")
        candidate.execute(f"ATTACH '{source_path}' AS backup (READ_ONLY)")
        source_schema = candidate.execute("DESCRIBE backup.canonical.stock_1min").fetchall()
        hot_schema = candidate.execute("DESCRIBE canonical.stock_1min_hot").fetchall()
        if [(r[0], r[1]) for r in source_schema] != [(r[0], r[1]) for r in hot_schema]:
            raise ValueError("Legacy minute source schema differs from the ten-column hot contract")
        nullable = candidate.execute("""
            SELECT is_nullable FROM duckdb_columns()
            WHERE database_name='backup' AND schema_name='canonical'
              AND table_name='stock_1min' AND column_name='amount'
        """).fetchone()
        if nullable is None:
            raise ValueError("Legacy stock_1min amount column is missing")
        source_amount_nullable = nullable[0]
        # 真实旧库可保留 2026-11-18 前的 amount NOT NULL；候选热表已由正式初始化强制为可空。
        # 这里只允许旧物理约束向当前契约放宽，全部业务值仍由后续逐日双向 EXCEPT ALL 核对。
        source_canonical = [row[0] for row in candidate.execute("""
            SELECT table_name FROM duckdb_tables()
            WHERE database_name='backup' AND schema_name='canonical' ORDER BY table_name
        """).fetchall()]
        canonical_tables = [row[0] for row in candidate.execute("""
            SELECT table_name FROM duckdb_tables()
            WHERE database_name=current_database() AND schema_name='canonical' ORDER BY table_name
        """).fetchall()]
        expected_source = sorted("stock_1min" if t == "stock_1min_hot" else t for t in canonical_tables)
        if source_canonical != expected_source:
            raise ValueError(f"Canonical table set differs: source={source_canonical}, expected={expected_source}")
        for table in canonical_tables:
            if table != "stock_1min_hot":
                # 其他 Canonical 保持当前 DDL、约束和字段顺序，不做业务转换。
                candidate.execute(f"INSERT INTO {relation('canonical.' + table)} "
                                  f"SELECT * FROM {relation('backup.canonical.' + table)}")
        for table in META_TABLES:
            candidate.execute(f"INSERT INTO {relation('meta.' + table)} SELECT * FROM {relation('backup.meta.' + table)}")
        candidate.execute("""
            INSERT INTO canonical.stock_1min_hot SELECT * FROM backup.canonical.stock_1min
            WHERE trade_date>?::DATE
        """, [args.cutoff])
        sequence = _copy_sequence(candidate)
        cold_days = [row[0].isoformat() for row in candidate.execute("""
            SELECT DISTINCT trade_date FROM backup.canonical.stock_1min
            WHERE trade_date<=?::DATE ORDER BY 1
        """, [args.cutoff]).fetchall()]
        if not cold_days:
            raise ValueError("No cold rows exist at or below cutoff; refusing to create an empty-glob View")
        if args.reuse_cold_files:
            # 仅复用外部日文件；候选库始终新建，避免恢复中断候选 WAL 或猜测上次提交阶段。
            files = _reuse_day_files(candidate, cold_days, args.export_root)
        else:
            migration_id = f"migration-{uuid4()}"
            files = [storage.export_day_file(candidate, "backup.canonical.stock_1min", day,
                                             args.export_root, migration_id) for day in cold_days]
            # 清理导出阶段已移空的 staging 子目录，避免同盘安装把空目录带入正式 cold_root。
            storage._prune_empty_dirs(args.export_root / "staging" / migration_id, args.export_root)
        with transaction(candidate):
            storage.configure_state(candidate, args.cutoff, args.export_root)
        all_days = [row[0].isoformat() for row in candidate.execute(
            "SELECT DISTINCT trade_date FROM backup.canonical.stock_1min ORDER BY 1").fetchall()]
        daily = [_compare_day(candidate, "backup.canonical.stock_1min", day) for day in all_days]
        canonical_reconciliation, meta = _reconcile_non_minute(candidate, canonical_tables)
        # 新导出或复用前均已记录全部冷文件哈希；此处走轻量存储边界与 Coverage 行数校验。
        verification = storage.verify(candidate, with_hashes=False)
        if verification["status"] != "OK":
            raise ValueError(f"Candidate storage verification failed: {verification['errors']}")
    finally:
        candidate.close()
    if _identity(args.source_backup) != source_identity:
        raise ValueError("source_backup identity changed during migration")
    queries = _query_acceptance(args.candidate_path, args.cutoff)
    dbt = _dbt_build(args.candidate_path)
    return {"status": "OK", "source_backup": source_identity, "cutoff": args.cutoff,
            "source_amount_nullable": source_amount_nullable,
            "cold_files_reused": args.reuse_cold_files,
            "duckdb_resources": {"threads": 4, "memory_limit": "4GB"},
            "export_root": str(args.export_root), "candidate_path": str(args.candidate_path),
            "final_db_path": str(args.final_db_path), "final_cold_root": str(args.final_cold_root),
            "files": files, "daily_reconciliation": daily,
            "canonical_reconciliation": canonical_reconciliation, "meta_reconciliation": meta,
            "sequence": sequence, "storage_verification": verification,
            "queries": queries, "dbt": dbt, "installed": False,
            "capacity_bytes": {"candidate_parent_free": shutil.disk_usage(args.candidate_path.parent).free,
                               "export_parent_free": shutil.disk_usage(args.export_root.parent).free}}


def _copy_file_durable(source, target):
    """流式复制文件并 fsync，确保跨文件系统落盘后再切换。"""
    source, target = Path(source), Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as reader, target.open("xb") as writer:
        shutil.copyfileobj(reader, writer, 16 * 1024 * 1024)
        writer.flush()
        os.fsync(writer.fileno())
    storage._fsync_directory(target.parent)


def _install_cold_files(report, export_root, final_root):
    if export_root == final_root:
        return "UNCHANGED"
    if not export_root.is_dir():
        raise ValueError(f"export_root does not exist: {export_root}")
    if final_root.exists():
        raise ValueError(f"final_cold_root already exists; refusing to merge or replace: {final_root}")
    final_root.parent.mkdir(parents=True, exist_ok=True)
    if export_root.stat().st_dev == final_root.parent.stat().st_dev:
        # 清理空 staging 目录后在同文件系统原子重命名，不复制或删除生产旧库。
        storage._prune_empty_dirs(export_root / "staging", export_root)
        export_root.rename(final_root)
        storage._fsync_directory(final_root.parent)
        return "RENAMED_SAME_FILESYSTEM"
    temporary = final_root.with_name(f".{final_root.name}.{uuid4().hex}.installing")
    temporary.mkdir(parents=True, exist_ok=False)
    try:
        for item in report["files"]:
            source = Path(item["final_path"])
            target = storage.day_file(temporary, item["trade_date"])
            _copy_file_durable(source, target)
            if target.stat().st_size != item["bytes"] or file_sha256(target) != item["sha256"]:
                raise ValueError(f"Installed cold file identity mismatch: {target}")
        temporary.rename(final_root)
        storage._fsync_directory(final_root.parent)
        return "COPIED_AND_RENAMED_CROSS_FILESYSTEM"
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def _copy_candidate(candidate, final):
    if candidate == final:
        return "IN_PLACE_CANDIDATE"
    if not candidate.is_file():
        raise ValueError(f"candidate_path does not exist: {candidate}")
    # 迁移 Spec §3.3：候选库必须已关闭且无 WAL 后才可拷贝。
    if Path(str(candidate) + ".wal").exists():
        raise ValueError(f"candidate_path has a WAL; refusing to copy an uncheckpointed database: {candidate}")
    if final.exists():
        raise ValueError(f"final_db_path already exists; production replacement is a separate explicit action: {final}")
    final.parent.mkdir(parents=True, exist_ok=True)
    temporary = final.with_name(f".{final.name}.{uuid4().hex}.tmp")
    try:
        _copy_file_durable(candidate, temporary)
        if file_sha256(temporary) != file_sha256(candidate):
            raise ValueError("Candidate database SHA-256 differs after installation copy")
        with _connect(str(temporary), read_only=True) as con:
            verification = storage.verify(con, with_hashes=False)
            if verification["status"] != "OK":
                raise ValueError(f"Installed candidate failed read-only verification: {verification['errors']}")
        temporary.replace(final)
        storage._fsync_directory(final.parent)
        return "COPIED_TO_NEW_FINAL_PATH"
    finally:
        if temporary.exists():
            temporary.unlink()


def install_candidate(args, report):
    if args.final_db_path.exists():
        raise ValueError(f"final_db_path already exists; production replacement is a separate explicit action: "
                         f"{args.final_db_path}")
    if not args.candidate_path.is_file():
        raise ValueError(f"candidate_path does not exist: {args.candidate_path}")
    if Path(str(args.candidate_path) + ".wal").exists():
        raise ValueError(f"candidate_path has a WAL; refusing to install an uncheckpointed database: {args.candidate_path}")
    action = _install_cold_files(report, args.export_root, args.final_cold_root)
    with _connect(str(args.candidate_path)) as con:
        with transaction(con):
            storage.configure_state(con, args.cutoff, args.final_cold_root)
        # 一次带哈希验证即可同时检查最终落点结构和全部冷文件身份，避免再重算一遍 SHA-256。
        verification = storage.verify(con, with_hashes=True)
        if verification["status"] != "OK":
            raise ValueError(f"Final cold_root verification failed: {verification['errors']}")
        actual_hashes = {item["trade_date"]: item["sha256"] for item in verification["files"]}
        expected_hashes = {item["trade_date"]: item["sha256"] for item in report["files"]}
        if actual_hashes != expected_hashes:
            raise ValueError("Final cold file hash set differs from build report")
        con.execute("CHECKPOINT")
    database_action = _copy_candidate(args.candidate_path, args.final_db_path)
    final_queries = _query_acceptance(args.final_db_path, args.cutoff)
    final_dbt = _dbt_build(args.final_db_path)
    report.update({"installed": True, "cold_install_action": action, "database_install_action": database_action,
                   "final_storage_verification": verification,
                   "final_queries": final_queries, "final_dbt": final_dbt})
    return report


def _reconcile_non_minute(con, canonical_tables):
    canonical_reconciliation = {}
    for table in canonical_tables:
        if table == "stock_1min_hot":
            continue
        differences = _set_difference(con, relation("backup.canonical." + table), relation("canonical." + table))
        if differences != (0, 0):
            raise ValueError(f"Canonical reconciliation failed for {table}: {differences}")
        rows = con.execute(f"SELECT count(*) FROM {relation('canonical.' + table)}").fetchone()[0]
        canonical_reconciliation[table] = {"rows": rows, "source_only": 0, "candidate_only": 0}
    meta = {}
    for table in META_TABLES:
        differences = _set_difference(con, relation("backup.meta." + table), relation("meta." + table))
        if differences != (0, 0):
            raise ValueError(f"Meta reconciliation failed for {table}: {differences}")
        meta[table] = {"source_only": 0, "candidate_only": 0}
    return canonical_reconciliation, meta


def _compare_day_counts(con, source_relation):
    source = dict(con.execute(f"""
        SELECT trade_date::VARCHAR,count(*) FROM {relation(source_relation)} GROUP BY 1
    """).fetchall())
    candidate = dict(con.execute("""
        SELECT trade_date::VARCHAR,count(*) FROM canonical.stock_1min GROUP BY 1
    """).fetchall())
    differences = [{"trade_date": day, "source_rows": source.get(day, 0),
                    "candidate_rows": candidate.get(day, 0)}
                   for day in sorted(set(source) | set(candidate))
                   if source.get(day, 0) != candidate.get(day, 0)]
    if differences:
        # REDUCED 豁免逐行值对账，但所有日期的行数仍必须完全一致。
        raise ValueError(f"Reduced daily count reconciliation failed: {differences[:3]}")
    return [{"trade_date": day, "rows": rows, "source_rows": rows, "candidate_rows": rows}
            for day, rows in sorted(source.items())]


def _recovery_sample_days(con, source_relation, cutoff):
    source = relation(source_relation)
    boundary = con.execute(f"""
        SELECT min(trade_date) FILTER (WHERE trade_date<=?::DATE),
               max(trade_date) FILTER (WHERE trade_date<=?::DATE),
               min(trade_date) FILTER (WHERE trade_date>?::DATE),
               max(trade_date) FILTER (WHERE trade_date>?::DATE)
        FROM {source}
    """, [cutoff] * 4).fetchone()
    days = {value.isoformat() for value in boundary if value is not None}
    yearly = con.execute(f"""
        SELECT year(trade_date),min(trade_date),max(trade_date) FROM {source} GROUP BY 1
    """).fetchall()
    days.update(value.isoformat() for _, first, last in yearly for value in (first, last))
    # 本次真实中断点的定向样本只在源数据确有该日时加入，不改变其他恢复的确定性规则。
    interrupted = date(2024, 8, 8)
    if con.execute(f"SELECT count(*) FROM {source} WHERE trade_date=?", [interrupted]).fetchone()[0]:
        days.add(interrupted.isoformat())
    return sorted(days)


def _copy_interrupted_candidate(source, target):
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target:
        raise ValueError("Recovered candidate must be a new copy, not the interrupted database itself")
    target.parent.mkdir(parents=True, exist_ok=True)
    copies = {}
    for label, suffix in (("database", ""), ("wal", ".wal")):
        origin = Path(str(source) + suffix)
        if not origin.is_file():
            if label == "database":
                raise ValueError(f"Interrupted candidate does not exist: {origin}")
            continue
        destination = Path(str(target) + suffix)
        if destination.exists():
            raise ValueError(f"Recovered candidate product already exists: {destination}")
        identity = _identity(origin)
        _copy_file_durable(origin, destination)
        recovered_input = _identity(destination)
        if ((identity["bytes"], identity["sha256"])
                != (recovered_input["bytes"], recovered_input["sha256"])):
            raise ValueError(f"Interrupted candidate copy differs: {destination}")
        copies[label] = {"source": identity, "recovered_input": recovered_input}
    return copies


def _checkpoint_recovered_candidate(candidate_path, source_backup):
    with _connect(str(candidate_path)) as con:
        con.execute("CHECKPOINT")
        source_path = str(source_backup).replace("'", "''")
        con.execute(f"ATTACH '{source_path}' AS backup (READ_ONLY)")
        definitions = {}
        for database in ("backup", con.execute("SELECT current_database()").fetchone()[0]):
            definitions[database] = con.execute("""
                SELECT sql FROM duckdb_sequences()
                WHERE database_name=? AND schema_name='meta' AND sequence_name='publication_seq'
            """, [database]).fetchone()[0]
        current_name = con.execute("SELECT current_database()").fetchone()[0]
        source_sql, candidate_sql = definitions["backup"], definitions[current_name]
        next_value = int(source_sql.rsplit(" START ", 1)[1].split()[0])
        candidate_next = int(candidate_sql.rsplit(" START ", 1)[1].split()[0])
        if candidate_next != next_value:
            maximum = con.execute("SELECT max(publication_id) FROM backup.meta.publication").fetchone()[0]
            if maximum is not None and next_value <= maximum:
                raise ValueError("Source publication sequence does not exceed existing Publication IDs")
            default = con.execute("""
                SELECT column_default FROM duckdb_columns()
                WHERE database_name=current_database() AND schema_name='meta'
                  AND table_name='publication' AND column_name='publication_id'
            """).fetchone()[0]
            if default != "nextval('meta.publication_seq')":
                raise ValueError("Unexpected publication_id default; refusing sequence recovery")
            # WAL 后 nextval 可能在同一连接内正确但重开丢失；只在恢复副本事务性重建序列和原默认值。
            with transaction(con):
                con.execute("ALTER TABLE meta.publication ALTER COLUMN publication_id DROP DEFAULT")
                con.execute("DROP SEQUENCE meta.publication_seq")
                con.execute(f"CREATE SEQUENCE meta.publication_seq START {next_value}")
                con.execute("ALTER TABLE meta.publication ALTER COLUMN publication_id "
                            "SET DEFAULT nextval('meta.publication_seq')")
        actual = con.execute("""
            SELECT sql FROM duckdb_sequences()
            WHERE database_name=current_database() AND schema_name='meta' AND sequence_name='publication_seq'
        """).fetchone()[0]
        if actual != source_sql:
            raise ValueError("Recovered candidate publication sequence differs after durable recovery")
        sequence = {"source": source_sql, "candidate_before": candidate_sql, "candidate": actual}
        con.execute("CHECKPOINT")
    if Path(str(candidate_path) + ".wal").exists():
        raise ValueError("Recovered candidate still has a WAL after CHECKPOINT")
    return sequence


def recover_reduced_candidate(args):
    manifest_path = args.candidate_path.with_suffix(".cold-manifest.json")
    if manifest_path == args.report:
        raise ValueError("Reduced acceptance report and cold manifest must use different paths")
    if manifest_path.exists():
        raise ValueError(f"Cold manifest already exists: {manifest_path}")
    _source_preflight(args.source_backup)
    source_identity = _identity(args.source_backup)
    recovery = _copy_interrupted_candidate(args.recover_reduced_from, args.candidate_path)
    # 只在恢复副本上回放 WAL；原中断库和 WAL 始终保留用于诊断。
    sequence_repair = _checkpoint_recovered_candidate(args.candidate_path, args.source_backup)
    with _connect(str(args.candidate_path), read_only=True) as con:
        db.check_meta(con)
        storage._check_minute_layout(con)
        state = storage.load_state(con)
        if (state is None or state["cold_cutoff"] != args.cutoff
                or Path(state["cold_root"]).resolve() != args.export_root):
            raise ValueError("Recovered candidate storage state/cold_root differs from the requested recovery")
        source_path = str(args.source_backup).replace("'", "''")
        con.execute(f"ATTACH '{source_path}' AS backup (READ_ONLY)")
        source_amount_nullable = con.execute("""
            SELECT is_nullable FROM duckdb_columns()
            WHERE database_name='backup' AND schema_name='canonical'
              AND table_name='stock_1min' AND column_name='amount'
        """).fetchone()[0]
        source_tables = [row[0] for row in con.execute("""
            SELECT table_name FROM duckdb_tables()
            WHERE database_name='backup' AND schema_name='canonical' ORDER BY table_name
        """).fetchall()]
        candidate_tables = [row[0] for row in con.execute("""
            SELECT table_name FROM duckdb_tables()
            WHERE database_name=current_database() AND schema_name='canonical' ORDER BY table_name
        """).fetchall()]
        expected = sorted("stock_1min" if table == "stock_1min_hot" else table for table in candidate_tables)
        if source_tables != expected:
            raise ValueError("Recovered candidate Canonical table set differs from source")
        cold_days = [row[0].isoformat() for row in con.execute("""
            SELECT DISTINCT trade_date FROM backup.canonical.stock_1min
            WHERE trade_date<=?::DATE ORDER BY 1
        """, [args.cutoff]).fetchall()]
        sample_days = _recovery_sample_days(con, "backup.canonical.stock_1min", args.cutoff)
        files = _reuse_day_files(con, cold_days, args.export_root,
                                 ordering_days=set(sample_days))
        daily = _compare_day_counts(con, "backup.canonical.stock_1min")
        file_counts = {item["trade_date"]: item["rows"] for item in files}
        wrong_file_counts = [item for item in daily
                             if item["trade_date"] <= args.cutoff
                             and file_counts.get(item["trade_date"]) != item["rows"]]
        if wrong_file_counts:
            raise ValueError(f"Cold manifest row counts differ from daily counts: {wrong_file_counts[:3]}")
        sampled = [_compare_day(con, "backup.canonical.stock_1min", day) for day in sample_days]
        canonical_reconciliation, meta = _reconcile_non_minute(con, candidate_tables)
        sequence_rows = con.execute("""
            SELECT database_name,sql FROM duckdb_sequences()
            WHERE database_name IN ('backup',current_database())
              AND schema_name='meta' AND sequence_name='publication_seq'
        """).fetchall()
        sequences = {name: sql for name, sql in sequence_rows}
        if len(sequences) != 2 or sequences.get("backup") != sequences.get(con.execute(
                "SELECT current_database()").fetchone()[0]):
            raise ValueError("Recovered candidate publication sequence differs from source")
        verification = storage.verify(con, with_hashes=False)
        if verification["status"] != "OK":
            raise ValueError(f"Recovered candidate storage verification failed: {verification['errors']}")
    if _identity(args.source_backup) != source_identity:
        raise ValueError("source_backup identity changed during reduced recovery")
    write_json(manifest_path, {"cutoff": args.cutoff, "source_backup": source_identity, "files": files})
    queries = _query_acceptance(args.candidate_path, args.cutoff)
    dbt = _dbt_build(args.candidate_path)
    return {"status": "OK_WITH_WAIVERS", "acceptance_mode": "REDUCED",
            "waiver": {"code": "STOCK_1MIN_FULL_DAILY_EXCEPT_ALL",
                       "approved_on": date.today().isoformat(),
                       "substitute": "ALL_DAILY_COUNTS_PLUS_BOUNDARY_AND_YEARLY_SAMPLES",
                       "residual_risk": "Unsampled days may contain value differences with unchanged row counts"},
            "source_backup": source_identity, "cutoff": args.cutoff,
            "source_amount_nullable": source_amount_nullable,
            "candidate_recovery": recovery, "cold_files_reused": True,
            "cold_manifest": _identity(manifest_path), "files": files,
            "daily_count_reconciliation": daily, "sample_reconciliation": sampled,
            "canonical_reconciliation": canonical_reconciliation, "meta_reconciliation": meta,
            "sequence_repair": sequence_repair,
            "sequence": sequences, "storage_verification": verification,
            "queries": queries, "dbt": dbt, "duckdb_resources": {"threads": 4, "memory_limit": "4GB"},
            "export_root": str(args.export_root), "candidate_path": str(args.candidate_path),
            "final_db_path": str(args.final_db_path), "final_cold_root": str(args.final_cold_root),
            "capacity_bytes": {"candidate_parent_free": shutil.disk_usage(args.candidate_path.parent).free,
                               "export_parent_free": shutil.disk_usage(args.export_root.parent).free},
            "installed": False, "installation_stage": "RECOVERED_REDUCED_CANDIDATE"}


def stage_reduced_candidate(args, report):
    if Path(str(args.candidate_path) + ".wal").exists():
        raise ValueError("Recovered candidate has a WAL; refusing REDUCED staging")
    cold_action = _install_cold_files(report, args.export_root, args.final_cold_root)
    with _connect(str(args.candidate_path)) as con:
        with transaction(con):
            storage.configure_state(con, args.cutoff, args.final_cold_root)
        verification = storage.verify(con, with_hashes=False)
        if verification["status"] != "OK":
            raise ValueError(f"REDUCED D-root verification failed: {verification['errors']}")
        # 同文件系统原子重命名不改变文件字节；跨文件系统复制已在 _install_cold_files 逐文件核对哈希。
        # 此处只复核最终路径的日期、行数和大小，沿用一次冷清单 SHA-256，避免重复全量读取。
        expected = {item["trade_date"]: (item["rows"], item["bytes"]) for item in report["files"]}
        actual = {item["trade_date"]: (item["rows"], item["bytes"]) for item in verification["files"]}
        if actual != expected:
            raise ValueError("D-root cold file rows/bytes differ from the accepted manifest")
        con.execute("CHECKPOINT")
    if Path(str(args.candidate_path) + ".wal").exists():
        raise ValueError("D-root candidate still has a WAL after CHECKPOINT")
    # 最终生产路径可以存在且保持不动；只在同一目录创建唯一临时候选供安装前验收。
    # dbt 会把数据库文件名映射为 Catalog；名称只用字母、数字、下划线和连字符，避免点前缀或多段点号。
    final = args.final_db_path
    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "-", final.stem)
    staged = final.with_name(f"{safe_stem}-reduced-installing-{uuid4().hex}{final.suffix}")
    database_action = _copy_candidate(args.candidate_path, staged)
    with _connect(str(staged), read_only=True) as con:
        staged_verification = storage.verify(con, with_hashes=False)
        if staged_verification["status"] != "OK":
            raise ValueError(f"REDUCED staged database verification failed: {staged_verification['errors']}")
    queries = _query_acceptance(staged, args.cutoff)
    dbt = _dbt_build(staged)
    report.update({"installation_stage": "STAGED_REDUCED_D_ROOT", "installed": False,
                   "production_replaced": False, "cold_install_action": cold_action,
                   "cold_identity_check": "FINAL_ROWS_BYTES_WITH_REUSED_SHA256_MANIFEST",
                   "d_root_storage_verification": verification,
                   "staged_db_path": str(staged), "staged_database_action": database_action,
                   "staged_storage_verification": staged_verification,
                   "staged_queries": queries, "staged_dbt": dbt})
    return report


def activate_reduced_candidate(args, report):
    final, staged = args.final_db_path, args.staged_db_path
    if (staged == final or staged.parent != final.parent
            or not staged.is_file() or not final.is_file()):
        raise ValueError("REDUCED activation requires the reported staged and production paths in one directory")
    if Path(str(staged) + ".wal").exists() or Path(str(final) + ".wal").exists():
        raise ValueError("REDUCED activation requires no staged or production WAL")
    source = Path(report["source_backup"]["path"])
    if not source.is_file() or source.stat().st_size != report["source_backup"]["bytes"]:
        raise ValueError("REDUCED source backup is missing or its size changed")
    if staged.stat().st_dev != final.stat().st_dev:
        raise ValueError("REDUCED activation rename must stay on the same filesystem")
    with _connect(str(staged), read_only=True) as con:
        storage._check_minute_layout(con)
        state = storage.load_state(con)
        sequence = con.execute("""
            SELECT sql FROM duckdb_sequences()
            WHERE schema_name='meta' AND sequence_name='publication_seq'
        """).fetchone()[0]
        if (state is None or state["cold_cutoff"] != args.cutoff
                or Path(state["cold_root"]).resolve() != args.final_cold_root
                or sequence != report["sequence"]["candidate"]):
            raise ValueError("Staged candidate state or sequence differs from the STAGED report")
    with _connect(str(final), read_only=True) as con:
        db.check_meta(con)
        running = con.execute("SELECT count(*) FROM meta.run WHERE status='RUNNING'").fetchone()[0]
        kind = con.execute("""
            SELECT table_type FROM information_schema.tables
            WHERE table_schema='canonical' AND table_name='stock_1min'
        """).fetchone()[0]
        if running or kind != "BASE TABLE":
            raise ValueError("Production has active Runs or is no longer the expected legacy native layout")
    old_production = {"path": str(final), "bytes": final.stat().st_size,
                      "mtime_ns": final.stat().st_mtime_ns}
    # 这是唯一不可逆的本地处置点；D 盘源备份和恢复候选仍保留，失败时停止而不自动反向迁移。
    final.unlink()
    staged.replace(final)
    storage._fsync_directory(final.parent)
    with _connect(str(final), read_only=True) as con:
        storage._check_minute_layout(con)
        state = storage.load_state(con)
        sequence = con.execute("""
            SELECT sql FROM duckdb_sequences()
            WHERE schema_name='meta' AND sequence_name='publication_seq'
        """).fetchone()[0]
        # 只确认新生产可实际读取热区；冷区及完整性能已使用同一候选字节通过 STAGED 验收。
        hot_probe = con.execute("SELECT 1 FROM canonical.stock_1min_hot LIMIT 1").fetchone()
        if (state is None or Path(state["cold_root"]).resolve() != args.final_cold_root
                or state["cold_cutoff"] != args.cutoff or sequence != report["sequence"]["candidate"]
                or hot_probe is None):
            raise ValueError("Activated REDUCED production failed its minimal layout/read check")
    report.update({"installation_stage": "ACTIVE_REDUCED_D_ROOT", "installed": True,
                   "production_replaced": True,
                   "activation": {"old_production": old_production,
                                  "activated_path": str(final), "activated_bytes": final.stat().st_size,
                                  "cold_root": str(args.final_cold_root),
                                  "minimal_hot_read": "OK"}})
    return report


def move_reduced_cold_to_wsl(args, report):
    production = args.final_db_path
    source_root = args.final_cold_root
    target_root = production.parent / "stock_1min_cold"
    if not production.is_file() or Path(str(production) + ".wal").exists():
        raise ValueError("WSL cold migration requires a closed activated production database")
    with _connect(str(production), read_only=True) as con:
        state = storage.load_state(con)
        if (state is None or state["cold_cutoff"] != args.cutoff
                or Path(state["cold_root"]).resolve() != source_root):
            raise ValueError("Production cold_root is not the expected D-root before WSL migration")
    if target_root.exists():
        raise ValueError(f"WSL cold target already exists: {target_root}")
    required = sum(item["bytes"] for item in report["files"])
    target_root.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(target_root.parent).free
    if free < required:
        raise ValueError(f"Insufficient WSL space for cold migration: required={required}, free={free}")
    temporary = target_root.with_name(f"{target_root.name}-installing-{uuid4().hex}")
    temporary.mkdir(parents=True, exist_ok=False)
    try:
        for item in report["files"]:
            day = item["trade_date"]
            source = storage.day_file(source_root, day)
            if not source.is_file() or source.stat().st_size != item["bytes"]:
                raise ValueError(f"D-root cold source is missing or size changed: {source}")
            target = storage.day_file(temporary, day)
            _copy_file_durable(source, target)
            # 复用验收清单中的源哈希，只对 WSL 新副本重新计算，不重复读取 D 源计算哈希。
            if target.stat().st_size != item["bytes"] or file_sha256(target) != item["sha256"]:
                raise ValueError(f"WSL cold file identity mismatch: {target}")
        # 目录与生产库位于同一文件系统；全部目标文件核验完成后才允许进入正式路径。
        temporary.rename(target_root)
        storage._fsync_directory(target_root.parent)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    with _connect(str(production)) as con:
        with transaction(con):
            storage.configure_state(con, args.cutoff, target_root)
        cold = max(report["files"], key=lambda item: item["trade_date"])
        hot = next(item for item in report["daily_count_reconciliation"]
                   if item["trade_date"] > args.cutoff)
        # 不重复全历史验收，只通过新生产逻辑 View 实际读取最近冷日和首个热日。
        cold_rows = con.execute("SELECT count(*) FROM canonical.stock_1min WHERE trade_date=?::DATE",
                                [cold["trade_date"]]).fetchone()[0]
        hot_rows = con.execute("SELECT count(*) FROM canonical.stock_1min WHERE trade_date=?::DATE",
                               [hot["trade_date"]]).fetchone()[0]
        state = storage.load_state(con)
        if (cold_rows != cold["rows"] or hot_rows != hot["rows"]
                or Path(state["cold_root"]).resolve() != target_root):
            raise ValueError("WSL cold migration failed its minimal logical View read")
        con.execute("CHECKPOINT")
    if Path(str(production) + ".wal").exists():
        raise ValueError("Production has a WAL after WSL cold migration")
    report.update({"installation_stage": "ACTIVE_REDUCED_WSL_ROOT", "installed": True,
                   "production_replaced": True, "wsl_cold_root": str(target_root),
                   "cold_move": {"source_root": str(source_root), "target_root": str(target_root),
                                 "files": len(report["files"]), "bytes": required,
                                 "source_retained": True,
                                 "cold_read": {"trade_date": cold["trade_date"], "rows": cold_rows},
                                 "hot_read": {"trade_date": hot["trade_date"], "rows": hot_rows}}})
    return report


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-from-report", type=Path,
                        help="两阶段安装：从既有通过验收的迁移报告直接安装候选库与冷文件")
    parser.add_argument("--stage-reduced-install", type=Path,
                        help="将 REDUCED 候选安装到 D 冷目录和 WSL 临时库，不替换生产")
    parser.add_argument("--activate-reduced-install", type=Path,
                        help="将已验收临时候选原子激活为生产；删除旧生产前执行轻量门禁")
    parser.add_argument("--move-reduced-cold-to-wsl", type=Path,
                        help="复制并核验 D 冷文件到 WSL，更新生产 cold_root 和 View")
    for name in ("source-backup", "export-root", "candidate-path", "final-db-path", "final-cold-root"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--cutoff", type=lambda value: date.fromisoformat(value).isoformat())
    parser.add_argument("--install", action="store_true", help="仅安装到不存在的最终路径；不替换或删除现有生产库")
    parser.add_argument("--reuse-cold-files", action="store_true",
                        help="复用既有完整冷文件并新建候选库；重新核验全部文件，不恢复旧候选 WAL")
    parser.add_argument("--recover-reduced-from", type=Path,
                        help="复制恢复中断候选，以逐日行数及抽样对账替代分钟全历史逐行验收")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    build_fields = ("source_backup", "export_root", "candidate_path", "final_db_path", "final_cold_root", "cutoff")
    action_names = ("install_from_report", "stage_reduced_install", "activate_reduced_install",
                    "move_reduced_cold_to_wsl")
    selected = [(name, getattr(args, name)) for name in action_names if getattr(args, name) is not None]
    if selected:
        if (len(selected) != 1 or any(getattr(args, name) is not None for name in build_fields)
                or args.install or args.reuse_cold_files or args.recover_reduced_from is not None
                or args.report is not None):
            parser.error("Migration report actions are mutually exclusive with all other options")
        name, value = selected[0]
        value = value.resolve()
        if not value.is_file():
            parser.error(f"Migration report does not exist: {value}")
        setattr(args, name, value)
        args.report = value
        return args
    if args.recover_reduced_from is not None and (args.install or args.reuse_cold_files):
        parser.error("--recover-reduced-from cannot be combined with --install or --reuse-cold-files")
    missing = [name for name in build_fields if getattr(args, name) is None]
    if missing:
        parser.error(f"Build mode requires: {', '.join('--' + name.replace('_', '-') for name in missing)}")
    for name in ("source_backup", "export_root", "candidate_path", "final_db_path", "final_cold_root"):
        setattr(args, name, getattr(args, name).resolve())
    if args.recover_reduced_from is not None:
        args.recover_reduced_from = args.recover_reduced_from.resolve()
        if not args.recover_reduced_from.is_file():
            parser.error(f"Interrupted candidate does not exist: {args.recover_reduced_from}")
    args.cutoff = date.fromisoformat(args.cutoff).isoformat()
    args.report = (args.report or args.candidate_path.with_suffix(".migration.json")).resolve()
    if args.candidate_path.exists() or args.report.exists():
        parser.error("candidate_path/report must not already exist; refusing to overwrite migration products")
    if args.reuse_cold_files or args.recover_reduced_from is not None:
        if not args.export_root.is_dir():
            parser.error("Reusing or recovering cold files requires an existing export_root directory")
    elif args.export_root.exists():
        parser.error("export_root must not already exist unless cold file reuse is explicit")
    if len({args.source_backup, args.candidate_path, args.final_db_path}) != 3:
        parser.error("source_backup, candidate_path and final_db_path must be distinct")
    if args.recover_reduced_from == args.candidate_path:
        parser.error("Recovered candidate_path must differ from --recover-reduced-from")
    args.candidate_path.parent.mkdir(parents=True, exist_ok=True)
    args.export_root.parent.mkdir(parents=True, exist_ok=True)
    return args


def _load_install_args(args):
    report = json.loads(args.install_from_report.read_text(encoding="utf-8"))
    if report.get("status") != "OK":
        raise ValueError("Refusing to install from a failed or incomplete migration report")
    if report.get("installed"):
        raise ValueError("Migration report is already marked installed")
    required = ("cutoff", "export_root", "candidate_path", "final_db_path", "final_cold_root", "files")
    if any(key not in report for key in required):
        raise ValueError("Migration report is missing required installation fields")
    args.cutoff = date.fromisoformat(report["cutoff"]).isoformat()
    args.export_root = Path(report["export_root"]).resolve()
    args.candidate_path = Path(report["candidate_path"]).resolve()
    args.final_db_path = Path(report["final_db_path"]).resolve()
    args.final_cold_root = Path(report["final_cold_root"]).resolve()
    return report


def _load_reduced_report(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    if (report.get("status") != "OK_WITH_WAIVERS" or report.get("acceptance_mode") != "REDUCED"
            or report.get("waiver", {}).get("code") != "STOCK_1MIN_FULL_DAILY_EXCEPT_ALL"):
        raise ValueError("Action requires an explicitly accepted REDUCED report")
    required = ("cutoff", "files", "cold_manifest", "source_backup", "candidate_path",
                "final_db_path", "final_cold_root")
    if any(key not in report for key in required):
        raise ValueError("REDUCED report is missing required action fields")
    manifest_path = Path(report["cold_manifest"]["path"]).resolve()
    identity = _identity(manifest_path)
    if ((identity["bytes"], identity["sha256"])
            != (report["cold_manifest"]["bytes"], report["cold_manifest"]["sha256"])):
        raise ValueError("REDUCED cold manifest identity changed since acceptance")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest.get("cutoff") != report["cutoff"] or manifest.get("files") != report["files"]
            or manifest.get("source_backup") != report["source_backup"]):
        raise ValueError("REDUCED cold manifest does not match the acceptance report")
    return report


def _load_reduced_staging_args(args):
    report = _load_reduced_report(args.stage_reduced_install)
    if report.get("installed") or report.get("installation_stage") != "RECOVERED_REDUCED_CANDIDATE":
        raise ValueError("REDUCED report is already staged or is not a recovered candidate")
    args.cutoff = date.fromisoformat(report["cutoff"]).isoformat()
    for name in ("export_root", "candidate_path", "final_db_path", "final_cold_root"):
        setattr(args, name, Path(report[name]).resolve())
    args.source_backup = Path(report["source_backup"]["path"]).resolve()
    return report


def _load_reduced_activation_args(args):
    report = _load_reduced_report(args.activate_reduced_install)
    if (report.get("installed") or report.get("production_replaced")
            or report.get("installation_stage") != "STAGED_REDUCED_D_ROOT"
            or not report.get("staged_db_path")):
        raise ValueError("REDUCED activation requires a non-installed STAGED_REDUCED_D_ROOT report")
    args.cutoff = date.fromisoformat(report["cutoff"]).isoformat()
    for name in ("candidate_path", "final_db_path", "final_cold_root", "staged_db_path"):
        setattr(args, name, Path(report[name]).resolve())
    args.source_backup = Path(report["source_backup"]["path"]).resolve()
    return report


def _load_reduced_move_args(args):
    report = _load_reduced_report(args.move_reduced_cold_to_wsl)
    if (not report.get("installed") or not report.get("production_replaced")
            or report.get("installation_stage") != "ACTIVE_REDUCED_D_ROOT"):
        raise ValueError("WSL cold migration requires an ACTIVE_REDUCED_D_ROOT production report")
    args.cutoff = date.fromisoformat(report["cutoff"]).isoformat()
    for name in ("final_db_path", "final_cold_root"):
        setattr(args, name, Path(report[name]).resolve())
    args.source_backup = Path(report["source_backup"]["path"]).resolve()
    return report


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.stage_reduced_install is not None:
            report = _load_reduced_staging_args(args)
            report = stage_reduced_candidate(args, report)
        elif args.activate_reduced_install is not None:
            report = _load_reduced_activation_args(args)
            report = activate_reduced_candidate(args, report)
        elif args.move_reduced_cold_to_wsl is not None:
            report = _load_reduced_move_args(args)
            report = move_reduced_cold_to_wsl(args, report)
        elif args.install_from_report is not None:
            report = _load_install_args(args)
            report = install_candidate(args, report)
        elif args.recover_reduced_from is not None:
            report = recover_reduced_candidate(args)
        else:
            report = build_candidate(args)
            if args.install:
                report = install_candidate(args, report)
        write_json(args.report, report)
        print(json.dumps({"status": report["status"], "report": str(args.report),
                          "installed": report["installed"]}))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
