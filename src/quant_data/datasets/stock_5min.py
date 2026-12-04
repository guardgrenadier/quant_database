"""已发布分钟事实的按日五分钟 Serving 派生；不参与采集和 Meta 发布。"""

from datetime import date
import os
from pathlib import Path
import re
import shutil

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from quant_data.db import transaction
from quant_data.datasets import stock_1min_storage as minute

LAYOUT_VERSION = "SERVING_5MIN_DAILY_V1"
DEFAULT_ROOT = Path("data/stock_5min")
FILE_SCHEMA = pa.schema([
    pa.field("ts_code", pa.string(), nullable=False), pa.field("bar_time", pa.time64("us"), nullable=False),
    pa.field("status", pa.string(), nullable=False),
    *[pa.field(column, pa.float64()) for column in ("open", "high", "low", "close", "non_traded_ref")],
    pa.field("twap_1m", pa.float32()), pa.field("volume", pa.int64(), nullable=False),
    pa.field("signed_volume", pa.int64()), pa.field("amount", pa.float64()),
    pa.field("rv_1m", pa.float32()), pa.field("rv_up_1m", pa.float32()),
    pa.field("hl_order", pa.int8()), pa.field("traded_bar_cnt", pa.uint8(), nullable=False),
])
COLUMN_ENCODINGS = {"amount": "BYTE_STREAM_SPLIT", "rv_1m": "BYTE_STREAM_SPLIT",
                    "rv_up_1m": "BYTE_STREAM_SPLIT", "volume": "DELTA_BINARY_PACKED"}
VIEW_SCHEMA = list(zip(
    "ts_code trade_date bar_time status open high low close reference_price vwap twap_1m volume signed_volume amount rv_1m rv_up_1m hl_order traded_bar_cnt".split(),
    "VARCHAR DATE TIME VARCHAR DOUBLE DOUBLE DOUBLE DOUBLE DOUBLE DOUBLE FLOAT BIGINT BIGINT DOUBLE FLOAT FLOAT TINYINT UTINYINT".split(),
))


def _literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def _date_range(start, end):
    # CLI 日期只接受成对的 ASCII YYYYMMDD 闭区间；内部统一使用 ISO 分区日期。
    if start is None and end is None:
        return None, None
    if start is None or end is None or any(not re.fullmatch(r"[0-9]{8}", str(v)) for v in (start, end)):
        raise ValueError("start-date and end-date must both be ASCII YYYYMMDD")
    start, end = date.fromisoformat(start).isoformat(), date.fromisoformat(end).isoformat()
    if start > end:
        raise ValueError("start-date must not be later than end-date")
    return start, end


def _config(con):
    tables = dict(con.execute("""
        SELECT table_name,table_type FROM information_schema.tables
        WHERE table_schema='storage' AND table_name IN ('stock_5min_config','stock_5min_day')
    """).fetchall())
    if not tables:
        return None
    # 已有控制表必须成对存在且已登记唯一根目录，不自动迁移或补全未知布局。
    if tables != {"stock_5min_config": "BASE TABLE", "stock_5min_day": "BASE TABLE"}:
        raise ValueError("Incomplete stock_5min storage tables")
    rows = con.execute("SELECT singleton,root_path,layout_version,updated_at FROM storage.stock_5min_config").fetchall()
    if len(rows) != 1 or rows[0][0] != 1:
        raise ValueError("stock_5min config must contain exactly one singleton row")
    _, root, version, updated = rows[0]
    if version != LAYOUT_VERSION or not Path(root).is_absolute():
        raise ValueError("Unsupported stock_5min root_path or layout_version")
    return {"root_path": root, "layout_version": version, "updated_at": updated.isoformat()}


def _registered_days(con, config):
    if config is None:
        return {}
    return {day.isoformat(): {"source_fingerprint": fingerprint, "unit_count": units, "row_count": rows,
                             "file_sha256": digest}
            for day, fingerprint, units, rows, digest in con.execute("""
                SELECT trade_date,source_fingerprint,unit_count,row_count,file_sha256
                FROM storage.stock_5min_day ORDER BY trade_date
            """).fetchall()}


def _source_days(con, start=None, end=None):
    # 先按日对有序 Unit/Publication 集合哈希，再加入布局版本及日线版本；不把千万 Unit 拉入 Python。
    rows = con.execute("""
        WITH minute_days AS (
            SELECT right(unit_key,10)::DATE AS trade_date, count(*) AS unit_count,
                sha256(string_agg(unit_key || ':' || publication_id::VARCHAR, chr(10) ORDER BY unit_key)) AS minute_hash
            FROM meta.coverage WHERE dataset='stock_1min' AND status='PUBLISHED'
                AND (?::DATE IS NULL OR right(unit_key,10)::DATE >= ?::DATE)
                AND (?::DATE IS NULL OR right(unit_key,10)::DATE <= ?::DATE)
            GROUP BY 1
        )
        SELECT m.trade_date, m.unit_count,
            sha256(? || chr(10) || m.minute_hash || chr(10) || coalesce(d.publication_id::VARCHAR,'NONE'))
        FROM minute_days m LEFT JOIN meta.coverage d
            ON d.dataset='stock_daily' AND d.unit_key=m.trade_date::VARCHAR AND d.status='PUBLISHED'
        ORDER BY m.trade_date
    """, [start, start, end, end, LAYOUT_VERSION]).fetchall()
    return {day.isoformat(): {"unit_count": units, "source_fingerprint": fingerprint}
            for day, units, fingerprint in rows}


def _scan_files(root):
    files, errors = {}, []
    folder = root / "files"
    if folder.is_symlink() or (folder.exists() and not folder.is_dir()):
        return {}, [f"Unexpected stock_5min query path: {folder}"]
    if not folder.exists():
        return files, errors
    # 查询目录只允许一层合法日期目录和唯一 data.parquet；不跟随链接或忽略陌生路径。
    for partition in sorted(folder.iterdir()):
        match = re.fullmatch(r"trade_date=([0-9]{4}-[0-9]{2}-[0-9]{2})", partition.name)
        try:
            day = date.fromisoformat(match[1]).isoformat() if match else None
        except ValueError:
            day = None
        if day is None or partition.is_symlink() or not partition.is_dir():
            errors.append(f"Unexpected stock_5min path: {partition}")
            continue
        for path in sorted(partition.iterdir()):
            if path.name != "data.parquet" or path.is_symlink() or not path.is_file():
                errors.append(f"Unexpected stock_5min path: {path}")
            else:
                files[day] = path
    return files, errors


def _inspect_file(path, *, with_hash=False):
    parquet = pq.ParquetFile(path)
    actual = parquet.schema_arrow
    # Parquet 是消费边界：禁止缺列、多列、类型漂移及越过既定行组/编码布局。
    if actual.names != FILE_SCHEMA.names or any(a.type != e.type for a, e in zip(actual, FILE_SCHEMA)):
        raise ValueError(f"stock_5min Parquet schema differs: {path}")
    for index in range(parquet.num_row_groups):
        group = parquet.metadata.row_group(index)
        if not 0 < group.num_rows <= minute.ROW_GROUP_SIZE:
            raise ValueError(f"Invalid stock_5min row group: {path}")
        for column in range(group.num_columns):
            meta = group.column(column)
            encoding = COLUMN_ENCODINGS.get(meta.path_in_schema, "RLE_DICTIONARY")
            if meta.compression != "ZSTD" or encoding not in meta.encodings:
                raise ValueError(f"Unexpected stock_5min encoding for {meta.path_in_schema}: {path}")
    report = {"row_count": parquet.metadata.num_rows, "bytes": path.stat().st_size}
    if with_hash:
        report["file_sha256"] = minute.file_sha256(path)
    return report


def _file_errors(path, record, *, with_hash=False):
    if path is None:
        return ["missing file"]
    try:
        report = _inspect_file(path, with_hash=with_hash)
    except (ValueError, OSError, pa.ArrowException) as exc:
        return [f"unreadable or incompatible file: {exc}"]
    errors = []
    # 元数据行数必须同时符合登记值和每 Unit 48 桶；全文件身份只在显式哈希验证时核对。
    if report["row_count"] != record["row_count"] or record["row_count"] != record["unit_count"] * 48:
        errors.append("file/state row count differs from unit_count * 48")
    if with_hash and report["file_sha256"] != record["file_sha256"]:
        errors.append("file SHA-256 differs from state")
    return errors


def _view_select(root):
    glob = root / "files" / "trade_date=*" / "data.parquet"
    # 仅已登记日期进入 SQL View，避免首次构建中断留下的孤儿文件直接成为 Serving 输出。
    # Hive 类型已经固定 DATE；保留冗余 DATE cast 会在 DuckDB 重开库后产生不同的引号序列化。
    return f"""SELECT p.ts_code,p.trade_date,p.bar_time::TIME AS bar_time,p.status,
        p.open,p.high,p.low,p.close,coalesce(p.close,p.non_traded_ref) AS reference_price,
        CASE WHEN p.volume>0 THEN p.amount/p.volume END AS vwap,p.twap_1m,p.volume,p.signed_volume,
        p.amount,p.rv_1m,p.rv_up_1m,p.hl_order,p.traded_bar_cnt
        FROM read_parquet({_literal(glob)},hive_partitioning=true,hive_types={{'trade_date':'DATE'}}) p
        JOIN storage.stock_5min_day d ON p.trade_date=d.trade_date"""


def _ensure_view(con, root):
    kind = con.execute("""SELECT table_type FROM information_schema.tables
        WHERE table_schema='serving' AND table_name='stock_5min'""").fetchone()
    # 不把已有未知实体表当作本模块的 View 覆盖。
    if kind and kind[0] != "VIEW":
        raise ValueError("serving.stock_5min must be a VIEW")
    if (con.execute("SELECT count(*) FROM storage.stock_5min_day").fetchone()[0]
            and any((root / "files").glob("trade_date=*/data.parquet"))):
        con.execute("CREATE SCHEMA IF NOT EXISTS serving")
        con.execute(f"CREATE OR REPLACE VIEW serving.stock_5min AS {_view_select(root)}")
    else:
        # 空文件 glob 无法绑定；删除最后一天时同步移除 View。
        con.execute("DROP VIEW IF EXISTS serving.stock_5min")


def _view_errors(con, root, has_days):
    kind = con.execute("""SELECT table_type FROM information_schema.tables
        WHERE table_schema='serving' AND table_name='stock_5min'""").fetchone()
    if not has_days:
        return (["stock_5min View exists without registered days"] if kind else []), bool(kind)
    if not kind or kind[0] != "VIEW":
        return ["stock_5min View is missing or is not a VIEW"], False
    try:
        actual = con.execute("""SELECT view_definition FROM information_schema.views
            WHERE table_schema='serving' AND table_name='stock_5min'""").fetchone()[0]
        # 用独立内存库取得 DuckDB 的规范化定义，逐字核对公式和路径；不在被检查库创建临时对象。
        with duckdb.connect() as expected:
            expected.execute("CREATE SCHEMA storage; CREATE SCHEMA serving; CREATE TABLE storage.stock_5min_day(trade_date DATE)")
            expected.execute(f"CREATE VIEW serving.stock_5min AS {_view_select(root)}")
            definition = expected.execute("""SELECT view_definition FROM information_schema.views
                WHERE table_schema='serving' AND table_name='stock_5min'""").fetchone()[0]
        errors = [] if actual == definition else ["stock_5min View definition differs from contract"]
        if [(r[0], r[1]) for r in con.execute("DESCRIBE serving.stock_5min").fetchall()] != VIEW_SCHEMA:
            errors.append("stock_5min View schema differs from 18-column contract")
        return errors, True
    except (ValueError, OSError, duckdb.Error) as exc:
        return [f"Cannot inspect stock_5min View: {exc}"], True


def _report(con, *, with_hashes=False):
    config = _config(con)
    sources = _source_days(con)
    records = _registered_days(con, config)
    files, errors = _scan_files(Path(config["root_path"])) if config else ({}, [])
    pending = minute.pending_repairs(con)
    if pending:
        errors.append("Unfinished stock_1min cold repair requires minute-storage recover")
    stale = []
    # 当前已发布范围、登记清单和磁盘日期取并集；撤销发布、孤儿和缺失都必须显式报告。
    for day in sorted(set(sources) | set(records) | set(files)):
        source, record = sources.get(day), records.get(day)
        reasons = []
        if source is None:
            reasons.append("no published stock_1min units")
        if record is None:
            reasons.append("missing day state")
        else:
            if source and (record["source_fingerprint"] != source["source_fingerprint"]
                           or record["unit_count"] != source["unit_count"]):
                reasons.append("source fingerprint/unit count differs")
            reasons.extend(_file_errors(files.get(day), record, with_hash=with_hashes))
        if reasons:
            stale.append({"trade_date": day, "reasons": reasons})
    view_errors, view_exists = _view_errors(con, Path(config["root_path"]) if config else DEFAULT_ROOT, bool(records))
    errors.extend(view_errors)
    return {"status": "ATTENTION_REQUIRED" if errors or stale or config is None else "OK",
            "config": config, "registered_days": len(records), "daily_files": len(files),
            "row_count": sum(r["row_count"] for r in records.values()), "view_exists": view_exists,
            "synchronization": "STALE_OR_MISSING" if stale else ("UP_TO_DATE" if config else "NOT_INITIALIZED"),
            "stale_or_missing_days": stale, "orphan_files": sorted(set(files) - set(records)), "errors": errors}


def status(con):
    """只读报告当前配置、缺失/过期日期及孤儿文件；不初始化、不清理 staging。"""
    return _report(con)


def verify(con, *, with_hashes=False):
    """只读校验当前源版本、文件集合/布局和 View；可选逐文件 SHA-256。"""
    report = _report(con, with_hashes=with_hashes)
    report["status"] = "OK" if report["status"] == "OK" else "FAILED"
    return report


def _build_day(con, day, state):
    # Coverage 是唯一发布范围；未发布热表残留和冷文件中的其他 Unit 不进入派生。
    con.execute("""CREATE OR REPLACE TEMP TABLE _five_units AS
        SELECT split_part(c.unit_key,':',1) AS ts_code,p.row_count
        FROM meta.coverage c LEFT JOIN meta.publication p ON p.publication_id=c.publication_id
            AND p.dataset=c.dataset AND p.unit_key=c.unit_key
        WHERE c.dataset='stock_1min' AND c.status='PUBLISHED' AND right(c.unit_key,10)=?
    """, [day])
    source = "canonical.stock_1min_hot"
    if state and day <= state["cold_cutoff"]:
        source = (f"read_parquet({_literal(minute.day_file(state['cold_root'], day))},"
                  "hive_partitioning=true,hive_types={'trade_date':'DATE'})")
    con.execute(f"""CREATE OR REPLACE TEMP TABLE _five_minutes AS
        SELECT m.* FROM {source} m JOIN _five_units u USING(ts_code) WHERE m.trade_date=?::DATE
    """, [day])
    # 已发布输入必须仍是完整网格：每个 Unit 的版本行数、唯一键和所有基础槽位同时成立。
    bad = con.execute("""
        WITH counts AS (
            SELECT ts_code,count(*) AS rows,count(DISTINCT bar_time) AS times,
                count(*) FILTER (WHERE bar_time<>TIME '09:25') AS continuous,
                count(*) FILTER (WHERE bar_time IS NULL OR bar_time<>make_time(hour(bar_time),minute(bar_time),0)
                    OR NOT (bar_time BETWEEN TIME '09:30' AND TIME '11:29'
                        OR bar_time BETWEEN TIME '13:00' AND TIME '14:59'
                        OR (ends_with(ts_code,'.BJ') AND bar_time IN (TIME '11:30',TIME '15:00'))
                        OR (bar_time=TIME '09:25' AND status='TRADED'))) AS invalid
            FROM _five_minutes GROUP BY ts_code
        ) SELECT count(*) FROM _five_units u LEFT JOIN counts c USING(ts_code)
        WHERE c.rows IS DISTINCT FROM u.row_count OR c.rows IS DISTINCT FROM c.times OR c.invalid>0
            OR c.continuous IS DISTINCT FROM CASE WHEN ends_with(u.ts_code,'.BJ') THEN 242 ELSE 240 END
    """).fetchone()[0]
    if bad:
        raise ValueError(f"Published stock_1min grid/Publication row count differs for {bad} units on {day}")
    daily_published = con.execute("""SELECT count(*) FROM meta.coverage
        WHERE dataset='stock_daily' AND status='PUBLISHED' AND unit_key=?""", [day]).fetchone()[0]
    # 未发布日线即使有残留行也不可用；缺表仅在无成功日线版本时允许为空。
    if daily_published:
        con.execute("""CREATE OR REPLACE TEMP TABLE _five_pre_close AS
            SELECT ts_code,pre_close FROM canonical.stock_daily WHERE trade_date=?::DATE""", [day])
    else:
        con.execute("CREATE OR REPLACE TEMP TABLE _five_pre_close(ts_code VARCHAR,pre_close DOUBLE)")
    con.execute("CREATE OR REPLACE TEMP TABLE _five_result AS " + Path(__file__).with_suffix(".sql").read_text())


def _stage_day(con, root, day, unit_count):
    staged = root / "staging" / f"{day}.parquet"
    staged.parent.mkdir(parents=True, exist_ok=True)
    # 固定列类型后才写盘；FLOAT32 的精度选择是输出契约，编码本身不损失这些已转换值。
    table = con.execute("SELECT * FROM _five_result ORDER BY ts_code,bar_time").to_arrow_table().cast(FILE_SCHEMA)
    pq.write_table(table, staged, compression="zstd", compression_level=9, row_group_size=minute.ROW_GROUP_SIZE,
                   use_dictionary=[name for name in FILE_SCHEMA.names if name not in COLUMN_ENCODINGS],
                   column_encoding=COLUMN_ENCODINGS)
    del table
    report = _inspect_file(staged, with_hash=True)
    if report["row_count"] != unit_count * 48:
        raise ValueError(f"stock_5min rows differ from unit_count * 48 on {day}")
    con.execute(f"""CREATE OR REPLACE TEMP VIEW _five_written AS SELECT * FROM
        read_parquet({_literal(staged)},hive_partitioning=false,file_row_number=true)""")
    fields = ",".join(FILE_SCHEMA.names)
    # 重读结果和类型转换后的计算结果逐行对账；NULL 与重复都参与比较。
    difference = con.execute(f"""SELECT count(*) FROM (
        (SELECT {fields} FROM _five_result EXCEPT ALL SELECT {fields} FROM _five_written)
        UNION ALL (SELECT {fields} FROM _five_written EXCEPT ALL SELECT {fields} FROM _five_result)
    )""").fetchone()[0]
    if difference:
        raise ValueError(f"stock_5min staged rows differ from computation on {day}")
    # 核心输出不变量在重读文件上检查；唯一升序键、每股 48 固定槽及逐股成交量守恒。
    invalid = con.execute("""
        WITH ordered AS (
            SELECT *,lag(ts_code) OVER (ORDER BY file_row_number) AS prev_code,
                lag(bar_time) OVER (ORDER BY file_row_number) AS prev_time FROM _five_written
        ) SELECT count(*) FROM ordered WHERE ts_code IS NULL OR bar_time IS NULL OR status IS NULL
            OR prev_code>ts_code OR (prev_code=ts_code AND prev_time>=bar_time)
            OR bar_time<>make_time(hour(bar_time),minute(bar_time),0) OR minute(bar_time)%5<>0
            OR NOT (bar_time BETWEEN TIME '09:30' AND TIME '11:25' OR bar_time BETWEEN TIME '13:00' AND TIME '14:55')
            OR status NOT IN ('TRADED','NO_TRADE','SUSPENDED') OR volume IS NULL OR volume<0
            OR traded_bar_cnt IS NULL OR traded_bar_cnt>5
            OR ((status='TRADED') IS DISTINCT FROM (traded_bar_cnt BETWEEN 1 AND 5))
            OR ((status='TRADED') IS DISTINCT FROM (hl_order IS NOT NULL)) OR hl_order NOT BETWEEN -4 AND 4
            OR (signed_volume IS NOT NULL AND abs(signed_volume::HUGEINT)>volume)
            OR ((rv_1m IS NULL) IS DISTINCT FROM (rv_up_1m IS NULL))
            OR (rv_1m IS NOT NULL AND (NOT isfinite(rv_1m) OR NOT isfinite(rv_up_1m) OR rv_up_1m<0 OR rv_up_1m>rv_1m))
            OR (status<>'TRADED' AND (open IS NOT NULL OR high IS NOT NULL OR low IS NOT NULL OR close IS NOT NULL
                OR volume<>0 OR signed_volume IS DISTINCT FROM 0 OR amount IS DISTINCT FROM 0))
    """).fetchone()[0]
    unequal_units = con.execute("""
        WITH source AS (SELECT ts_code,sum(volume) AS volume FROM _five_minutes GROUP BY ts_code),
        output AS (SELECT ts_code,count(*) AS rows,sum(volume) AS volume FROM _five_written GROUP BY ts_code)
        SELECT count(*) FROM source FULL JOIN output USING(ts_code)
        WHERE output.rows IS DISTINCT FROM 48 OR source.volume IS DISTINCT FROM output.volume
    """).fetchone()[0]
    # 直接按源行归桶核对未知成交额；竞价与北交所边界均应传播至所在桶。
    wrong_amount = con.execute("""
        WITH source AS (
            SELECT ts_code,CASE WHEN bar_time=TIME '09:25' THEN TIME '09:30'
                WHEN bar_time=TIME '11:30' THEN TIME '11:25'
                WHEN bar_time=TIME '15:00' THEN TIME '14:55'
                ELSE make_time(hour(bar_time),minute(bar_time)-minute(bar_time)%5,0) END AS bucket,
                bool_or(status='TRADED' AND amount IS NULL) AS unknown_amount
            FROM _five_minutes GROUP BY ts_code,bucket
        ) SELECT count(*) FROM source s JOIN _five_written w ON s.ts_code=w.ts_code AND s.bucket=w.bar_time
        WHERE s.unknown_amount IS DISTINCT FROM (w.amount IS NULL)
    """).fetchone()[0]
    if invalid or unequal_units or wrong_amount:
        raise ValueError(f"stock_5min staged invariant failed on {day}: rows={invalid}, units={unequal_units}, amount={wrong_amount}")
    # 数据先持久化，再复用既有单日原子替换和目录 fsync；状态提交失败由下次 sync 重算。
    with staged.open("rb") as stream:
        os.fsync(stream.fileno())
    return {**report, "sha256": report["file_sha256"], "staged_path": str(staged),
            "final_path": str(minute.day_file(root, day))}


def _record_day(con, root, day, source, report):
    with transaction(con):
        con.execute("""INSERT INTO storage.stock_5min_day VALUES (?::DATE,?,?,?,?,now())
            ON CONFLICT(trade_date) DO UPDATE SET source_fingerprint=excluded.source_fingerprint,
            unit_count=excluded.unit_count,row_count=excluded.row_count,file_sha256=excluded.file_sha256,updated_at=now()
        """, [day, source["source_fingerprint"], source["unit_count"], report["row_count"], report["file_sha256"]])
        _ensure_view(con, root)


def sync(con, *, root=None, start_date=None, end_date=None):
    """串行维护窗口内按日同步；任何不一致均从上游重算，不补登遗留文件。"""
    start, end = _date_range(start_date, end_date)
    minute.assert_no_pending_repair(con)
    minute.assert_no_active_minute_run(con)
    config = _config(con)
    # 登记后 root 固定；省略参数沿用登记值，不能因更换工作目录写到另一份派生路径。
    selected = Path(root).resolve() if root is not None else Path(config["root_path"] if config else DEFAULT_ROOT).resolve()
    if config and str(selected) != config["root_path"]:
        raise ValueError("--root differs from registered stock_5min root_path")
    state = minute.load_state(con)
    # 派生根目录不得覆盖 Canonical 冷目录，也不得占用生产权威备份目录。
    protected = [Path("/mnt/d/quant_data_backups").resolve()]
    if state:
        if state["layout_version"] != minute.LAYOUT_VERSION:
            raise ValueError("Unsupported stock_1min layout_version")
        protected.append(Path(state["cold_root"]).resolve())
    if any(selected == p or selected.is_relative_to(p) or p.is_relative_to(selected) for p in protected):
        raise ValueError("stock_5min root overlaps Canonical cold storage or production backup directory")
    staging = selected / "staging"
    if staging.is_symlink() or (staging.exists() and not staging.is_dir()):
        raise ValueError(f"Unexpected stock_5min staging path: {staging}")
    # 已获授权清理的是派生暂存目录；files 中的不明路径仍须硬阻断，绝不自动删除。
    if staging.exists():
        shutil.rmtree(staging)
    files, errors = _scan_files(selected)
    if errors:
        raise ValueError("; ".join(errors))
    sources = _source_days(con, start, end)
    records = _registered_days(con, config)
    # 根目录先独立提交，首次文件安装后中断也能通过不带 --root 的 sync 找回现场。
    if config is None:
        with transaction(con):
            con.execute("""CREATE SCHEMA IF NOT EXISTS storage;
                CREATE TABLE storage.stock_5min_config(
                    singleton INTEGER PRIMARY KEY CHECK(singleton=1),root_path VARCHAR NOT NULL,
                    layout_version VARCHAR NOT NULL,updated_at TIMESTAMPTZ NOT NULL);
                CREATE TABLE storage.stock_5min_day(
                    trade_date DATE PRIMARY KEY,source_fingerprint VARCHAR NOT NULL,unit_count BIGINT NOT NULL,
                    row_count BIGINT NOT NULL,file_sha256 VARCHAR NOT NULL,updated_at TIMESTAMPTZ NOT NULL);
            """)
            con.execute("INSERT INTO storage.stock_5min_config VALUES (1,?,?,now())", [str(selected), LAYOUT_VERSION])
    days = sorted(day for day in set(sources) | set(records) | set(files)
                  if (start is None or day >= start) and (end is None or day <= end))
    updated, removed, skipped = [], [], []
    for day in days:
        source, record = sources.get(day), records.get(day)
        if source is None:
            # 包括合法孤儿日期：无已发布输入就删除派生，不创造空的股票日版本。
            if day in files:
                files[day].unlink()
                minute._fsync_directory(files[day].parent)
                files[day].parent.rmdir()
                minute._fsync_directory(selected / "files")
            with transaction(con):
                con.execute("DELETE FROM storage.stock_5min_day WHERE trade_date=?::DATE", [day])
                _ensure_view(con, selected)
            removed.append(day)
        elif (record and source["source_fingerprint"] == record["source_fingerprint"]
              and source["unit_count"] == record["unit_count"] and not _file_errors(files.get(day), record)):
            skipped.append(day)
        else:
            _build_day(con, day, state)
            report = _stage_day(con, selected, day, source["unit_count"])
            minute.install_staged_day(report)
            # 首次安装会新建日期目录，额外持久化它在 files 下的目录项。
            minute._fsync_directory(selected / "files")
            _record_day(con, selected, day, source, report)
            updated.append(day)
    # 即使所有日期都跳过，也应修复独立损坏/缺失的 View；空库保持无空 glob View。
    with transaction(con):
        _ensure_view(con, selected)
    if staging.exists():
        staging.rmdir()
    return {"status": "OK", "root_path": str(selected), "updated_days": updated, "removed_days": removed,
            "skipped_days": skipped, "row_count": con.execute("SELECT coalesce(sum(row_count),0) FROM storage.stock_5min_day").fetchone()[0]}
