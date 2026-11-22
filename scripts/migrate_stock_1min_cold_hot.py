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


def _source_preflight(path):
    if not path.is_file():
        raise ValueError(f"source_backup does not exist: {path}")
    if Path(str(path) + ".wal").exists():
        raise ValueError("source_backup has a WAL; provide a closed, verified full backup")
    with duckdb.connect(str(path), read_only=True) as con:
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
    with duckdb.connect(str(path), read_only=True) as con:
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


def build_candidate(args):
    _source_preflight(args.source_backup)
    source_identity = _identity(args.source_backup)
    candidate = duckdb.connect(str(args.candidate_path))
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
        if nullable != (True,):
            raise ValueError("Legacy stock_1min amount must be nullable")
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
        canonical_reconciliation = {}
        for table in canonical_tables:
            if table == "stock_1min_hot":
                continue
            differences = _set_difference(candidate, relation("backup.canonical." + table), relation("canonical." + table))
            if differences != (0, 0):
                raise ValueError(f"Canonical reconciliation failed for {table}: {differences}")
            rows = candidate.execute(f"SELECT count(*) FROM {relation('canonical.' + table)}").fetchone()[0]
            canonical_reconciliation[table] = {"rows": rows, "source_only": 0, "candidate_only": 0}
        meta = {}
        for table in META_TABLES:
            differences = _set_difference(candidate, relation("backup.meta." + table), relation("meta." + table))
            if differences != (0, 0):
                raise ValueError(f"Meta reconciliation failed for {table}: {differences}")
            meta[table] = {"source_only": 0, "candidate_only": 0}
        # 导出阶段已记录全部冷文件哈希；此处走轻量存储边界与 Coverage 行数校验。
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
        with duckdb.connect(str(temporary), read_only=True) as con:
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
    with duckdb.connect(str(args.candidate_path)) as con:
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


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-from-report", type=Path,
                        help="两阶段安装：从既有通过验收的迁移报告直接安装候选库与冷文件")
    for name in ("source-backup", "export-root", "candidate-path", "final-db-path", "final-cold-root"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--cutoff", type=lambda value: date.fromisoformat(value).isoformat())
    parser.add_argument("--install", action="store_true", help="仅安装到不存在的最终路径；不替换或删除现有生产库")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    build_fields = ("source_backup", "export_root", "candidate_path", "final_db_path", "final_cold_root", "cutoff")
    if args.install_from_report is not None:
        if any(getattr(args, name) is not None for name in build_fields) or args.install or args.report is not None:
            parser.error("--install-from-report cannot be combined with build options or --install")
        args.install_from_report = args.install_from_report.resolve()
        if not args.install_from_report.is_file():
            parser.error(f"Migration report does not exist: {args.install_from_report}")
        args.report = args.install_from_report
        return args
    missing = [name for name in build_fields if getattr(args, name) is None]
    if missing:
        parser.error(f"Build mode requires: {', '.join('--' + name.replace('_', '-') for name in missing)}")
    for name in ("source_backup", "export_root", "candidate_path", "final_db_path", "final_cold_root"):
        setattr(args, name, getattr(args, name).resolve())
    args.cutoff = date.fromisoformat(args.cutoff).isoformat()
    args.report = (args.report or args.candidate_path.with_suffix(".migration.json")).resolve()
    if args.candidate_path.exists() or args.export_root.exists() or args.report.exists():
        parser.error("candidate_path/export_root/report must not already exist; refusing to overwrite migration products")
    if len({args.source_backup, args.candidate_path, args.final_db_path}) != 3:
        parser.error("source_backup, candidate_path and final_db_path must be distinct")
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


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.install_from_report is not None:
            report = _load_install_args(args)
            report = install_candidate(args, report)
        else:
            report = build_candidate(args)
            if args.install:
                report = install_candidate(args, report)
        write_json(args.report, report)
        print(json.dumps({"status": "OK", "report": str(args.report), "installed": report["installed"]}))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
