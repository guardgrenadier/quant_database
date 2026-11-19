"""四个沪深改码证券的当前 FAILED Unit 银河分段修复；不执行备份。"""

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


CODES = ("302132.SZ", "001914.SZ", "001872.SZ", "601360.SH")
DEFAULT_WORK_DIR = PROJECT_ROOT / "data/probes/shsz_legacy_code_repair/overnight"


def legacy_baseline(con):
    """只选择四个代码当前仍为 FAILED 的日线—分钟交付冲突 Unit。"""
    rows = con.execute("""
        WITH ranked AS (
            SELECT u.run_id,u.unit_key,u.check_ids,u.status,r.started_at,
                   row_number() OVER(PARTITION BY u.unit_key ORDER BY r.started_at DESC,r.run_id DESC) AS rn
            FROM meta.run_unit u JOIN meta.run r USING(run_id)
            JOIN meta.coverage c ON c.dataset=u.dataset AND c.unit_key=u.unit_key
            WHERE u.dataset='stock_1min' AND c.status='FAILED'
              AND split_part(u.unit_key,':',1) IN ('302132.SZ','001914.SZ','001872.SZ','601360.SH')
              AND substr(u.unit_key,length(u.unit_key)-9,4) BETWEEN '2013' AND '2025'
        )
        SELECT run_id,unit_key,check_ids FROM ranked WHERE rn=1 AND status='FAILED'
    """).fetchall()
    run_ids = {row[0] for row in rows}
    checks = {(run_id, check_id): rule
              for run_id, check_id, rule in con.execute(
                  "SELECT run_id,check_id,rule FROM meta.validation_check").fetchall()
              if run_id in run_ids}
    baseline = []
    for run_id, unit_key, check_text in rows:
        rules = {checks.get((run_id, int(check_id)))
                 for check_id in (json.loads(check_text) if check_text else [])}
        if not rules.intersection(("local.daily_conflict", "source.daily_conflict")):
            continue
        code, day = unit_key.split(":")
        baseline.append({"unit_key": unit_key, "ts_code": code, "date": day})
    return sorted(baseline, key=lambda row: (row["ts_code"], row["date"]))


def build_segments(con, baseline):
    """按连续失败开市日分段，每段最多十日，保证不夹带 PUBLISHED Unit。"""
    failed_by_code = {code: {row["date"] for row in baseline if row["ts_code"] == code} for code in CODES}
    segments = []
    for code, failed in failed_by_code.items():
        if not failed:
            continue
        days = [row[0] for row in con.execute("""
            SELECT cal_date FROM canonical.trade_calendar
            WHERE cal_date BETWEEN ?::DATE AND ?::DATE AND is_open ORDER BY cal_date
        """, [min(failed), max(failed)]).fetchall()]
        calendar = [day.isoformat() for day in days]
        if any(day not in calendar for day in failed):
            raise RuntimeError(f"Failed Unit is not on an open trading day: {code}")
        index = 0
        while index < len(calendar):
            current = []
            while index < len(calendar) and calendar[index] in failed and len(current) < 10:
                current.append(calendar[index])
                index += 1
            if not current:
                index += 1
                continue
            unit_keys = [f"{code}:{day}" for day in current]
            segments.append({"ts_code": code, "start_date": current[0], "end_date": current[-1],
                             "unit_keys": unit_keys})
    return segments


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
    zero_streak = 0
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
                units = legacy_baseline(con)
                baseline = {"units": units, "segments": build_segments(con, units)}
            overnight.write_json(baseline_path, baseline)
        records = [json.loads(line) for line in (args.work_dir / "daily.jsonl").read_text().splitlines()
                   if line] if (args.work_dir / "daily.jsonl").exists() else []
        recorded = {record["segment_id"] for record in records}
        zero_streak = 0
        for record in records:
            zero_streak = zero_streak + 1 if record["published"] == 0 else 0
        print(json.dumps({"event": "BASELINE", "units": len(baseline["units"]),
                          "segments": len(baseline["segments"])}), flush=True)
        for segment in baseline["segments"]:
            start, end = segment["start_date"], segment["end_date"]
            segment_id = f"{segment['ts_code']}-{start}-{end}"
            if segment_id in recorded:
                continue
            day = start.replace("-", "")
            overnight.assert_no_lock(args.db)
            overnight.assert_resources(args)
            expected_units = set(segment["unit_keys"])
            with duckdb.connect(str(args.db), read_only=True) as con:
                current = con.execute("""
                    SELECT unit_key,status FROM meta.coverage
                    WHERE dataset='stock_1min' AND unit_key IN (SELECT unnest(?::VARCHAR[]))
                """, [sorted(expected_units)]).fetchall()
                if len(current) != len(expected_units) or any(status != "FAILED" for _, status in current):
                    raise RuntimeError(f"Target Coverage changed before {segment_id}")
            output, elapsed, max_rss, paths = repair.run_galaxy_day(
                day, [segment["ts_code"]], args, end_day=end.replace("-", ""))
            with duckdb.connect(str(args.db), read_only=True) as con:
                result = repair.inspect_galaxy_run(con, output, expected_units, allow_out_of_scope=True)
            result.update({"segment_id": segment_id, "date": start, "elapsed_seconds": round(elapsed, 2),
                           "max_rss_kib": max_rss})
            overnight.append_jsonl(args.work_dir / "daily.jsonl", [result])
            overnight.compress_stdout(paths)
            print(json.dumps(result, ensure_ascii=False), flush=True)
            if result["problems"]:
                raise RuntimeError("; ".join(result["problems"]))
            zero_streak = zero_streak + 1 if result["published"] == 0 else 0
            if zero_streak >= 2:
                raise RuntimeError("Two consecutive repair segments have zero PUBLISHED Units")
            recorded.add(segment_id)
        records = [json.loads(line) for line in (args.work_dir / "daily.jsonl").read_text().splitlines()
                   if line] if (args.work_dir / "daily.jsonl").exists() else []
        errors, warnings = Counter(), Counter()
        for record in records:
            errors.update(record.get("error_rules", {}))
            warnings.update(record.get("warning_rules", {}))
        summary = {
            "baseline_units": len(baseline["units"]), "segments": len(records),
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
