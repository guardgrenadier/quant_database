"""2021—2024 北交所 daily/auction FAILED Unit 的银河串行修复；不创建或核验备份。"""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import traceback

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts import run_local_minute_overnight as overnight

DEFAULT_WORK_DIR = PROJECT_ROOT / "data/probes/bj_galaxy_repair_2021_2024_overnight"
ALLOWED_ERRORS = {"source.request", "source.daily_conflict"}
ALLOWED_WARNINGS = {"snapshot.zero_auction", "source.request_retry"}


def current_bj_baseline(con):
    """只选择当前 Coverage=FAILED 且最新本地尝试为 daily/auction 的北交所 Unit。"""
    rows = con.execute("""
        WITH ranked AS (
            SELECT u.run_id,u.unit_key,u.check_ids,u.status,r.started_at,r.run_id AS latest_run_id,
                   row_number() OVER(PARTITION BY u.unit_key ORDER BY r.started_at DESC,r.run_id DESC) AS rn
            FROM meta.run_unit u JOIN meta.run r USING(run_id)
            JOIN meta.coverage c ON c.dataset=u.dataset AND c.unit_key=u.unit_key
            WHERE u.dataset='stock_1min' AND c.status='FAILED'
              AND split_part(u.unit_key,':',1) LIKE '%.BJ'
              AND substr(u.unit_key,length(u.unit_key)-9,4) BETWEEN '2021' AND '2024'
        )
        SELECT run_id,unit_key,check_ids FROM ranked WHERE rn=1 AND status='FAILED'
    """).fetchall()
    run_ids = {row[0] for row in rows}
    checks = {}
    for run_id, check_id, rule in con.execute(
            "SELECT run_id,check_id,rule FROM meta.validation_check").fetchall():
        if run_id in run_ids:
            checks[(run_id, check_id)] = rule
    baseline = []
    for run_id, unit_key, check_ids_text in rows:
        rules = sorted({checks.get((run_id, int(check_id)))
                        for check_id in (json.loads(check_ids_text) if check_ids_text else [])})
        target_rules = [rule for rule in rules if rule in ("local.daily_conflict", "local.auction_not_reported")]
        if not target_rules:
            continue
        date, code = unit_key.rsplit(":", 1)[1], unit_key.split(":", 1)[0]
        baseline.append({"unit_key": unit_key, "date": date, "ts_code": code,
                         "rule": ",".join(target_rules)})
    return sorted(baseline, key=lambda row: (row["date"], row["ts_code"]))


def inspect_galaxy_run(con, output, expected_units, allow_out_of_scope=False,
                       extra_allowed_errors=(), extra_allowed_warnings=()):
    """验收目标集合、发布守恒和已知交付错误；任何其他异常都停止。"""
    allowed_errors = ALLOWED_ERRORS | set(extra_allowed_errors)
    allowed_warnings = ALLOWED_WARNINGS | set(extra_allowed_warnings)
    run_id = output["run_id"]
    status, summary_text, run_error = con.execute(
        "SELECT status,summary,error FROM meta.run WHERE run_id=?", [run_id]).fetchone()
    summary = json.loads(summary_text)
    units = con.execute("""
        SELECT unit_key,status,scope_decision,row_count,publication_id
        FROM meta.run_unit WHERE run_id=?
    """, [run_id]).fetchall()
    problems = []
    if run_error:
        problems.append(f"Run.error: {run_error}")
    actual_units = {row[0] for row in units if not allow_out_of_scope or row[2] == "IN_SCOPE"}
    if actual_units != expected_units:
        problems.append("Run Unit set differs from approved baseline day")
    published = {row[0] for row in units if row[1] == "PUBLISHED"}
    failed = {row[0] for row in units if row[1] == "FAILED"}
    for _, unit_status, decision, *_ in units:
        if decision == "UNKNOWN" or unit_status in ("PENDING", "UNKNOWN"):
            problems.append("PENDING/UNKNOWN Units remain")
        elif decision == "IN_SCOPE" and unit_status not in ("PUBLISHED", "FAILED"):
            problems.append("IN_SCOPE Unit has invalid execution status")
        elif not allow_out_of_scope and decision != "IN_SCOPE":
            problems.append("Unexpected non-IN_SCOPE Unit")
        elif allow_out_of_scope and decision == "OUT_OF_SCOPE" and unit_status != "OUT_OF_SCOPE":
            problems.append("OUT_OF_SCOPE Unit has invalid execution status")
    publication_count, publication_rows = con.execute("""
        SELECT count(*),COALESCE(sum(row_count),0) FROM meta.publication WHERE run_id=?
    """, [run_id]).fetchone()
    if len(published) != publication_count:
        problems.append("PUBLISHED Unit count differs from Publication count")
    if sum(row[3] or 0 for row in units if row[1] == "PUBLISHED") != publication_rows:
        problems.append("Run Unit row_count differs from Publication row_count")
    coverage_mismatch = con.execute("""
        SELECT count(*) FROM meta.run_unit u LEFT JOIN meta.coverage c
          ON c.dataset=u.dataset AND c.unit_key=u.unit_key
        WHERE u.run_id=? AND u.status='PUBLISHED'
          AND c.publication_id IS DISTINCT FROM u.publication_id
    """, [run_id]).fetchone()[0]
    if coverage_mismatch:
        problems.append(f"Successful Coverage pointers differ: {coverage_mismatch}")
    failed_publications = con.execute("""
        SELECT count(*) FROM meta.run_unit u JOIN meta.publication p
          ON p.run_id=u.run_id AND p.unit_key=u.unit_key
        WHERE u.run_id=? AND u.status<>'PUBLISHED'
    """, [run_id]).fetchone()[0]
    if failed_publications:
        problems.append(f"Failed Units have new Publications: {failed_publications}")
    error_rules, warning_rules = Counter(), Counter()
    for level, rule, units_text in con.execute(
            "SELECT level,rule,units FROM meta.validation_check WHERE run_id=?", [run_id]).fetchall():
        affected = json.loads(units_text) if units_text is not None else None
        count = len(affected) if affected is not None else 1
        if level == "ERROR":
            error_rules[rule] += count
            if rule not in allowed_errors:
                problems.append(f"Unexpected ERROR rule: {rule}")
        else:
            warning_rules[rule] += count
            if rule not in allowed_warnings:
                problems.append(f"Unexpected WARNING rule: {rule}")
        if affected is None:
            problems.append(f"Global check is not allowed: {level}/{rule}")
    expected_status = "PARTIAL" if published and failed else "FAILED" if failed else "SUCCESS"
    if status != expected_status or output.get("status") != status:
        problems.append(f"Run status mismatch: Meta={status}, CLI={output.get('status')}")
    if summary.get("request_attempts", 0) <= 0:
        problems.append("Galaxy repair Run has no request attempts")
    return {
        "run_id": run_id, "status": status, "scope": len(units),
        "published": len(published), "failed": len(failed),
        "publication_rows": publication_rows, "error_rules": dict(error_rules),
        "warning_rules": dict(warning_rules), "problems": problems,
    }


def run_galaxy_day(day, codes, args, end_day=None):
    """正式 CLI 只写目标 Unit；本编排器没有直接 Canonical 写入路径。"""
    end_day = end_day or day
    log_day = day if end_day == day else f"{day}-{end_day}"
    # 单代码分段可能跨证券共用日期范围，日志必须携带代码避免覆盖历史证据。
    if len(codes) == 1:
        log_day = f"{codes[0]}-{log_day}"
    paths = {name: args.logs_dir / f"{log_day}.{suffix}" for name, suffix in {
        "stdout": "stdout.json", "stderr": "stderr.log", "time": "time.log",
    }.items()}
    for path in paths.values():
        if path.exists() or paths["stdout"].with_suffix(".json.gz").exists():
            raise RuntimeError(f"Refusing to overwrite existing day log: {log_day}")
    command = [
        overnight.TIME_COMMAND, "-v", "-o", str(paths["time"]),
        *overnight.CLI_PREFIX, *overnight.minute_write_command(args.db, day, end_day),
        "--start-date", day, "--end-date", end_day, "--parallel", "2",
        "--db", str(args.db), "--landing-dir", str(args.landing_dir),
    ]
    for code in codes:
        command.extend(["--ts-code", code])
    started = time.perf_counter()
    with paths["stdout"].open("wb") as stdout, paths["stderr"].open("wb") as stderr:
        process = subprocess.Popen(command, cwd=PROJECT_ROOT, stdout=stdout, stderr=stderr,
                                   start_new_session=True)
        try:
            returncode = process.wait(timeout=args.day_timeout_seconds)
        except BaseException:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
            raise
    elapsed = time.perf_counter() - started
    time_text = paths["time"].read_text(encoding="utf-8") if paths["time"].exists() else ""
    rss_match = re.search(r"Maximum resident set size \(kbytes\): (\d+)", time_text)
    max_rss = int(rss_match[1]) if rss_match else None
    output = json.loads(paths["stdout"].read_text(encoding="utf-8"))
    if returncode not in (0, 1) or not output.get("run_id"):
        raise RuntimeError(f"Galaxy CLI failed with exit {returncode}; see {paths['stderr']}")
    if (returncode == 0) != (output.get("status") == "SUCCESS"):
        raise RuntimeError(f"CLI exit {returncode} and status {output.get('status')} disagree")
    return output, elapsed, max_rss, paths


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=PROJECT_ROOT / "data/warehouse.duckdb")
    parser.add_argument("--landing-dir", type=Path, default=PROJECT_ROOT / "data/landing")
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK_DIR)
    parser.add_argument("--day-timeout-seconds", type=int, default=3600)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args(argv)
    args.db = args.db.resolve()
    args.landing_dir = args.landing_dir.resolve()
    args.work_dir = args.work_dir.resolve()
    args.logs_dir = args.work_dir / "logs"
    args.min_free_gib = 20
    if args.day_timeout_seconds <= 0:
        parser.error("Invalid day timeout")
    return args


def main(argv=None):
    args = parse_args(argv)
    args.work_dir.mkdir(parents=True, exist_ok=True)
    args.logs_dir.mkdir(parents=True, exist_ok=True)
    stopped = overnight.load_json(args.work_dir / "STOPPED.json", None)
    if stopped and not args.resume:
        print(f"STOPPED: previous stop requires review: {stopped['reason']}", file=sys.stderr)
        return 1
    if stopped and args.resume:
        (args.work_dir / "STOPPED.json").unlink()
    day = None
    try:
        overnight.assert_no_lock(args.db)
        overnight.assert_resources(args)
        baseline_path = args.work_dir / "baseline.json"
        if baseline_path.exists():
            baseline = overnight.load_json(baseline_path, None)
        else:
            if args.resume:
                raise RuntimeError("Cannot resume without baseline.json")
            with duckdb.connect(str(args.db), read_only=True) as con:
                baseline = current_bj_baseline(con)
            overnight.write_json(baseline_path, baseline)
        if not baseline:
            raise RuntimeError("No approved BJ repair Units")
        by_day = {}
        for row in baseline:
            by_day.setdefault(row["date"], []).append(row)
        records = [json.loads(line) for line in (args.work_dir / "daily.jsonl").read_text().splitlines()
                   if line] if (args.work_dir / "daily.jsonl").exists() else []
        recorded_days = {record["date"] for record in records}
        print(json.dumps({"event": "BASELINE", "units": len(baseline), "days": len(by_day)}), flush=True)
        for date, rows in sorted(by_day.items()):
            if date in recorded_days:
                continue
            day = date.replace("-", "")
            overnight.assert_no_lock(args.db)
            overnight.assert_resources(args)
            expected_units = {row["unit_key"] for row in rows}
            with duckdb.connect(str(args.db), read_only=True) as con:
                # 串行边界内不允许其他流程提前改变本日目标 Coverage。
                current = con.execute("""
                    SELECT unit_key,status FROM meta.coverage
                    WHERE dataset='stock_1min' AND unit_key IN (SELECT unnest(?::VARCHAR[]))
                """, [sorted(expected_units)]).fetchall()
                if len(current) != len(expected_units) or any(status != "FAILED" for _, status in current):
                    raise RuntimeError(f"Target Coverage changed before {date}")
            codes = sorted({row["ts_code"] for row in rows})
            output, elapsed, max_rss, paths = run_galaxy_day(day, codes, args)
            with duckdb.connect(str(args.db), read_only=True) as con:
                result = inspect_galaxy_run(con, output, expected_units)
            result.update({"date": date, "elapsed_seconds": round(elapsed, 2), "max_rss_kib": max_rss})
            if result["published"] == 0 and not result["problems"]:
                # 用户明确允许北交所无合格交付时留 FAILED 并推进；不改写业务状态或制造空网格。
                result["policy_action"] = "RECORD_ZERO_PUBLISH_AND_CONTINUE"
            overnight.append_jsonl(args.work_dir / "daily.jsonl", [result])
            overnight.compress_stdout(paths)
            print(json.dumps(result, ensure_ascii=False), flush=True)
            if result["problems"]:
                raise RuntimeError("; ".join(result["problems"]))
            recorded_days.add(date)
        summary = {
            "baseline_units": len(baseline), "days": len(records), "repaired_units": 0,
            "remaining_failed_units": 0, "publication_rows": 0,
            "elapsed_seconds": 0, "max_rss_kib": 0,
            "error_rules": {}, "warning_rules": {},
            "backup_policy": "NO_BACKUP_CREATION_ROTATION_OR_VERIFICATION",
        }
        if (args.work_dir / "daily.jsonl").exists():
            records = [json.loads(line) for line in (args.work_dir / "daily.jsonl").read_text().splitlines()
                       if line]
            errors, warnings = Counter(), Counter()
            for record in records:
                errors.update(record.get("error_rules", {}))
                warnings.update(record.get("warning_rules", {}))
            summary.update({
                "days": len(records),
                "repaired_units": sum(record["published"] for record in records),
                "remaining_failed_units": sum(record["failed"] for record in records),
                "publication_rows": sum(record["publication_rows"] for record in records),
                "elapsed_seconds": round(sum(record["elapsed_seconds"] for record in records), 2),
                "max_rss_kib": max(record["max_rss_kib"] or 0 for record in records),
                "error_rules": dict(errors), "warning_rules": dict(warnings),
            })
        overnight.write_json(args.work_dir / "campaign-summary.json", summary)
        print(json.dumps({"event": "CAMPAIGN_DONE", **summary}, ensure_ascii=False), flush=True)
        return 0
    except BaseException as exc:
        overnight.save_stop(args.work_dir, int(day[:4]) if day else 2021, day, f"{type(exc).__name__}: {exc}")
        (args.work_dir / "stop.traceback.log").write_text(traceback.format_exc(), encoding="utf-8")
        print(f"STOPPED: {type(exc).__name__}: {exc}; see {args.work_dir / 'STOPPED.json'}", file=sys.stderr)
        return 1 if not isinstance(exc, KeyboardInterrupt) else 130


if __name__ == "__main__":
    raise SystemExit(main())
