"""stock_1min 的按日 Canonical 冷文件、逻辑 View 和存储边界。"""

from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
from uuid import uuid4

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from quant_data.db import relation, transaction

LAYOUT_VERSION = "CANONICAL_DAILY_V1"
ROW_GROUP_SIZE = 1_048_576
LOGICAL_COLUMNS = (
    "ts_code", "trade_date", "bar_time", "status", "open", "high", "low", "close", "volume", "amount",
)
FILE_COLUMNS = tuple(column for column in LOGICAL_COLUMNS if column != "trade_date")
FILE_SCHEMA = (
    pa.field("ts_code", pa.string()), pa.field("bar_time", pa.time64("us")),
    pa.field("status", pa.string()), pa.field("open", pa.float64()), pa.field("high", pa.float64()),
    pa.field("low", pa.float64()), pa.field("close", pa.float64()), pa.field("volume", pa.int64()),
    pa.field("amount", pa.float64()),
)
FINAL_OPERATION_STAGES = {"COMPLETED", "ROLLED_BACK", "RECOVERED"}


def _literal(value):
    return "'" + str(value).replace("'", "''") + "'"


def _day(value):
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    # 外部日期边界同时接受 CLI 的 YYYYMMDD 和内部 ISO，输出始终是 Hive 使用的 ISO。
    parsed = date.fromisoformat(text)
    return parsed.isoformat()


def _root(value):
    path = Path(value).resolve()
    if not path.is_absolute():
        raise ValueError("cold_root must be absolute")
    return path


def day_file(cold_root, trade_date):
    return _root(cold_root) / "files" / f"trade_date={_day(trade_date)}" / "data.parquet"


def file_sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _fsync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _atomic_replace(source, target):
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    os.replace(source, target)
    _fsync_directory(target.parent)


def _prune_empty_dirs(path, stop_at):
    """删除操作回滚或安装后留下的空目录，遇到非空目录或边界立即停止。"""
    current = Path(path)
    boundary = Path(stop_at).resolve()
    while current.exists() and current.resolve() != boundary:
        try:
            current.rmdir()
        except OSError:
            break
        parent = current.parent
        if parent.exists():
            _fsync_directory(parent)
        current = parent


def _check_minute_layout(con):
    """只读检查分钟逻辑 View 与热表契约；旧原生表在此明确报错。"""
    from quant_data import db
    from quant_data.datasets.stock_1min import Stock1MinDataset
    db.check_split_minute_layout(con, Stock1MinDataset())


def load_state(con):
    """热-only 返回 None；冷热模式只有一行状态，根目录在写入时已规范化。"""
    exists = con.execute("""
        SELECT count(*) FROM information_schema.tables
        WHERE table_schema='storage' AND table_name='stock_1min_state' AND table_type='BASE TABLE'
    """).fetchone()[0]
    if not exists:
        return None
    rows = con.execute("""
        SELECT cold_cutoff,cold_root,layout_version,updated_at FROM storage.stock_1min_state
    """).fetchall()
    if not rows:
        return None
    if len(rows) != 1:
        raise ValueError("stock_1min storage state must contain exactly one row")
    cutoff, root, layout, updated = rows[0]
    return {"cold_cutoff": cutoff.isoformat(), "cold_root": root,
            "layout_version": layout, "updated_at": updated.isoformat()}


def _view_select(cold_root, cold_cutoff):
    columns = ",\n    ".join(LOGICAL_COLUMNS)
    glob = str(_root(cold_root) / "files" / "*" / "*.parquet")
    cutoff = _day(cold_cutoff)
    return f"""SELECT
    ts_code,
    trade_date::DATE AS trade_date,
    bar_time::TIME AS bar_time,
    status,
    open, high, low, close,
    volume::BIGINT AS volume,
    amount::DOUBLE AS amount
FROM read_parquet(
    {_literal(glob)},
    hive_partitioning = true,
    hive_types = {{'trade_date': 'DATE'}}
)
WHERE trade_date <= DATE {_literal(cutoff)}

UNION ALL

SELECT
    {columns}
FROM canonical.stock_1min_hot
WHERE trade_date > DATE {_literal(cutoff)}"""


def _create_view(con, cold_root, cold_cutoff):
    # 固定 cutoff 同时存在于两个分支；UNION ALL 不去重，也不隐式修复重叠。
    con.execute(f"CREATE OR REPLACE VIEW canonical.stock_1min AS {_view_select(cold_root, cold_cutoff)}")


def configure_state(con, cold_cutoff, cold_root):
    """建立或更新存储状态与 View；调用方负责文件门禁和外层事务。"""
    root = _root(cold_root)
    cutoff = _day(cold_cutoff)
    # DuckDB 在空 glob 上连 CREATE VIEW 都会失败，不能用无冷文件 View 冒充可用冷热布局。
    if not list((root / "files").glob("trade_date=*/data.parquet")):
        raise ValueError("Cold/hot storage requires at least one validated daily Parquet file")
    con.execute("""
        INSERT INTO storage.stock_1min_state(singleton,cold_cutoff,cold_root,layout_version)
        VALUES (1,?,?,?)
        ON CONFLICT(singleton) DO UPDATE SET cold_cutoff=excluded.cold_cutoff,
            cold_root=excluded.cold_root,layout_version=excluded.layout_version,updated_at=now()
    """, [cutoff, str(root), LAYOUT_VERSION])
    _create_view(con, root, cutoff)


def enable_cold_hot(con, cold_cutoff, cold_root):
    """供迁移和受控测试使用的事务入口；正式日常启用走 promote。"""
    with transaction(con):
        configure_state(con, cold_cutoff, cold_root)


def _parquet_source(path):
    return (f"read_parquet({_literal(Path(path).resolve())}, hive_partitioning=true, "
            "hive_types={'trade_date':'DATE'}, file_row_number=true)")


def _logical_from_file(path):
    return (f"SELECT ts_code,trade_date::DATE AS trade_date,bar_time::TIME AS bar_time,status,"
            f"open,high,low,close,volume::BIGINT AS volume,amount::DOUBLE AS amount FROM {_parquet_source(path)}")


def compare_day(con, expected_relation, trade_date, path):
    """预期日集合与实际文件执行双向 EXCEPT ALL，保留重复和 NULL 差异。"""
    expected = relation(expected_relation)
    day = _day(trade_date)
    fields = ",".join(LOGICAL_COLUMNS)
    result = con.execute(f"""
        WITH expected AS (
            SELECT {fields} FROM {expected} WHERE trade_date=DATE {_literal(day)}
        ), actual AS (
            {_logical_from_file(path)}
        ), expected_only AS (
            SELECT {fields} FROM expected EXCEPT ALL SELECT {fields} FROM actual
        ), actual_only AS (
            SELECT {fields} FROM actual EXCEPT ALL SELECT {fields} FROM expected
        )
        SELECT (SELECT count(*) FROM expected),(SELECT count(*) FROM actual),
               (SELECT count(*) FROM expected_only),(SELECT count(*) FROM actual_only)
    """).fetchone()
    if result[2] or result[3]:
        raise ValueError(f"Daily Parquet differs from expected Canonical rows for {day}: "
                         f"expected_only={result[2]}, actual_only={result[3]}")
    return {"trade_date": day, "expected_rows": result[0], "file_rows": result[1],
            "expected_only": result[2], "actual_only": result[3]}


def inspect_day_file(con, path, trade_date=None, *, with_hash=False, check_ordering=False):
    """检查九列物理 Schema、压缩、行组和目录日期；check_ordering 开启时再做全行排序与 Hive 读检。"""
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"Daily Parquet is missing: {path}")
    try:
        parquet = pq.ParquetFile(path)
    except Exception as exc:
        # Parquet 是外部文件边界；解码失败进入 verify/recover 的明确错误报告。
        raise ValueError(f"Cannot decode daily Parquet metadata: {path}: {exc}") from exc
    schema = parquet.schema_arrow
    # 物理文件只保存九列；trade_date 必须完全来自目录分区。
    if tuple(schema.names) != FILE_COLUMNS:
        raise ValueError(f"Daily Parquet columns differ from the nine-column contract: {path}")
    for actual, expected in zip(schema, FILE_SCHEMA):
        if actual.type != expected.type:
            raise ValueError(f"Daily Parquet column {actual.name} has type {actual.type}, expected {expected.type}")
    if not schema.field("amount").nullable:
        raise ValueError("Daily Parquet amount must remain nullable")
    for index in range(parquet.num_row_groups):
        group = parquet.metadata.row_group(index)
        # 写出参数固定最大行组；最后行组可以更小。
        if group.num_rows > ROW_GROUP_SIZE or group.num_rows <= 0:
            raise ValueError(f"Daily Parquet has an invalid row group size: {path}")
        for column in range(group.num_columns):
            if group.column(column).compression != "ZSTD":
                raise ValueError(f"Daily Parquet must use ZSTD compression: {path}")
    day = _day(trade_date) if trade_date is not None else None
    if day is not None and path.parent.name != f"trade_date={day}":
        raise ValueError(f"Daily Parquet Hive trade_date does not match its directory: {path}")
    if check_ordering:
        # 使用 IS DISTINCT FROM 避免 Hive 解析出 NULL 时被 SQL 三值逻辑静默放过。
        condition = f"trade_date IS DISTINCT FROM DATE {_literal(day)}" if day is not None else "trade_date IS NULL"
        wrong_day = con.execute(f"""
            SELECT count(*) FROM {_parquet_source(path)}
            WHERE {condition}
        """).fetchone()[0]
        if wrong_day:
            raise ValueError(f"Daily Parquet Hive trade_date does not match its directory: {path}")
        ordering = con.execute(f"""
            WITH rows AS (
                SELECT ts_code,bar_time,file_row_number,
                       lag(ts_code) OVER (ORDER BY file_row_number) AS previous_code,
                       lag(bar_time) OVER (ORDER BY file_row_number) AS previous_time
                FROM {_parquet_source(path)}
            )
            SELECT count(*) FROM rows
            WHERE previous_code>ts_code OR (previous_code=ts_code AND previous_time>bar_time)
        """).fetchone()[0]
        if ordering:
            raise ValueError(f"Daily Parquet is not sorted by ts_code,bar_time: {path}")
    result = {"path": str(path), "trade_date": day, "rows": parquet.metadata.num_rows,
              "bytes": path.stat().st_size, "row_groups": parquet.num_row_groups}
    if with_hash:
        result["sha256"] = file_sha256(path)
    return result


def stage_day_file(con, expected_relation, trade_date, cold_root, operation_id=None):
    """把一日完整预期集合写入 staging，再与源执行双向逐行对账。"""
    root = _root(cold_root)
    day = _day(trade_date)
    operation = operation_id or f"export-{uuid4()}"
    staged = root / "staging" / operation / "files" / f"trade_date={day}" / "data.parquet"
    staged.parent.mkdir(parents=True, exist_ok=True)
    if staged.exists():
        raise ValueError(f"Refusing to overwrite an existing staged file: {staged}")
    temporary = staged.with_name(f".{staged.name}.{uuid4().hex}.tmp")
    # Candidate 的 Polars TIME_NS 在热表 INSERT 时原本会转 TIME；冷文件必须显式保持同一物理契约。
    fields = ("ts_code::VARCHAR AS ts_code,bar_time::TIME AS bar_time,status::VARCHAR AS status,"
              "open::DOUBLE AS open,high::DOUBLE AS high,low::DOUBLE AS low,close::DOUBLE AS close,"
              "volume::BIGINT AS volume,amount::DOUBLE AS amount")
    try:
        # 冷文件只改变物理布局；九列来自已发布 Canonical，排序和压缩参数是存储契约。
        con.execute(f"""
            COPY (SELECT {fields} FROM {relation(expected_relation)}
                  WHERE trade_date=DATE {_literal(day)} ORDER BY ts_code,bar_time)
            TO {_literal(temporary)} (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE {ROW_GROUP_SIZE})
        """)
        temporary.replace(staged)
        compare_day(con, expected_relation, day, staged)
        report = inspect_day_file(con, staged, day, with_hash=True, check_ordering=True)
        report.update({"operation_id": operation, "staged_path": str(staged),
                       "final_path": str(day_file(root, day))})
        return report
    finally:
        if temporary.exists():
            temporary.unlink()


def install_staged_day(report):
    """所有文件完成 staging 验证后，才允许原子安装到固定日路径。"""
    staged, final = Path(report["staged_path"]), Path(report["final_path"])
    if not staged.is_file() or file_sha256(staged) != report["sha256"]:
        raise ValueError(f"Staged daily Parquet identity changed: {staged}")
    _atomic_replace(staged, final)
    return final


def export_day_file(con, expected_relation, trade_date, cold_root, operation_id=None):
    """供迁移与晋级复用的单日写出；同盘原子安装后仅核对元数据与哈希，不重复全行重扫。"""
    root = _root(cold_root)
    report = stage_day_file(con, expected_relation, trade_date, root, operation_id)
    install_staged_day(report)
    installed = inspect_day_file(con, report["final_path"], trade_date, with_hash=True, check_ordering=False)
    if installed["sha256"] != report["sha256"]:
        raise ValueError(f"Installed daily Parquet hash differs from staging: {report['final_path']}")
    _prune_empty_dirs(Path(report["staged_path"]).parent, root / "staging")
    return {**report, **installed, "operation_id": report["operation_id"],
            "staged_path": report["staged_path"], "final_path": report["final_path"]}


def _operation_logs(con):
    state = load_state(con)
    if state is None:
        return []
    staging = Path(state["cold_root"]) / "staging"
    if not staging.exists():
        return []
    logs = []
    for path in sorted(staging.glob("*/operation.json")):
        try:
            operation = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            # 无法解释的修复日志必须失败关闭，不能让普通 reconcile 猜测提交点。
            raise ValueError(f"Unreadable stock_1min storage operation log: {path}: {exc}") from exc
        operation["log_path"] = str(path)
        logs.append(operation)
    return logs


def pending_repairs(con):
    return [operation for operation in _operation_logs(con)
            if operation.get("kind") == "COLD_REPAIR" and operation.get("stage") not in FINAL_OPERATION_STAGES]


def assert_no_pending_repair(con):
    pending = pending_repairs(con)
    if pending:
        runs = [operation.get("run_id") for operation in pending]
        raise ValueError(f"Unfinished stock_1min cold repair requires minute-storage recover first: {runs}")


def _request_range(params):
    return _day(params["start_date"]), _day(params["end_date"])


def assert_hot_request(con, params):
    """普通 ingestion 只允许完整晚于 cutoff 的请求，绝不自动拆分跨区范围。"""
    state = load_state(con)
    if state is None:
        return
    start, end = _request_range(params)
    if start > end:
        raise ValueError("Invalid stock_1min date range")
    if start <= state["cold_cutoff"]:
        raise ValueError(f"Ordinary stock_1min ingestion only writes dates after cold_cutoff={state['cold_cutoff']}; "
                         "use minute-storage repair for a wholly cold request")


def assert_cold_request(con, params):
    state = load_state(con)
    if state is None:
        raise ValueError("minute-storage repair requires an initialized cold/hot state")
    start, end = _request_range(params)
    if start > end or end > state["cold_cutoff"]:
        raise ValueError(f"minute-storage repair requires a wholly cold range ending by {state['cold_cutoff']}")


def assert_no_active_minute_run(con):
    active = con.execute("SELECT count(*) FROM meta.run WHERE dataset='stock_1min' AND status='RUNNING'").fetchone()[0]
    if active:
        raise ValueError("stock_1min storage maintenance requires no active minute Run")


def _published_day_counts(con):
    return dict(con.execute("""
        SELECT right(c.unit_key,10),sum(p.row_count)::BIGINT
        FROM meta.coverage c JOIN meta.publication p ON p.publication_id=c.publication_id
        WHERE c.dataset='stock_1min' AND c.status='PUBLISHED'
        GROUP BY 1
    """).fetchall())


def status(con):
    _check_minute_layout(con)
    state = load_state(con)
    pending = pending_repairs(con)
    result = {"mode": "COLD_HOT" if state else "HOT_ONLY", "state": state,
              "pending_repairs": [{"run_id": op.get("run_id"), "stage": op.get("stage"),
                                   "log_path": op["log_path"]} for op in pending]}
    result["hot_rows"] = con.execute("SELECT count(*) FROM canonical.stock_1min_hot").fetchone()[0]
    result["daily_files"] = (len(list((Path(state["cold_root"]) / "files").glob("trade_date=*/data.parquet")))
                             if state else 0)
    result["status"] = "ATTENTION_REQUIRED" if pending else "OK"
    return result


def verify(con, *, with_hashes=False, allow_pending_run=None):
    """只读验证存储边界、Parquet 元数据和当前成功版本行数；所有异常进入报告，不自动修复。"""
    errors = []
    try:
        _check_minute_layout(con)
    except Exception as exc:
        errors.append(str(exc))
    state = load_state(con)
    pending = [operation for operation in pending_repairs(con)
               if operation.get("run_id") != allow_pending_run]
    if pending:
        errors.append(f"Unfinished cold repair requires recover: {[op.get('run_id') for op in pending]}")
    files = {}
    file_reports = []
    if state:
        root = Path(state["cold_root"])
        if not root.is_absolute() or state["layout_version"] != LAYOUT_VERSION:
            errors.append("Invalid cold_root or layout_version")
        definition = con.execute("""
            SELECT view_definition FROM information_schema.views
            WHERE table_schema='canonical' AND table_name='stock_1min'
        """).fetchone()
        # information_schema 返回 DuckDB 规范化后的 SQL；同时核对 glob、Hive 选项与冷/热比较边界。
        normalized = definition[0] if definition else ""
        expected_glob = _literal(str(root / "files" / "*" / "*.parquet"))
        cutoff_pattern = rf"CAST\('{state['cold_cutoff']}' AS \"?DATE\"?\)"
        has_cold_bound = bool(re.search(rf"trade_date\s*<=\s*{cutoff_pattern}", normalized))
        has_hot_bound = bool(re.search(rf"trade_date\s*>\s*{cutoff_pattern}", normalized))
        if (expected_glob not in normalized or len(re.findall(cutoff_pattern, normalized)) != 2
                or not has_cold_bound or not has_hot_bound
                or "read_parquet" not in normalized or "hive_partitioning" not in normalized
                or "canonical.stock_1min_hot" not in normalized or "UNION ALL" not in normalized):
            errors.append("Logical View does not match cold_root/cold_cutoff")
        files_root = root / "files"
        paths = sorted(path for path in files_root.rglob("*") if path.is_file()) if files_root.exists() else []
        for path in paths:
            relative = path.relative_to(files_root)
            match = re.fullmatch(r"trade_date=(\d{4}-\d{2}-\d{2})/data\.parquet", relative.as_posix())
            if not match:
                errors.append(f"Unexpected file in cold query path: {path}")
                continue
            day = match[1]
            if day > state["cold_cutoff"]:
                errors.append(f"Cold file is later than cutoff: {path}")
            files[day] = path
        for day, path in sorted(files.items()):
            try:
                file_reports.append(inspect_day_file(con, path, day, with_hash=with_hashes, check_ordering=False))
            except (ValueError, OSError) as exc:
                errors.append(str(exc))
    try:
        actual_counts = dict(con.execute("""
            SELECT trade_date::VARCHAR,count(*) FROM canonical.stock_1min GROUP BY 1
        """).fetchall())
        expected_counts = _published_day_counts(con)
        for day in sorted(set(actual_counts) | set(expected_counts)):
            if actual_counts.get(day, 0) != expected_counts.get(day, 0):
                errors.append(f"Logical rows differ from Coverage/Publication on {day}: "
                              f"actual={actual_counts.get(day, 0)}, expected={expected_counts.get(day, 0)}")
        hot_days = dict(con.execute("""
            SELECT trade_date::VARCHAR,count(*) FROM canonical.stock_1min_hot GROUP BY 1
        """).fetchall())
        if state:
            for day in sorted(set(hot_days) | set(expected_counts) | set(files)):
                if day <= state["cold_cutoff"]:
                    if day in hot_days:
                        errors.append(f"Hot table contains cold rows on {day}")
                    if expected_counts.get(day, 0) and day not in files:
                        errors.append(f"Published cold day has no daily file: {day}")
                    if not expected_counts.get(day, 0) and day in files:
                        errors.append(f"Cold file has no current published rows: {day}")
                elif day in files:
                    errors.append(f"Cold file exists in hot range: {day}")
    except Exception as exc:
        errors.append(f"Cannot query logical stock_1min layout: {type(exc).__name__}: {exc}")
    return {"status": "OK" if not errors else "FAILED", "mode": "COLD_HOT" if state else "HOT_ONLY",
            "state": state, "files": file_reports, "errors": errors,
            "pending_repairs": [op.get("run_id") for op in pending]}


def plan_promotion(con, cold_cutoff, cold_root=None):
    """只读生成 (C,D] 晋级计划，并识别杂文件及上次中断留下的目标日文件。"""
    _check_minute_layout(con)
    assert_no_pending_repair(con)
    assert_no_active_minute_run(con)
    state = load_state(con)
    target = _day(cold_cutoff)
    if state is None and cold_root is None:
        raise ValueError("Initial promotion requires --cold-root")
    root = _root(cold_root or state["cold_root"])
    if state and root != Path(state["cold_root"]):
        raise ValueError("promote cannot change cold_root; use the explicit migration path installation")
    previous = state["cold_cutoff"] if state else None
    if previous and target <= previous:
        raise ValueError(f"Promotion cutoff must advance beyond {previous}")
    if previous and con.execute(
            "SELECT count(*) FROM canonical.stock_1min_hot WHERE trade_date<=?", [previous]).fetchone()[0]:
        raise ValueError("Hot table already contains rows at or before the committed cold cutoff")
    rows = con.execute("""
        SELECT trade_date::VARCHAR,count(*) FROM canonical.stock_1min_hot
        WHERE (? IS NULL OR trade_date>?::DATE) AND trade_date<=?::DATE
        GROUP BY 1 ORDER BY 1
    """, [previous, previous, target]).fetchall()
    days = {day: {"trade_date": day, "hot_rows": count, "existing_file": False,
                  "reusable_file": False} for day, count in rows}
    files_root = root / "files"
    if files_root.exists():
        # 事务提交删除热行前必须先拦截查询路径中的杂文件，避免提交后 verify 才报错。
        for path in sorted(p for p in files_root.rglob("*") if p.is_file()):
            relative = path.relative_to(files_root)
            match = re.fullmatch(r"trade_date=(\d{4}-\d{2}-\d{2})/data\.parquet", relative.as_posix())
            if not match:
                raise ValueError(f"Unexpected file in cold query path: {path}")
            day = _day(match[1])
            if previous and day <= previous:
                continue
            if day > target:
                raise ValueError(f"Unexpected promoted file beyond requested cutoff: {path}")
            if day not in days:
                raise ValueError(f"Residual promotion file has no hot rows to verify: {path}")
            days[day]["existing_file"] = True
            try:
                # 先校验物理 Parquet 元数据与排序，再与热表执行双向对账；损坏残留统一从热行重建。
                inspect_day_file(con, path, day, check_ordering=True)
                compare_day(con, "canonical.stock_1min_hot", day, path)
                days[day]["reusable_file"] = True
            except (ValueError, OSError, duckdb.Error):
                # 目标范围内的中断残留不是已晋级事实；执行时会从仍为权威的热行重建。
                pass
    if not days:
        if previous is None:
            raise ValueError("Initial promotion has no hot rows; an empty Parquet glob cannot back the cold/hot View")
        raise ValueError(f"Promotion range ({previous}, {target}] has no hot rows to promote")
    return {"status": "OK", "previous_cutoff": previous, "target_cutoff": target,
            "cold_root": str(root), "days": list(days.values()),
            "hot_rows": sum(item["hot_rows"] for item in days.values())}


def promote(con, cold_cutoff, cold_root=None):
    """准备全部日文件后，在一个 DuckDB 事务中推进 cutoff、View 和热行删除。"""
    plan = plan_promotion(con, cold_cutoff, cold_root)
    operation_id = f"promote-{uuid4()}"
    root = Path(plan["cold_root"])
    created = []
    reports = []
    committed = False
    try:
        for item in plan["days"]:
            day = item["trade_date"]
            final = day_file(root, day)
            if item["reusable_file"]:
                # 重入只复用已通过热表双向 EXCEPT ALL 与排序校验的残留文件。
                report = inspect_day_file(con, final, day, with_hash=True, check_ordering=False)
                report.update({"trade_date": day, "final_path": str(final), "reused": True})
            else:
                existed = final.exists()
                if not existed:
                    created.append(final)
                report = export_day_file(con, "canonical.stock_1min_hot", day, root, operation_id)
                report["reused"] = False
            reports.append(report)
        # 文件全部就绪后再次确认没有活动分钟 Run，防止受控串行边界被意外破坏。
        assert_no_active_minute_run(con)
        with transaction(con):
            current = load_state(con)
            expected_previous = plan["previous_cutoff"]
            if (current["cold_cutoff"] if current else None) != expected_previous:
                raise ValueError("Storage cutoff changed while promotion files were being prepared")
            configure_state(con, plan["target_cutoff"], root)
            # 晋级只移动物理位置；这里不产生 Publication，也不修改 Coverage。
            con.execute("DELETE FROM canonical.stock_1min_hot WHERE trade_date<=?::DATE",
                        [plan["target_cutoff"]])
        committed = True
        _prune_empty_dirs(root / "staging" / operation_id, root / "staging")
        # 本次晋级日已完成双向对账与哈希核验；提交后全库走轻量验证，避免重算全部历史 SHA-256。
        verification = verify(con, with_hashes=False)
        if verification["status"] != "OK":
            raise ValueError(f"Promotion post-commit verification failed: {verification['errors']}")
        return {"status": "OK", "operation_id": operation_id, "plan": plan,
                "files": reports, "verification": verification}
    except BaseException:
        # 只有未提交失败可清理本次新文件；提交后验证失败绝不能删除已可见的冷事实。
        if not committed:
            for path in reversed(created):
                if path.exists():
                    path.unlink()
                    _fsync_directory(path.parent)
                    _prune_empty_dirs(path.parent, root / "files")
            _prune_empty_dirs(root / "staging" / operation_id, root / "staging")
        raise


def _write_operation(operation, stage=None):
    """原子持久化冷修复阶段；日志是外部文件与 DuckDB 之间的恢复依据。"""
    if stage is not None:
        operation["stage"] = stage
    path = Path(operation["log_path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        json.dump(operation, stream, ensure_ascii=False, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    _atomic_replace(temporary, path)


def _copy_verified(source, target, expected_hash):
    """复制旧日文件到操作目录或恢复路径，复制后再次核对完整哈希。"""
    import shutil
    source, target = Path(source), Path(target)
    if not source.is_file() or file_sha256(source) != expected_hash:
        raise ValueError(f"Cold repair backup source is missing or has the wrong hash: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{uuid4().hex}.tmp")
    try:
        with source.open("rb") as reader, temporary.open("xb") as writer:
            shutil.copyfileobj(reader, writer, 16 * 1024 * 1024)
            writer.flush()
            os.fsync(writer.fileno())
        if file_sha256(temporary) != expected_hash:
            raise ValueError(f"Cold repair backup copy has the wrong hash: {temporary}")
        _atomic_replace(temporary, target)
    finally:
        if temporary.exists():
            temporary.unlink()


def _restore_operation_files(operation):
    """按旧文件副本回滚一次未提交修复；身份不明时停止而不猜测。"""
    files_root = Path(operation["cold_root"]) / "files"
    for item in operation["days"]:
        final = Path(item["final_path"])
        if item["old_exists"]:
            backup = Path(item["backup_path"])
            if final.is_file() and file_sha256(final) == item["old_sha256"]:
                continue
            _copy_verified(backup, final, item["old_sha256"])
        elif final.exists():
            # 原先不存在的日文件只能删除本次已登记的新字节，避免误删来源不明文件。
            if not item.get("new_sha256") or file_sha256(final) != item["new_sha256"]:
                raise ValueError(f"Uncommitted repair found an unidentified new file: {final}")
            final.unlink()
            _fsync_directory(final.parent)
            _prune_empty_dirs(final.parent, files_root)
        if final.exists():
            # 哈希是恢复身份门禁；文件结构与逻辑集合由紧随其后的 verify 检查。
            if file_sha256(final) != item["old_sha256"]:
                raise ValueError(f"Cold repair rollback hash mismatch: {final}")


def _repair_expected(con, candidate, accepted_relation, day, old_file):
    """构造受影响日的完整新集合，失败/UNKNOWN Unit 的旧行保持原样。"""
    candidate_relation = relation(candidate)
    candidate_key = f"c.ts_code||':'||strftime(c.trade_date,'%Y-%m-%d')"
    old_key = f"o.ts_code||':'||strftime(o.trade_date,'%Y-%m-%d')"
    fields = ",".join(LOGICAL_COLUMNS)
    if old_file.exists():
        old = f"""SELECT {fields} FROM ({_logical_from_file(old_file)}) o
                  LEFT JOIN {accepted_relation} a ON ({old_key})=a.unit_key
                  WHERE a.unit_key IS NULL"""
    else:
        old = f"SELECT {fields} FROM {candidate_relation} c WHERE FALSE"
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE _cold_expected AS
        SELECT * FROM (
            {old}
            UNION ALL
            SELECT {fields} FROM {candidate_relation} c
            JOIN {accepted_relation} a ON ({candidate_key})=a.unit_key
            WHERE c.trade_date=DATE {_literal(day)}
        ) AS expected
    """)
    return "_cold_expected"


def _verify_repair_files(con, operation):
    for item in operation["days"]:
        final = Path(item["final_path"])
        # 先核对操作日志身份，再解析 Parquet，损坏文件应明确报告哈希/身份错误。
        if not final.is_file() or file_sha256(final) != item["new_sha256"]:
            raise ValueError(f"Committed cold repair file hash mismatch: {final}")
        inspect_day_file(con, final, item["trade_date"], with_hash=True, check_ordering=True)
        # 逻辑 View 与固定日文件逐行一致，同时检查冷热重叠或丢失。
        compare_day(con, "canonical.stock_1min", item["trade_date"], final)


def publish_cold(con, dataset, candidate, passed_units, pins, run_id):
    """仅供 minute-storage repair 注入的离线冷文件发布器。"""
    from quant_data.core import deps, publisher
    from quant_data.core.models import Publication
    from quant_data.db import registered
    if not passed_units:
        return ()
    if dataset.name != "stock_1min" or dataset.table != "canonical.stock_1min":
        raise ValueError("Cold publisher is exclusive to stock_1min")
    if candidate is None or len(set(passed_units)) != len(passed_units):
        raise ValueError("An explicit candidate and unique publication units are required")
    state = load_state(con)
    if state is None:
        raise ValueError("Cold repair requires cold/hot storage state")
    assert_no_pending_repair(con)
    days = sorted({_day(unit.rsplit(":", 1)[1]) for unit in passed_units})
    # 发布器自身再次执行冷区门禁，不能依赖调用入口自觉。
    if any(day > state["cold_cutoff"] for day in days):
        raise ValueError(f"Cold publisher rejects Units after cutoff {state['cold_cutoff']}")
    root = Path(state["cold_root"])
    operation_dir = root / "staging" / run_id
    if operation_dir.exists():
        raise ValueError(f"Cold repair operation directory already exists: {operation_dir}")
    # 先校验许可范围和处置格式，通过后再落盘操作目录，避免前置参数错误留下悬空待恢复日志。
    accepted_frame, disposition_frame = publisher.publication_frames(con, run_id, passed_units)
    with registered(con, "_accepted_units", accepted_frame) as accepted_relation, \
         registered(con, "_publication_dispositions", disposition_frame) as disposition_relation:
        publisher.check_publication_scope(con, accepted_relation)
        operation_dir.mkdir(parents=True, exist_ok=False)
        entries = []
        for day in days:
            final = day_file(root, day)
            entries.append({
                "trade_date": day, "final_path": str(final),
                "backup_path": str(operation_dir / "backup" / f"trade_date={day}" / "data.parquet"),
                "staged_path": str(operation_dir / "files" / f"trade_date={day}" / "data.parquet"),
                "old_exists": final.exists(), "old_sha256": file_sha256(final) if final.exists() else None,
                "new_sha256": None, "installed": False,
            })
        operation = {"version": 1, "kind": "COLD_REPAIR", "run_id": run_id,
                     "cold_root": str(root), "cold_cutoff": state["cold_cutoff"],
                     "passed_units": list(passed_units), "days": entries, "stage": "PREPARING",
                     "log_path": str(operation_dir / "operation.json")}
        _write_operation(operation)
        committed = False
        try:
            for item in entries:
                expected = _repair_expected(con, candidate, accepted_relation, item["trade_date"],
                                            Path(item["final_path"]))
                staged = stage_day_file(con, expected, item["trade_date"], root, run_id)
                item["new_sha256"] = staged["sha256"]
                item["sha256"] = staged["sha256"]
                item["staged_path"] = staged["staged_path"]
            _write_operation(operation, "STAGED")
            # 全部旧文件副本均核验成功后才开始任何固定路径替换。
            for item in entries:
                if item["old_exists"]:
                    _copy_verified(item["final_path"], item["backup_path"], item["old_sha256"])
            _write_operation(operation, "BACKUPS_READY")
            for item in entries:
                if file_sha256(item["staged_path"]) != item["new_sha256"]:
                    raise ValueError(f"Staged repair file changed before installation: {item['staged_path']}")
                install_staged_day(item)
                item["installed"] = True
                _write_operation(operation, "REPLACING")
            _write_operation(operation, "FILES_REPLACED")
            with transaction(con):
                # 依赖变化会回滚 DuckDB 元数据；外层 catch 同时恢复已替换的外部文件。
                deps.recheck(con, pins)
                publication_rows = publisher.write_success_metadata(
                    con, dataset, relation(candidate), accepted_relation, disposition_relation, run_id)
            committed = True
            _write_operation(operation, "METADATA_COMMITTED")
            _verify_repair_files(con, operation)
            # 受影响日已完成哈希、排序与逐行对账；全库边界和行数走轻量验证。
            verification = verify(con, with_hashes=False, allow_pending_run=run_id)
            if verification["status"] != "OK":
                raise ValueError(f"Cold repair post-commit verification failed: {verification['errors']}")
            _write_operation(operation, "COMPLETED")
        except BaseException as exc:
            if committed:
                # 提交后只能保留新文件并交 recover 验证，绝不能按旧副本反向覆盖已发布事实。
                operation["post_commit_error"] = f"{type(exc).__name__}: {exc}"
                _write_operation(operation, "COMMITTED_VERIFICATION_FAILED")
                raise
            try:
                _restore_operation_files(operation)
                verification = verify(con, with_hashes=False, allow_pending_run=run_id)
                if verification["status"] != "OK":
                    raise ValueError(f"Cold repair rollback verification failed: {verification['errors']}")
                _write_operation(operation, "ROLLED_BACK")
            except BaseException as rollback_error:
                operation["rollback_error"] = f"{type(rollback_error).__name__}: {rollback_error}"
                _write_operation(operation, "RECOVERY_REQUIRED")
                # 不把 KeyboardInterrupt/SystemExit 包装成普通 ValueError，保留进程中断语义。
                if isinstance(rollback_error, (KeyboardInterrupt, SystemExit)):
                    raise
                raise ValueError(f"Cold repair needs minute-storage recover: {rollback_error}") from exc
            raise
        finally:
            con.execute("DROP TABLE IF EXISTS _cold_expected")
    return tuple(Publication(*row) for row in publication_rows)


def recover(con):
    """只恢复上次冷修复，不获取来源；文件闭合后才按既有审计规则收尾 Run。"""
    from quant_data.core import audit
    pending = pending_repairs(con)
    if not pending:
        return {"status": "OK", "action": "NO_PENDING_REPAIR", "reconciled_runs": []}
    if len(pending) != 1:
        raise ValueError("Multiple unfinished cold repairs have an ambiguous recovery order")
    operation = pending[0]
    state = load_state(con)
    if (state is None or operation.get("cold_root") != state["cold_root"]
            or operation.get("cold_cutoff") != state["cold_cutoff"]):
        raise ValueError("Cold repair state/cutoff changed; recovery commit point is unclear")
    run_id = operation.get("run_id")
    publications = con.execute("""
        SELECT unit_key FROM meta.publication WHERE run_id=? AND dataset='stock_1min'
    """, [run_id]).fetchall()
    actual_units = {row[0] for row in publications}
    expected_units = set(operation.get("passed_units", []))
    if not publications:
        committed = False
    elif len(publications) == len(actual_units) and actual_units == expected_units and expected_units:
        committed = True
    else:
        raise ValueError("Cold repair Publication set is partial or inconsistent with its operation log")
    if committed:
        _verify_repair_files(con, operation)
        action = "KEPT_COMMITTED_FILES"
    else:
        _restore_operation_files(operation)
        action = "RESTORED_PRECOMMIT_FILES"
    # 受影响日已完成哈希核验；全库走轻量验证以确认边界和 Coverage 行数一致。
    verification = verify(con, with_hashes=False, allow_pending_run=run_id)
    if verification["status"] != "OK":
        raise ValueError(f"Recovered cold storage failed verification: {verification['errors']}")
    _write_operation(operation, "FILES_RECOVERED")
    reconciled = audit.reconcile(con)
    operation["recovery_action"] = action
    _write_operation(operation, "RECOVERED")
    return {"status": "OK", "run_id": run_id, "action": action,
            "verification": verification, "reconciled_runs": reconciled}
