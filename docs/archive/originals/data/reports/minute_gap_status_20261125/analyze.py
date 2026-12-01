"""一次性只读分钟缺口分析；在仓库根目录运行 .venv/bin/python 本文件。"""
import csv
import gc
import json
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "src"))
import duckdb
from quant_data.core.deps import check
from quant_data.datasets.stock_1min import Stock1MinDataset

OUT = Path(__file__).resolve().parent
DB = ROOT / "data/warehouse.duckdb"
BEFORE = (DB.stat().st_size, DB.stat().st_mtime_ns)
c = duckdb.connect(str(DB), read_only=True, config={"threads": 4, "memory_limit": "3GB"})
c.execute("BEGIN TRANSACTION")

def rows(sql, args=None):
    result = c.execute(sql, args or [])
    return [dict(zip([d[0] for d in result.description], r)) for r in result.fetchall()]

def save(name, value):
    (OUT / (name + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n")
    if isinstance(value, list) and value:
        with (OUT / (name + ".csv")).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=value[0].keys())
            writer.writeheader()
            writer.writerows({k: json.dumps(v, ensure_ascii=False, default=str) if isinstance(v, (list, dict)) else v
                             for k, v in row.items()} for row in value)

summary = {"as_of": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(), "db": str(DB)}
summary["runs"] = rows("""SELECT status,count(*) AS runs,max(finished_at) AS last_finished_at
    FROM meta.run WHERE dataset='stock_1min' GROUP BY 1""")
summary["audit_states"] = rows("SELECT audit_state,count(*) AS runs FROM meta.run WHERE dataset='stock_1min' GROUP BY 1")
summary["years"] = rows("""SELECT left(right(unit_key,10),4) AS year,status,count(*) AS units
    FROM meta.coverage WHERE dataset='stock_1min' GROUP BY 1,2 ORDER BY 1,2""")
summary["publication_integrity"] = rows("""SELECT count(*) AS published_units,sum(p.row_count) AS rows,
    count(*) FILTER(WHERE p.publication_id IS NULL OR p.dataset<>c.dataset OR p.unit_key<>c.unit_key) AS broken_pointers,
    count(*) FILTER(WHERE json_array_length(p.dispositions)>0) AS disposition_units,
    sum(json_array_length(p.dispositions)) AS disposition_records
    FROM meta.coverage c LEFT JOIN meta.publication p USING(publication_id)
    WHERE c.dataset='stock_1min' AND c.status='PUBLISHED'""")
summary["physical_rows"] = c.execute("SELECT count(*) FROM canonical.stock_1min").fetchone()[0]

# 业务口径：Coverage 是当前权威；只关联每个未发布 Unit 的最后一次非 OUT_OF_SCOPE 尝试。
c.execute("CREATE TEMP TABLE gaps AS SELECT * FROM meta.coverage WHERE dataset='stock_1min' AND status<>'PUBLISHED'")
c.execute("""CREATE TEMP TABLE gap_history AS
    SELECT u.*,r.started_at,r.finished_at,r.params FROM gaps g JOIN meta.run_unit u USING(unit_key)
    JOIN meta.run r USING(run_id) WHERE u.dataset='stock_1min' AND u.status<>'OUT_OF_SCOPE'""")
c.execute("""CREATE TEMP TABLE latest AS SELECT * FROM gap_history
    QUALIFY row_number() OVER(PARTITION BY unit_key ORDER BY started_at DESC,run_id DESC)=1""")
c.execute("""CREATE TEMP TABLE latest_checks AS
    SELECT u.unit_key,v.* FROM latest u JOIN meta.validation_check v ON v.run_id=u.run_id
      AND list_contains(u.check_ids::INTEGER[],v.check_id)""")
c.execute("""CREATE TEMP TABLE historical_checks AS
    SELECT u.unit_key,u.started_at,v.* FROM gap_history u JOIN meta.validation_check v
      ON v.run_id=u.run_id AND list_contains(u.check_ids::INTEGER[],v.check_id)""")
c.execute("""CREATE TEMP TABLE latest_requests AS
    SELECT u.unit_key,a.* FROM latest u JOIN meta.request_attempt a ON a.run_id=u.run_id
      AND list_contains(u.request_ids::VARCHAR[],a.request_id)""")

gap_rows = rows("""SELECT g.unit_key,split_part(g.unit_key,':',1) AS ts_code,b.name,
    right(g.unit_key,10) AS trade_date,g.status,g.note,u.run_id,u.started_at,u.finished_at,
    u.scope_decision,u.reason,u.stage,u.delivery_state,u.error,u.request_ids,
    coalesce((SELECT list_sort(list_distinct(list(rule))) FROM latest_checks v
      WHERE v.unit_key=g.unit_key AND level='ERROR'),[]) AS latest_errors,
    coalesce((SELECT list_sort(list_distinct(list(rule))) FROM historical_checks v
      WHERE v.unit_key=g.unit_key AND level='ERROR'),[]) AS historical_errors,
    (SELECT count(*) FROM gap_history h WHERE h.unit_key=g.unit_key) AS attempts,
    coalesce((SELECT list_sort(list_distinct(list(coalesce(api_name,'')||' | code='||coalesce(provider_code::VARCHAR,'NULL')||' | '||coalesce(error,''))))
      FROM latest_requests a WHERE a.unit_key=g.unit_key),[]) AS latest_request_patterns
    FROM gaps g LEFT JOIN latest u USING(unit_key)
    LEFT JOIN canonical.stock_basic b ON b.ts_code=split_part(g.unit_key,':',1)
    ORDER BY g.unit_key""")

# 最新 ERROR 标签会重叠；以下优先级只为报告生成互斥分类，不改变业务状态或契约。
for g in gap_rows:
    errors = set(g["latest_errors"])
    if g["status"] == "UNKNOWN":
        category = "UNKNOWN 停牌与日线正成交冲突"
    elif "auction.conservation" in errors:
        category = "竞价守恒冲突"
    elif "suspend.timing_format" in errors or "suspend.timing_range" in errors:
        category = "停牌时段格式或区间错误"
    elif g["stage"] == "publish" and "NOT NULL constraint failed: stock_1min.amount" in (g["error"] or ""):
        category = "生产表 amount 非空约束阻断发布"
    elif "source.empty_ambiguous" in errors:
        category = "银河空交付且历史非交易状态不明"
    elif "source.daily_conflict" in errors:
        category = "银河交付与日线正成交冲突"
    elif "source.request" in errors:
        category = "其他银河请求交付失败"
    else:
        category = "其他：" + ",".join(sorted(errors))
    g["category"] = category
    g["latest_errors"] = sorted(errors)
    g["request_ids"] = json.loads(g["request_ids"] or "[]")
save("current_gaps", gap_rows)
with (OUT / "publish_schema_failures.csv").open("w", newline="") as f:
    fields = ["unit_key", "name", "status", "run_id", "stage", "error"]
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows({k: g[k] for k in fields} for g in gap_rows
                     if g["category"] == "生产表 amount 非空约束阻断发布")
summary["categories"] = dict(Counter(g["category"] for g in gap_rows))
summary["rule_units"] = rows("""SELECT level,rule,count(DISTINCT unit_key) AS units FROM latest_checks GROUP BY 1,2 ORDER BY 1,3 DESC""")
summary["request_patterns"] = rows("""SELECT api_name,provider_code,error,count(*) AS attempts,
    count(DISTINCT unit_key) AS units FROM latest_requests GROUP BY 1,2,3 ORDER BY 5 DESC""")
summary["history_patterns"] = rows("""SELECT rule,count(DISTINCT unit_key) AS units FROM historical_checks
    WHERE level='ERROR' GROUP BY 1 ORDER BY 2 DESC""")
save("error_details", rows("SELECT * FROM latest_checks WHERE level='ERROR' ORDER BY unit_key,check_id"))
save("gaps_by_security", rows("""SELECT split_part(g.unit_key,':',1) AS ts_code,b.name,
    count(*) AS gaps,min(right(g.unit_key,10)) AS first_day,max(right(g.unit_key,10)) AS last_day
    FROM gaps g LEFT JOIN canonical.stock_basic b ON b.ts_code=split_part(g.unit_key,':',1)
    GROUP BY 1,2 ORDER BY 3 DESC,1"""))
save("gaps_by_day", rows("""SELECT right(unit_key,10) AS trade_date,status,count(*) AS units
    FROM gaps GROUP BY 1,2 ORDER BY 1,2"""))

# 累计修复按股票日去重：曾经 FAILED/UNKNOWN/PENDING 且现在 PUBLISHED，不累加重复 Publication。
summary["repaired_ever"] = rows("""WITH history AS (
    SELECT u.unit_key,min(r.started_at) FILTER(WHERE u.status IN ('FAILED','UNKNOWN','PENDING')) AS first_bad,
      bool_or(u.status='FAILED') AS ever_failed,bool_or(u.status='UNKNOWN') AS ever_unknown
    FROM meta.run_unit u JOIN meta.run r USING(run_id) WHERE u.dataset='stock_1min'
    GROUP BY u.unit_key)
    SELECT left(right(c.unit_key,10),4) AS year,count(*) AS repaired_units,
      count(*) FILTER(WHERE ever_failed) AS ever_failed,
      count(*) FILTER(WHERE ever_unknown) AS ever_unknown,sum(p.row_count) AS current_rows
    FROM history h JOIN meta.coverage c ON c.dataset='stock_1min' AND c.unit_key=h.unit_key AND c.status='PUBLISHED'
    JOIN meta.publication p USING(publication_id) WHERE h.first_bad IS NOT NULL
      AND h.first_bad<p.published_at GROUP BY 1 ORDER BY 1""")
summary["repeated_publications"] = rows("""SELECT count(*) AS all_publications,count(DISTINCT unit_key) AS distinct_units,
    sum(row_count) AS publication_rows FROM meta.publication WHERE dataset='stock_1min'""")
save("current_dispositions", rows("""SELECT c.unit_key,p.publication_id,p.run_id,p.dispositions FROM meta.coverage c
    JOIN meta.publication p USING(publication_id) WHERE c.dataset='stock_1min' AND c.status='PUBLISHED'
    AND json_array_length(p.dispositions)>0 ORDER BY c.unit_key"""))
baseline = json.loads((ROOT / "docs/archive/originals/docs/operations/stock_1min_2025_failure_baseline.json").read_text())
summary["baseline_2025_structure"] = {k: type(v).__name__ for k, v in baseline.items()}
baseline_keys = {r["unit_key"] for r in baseline["failures"]}
current_2025_gaps = {g["unit_key"] for g in gap_rows if g["trade_date"].startswith("2025-")}
summary["baseline_2025_comparison"] = {"baseline_date": baseline["baseline_date"],
    "original_failed": len(baseline_keys), "repaired": len(baseline_keys - current_2025_gaps),
    "still_unpublished": len(baseline_keys & current_2025_gaps),
    "new_gaps_outside_baseline": len(current_2025_gaps - baseline_keys)}

# 复用正式依赖固定和 Scope 解析，逐年查未登记 Unit；不会由空 Coverage 推断应有股票日。
scope_results, unregistered = [], []
dataset = Stock1MinDataset()
for year in range(2013, 2027):
    end = date(year, 12, 31) if year < 2026 else date(2026, 11, 19)
    params = {"start_date": f"{year}0101", "end_date": end.strftime("%Y%m%d")}
    pins = check(c, dataset.dependencies(params, c))
    scope = dataset.resolve_scope(params, pins, c)
    current = dict(c.execute("""SELECT unit_key,status FROM meta.coverage WHERE dataset='stock_1min'
        AND right(unit_key,10) BETWEEN ? AND ?""", [f"{year}-01-01", end.isoformat()]).fetchall())
    expected = set(scope.units) | {r.unit_key for r in scope.unknown}
    absent = sorted(expected - current.keys())
    unregistered.extend({"unit_key": u, "status": "UNREGISTERED"} for u in absent)
    result = {"year": year, "in_scope": len(scope.units), "unknown": len(scope.unknown),
              "expected": len(expected), "coverage": len(current), "unregistered": len(absent),
              "coverage_outside_current_scope": len(current.keys() - expected),
              "unknown_scope_published": sum(current.get(r.unit_key) == "PUBLISHED" for r in scope.unknown)}
    scope_results.append(result)
    print("scope", result, flush=True)
    del scope, current, expected
    gc.collect()
summary["scope_verification"] = scope_results
save("unregistered_units", unregistered)

# 最新业务日之后是尚未运行的尾部，不与已有历史失败混算；今日可能尚未形成终态。
summary["unattempted_tail"] = rows("""SELECT cal.cal_date,count(b.ts_code) AS membership_units,
    (SELECT status FROM meta.coverage WHERE dataset='stock_daily' AND unit_key=cal.cal_date::VARCHAR) AS stock_daily_status,
    (SELECT status FROM meta.coverage WHERE dataset='suspend_daily' AND unit_key=cal.cal_date::VARCHAR) AS suspend_daily_status
    FROM canonical.trade_calendar cal JOIN canonical.stock_basic b
      ON b.exchange IN ('SSE','SZSE','BSE') AND b.list_date<=cal.cal_date
      AND (b.delist_date IS NULL OR b.delist_date>=cal.cal_date)
      AND (NOT ends_with(b.ts_code,'.BJ') OR cal.cal_date>=DATE '2021-11-15')
    WHERE cal.exchange='SSE' AND cal.is_open AND cal.cal_date BETWEEN DATE '2026-11-20' AND DATE '2026-11-25'
    GROUP BY 1 ORDER BY 1""")

# 行数对账检验实际事实与当前成功版本一致；不读取所有价格字段，不冒充逐 bar 质量重验。
summary["row_reconciliation"] = rows("""WITH expected AS (
    SELECT right(c.unit_key,10)::DATE AS trade_date,sum(p.row_count) AS expected_rows
    FROM meta.coverage c JOIN meta.publication p USING(publication_id)
    WHERE c.dataset='stock_1min' AND c.status='PUBLISHED' GROUP BY 1), actual AS (
    SELECT trade_date,count(*) AS actual_rows FROM canonical.stock_1min GROUP BY 1)
    SELECT coalesce(e.trade_date,a.trade_date) AS trade_date,e.expected_rows,a.actual_rows
    FROM expected e FULL JOIN actual a USING(trade_date) WHERE e.expected_rows IS DISTINCT FROM a.actual_rows ORDER BY 1""")
summary["pending_units"] = c.execute("SELECT count(*) FROM meta.run_unit WHERE dataset='stock_1min' AND status='PENDING'").fetchone()[0]
summary["amount_schema"] = c.execute("""SELECT is_nullable FROM information_schema.columns
    WHERE table_schema='canonical' AND table_name='stock_1min' AND column_name='amount'""").fetchone()[0]
summary["upstream_snapshots"] = c.execute("""SELECT c.dataset,c.unit_key,p.published_at,p.row_count
    FROM meta.coverage c JOIN meta.publication p USING(publication_id)
    WHERE c.dataset IN ('stock_basic','bse_mapping')""").fetchall()
summary["historical_rule_cohorts"] = rows("""WITH tagged AS (
    SELECT DISTINCT v.rule,j.value::VARCHAR::JSON->>'$' AS unit_key
    FROM meta.validation_check v JOIN meta.run r USING(run_id),json_each(v.units) j
    WHERE r.dataset='stock_1min' AND v.level='ERROR'
      AND v.rule IN ('stock_1min.status_values','local.volume','local.ohlc'))
    SELECT t.rule,c.status,count(*) AS units FROM tagged t JOIN meta.coverage c
      ON c.dataset='stock_1min' AND c.unit_key=t.unit_key GROUP BY 1,2 ORDER BY 1,2""")
c.execute("ROLLBACK")
c.close()
summary["db_file_unchanged"] = BEFORE == (DB.stat().st_size, DB.stat().st_mtime_ns)
summary["totals"] = {"expected_units": sum(r["expected"] for r in scope_results),
    "published_units": sum(r["units"] for r in summary["years"] if r["status"] == "PUBLISHED"),
    "gaps": len(gap_rows), "affected_securities": len({g["ts_code"] for g in gap_rows}),
    "affected_days": len({g["trade_date"] for g in gap_rows}),
    "repaired_ever": sum(r["repaired_units"] for r in summary["repaired_ever"]),
    "repaired_current_rows": sum(r["current_rows"] for r in summary["repaired_ever"])}
summary["remaining_historical_labels"] = dict(Counter(rule for g in gap_rows for rule in g["historical_errors"]))

# 分析自检：互斥分类、年度总量、Coverage 指针、物理行数与正式 Scope 相互对账。
assert sum(summary["categories"].values()) == len(gap_rows)
assert sum(r["units"] for r in summary["years"] if r["status"] != "PUBLISHED") == len(gap_rows)
assert summary["publication_integrity"][0]["broken_pointers"] == 0
assert summary["physical_rows"] == summary["publication_integrity"][0]["rows"]
assert summary["db_file_unchanged"]
save("summary", summary)
print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
