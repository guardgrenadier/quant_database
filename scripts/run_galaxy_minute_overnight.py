"""银河分钟逐日回填：记录单日失败后继续，不备份、不作额外数据对账。"""

import argparse
from collections import Counter
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from scripts import run_local_minute_overnight as overnight
from quant_data.sources.galaxy.worker import CIRCUIT_CODES


def now():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()


def execute_day(args, day, codes=()):
    """独立进程执行正式 CLI；超时先收尾整个进程组，再允许下一天。"""
    stdout_path = args.work_dir / "logs" / f"{day}.stdout.json"
    stderr_path = args.work_dir / "logs" / f"{day}.stderr.log"
    started = time.monotonic()
    # 中断恢复优先读取既有输出；不覆盖证据，也不重复已经提交的股票日。
    if not stdout_path.exists():
        command = [
            *overnight.CLI_PREFIX, *overnight.minute_write_command(args.db, day, day),
            "--start-date", day, "--end-date", day,
            "--parallel", str(args.parallel), "--db", str(args.db),
            "--landing-dir", str(PROJECT_ROOT / "data/landing"),
        ]
        # 缺口补跑通过正式代码子集入口，普通逐日回填仍使用完整 Scope。
        for code in codes:
            command.extend(("--ts-code", code))
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            process = subprocess.Popen(command, cwd=PROJECT_ROOT, stdin=subprocess.DEVNULL,
                                       stdout=stdout, stderr=stderr, start_new_session=True)
            try:
                returncode = process.wait(timeout=args.day_timeout_seconds)
            except BaseException:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=30)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()
                raise
    else:
        returncode = None
    output = json.loads(stdout_path.read_text(encoding="utf-8"))
    # 只读取本次 CLI 的控制输出和已有审计；不扫描或重新验收 Canonical。
    result = {
        "date": day, "status": output.get("status", "FAILED"),
        "run_id": output.get("run_id"), "error": output.get("error"),
        "returncode": returncode, "elapsed_seconds": round(time.monotonic() - started, 2),
        "finished_at": now(), "stdout": str(stdout_path), "stderr": str(stderr_path),
        "published": len(output.get("publications", [])),
        "publication_rows": sum(p["row_count"] for p in output.get("publications", [])),
        "unit_counts": dict(Counter(u["status"] for u in output.get("units", []))),
    }
    if result["run_id"]:
        with duckdb.connect(str(args.db), read_only=True) as con:
            result["checks"] = [
                {"level": level, "rule": rule, "units": json.loads(units) if units else None,
                 "detail": json.loads(detail)}
                for level, rule, units, detail in con.execute(
                    "SELECT level,rule,units,detail FROM meta.validation_check WHERE run_id=?",
                    [result["run_id"]]).fetchall()
            ]
            result["request_errors"] = [
                {"provider_code": code, "error": error, "count": count}
                for code, error, count in con.execute("""
                    SELECT provider_code,error,count(*) FROM meta.request_attempt
                    WHERE run_id=? AND error IS NOT NULL GROUP BY provider_code,error
                """, [result["run_id"]]).fetchall()
            ]
    return result


def stop_reason(result):
    """跨日期也不得用新 Run 绕过供应商熔断或已耗尽的会话恢复预算。"""
    for error in result.get("request_errors", []):
        if error["provider_code"] in CIRCUIT_CODES:
            return f"Galaxy circuit breaker: {error['provider_code']}"
        if "Galaxy worker did not complete after" in (error["error"] or ""):
            return "Galaxy session recovery exhausted"
    return None


def run_days(args, days):
    """台账中的每个日期只尝试一次；普通异常只影响当天，后续日期继续。"""
    ledger = args.work_dir / "daily.jsonl"
    records = [json.loads(line) for line in ledger.read_text().splitlines()] if ledger.exists() else []
    completed = {record["date"] for record in records}
    for day in days:
        if day in completed:
            continue
        # 串行和磁盘门槛属于运行保护；失败时不启动新的写库进程。
        overnight.assert_no_lock(args.db)
        overnight.assert_resources(args)
        overnight.write_json(args.work_dir / "state.json", {
            "status": "RUNNING", "date": day, "attempted_days": len(records), "updated_at": now(),
        })
        print(json.dumps({"event": "DAY_START", "date": day, "at": now()}), flush=True)
        try:
            result = execute_day(args, day)
        except Exception as exc:
            # 未知异常不改写业务数据或放松内置门禁；完整 stderr 单独留档。
            result = {"date": day, "status": "FAILED", "error": f"{type(exc).__name__}: {exc}",
                      "stderr": str(args.work_dir / "logs" / f"{day}.stderr.log"), "finished_at": now()}
        overnight.append_jsonl(ledger, [result])
        records.append(result)
        if result["status"] != "SUCCESS" or result.get("error"):
            overnight.append_jsonl(args.work_dir / "issues.jsonl", [result])
        print(json.dumps({k: v for k, v in result.items() if k not in ("checks", "request_errors")}), flush=True)
        reason = stop_reason(result)
        if reason:
            raise RuntimeError(reason)
        if args.pilot_only:
            break
    attempted = {record["date"] for record in records}
    state = {"status": "DONE" if set(days) <= attempted else "PILOT_DONE",
             "planned_days": len(days), "attempted_days": len(records),
             "day_status_counts": dict(Counter(record["status"] for record in records)),
             "published": sum(record.get("published", 0) for record in records),
             "publication_rows": sum(record.get("publication_rows", 0) for record in records),
             "updated_at": now()}
    overnight.write_json(args.work_dir / "state.json", state)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start-date", required=True)
    parser.add_argument("--end-date", required=True)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--db", type=Path, default=PROJECT_ROOT / "data/warehouse.duckdb")
    parser.add_argument("--parallel", type=int, choices=(2, 4), default=4)
    parser.add_argument("--day-timeout-seconds", type=int, default=3600)
    parser.add_argument("--pilot-only", action="store_true")
    args = parser.parse_args()
    start = datetime.strptime(args.start_date, "%Y%m%d").date()
    end = datetime.strptime(args.end_date, "%Y%m%d").date()
    # 只允许明确的历史闭区间，数据库路径笔误不能生成空库。
    if start > end or end > datetime.now(ZoneInfo("Asia/Shanghai")).date() or args.day_timeout_seconds <= 0:
        parser.error("Invalid historical date range or day timeout")
    args.db = args.db.resolve(strict=True)
    args.work_dir = args.work_dir.resolve()
    args.min_free_gib = 20
    (args.work_dir / "logs").mkdir(parents=True, exist_ok=True)
    with (args.work_dir / "runner.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # 持久化的停止原因必须先处理，避免重启整轮时绕过额度熔断。
        if (args.work_dir / "STOPPED.json").exists():
            raise RuntimeError("Review STOPPED.json before restarting")
        try:
            overnight.assert_no_lock(args.db)
            with duckdb.connect(str(args.db), read_only=True) as con:
                days = [row[0].strftime("%Y%m%d") for row in con.execute("""
                    SELECT cal_date FROM canonical.trade_calendar
                    WHERE exchange='SSE' AND is_open AND cal_date BETWEEN ? AND ? ORDER BY cal_date
                """, [start, end]).fetchall()]
            plan = {"db": str(args.db), "start_date": args.start_date, "end_date": args.end_date,
                    "parallel": args.parallel, "days": days, "backup": False, "extra_validation": False}
            # 同一台账仅对应一个固定范围，防止恢复时混用其他任务的结果。
            plan_path = args.work_dir / "plan.json"
            if plan_path.exists() and overnight.load_json(plan_path, None) != plan:
                raise ValueError("Existing plan differs from requested campaign")
            overnight.write_json(plan_path, plan)
            print(json.dumps(run_days(args, days)), flush=True)
        except Exception as exc:
            overnight.write_json(args.work_dir / "STOPPED.json", {
                "reason": f"{type(exc).__name__}: {exc}", "stopped_at": now(),
            })
            raise


if __name__ == "__main__":
    main()
