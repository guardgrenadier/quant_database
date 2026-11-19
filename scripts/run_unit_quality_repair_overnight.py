"""2013—2024 可由现有银河链路尝试的零散 Unit 质量修复；不修改业务代码、不备份。"""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import traceback

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts import run_bj_minute_repair_overnight as repair
from scripts import run_local_minute_overnight as overnight

DEFAULT_WORK_DIR = PROJECT_ROOT / "data/probes/unit_quality_galaxy_repair_2013_2024_overnight"
FIELD_RULES = {"local.volume_amount", "local.ohlc", "local.volume"}


def select_rule(date, rules):
    """只纳入无需新代码/新语义的字段错误和 2013-01-04 旧银河 Unit。"""
    field = sorted(FIELD_RULES.intersection(rules))
    if field:
        return ",".join(field)
    if date == "2013-01-04" and "stock_1min.status_values" in rules:
        return "stock_1min.status_values"
    if date == "2013-01-04" and "source.request" in rules and rules <= {"source.request", "source.request_retry"}:
        return "source.request"
    return None


def quality_baseline(con):
    rows = con.execute("""
        WITH ranked AS (
            SELECT u.run_id,u.unit_key,u.check_ids,u.status,r.started_at,
                   row_number() OVER(PARTITION BY u.unit_key ORDER BY r.started_at DESC,r.run_id DESC) AS rn
            FROM meta.run_unit u JOIN meta.run r USING(run_id)
            JOIN meta.coverage c ON c.dataset=u.dataset AND c.unit_key=u.unit_key
            WHERE u.dataset='stock_1min' AND c.status='FAILED'
              AND substr(u.unit_key,length(u.unit_key)-9,4) BETWEEN '2013' AND '2024'
        )
        SELECT run_id,unit_key,check_ids FROM ranked WHERE rn=1 AND status='FAILED'
    """).fetchall()
    run_ids = {row[0] for row in rows}
    checks = {(run_id, check_id): (rule, level, units is None)
              for run_id, check_id, rule, level, units in con.execute(
                  "SELECT run_id,check_id,rule,level,units FROM meta.validation_check").fetchall()
              if run_id in run_ids}
    baseline = []
    for run_id, unit_key, check_text in rows:
        selected_checks = [checks.get((run_id, int(check_id)))
                           for check_id in (json.loads(check_text) if check_text else [])]
        # 全局 ERROR 的整日连带失败不属于零散 Unit 修复范围。
        if any(check and check[1] == "ERROR" and check[2] for check in selected_checks):
            continue
        rules = {check[0] for check in selected_checks if check}
        code, day = unit_key.split(":")
        selected = select_rule(day, rules)
        if selected is not None:
            baseline.append({"unit_key": unit_key, "ts_code": code, "date": day, "rule": selected})
    return sorted(baseline, key=lambda row: (row["date"] == "2013-01-04", row["date"], row["ts_code"]))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=PROJECT_ROOT / "data/warehouse.duckdb")
    parser.add_argument("--landing-dir", type=Path, default=PROJECT_ROOT / "data/landing")
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK_DIR)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--day-timeout-seconds", type=int, default=3600)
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
                baseline = quality_baseline(con)
            overnight.write_json(baseline_path, baseline)
        if not baseline:
            raise RuntimeError("No approved quality repair Units")
        by_day = {}
        for row in baseline:
            by_day.setdefault(row["date"], []).append(row)
        records = [json.loads(line) for line in (args.work_dir / "daily.jsonl").read_text().splitlines()
                   if line] if (args.work_dir / "daily.jsonl").exists() else []
        recorded = {record["date"] for record in records}
        zero_streak = 0
        for record in records:
            zero_streak = zero_streak + 1 if record["published"] == 0 else 0
        print(json.dumps({"event": "BASELINE", "units": len(baseline), "days": len(by_day)}), flush=True)
        for date in sorted(by_day, key=lambda value: (value == "2013-01-04", value)):
            if date in recorded:
                continue
            rows = by_day[date]
            day = date.replace("-", "")
            overnight.assert_no_lock(args.db)
            overnight.assert_resources(args)
            expected_units = {row["unit_key"] for row in rows}
            with duckdb.connect(str(args.db), read_only=True) as con:
                current = con.execute("""
                    SELECT unit_key,status FROM meta.coverage
                    WHERE dataset='stock_1min' AND unit_key IN (SELECT unnest(?::VARCHAR[]))
                """, [sorted(expected_units)]).fetchall()
                if len(current) != len(expected_units) or any(status != "FAILED" for _, status in current):
                    raise RuntimeError(f"Target Coverage changed before {date}")
            output, elapsed, max_rss, paths = repair.run_galaxy_day(
                day, sorted({row["ts_code"] for row in rows}), args)
            with duckdb.connect(str(args.db), read_only=True) as con:
                result = repair.inspect_galaxy_run(
                    con, output, expected_units,
                    extra_allowed_errors={"source.empty_ambiguous"},
                    extra_allowed_warnings={"snapshot.history_unavailable"})
            result.update({"date": date, "elapsed_seconds": round(elapsed, 2), "max_rss_kib": max_rss})
            overnight.append_jsonl(args.work_dir / "daily.jsonl", [result])
            overnight.compress_stdout(paths)
            print(json.dumps(result, ensure_ascii=False), flush=True)
            if result["problems"]:
                raise RuntimeError("; ".join(result["problems"]))
            zero_streak = zero_streak + 1 if result["published"] == 0 else 0
            if zero_streak >= 2:
                raise RuntimeError("Two consecutive quality repair days have zero PUBLISHED Units")
            recorded.add(date)
        records = [json.loads(line) for line in (args.work_dir / "daily.jsonl").read_text().splitlines()
                   if line] if (args.work_dir / "daily.jsonl").exists() else []
        errors, warnings = Counter(), Counter()
        for record in records:
            errors.update(record.get("error_rules", {}))
            warnings.update(record.get("warning_rules", {}))
        summary = {
            "baseline_units": len(baseline), "days": len(records),
            "repaired_units": sum(record["published"] for record in records),
            "remaining_failed_units": sum(record["failed"] for record in records),
            "publication_rows": sum(record["publication_rows"] for record in records),
            "elapsed_seconds": round(sum(record["elapsed_seconds"] for record in records), 2),
            "max_rss_kib": max((record["max_rss_kib"] or 0 for record in records), default=0),
            "error_rules": dict(errors), "warning_rules": dict(warnings),
            "backup_policy": "NO_BACKUP_CREATION_ROTATION_OR_VERIFICATION",
        }
        overnight.write_json(args.work_dir / "campaign-summary.json", summary)
        print(json.dumps({"event": "CAMPAIGN_DONE", **summary}, ensure_ascii=False), flush=True)
        return 0
    except BaseException as exc:
        overnight.save_stop(args.work_dir, int(day[:4]) if day else 2013, day, f"{type(exc).__name__}: {exc}")
        (args.work_dir / "stop.traceback.log").write_text(traceback.format_exc(), encoding="utf-8")
        print(f"STOPPED: {type(exc).__name__}: {exc}; see {args.work_dir / 'STOPPED.json'}", file=sys.stderr)
        return 1 if not isinstance(exc, KeyboardInterrupt) else 130


if __name__ == "__main__":
    raise SystemExit(main())
