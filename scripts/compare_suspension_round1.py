"""可丢弃的日级停牌研究：只读生产库，原始请求与对照结果写入独立探针目录。

分阶段运行 prepare / tushare / galaxy / analyze；不发布事实，不修改生产规则。
"""

import argparse
from collections import Counter
import csv
from dataclasses import asdict
from datetime import date
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import time

import duckdb
from dotenv import dotenv_values

import probe_amazingdata as evidence
from quant_data.sources.galaxy.worker import PROXY_NAMES, _credentials, _load_sdk
from quant_data.sources.tushare.client import TushareClient

ROOT = Path(__file__).resolve().parents[1]
# 研究标签来自公告；恢复日为开市复牌，停牌区间右端不包含恢复日。
KNOWN = [
    {"code": "000002.SZ", "start": "2015-12-21", "resume": "2016-07-04",
     "middle": "2016-03-01", "sources": [
         "https://static.cninfo.com.cn/finalpage/2016-12-19/1202887776.PDF",
         "https://static.cninfo.com.cn/finalpage/2016-07-02/1202445846.PDF"]},
    {"code": "300104.SZ", "start": "2017-04-17", "resume": "2018-01-24",
     "middle": "2017-08-01", "sources": [
         "https://static.cninfo.com.cn/finalpage/2018-01-24/1204357880.PDF",
         "https://static.cninfo.com.cn/finalpage/2018-03-31/1204602950.PDF"]},
    {"code": "600150.SH", "start": "2017-09-27", "resume": "2018-03-21",
     "middle": "2017-12-29", "sources": [
         "https://www.sse.com.cn/disclosure/fund/announcement/c/2018-03-30/510310_2017_n.pdf"]},
]


def read(path):
    return json.loads(path.read_text())


def ts_client():
    values = dotenv_values(ROOT / ".env")
    token = os.environ.get("TUSHARE_TOKEN") or values.get("TUSHARE_TOKEN")
    if not token:
        raise RuntimeError("TUSHARE_TOKEN is required")
    evidence.SECRETS.add(token)
    return TushareClient(token, timeout=25, attempts=2)


def ts_query(client, out, name, api, params, fields):
    """复用正式协议校验和脱敏，但不创建正式 Run 或 Coverage。"""
    path = out / "tushare" / f"{name}.json"
    if path.exists():
        return read(path)
    attempts = []

    def record(attempt, payload):
        attempts.append({"attempt": asdict(attempt), "payload": payload})

    result = {"requested_at": evidence.timestamp(), "api": api, "params": params}
    try:
        body = client.query(api, params, fields, request_id=name, on_attempt=record)
        data = body["data"]
        # 外部交付边界：有返回不等于完整；研究同样不使用触顶或缺终止标记的数据。
        if data.get("has_more") is not False or len(data["items"]) >= 5000:
            raise ValueError("Response completeness not established")
        if not set(fields) <= set(data["fields"]):
            raise ValueError("Missing requested fields")
        result["records"] = [dict(zip(data["fields"], row)) for row in data["items"]]
        result["error"] = None
    except (RuntimeError, ValueError, OSError) as exc:
        result["error"] = evidence.redact(f"{type(exc).__name__}: {exc}")
    result["attempts"] = attempts
    evidence.write_json(path, result)
    time.sleep(0.14)
    return result


def prepare(out, db):
    out.mkdir(parents=True, exist_ok=False)
    (out / "tushare").mkdir()
    (out / "galaxy").mkdir()
    old = read(ROOT / "docs/archive/originals/docs/research/p1-listing-status-gap-summary-2026-11-04.json")
    # 生产连接在整个读取期间固定为只读事务；仅保存选中证券日及版本，不复制数据库。
    con = duckdb.connect(str(db), read_only=True)
    con.execute("BEGIN TRANSACTION")
    conflicts = con.execute("""
        SELECT s.ts_code, s.trade_date::VARCHAR, EXISTS (
            SELECT 1 FROM canonical.suspend_daily r WHERE r.ts_code=s.ts_code
              AND r.trade_date=s.trade_date AND r.suspend_type='R') AS has_r
        FROM canonical.suspend_daily s JOIN canonical.stock_daily d USING(ts_code,trade_date)
        WHERE s.suspend_type='S' AND s.suspend_timing IS NULL AND d.vol>0
          AND s.trade_date BETWEEN '2013-01-01' AND '2025-12-31'
        ORDER BY s.trade_date,s.ts_code
    """).fetchall()
    anchors = [{"code": c, "date": d, "group": "same_day_sr" if r else "positive_daily_conflict"}
               for c, d, r in conflicts]
    anchors += [{"code": "600568.SH", "date": "2015-11-23", "group": "positive_minute_conflict"}]
    anchors += [{"code": r["ts_code"], "date": "2013-01-04", "group": "historical_nontrading",
                 "source": r["primary_source"]} for r in old["codes"]]
    for item in KNOWN:
        anchors += [{"code": item["code"], "date": item[key], "group": "known_" + key}
                    for key in ("start", "middle", "resume")]
    anchors += [{"code": c, "date": d, "group": g} for c, d, g in [
        ("000001.SZ", "2013-01-04", "normal_control"),
        ("600519.SH", "2013-01-04", "normal_control"),
        ("300819.SZ", "2020-03-12", "intraday_control"),
        ("000002.SZ", "2015-12-18", "intraday_control"),
        ("000001.SZ", "2025-06-10", "normal_control"),
        ("688981.SH", "2025-06-10", "normal_control"),
    ]]
    calendar = [str(r[0]) for r in con.execute("""
        SELECT cal_date FROM canonical.trade_calendar
        WHERE exchange='SSE' AND is_open ORDER BY cal_date
    """).fetchall()]
    # 已有日历从 2013 开始；另取此前交易日用于五日前窗口，不推测节假日。
    response = ts_query(ts_client(), out, "calendar_201212", "trade_cal",
                        {"exchange": "SSE", "start_date": "20121201", "end_date": "20121231"},
                        ("exchange", "cal_date", "is_open"))
    if response.get("error"):
        raise RuntimeError(response["error"])
    calendar = sorted(set(calendar) | {
        date.fromisoformat(r["cal_date"]).isoformat() if "-" in r["cal_date"] else
        f'{r["cal_date"][:4]}-{r["cal_date"][4:6]}-{r["cal_date"][6:]}'
        for r in response["records"] if r["is_open"] == 1})
    windows = []
    keys = set()
    for anchor in anchors:
        i = calendar.index(anchor["date"])
        days = calendar[i - 5:i + 6]
        if len(days) != 11:
            raise ValueError("Five-day boundary window unavailable")
        window = {**anchor, "begin": days[0], "end": days[-1], "days": days}
        windows.append(window)
        keys.update((anchor["code"], day) for day in days)
    con.execute("CREATE TEMP TABLE selected(code VARCHAR, day DATE)")
    con.executemany("INSERT INTO selected VALUES (?,?)", sorted(keys))
    snapshot = {}
    for name, query in {
        "suspend": "SELECT s.* FROM canonical.suspend_daily s JOIN selected k ON s.ts_code=k.code AND s.trade_date=k.day ORDER BY ts_code,trade_date,suspend_type",
        "daily": "SELECT s.* FROM canonical.stock_daily s JOIN selected k ON s.ts_code=k.code AND s.trade_date=k.day ORDER BY ts_code,trade_date",
        "coverage": "SELECT c.* FROM meta.coverage c WHERE c.dataset IN ('suspend_daily','stock_daily','stock_1min') AND (c.unit_key IN (SELECT DISTINCT day::VARCHAR FROM selected) OR c.unit_key IN (SELECT code || ':' || day::VARCHAR FROM selected)) ORDER BY dataset,unit_key",
    }.items():
        cur = con.execute(query)
        snapshot[name] = [dict(zip([x[0] for x in cur.description], r)) for r in cur.fetchall()]
    cur = con.execute("""
        SELECT ts_code,list_date,delist_date FROM canonical.stock_basic
        WHERE ts_code IN (SELECT code FROM selected) ORDER BY ts_code
    """)
    membership = [dict(zip([x[0] for x in cur.description], r)) for r in cur.fetchall()]
    con.execute("COMMIT")
    con.close()
    evidence.write_json(out / "local_snapshot.json", snapshot)
    evidence.write_json(out / "local_membership.json", {"captured_at": evidence.timestamp(),
                        "database_read_only": True, "records": membership})
    evidence.write_json(out / "plan.json", {"prepared_at": evidence.timestamp(), "db": str(db),
        "database_read_only": True, "anchors": windows, "known_intervals": KNOWN,
        "historical_prior": "docs/archive/originals/docs/research/p1-listing-status-gap-summary-2026-11-04.json"})
    print("Prepared", len(windows), "anchors", len(keys), "unique security-days", flush=True)


def fetch_tushare(out):
    client = ts_client()
    plan = read(out / "plan.json")
    for i, w in enumerate(plan["anchors"]):
        params = {"ts_code": w["code"], "start_date": w["begin"].replace("-", ""),
                  "end_date": w["end"].replace("-", "")}
        for api, fields in [("suspend_d", ("ts_code", "trade_date", "suspend_type", "suspend_timing")),
                            ("daily", ("ts_code", "trade_date", "vol", "amount", "open", "high", "low", "close"))]:
            ts_query(client, out, f"{i:03}_{api}", api, params, fields)
        print("Tushare", i + 1, "/", len(plan["anchors"]), w["code"], w["date"], flush=True)


def raw_status(tgw, code, begin, end):
    task_id = tgw.GetTaskID()
    for name, value in (("function_id", "A010060005"), ("market_code", code),
                        ("start_date", begin.replace("-", "")), ("end_date", end.replace("-", ""))):
        if tgw.SetThirdInfoParam(task_id, name, value) != 0:
            raise RuntimeError(f"Rejected ThirdInfo parameter: {name}")
    return evidence.query_async_with_timeout(
        lambda callback: tgw.QueryThirdInfo(task_id, query_spi=callback, return_df_format=False),
        25, f"status {code} {begin} {end}")


def save_galaxy(path, request, fn):
    if path.exists():
        return read(path)
    value = {"requested_at": evidence.timestamp(), "request": request}
    try:
        value["response"] = fn()
        value["error"] = None
    except Exception as exc:
        value["error"] = evidence.redact(f"{type(exc).__name__}: {exc}")
    evidence.write_json(path, value)
    # 会话限额/流量/无权限或超时不继续请求，保留尚未查询样本为未知。
    code = value.get("response", {}).get("callback_status")
    if code in {-82, -78, -91} or value.get("error"):
        raise RuntimeError(f"Galaxy stopped: {code} {value.get('error')}")
    return value


def fetch_galaxy(out):
    plan = read(out / "plan.json")
    for name in PROXY_NAMES:
        os.environ.pop(name, None)
    username, password, host, port = _credentials()
    evidence.SECRETS.update((username, password))
    work = out / "sdk_work"
    work.mkdir(exist_ok=False)
    previous = Path.cwd()
    manifest = {"started_at": evidence.timestamp(), "force_logout": False, "status": "RUNNING"}
    tgw = None
    try:
        os.chdir(work)
        ad, tgw, set_cfg = _load_sdk()
        evidence.tgw = tgw
        cfg, mode, log_spi = set_cfg(username, password, host, port, force_logout=False)
        if not tgw.Login(cfg, mode):
            raise RuntimeError("Galaxy login failed")
        manifest["sdk"] = {"AmazingData": ad.__version__, "tgw": tgw.GetVersion()}
        calendar = ad.BaseData().get_calendar(data_type="str", market="SH", date=20251101)
        if not calendar:
            raise RuntimeError("Empty warmup calendar")
        ad.MarketData(calendar)
        info = ad.InfoData()
        for i, w in enumerate(plan["anchors"]):
            request = {"code": w["code"], "begin": w["begin"], "end": w["end"]}
            save_galaxy(out / "galaxy" / f"{i:03}_status.json", request,
                        lambda: raw_status(tgw, w["code"], w["begin"], w["end"]))
            # 当日行情提供独立于停牌字段的成交证据；不以无行情推断停牌。
            save_galaxy(out / "galaxy" / f"{i:03}_day.json", request,
                        lambda: evidence.query_raw_kline(w["code"], int(w["date"].replace("-", "")),
                            ad.constant.Period.day.value, auto_complete=0, timeout=25))
            if w["group"] in {"positive_daily_conflict", "positive_minute_conflict", "same_day_sr"}:
                save_galaxy(out / "galaxy" / f"{i:03}_minute.json", request,
                            lambda: evidence.query_raw_kline(w["code"], int(w["date"].replace("-", "")),
                                ad.constant.Period.min1.value, auto_complete=0, timeout=25))
            # 每类取代表样本核对用户所指的高层方法，原始功能号用于完整日级对照。
            if (w["group"] in {"known_start", "known_resume", "same_day_sr", "intraday_control"}
                    or w["group"] == "positive_daily_conflict" and w["date"] >= "2014-01-01"
                    or i in {0, 27, 43, 62}):
                save_galaxy(out / "galaxy" / f"{i:03}_high.json", request,
                    lambda: evidence.dict_frames_payload(info.get_history_stock_status(
                        [w["code"]], local_path=str(work / f"high_{i}") + "/", is_local=False,
                        begin_date=int(w["begin"].replace("-", "")),
                        end_date=int(w["end"].replace("-", "")))))
            print("Galaxy", i + 1, "/", len(plan["anchors"]), w["code"], w["date"], flush=True)
        manifest["status"] = "COMPLETED"
    except Exception as exc:
        manifest["status"] = "FAILED"
        manifest["error"] = evidence.redact(f"{type(exc).__name__}: {exc}")
        raise
    finally:
        if tgw is not None:
            tgw.Close()
        os.chdir(previous)
        # 缓存不是新供应商证据，保存完整 JSON 后只删除本轮创建的隔离缓存。
        shutil.rmtree(work)
        manifest["finished_at"] = evidence.timestamp()
        evidence.write_json(out / "galaxy_manifest.json", manifest)


def daily_ts_state(records):
    """只产生研究标签；S+R 保留歧义，空响应不冒充正常交易。"""
    kinds = {r["suspend_type"] for r in records}
    if kinds == {"S", "R"}:
        return "S_AND_R"
    if any(r["suspend_type"] == "S" and not (r.get("suspend_timing") or "").strip() for r in records):
        return "FULL_DAY_CANDIDATE"
    if "S" in kinds:
        return "INTRADAY_REPORTED"
    return "R_ONLY" if "R" in kinds else "NO_REPORT"


def galaxy_state(payload, code, day):
    """严格匹配代码日期；错误、重复、缺行、未知标志均不能转换为 0。"""
    if payload.get("error"):
        return "REQUEST_ERROR", []
    response = payload.get("response", {})
    if response.get("accepted") is not True or response.get("callback_status") not in (None, 0):
        return "EMPTY_RESPONSE" if response.get("callback_status") == -76 else "PROVIDER_ERROR", []
    rows = response.get("records") or []
    selected = [r for r in rows if str(r.get("TRD_DATE")) == day.replace("-", "")
                and f'{r.get("STK_CODE")}.{r.get("TRD_MKT_CODE")}' == code]
    if len(selected) != 1:
        return ("DUPLICATE" if selected else "MISSING_DAY"), selected
    flag = selected[0].get("IS_SUSP_SEC")
    return {"0": "NOT_SUSPENDED", "1": "SUSPENDED"}.get(flag, "UNKNOWN_FLAG"), selected


def bar_summary(payload, code, day, kind):
    """成交证据必须是成功响应且归属目标证券日；不把失败/错日/错股视为正成交。"""
    response = payload.get("response", {})
    rows = response.get("records") or []
    if (payload.get("error") or response.get("accepted") is not True
            or response.get("callback_status") not in (None, 0) or not rows):
        return {"rows": len(rows), "volume_shares": None, "amount_yuan": None,
                "status": response.get("callback_status"), "evidence_valid": False}
    market = {"SH": 101, "SZ": 102}[code.split(".")[1]]
    expected = day.replace("-", "")
    if any(r["security_code"] != code.split(".")[0] or r["market_type"] != market
           or str(r["kline_time"])[:8] != expected
           or r["volume_trade"] < 0 or r["value_trade"] < 0 for r in rows):
        raise ValueError(f"Invalid {kind} evidence for {code} {day}")
    if len({r["kline_time"] for r in rows}) != len(rows) or kind == "day" and len(rows) != 1:
        raise ValueError(f"Duplicate {kind} evidence for {code} {day}")
    # 底层成交量为百分之一股、金额为十万分之一元；不按高层逐根截断。
    return {"rows": len(rows), "volume_shares": sum(r["volume_trade"] for r in rows) / 100,
            "amount_yuan": sum(r["value_trade"] for r in rows) / 100000,
            "status": response.get("callback_status"), "evidence_valid": True}


def analyze(out):
    plan = read(out / "plan.json")
    snapshot = read(out / "local_snapshot.json")
    membership = {r["ts_code"]: r for r in read(out / "local_membership.json")["records"]}
    days, anchors, high_checks = {}, [], []
    for i, w in enumerate(plan["anchors"]):
        ts_s = read(out / "tushare" / f"{i:03}_suspend_d.json")
        ts_d = read(out / "tushare" / f"{i:03}_daily.json")
        gp = out / "galaxy" / f"{i:03}_status.json"
        galaxy = read(gp) if gp.exists() else {"error": "NOT_REQUESTED"}
        for day in w["days"]:
            s = [r for r in ts_s.get("records", []) if r["ts_code"] == w["code"] and r["trade_date"] == day.replace("-", "")]
            d = [r for r in ts_d.get("records", []) if r["ts_code"] == w["code"] and r["trade_date"] == day.replace("-", "")]
            gs, gr = galaxy_state(galaxy, w["code"], day)
            row = {"code": w["code"], "date": day, "ts_state": "REQUEST_ERROR" if ts_s.get("error") else daily_ts_state(s),
                   "galaxy_state": gs, "ts_daily_vol": d[0]["vol"] if len(d) == 1 else None,
                   "ts_daily_amount_thousand_yuan": d[0]["amount"] if len(d) == 1 else None,
                   "ts_daily_error": ts_d.get("error"), "ts_records": s, "galaxy_records": gr,
                   "evidence_prefix": f"{i:03}", "group": w["group"], "reference": "UNRESOLVED"}
            basic = membership.get(w["code"])
            # 请求窗口可能跨证券存续边界；上市前及退市生效日起的缺状态不计为供应商覆盖缺口。
            row["applicability"] = ("BEFORE_LISTING" if basic and basic["list_date"] and day < basic["list_date"]
                                    else "AFTER_DELISTING" if basic and basic["delist_date"] and day >= basic["delist_date"]
                                    else "IN_LIFETIME" if basic else "MEMBERSHIP_UNKNOWN")
            # 正成交是非全天停牌证据；无行不能反向证明停牌。
            if row["ts_daily_vol"] is not None and row["ts_daily_vol"] > 0:
                row["reference"] = "TRADED_TUSHARE_DAILY"
            for known in KNOWN:
                if known["code"] == w["code"] and known["start"] <= day < known["resume"]:
                    row["reference"] = "SUSPENDED_DISCLOSURE"
                    row["reference_sources"] = known["sources"]
            if w["group"] == "historical_nontrading" and day == w["date"]:
                row["reference"] = "HISTORICAL_NONTRADING_PRIOR_DISCLOSURE"
                row["reference_sources"] = [w["source"]]
            previous = days.get((w["code"], day))
            # 重叠窗口不能静默覆盖不同结果；重复查询只比较业务字段，保留首次证据指针。
            if previous and any(previous[k] != row[k] for k in ("ts_state", "galaxy_state", "ts_daily_vol")):
                raise ValueError(f"Overlapping requests disagree: {w['code']} {day}")
            days.setdefault((w["code"], day), row)
            if day == w["date"]:
                row = dict(row)
                for kind in ("day", "minute"):
                    p = out / "galaxy" / f"{i:03}_{kind}.json"
                    payload = read(p) if p.exists() else {}
                    row.update({f"galaxy_{kind}_{k}": v for k, v in bar_summary(payload, w["code"], day, kind).items()})
                # Tushare 日线单位为手/千元；金额有展示精度误差，成交量按股比较。
                row["ts_galaxy_day_volume_match"] = (
                    math.isclose(row["ts_daily_vol"] * 100, row["galaxy_day_volume_shares"], abs_tol=0.001)
                    if row["ts_daily_vol"] is not None and row["galaxy_day_volume_shares"] is not None else None)
                row["galaxy_day_minute_volume_match"] = (
                    math.isclose(row["galaxy_day_volume_shares"], row["galaxy_minute_volume_shares"], abs_tol=0.001)
                    if row["galaxy_day_volume_shares"] is not None and row["galaxy_minute_volume_shares"] is not None else None)
                local = [{k: r[k] for k in ("ts_code", "trade_date", "suspend_type", "suspend_timing")}
                         for r in snapshot["suspend"] if r["ts_code"] == w["code"] and r["trade_date"] == day]
                fresh = [{**r, "trade_date": day} for r in s]
                row["ts_suspend_matches_local"] = (sorted(local, key=str) == sorted(fresh, key=str)) if not ts_s.get("error") else None
                anchors.append(row)
        hp = out / "galaxy" / f"{i:03}_high.json"
        if hp.exists():
            high = read(hp)
            frame = high.get("response", {}).get("frames", {}).get(w["code"])
            raw_rows = galaxy.get("response", {}).get("records") or []
            raw_flags = sorted((str(r["TRD_DATE"]), r["IS_SUSP_SEC"]) for r in raw_rows)
            high_rows = frame.get("records", []) if frame else []
            high_flags = sorted((str(r["TRADE_DATE"]), r["IS_SUSP_SEC"]) for r in high_rows)
            high_checks.append({"prefix": f"{i:03}", "code": w["code"], "date": w["date"],
                                "error": high.get("error"), "raw_rows": len(raw_flags),
                                "high_rows": len(high_flags), "flags_equal": raw_flags == high_flags})
    evidence.write_json(out / "comparison_days.json", list(days.values()))
    evidence.write_json(out / "comparison_anchors.json", anchors)
    evidence.write_json(out / "high_level_checks.json", high_checks)
    for filename, rows in (("comparison_days.csv", list(days.values())), ("comparison_anchors.csv", anchors)):
        fields = list(dict.fromkeys(k for r in rows for k in r))
        with (out / filename).open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v
                             for k, v in r.items()} for r in rows)
    summary = {"analyzed_at": evidence.timestamp(), "anchors": len(anchors), "security_days": len(days),
               "groups": dict(Counter(r["group"] for r in anchors)),
               "anchor_states": {g: dict(Counter(r["galaxy_state"] for r in anchors if r["group"] == g))
                                 for g in sorted({r["group"] for r in anchors})},
               "tushare_errors": sum(bool(read(p).get("error")) for p in (out / "tushare").glob("*.json")),
               "high_level_checks": len(high_checks),
               "high_level_mismatches": sum(not r["flags_equal"] or bool(r["error"]) for r in high_checks),
               "anchor_tushare_revisions": sum(r["ts_suspend_matches_local"] is False for r in anchors),
               "conflict_positive_volume_confirmed": sum(
                   r["group"] == "positive_daily_conflict" and r["ts_galaxy_day_volume_match"] is True
                   and r["galaxy_day_minute_volume_match"] is True for r in anchors),
               "window_applicability": dict(Counter(r["applicability"] for r in days.values())),
               "in_lifetime_galaxy_states": dict(Counter(r["galaxy_state"] for r in days.values()
                                                          if r["applicability"] == "IN_LIFETIME")),
               "local_snapshot_rows": {k: len(v) for k, v in snapshot.items()}}
    # 定向样本只能报告命中数，不能把有覆盖子集的通过比例包装成总体准确率。
    known_days = [r for r in days.values() if r["reference"] == "SUSPENDED_DISCLOSURE"]
    summary["disclosure_confirmed_suspension_days"] = len(known_days)
    summary["disclosure_confirmed_suspension_day_states"] = dict(Counter(
        f'{r["ts_state"]}/{r["galaxy_state"]}' for r in known_days))
    evidence.write_json(out / "summary.json", summary)
    # 每个原始请求与本地快照都提供哈希，支持报告逐条追溯。
    hashes = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(out.rglob("*")) if p.is_file() and p.name != "hashes.json"}
    evidence.write_json(out / "hashes.json", hashes)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "tushare", "galaxy", "analyze"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--db", type=Path, default=ROOT / "data/warehouse.duckdb")
    args = parser.parse_args()
    out = args.output.resolve()
    if args.phase == "prepare":
        prepare(out, args.db.resolve())
    elif args.phase == "tushare":
        fetch_tushare(out)
    elif args.phase == "galaxy":
        fetch_galaxy(out)
    else:
        analyze(out)


if __name__ == "__main__":
    main()
