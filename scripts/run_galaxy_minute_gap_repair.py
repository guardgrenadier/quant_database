"""按当前分钟 Coverage 逐日补跑未发布 Unit，单日失败留证后继续。"""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
import fcntl
import json
from pathlib import Path
import subprocess
import sys

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from scripts import run_galaxy_minute_overnight as galaxy
from scripts import run_local_minute_overnight as overnight
from quant_data.sources.galaxy.worker import CIRCUIT_CODES


def coverage_totals(con, start, end):
    """按当前权威 Coverage 计数，旧失败不会重复累计。"""
    return con.execute("""
        SELECT left(right(unit_key,10),4), status, count(*)
        FROM meta.coverage WHERE dataset='stock_1min' AND right(unit_key,10) BETWEEN ? AND ?
        GROUP BY 1,2 ORDER BY 1,2
    """, [start, end]).fetchall()


def make_plan(args):
    with closing(duckdb.connect(str(args.db), read_only=True, config={"threads": 4})) as con:
        # Scope 的未登记缺口由运行前正式 Dataset 复核。本轮输入是当前未发布的股票日。
        rows = con.execute("""
            SELECT unit_key,status FROM meta.coverage
            WHERE dataset='stock_1min' AND status<>'PUBLISHED' AND right(unit_key,10) BETWEEN ? AND ?
            ORDER BY right(unit_key,10),unit_key
        """, [args.start, args.end]).fetchall()
        totals = coverage_totals(con, args.start, args.end)
    return {"started_at": galaxy.now(), "db": str(args.db), "start": args.start, "end": args.end,
            "parallel": args.parallel, "before": totals, "units": rows}


def check_pending_codes(args, day, codes):
    keys = [f"{code}:{date.fromisoformat(day).isoformat()}" for code in codes]
    with closing(duckdb.connect(str(args.db), read_only=True)) as con:
        # 发布成功的版本禁止再次请求。异常退出恢复时也保留已提交的单位。
        published = {key for key, in con.execute("""
            SELECT unit_key FROM meta.coverage WHERE dataset='stock_1min' AND status='PUBLISHED'
              AND unit_key IN (SELECT unnest(?::VARCHAR[]))
        """, [keys]).fetchall()}
    return [code for code, key in zip(codes, keys) if key not in published]


def run_days(args, plan):
    by_day = defaultdict(list)
    for unit, _ in plan["units"]:
        code, day = unit.split(":")
        by_day[day.replace("-", "")].append(code)
    ledger = args.work_dir / "daily.jsonl"
    records = [json.loads(line) for line in ledger.read_text().splitlines()] if ledger.exists() else []
    recorded = {r["date"] for r in records}
    circuit = next((r["circuit"] for r in records if r.get("circuit") is not None), None)
    print(json.dumps({"event": "PLAN", "days": len(by_day), "units": len(plan["units"])}), flush=True)
    for day, codes in by_day.items():
        if day in recorded:
            continue
        result = {"date": day, "target_count": len(codes), "submitted_count": 0}
        if circuit is not None:
            # 账户级熔断停止后续供应商调用，剩余日期仍逐日记账以区分未尝试与失败。
            result.update(status="SKIPPED_CIRCUIT", error=f"Galaxy circuit breaker: {circuit}")
        else:
            try:
                overnight.assert_no_lock(args.db)
                overnight.assert_resources(args)
                selected = check_pending_codes(args, day, codes)
                if selected or (args.work_dir / "logs" / f"{day}.stdout.json").exists():
                    result["submitted_count"] = len(selected)
                    result.update(galaxy.execute_day(args, day, selected))
                else:
                    result.update(status="ALREADY_PUBLISHED")
            except Exception as exc:
                # 超时、依赖、校验和环境异常留在当前日。正式 CLI 仍控制事务与发布。
                result.update(status="EXECUTION_ERROR", error=f"{type(exc).__name__}: {exc}",
                              stderr=str(args.work_dir / "logs" / f"{day}.stderr.log"))
            for error in result.get("request_errors", []):
                if error["provider_code"] in CIRCUIT_CODES:
                    circuit = result["circuit"] = error["provider_code"]
                    break
        result.setdefault("finished_at", galaxy.now())
        overnight.append_jsonl(ledger, [result])
        records.append(result)
        print(json.dumps({k: v for k, v in result.items() if k not in ("checks", "request_errors")},
                         ensure_ascii=False), flush=True)
    return records


def write_report(args, summary, gaps, records):
    before = {(year, status): count for year, status, count in summary["before"]}
    after = {(year, status): count for year, status, count in summary["after"]}
    gap_statuses = ("FAILED", "UNKNOWN", "PENDING")
    lines = [
        "# 股票分钟历史缺口银河回补结果", "",
        f"覆盖 {args.start} 至 {args.end}。结束时间 {summary['finished_at']}。", "",
        f"共登记 **{summary['target_days']:,} 个目标日、{summary['target_units']:,} 个 Unit**。",
        f"本轮发布 **{summary['new_publications']:,} 个 Unit、{summary['publication_rows']:,} 行**。",
        f"生产库剩余 **{len(gaps):,} 个缺口**。本轮未创建生产备份。", "",
        f"目标中有 **{summary['units_with_sdk_attempt']:,} 个 Unit** 至少有一条 SDK 调用审计。"
        "全日停牌可由正式输入生成网格，Scope 仍为 UNKNOWN 的 Unit 不发请求。"
        "熔断后的未调度标记及会话恢复用尽的合成记录不计作 SDK 调用。", "",
        "## 年度缺口", "",
        "| 年度 | 回补前缺口 | 回补后 FAILED | 回补后 UNKNOWN | 回补后 PENDING | 回补后缺口 | 当前 PUBLISHED |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for year in sorted({year for year, _ in before.keys() | after.keys()}):
        initial = sum(before.get((year, status), 0) for status in gap_statuses)
        failed, unknown, pending = (after.get((year, status), 0) for status in gap_statuses)
        published = after.get((year, "PUBLISHED"), 0)
        lines.append(f"| {year} | {initial:,} | {failed:,} | {unknown:,} | {pending:,} | {failed + unknown + pending:,} | {published:,} |")
    lines.extend(["", "## 本轮逐日结局", ""])
    for status, count in sorted(summary["day_status"].items()):
        lines.append(f"- `{status}` {count:,} 日。")
    issue_counts = Counter(r["error"] for r in records if r.get("error"))
    for error, count in issue_counts.most_common(12):
        lines.append(f"- {count:,} 日出现 `{error}`。")
    if summary["unexpected_run_units"]:
        lines.append(f"- 审计发现 {len(summary['unexpected_run_units']):,} 个计划外 Run Unit，详见汇总 JSON。")
    rules = Counter(rule for gap in gaps for rule in gap[-1])
    lines.extend(["", "## 当前缺口的最新 ERROR 规则", "",
                  "规则可能重叠，Coverage 与 Scope 原因可在逐 Unit 清单中查看。", ""])
    for rule, count in rules.most_common():
        lines.append(f"- `{rule}` {count:,} 个 Unit。")
    lines.extend(["", "## 本轮银河检查模式", "",
                  "| 等级 | 规则 | 检查条数 | 涉及日期 | 关联 Unit 次数 |", "|---|---|---:|---:|---:|"])
    for level, rule, count, days, units in summary["check_patterns"]:
        lines.append(f"| {level} | `{rule}` | {count:,} | {days:,} | {units:,} |")
    lines.extend(["", "## 本轮银河请求模式", "",
                  "每次主请求及补取分别计数。下表列出错误和负状态码，完整统计在汇总 JSON。", "",
                  "| 接口 | 银河状态码 | 返回模式 | 审计条数 | 涉及日期 |", "|---|---:|---|---:|---:|"])
    patterns = [(api, code, error, count, days)
                for api, code, error, count, days in summary["request_patterns"]
                if error or (code is not None and code < 0)]
    for api, code, error, count, days in patterns[:20]:
        pattern = (error or "明确空交付或历史快照不可得").replace("|", "&#124;").replace("\n", " ")
        lines.append(f"| `{api}` | {code if code is not None else '—'} | {pattern} | {count:,} | {days:,} |")
    rules_seen = {rule for _, rule, *_ in summary["check_patterns"]}
    explanations = {
        "source.request": "主请求及现有补取流程结束后仍缺合格交付。快照返回 `None` 或成员缺席会阻断对应 Unit。",
        "source.empty_ambiguous": "日线和分钟均无正成交证据，需历史非交易状态事实才能判定全天状态。",
        "source.daily_conflict": "分钟与固定日线的正成交事实冲突，发布被阻断。",
        "snapshot.history_unavailable": "历史快照明确不可得时记 WARNING，使用现有连续网格降级口径。",
        "auction.conservation": "竞价与 09:30 源量额守恒校验未通过。",
        "auction.remainder": "09:30 扣减后的量额组合无法形成合规分钟。",
        "source.volume_scale": "银河原始量额未满足现有量纲和字段验收。",
    }
    lines.append("")
    for rule, explanation in explanations.items():
        if rule in rules_seen:
            lines.append(f"- `{rule}`。{explanation}")
    lines.extend(["", "## 明细", "",
                  "- [最新缺口逐 Unit 清单](latest-gaps.json)",
                  "- [逐日执行台账](daily.jsonl)",
                  "- [回补发布清单](publications.json)",
                  "- [完整计数与请求模式](campaign-summary.json)"])
    if (args.work_dir / "scope-preflight.json").is_file():
        lines.append("- [正式 Scope 与 Coverage 缺口核对](scope-preflight.json)")
    lines.append("")
    path = args.work_dir / "report.md"
    temporary = path.with_suffix(".md.tmp")
    temporary.write_text("\n".join(lines), encoding="utf-8")
    temporary.replace(path)


def collect_results(args, plan, records):
    """以正式 Meta 核对本轮发布和现存缺口，包含单日没有正常 CLI 输出的 Run。"""
    # CLI 自动收尾上一日遗留 Run，这里也处理末日异常退出。
    with closing(duckdb.connect(str(args.db), read_only=True)) as con:
        interrupted = con.execute("SELECT EXISTS (SELECT 1 FROM meta.run WHERE status='RUNNING')").fetchone()[0]
    if interrupted:
        overnight.assert_no_lock(args.db)
        subprocess.run([*overnight.CLI_PREFIX, "meta", "reconcile", "--db", str(args.db)],
                       cwd=PROJECT_ROOT, check=True, timeout=120)
    with closing(duckdb.connect(str(args.db), read_only=True, config={"threads": 4})) as con:
        days = [r["date"] for r in records if r["submitted_count"] or r.get("run_id")]
        con.execute("CREATE TEMP TABLE campaign_days AS SELECT unnest(?::VARCHAR[]) AS day", [days])
        # 子进程独立写库。按本轮时间与单日子集参数恢复超时后已提交的结果。
        con.execute("""
            CREATE TEMP TABLE campaign_runs AS
            SELECT r.run_id, d.day FROM meta.run r JOIN campaign_days d
              ON replace(r.params->>'start_date','-','')=d.day
              AND replace(r.params->>'end_date','-','')=d.day
            WHERE r.dataset='stock_1min' AND r.started_at>=?::TIMESTAMPTZ
              AND (r.params->'ts_codes') IS NOT NULL
        """, [plan["started_at"]])
        publication_rows = con.execute("""
            SELECT p.unit_key,p.row_count,p.run_id FROM campaign_runs r JOIN meta.publication p USING(run_id)
        """).fetchall()
        # 只保留每个未发布 Unit 的最新决策和对应 ERROR 检查。
        gaps = con.execute("""
            WITH current_gaps AS (
                SELECT unit_key,status,note FROM meta.coverage WHERE dataset='stock_1min'
                  AND status<>'PUBLISHED' AND right(unit_key,10) BETWEEN ? AND ?
            ), latest AS (
                SELECT u.* FROM current_gaps g JOIN meta.run_unit u USING(unit_key)
                JOIN meta.run r USING(run_id)
                WHERE u.dataset='stock_1min' AND u.status<>'OUT_OF_SCOPE'
                QUALIFY row_number() OVER (PARTITION BY u.unit_key ORDER BY r.started_at DESC,r.run_id DESC)=1
            )
            SELECT g.unit_key,g.status,g.note,u.run_id,u.stage,u.reason,u.error,
                   u.delivery_state,u.request_ids,coalesce(list_sort(list_distinct(list(v.rule)
                     FILTER (WHERE v.rule IS NOT NULL))),[]) AS rules
            FROM current_gaps g LEFT JOIN latest u USING(unit_key)
            LEFT JOIN meta.validation_check v ON v.run_id=u.run_id AND v.level='ERROR'
              AND list_contains(u.check_ids::INTEGER[],v.check_id)
            GROUP BY ALL ORDER BY 1
        """, [args.start, args.end]).fetchall()
        gaps.sort(key=lambda row: (row[0][-10:], row[0]))
        check_patterns = con.execute("""
            SELECT v.level,v.rule,count(*),count(DISTINCT r.day),
                   sum(coalesce(json_array_length(v.units),0))::BIGINT
            FROM campaign_runs r JOIN meta.validation_check v USING(run_id)
            GROUP BY ALL ORDER BY 1,5 DESC,2
        """).fetchall()
        request_patterns = con.execute("""
            SELECT a.api_name,a.provider_code,a.error,count(*),count(DISTINCT r.day)
            FROM campaign_runs r JOIN meta.request_attempt a USING(run_id)
            GROUP BY ALL ORDER BY 4 DESC,1,2,3
        """).fetchall()
        run_units = con.execute("""
            SELECT u.run_id,u.unit_key,u.status,u.request_ids
            FROM campaign_runs r JOIN meta.run_unit u USING(run_id)
        """).fetchall()
        # 熔断和会话耗尽会写零耗时合成审计，不能用来宣称已实际发到 SDK。
        sdk_attempts = set(con.execute("""
            SELECT DISTINCT a.run_id,a.request_id
            FROM campaign_runs r JOIN meta.request_attempt a USING(run_id)
            WHERE a.error IS NULL OR (
              a.error NOT LIKE 'Not scheduled after Galaxy circuit breaker%'
              AND a.error NOT LIKE 'Galaxy worker did not complete after%'
            )
        """).fetchall())
        after = coverage_totals(con, args.start, args.end)
    target_keys = {unit for unit, _ in plan["units"]}
    unexpected = sorted({unit for _, unit, *_ in run_units} - target_keys)
    requested = {unit for _, unit, _, ids in run_units if json.loads(ids)}
    called = {unit for run_id, unit, _, ids in run_units
              if any((run_id, request_id) in sdk_attempts for request_id in json.loads(ids))}
    summary = {
        "started_at": plan["started_at"], "finished_at": galaxy.now(),
        "start": args.start, "end": args.end, "target_units": len(target_keys),
        "target_days": len(records), "day_status": dict(Counter(r["status"] for r in records)),
        "units_with_request_audit": len(requested), "units_with_sdk_attempt": len(called),
        "new_publications": len(publication_rows), "publication_rows": sum(r[1] for r in publication_rows),
        "before": plan["before"], "after": after, "latest_gap_units": len(gaps),
        "unexpected_run_units": unexpected,
        "check_patterns": check_patterns, "request_patterns": request_patterns,
    }
    overnight.write_json(args.work_dir / "latest-gaps.json", [
        dict(zip(("unit_key", "status", "coverage_note", "run_id", "stage", "scope_reason",
                  "error", "delivery_state", "request_ids", "error_rules"), row[:8] + (json.loads(row[8] or "[]"), row[9])))
        for row in gaps
    ])
    overnight.write_json(args.work_dir / "publications.json", publication_rows)
    overnight.write_json(args.work_dir / "campaign-summary.json", summary)
    write_report(args, summary, gaps, records)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, type=lambda value: date.fromisoformat(value).isoformat())
    parser.add_argument("--end", required=True, type=lambda value: date.fromisoformat(value).isoformat())
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--db", type=Path, default=PROJECT_ROOT / "data/warehouse.duckdb")
    parser.add_argument("--parallel", type=int, choices=(2, 4), default=4)
    parser.add_argument("--day-timeout-seconds", type=int, default=900)
    parser.add_argument("--finalize-only", action="store_true", help="从已完成的台账生成报告")
    args = parser.parse_args()
    if args.start > args.end or args.day_timeout_seconds <= 0:
        parser.error("Invalid historical date range or day timeout")
    args.db = args.db.resolve(strict=True)
    args.work_dir = args.work_dir.resolve()
    args.min_free_gib = 20
    (args.work_dir / "logs").mkdir(parents=True, exist_ok=True)
    with (args.work_dir / "runner.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan_path = args.work_dir / "plan.json"
        plan = overnight.load_json(plan_path, None)
        if plan is None:
            if args.finalize_only:
                parser.error("Finalization requires an existing campaign plan")
            # 整轮启动前消除现有外部锁，避免把所有日期误记成单日失败。
            overnight.assert_no_lock(args.db)
            overnight.assert_resources(args)
            plan = make_plan(args)
            overnight.write_json(plan_path, plan)
        elif (plan["db"], plan["start"], plan["end"], plan["parallel"]) != (str(args.db), args.start, args.end, args.parallel):
            parser.error("Existing plan differs from requested campaign")
        if args.finalize_only:
            records = [json.loads(line) for line in (args.work_dir / "daily.jsonl").read_text().splitlines()]
            planned_days = {unit.rsplit(":", 1)[1].replace("-", "") for unit, _ in plan["units"]}
            if planned_days != {r["date"] for r in records}:
                parser.error("The campaign ledger does not yet cover all planned dates")
        else:
            records = run_days(args, plan)
        summary = collect_results(args, plan, records)
        print(json.dumps({k: v for k, v in summary.items() if not k.endswith("_patterns")}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
