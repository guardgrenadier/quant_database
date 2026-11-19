"""可丢弃研究探针：四组历史代码的源覆盖核查，不映射或发布任何生产行情。"""

import argparse
from collections import Counter
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil

import duckdb

import probe_amazingdata as evidence
from compare_suspension_round1 import ts_client, ts_query
from quant_data.sources.galaxy.client import GalaxyRequest
from quant_data.sources.galaxy.worker import PROXY_NAMES, _credentials, _load_sdk, _query_snapshot
from quant_data.sources.galaxy.stock_1min import _raw_integer, PRICE_SCALE, VOLUME_SCALE, AMOUNT_SCALE

ROOT = Path(__file__).resolve().parents[1]
# 这里只描述有公告来源的研究样本，不是生产代码映射规则。
PAIRS = [
    {"current": "302132.SZ", "old": "300114.SZ", "effective": "2025-02-17",
     "last_local_failure": "2024-12-31", "last_old_trade": "2025-02-14",
     "source": "https://disc.static.szse.cn/disc/disk03/finalpage/2025-02-15/cedb693a-f5ee-4463-9682-ea33d406b569.PDF"},
    {"current": "001914.SZ", "old": "000043.SZ", "effective": "2019-12-16",
     "last_local_failure": "2019-12-13", "last_old_trade": "2019-12-13",
     "source": "https://static.cninfo.com.cn/finalpage/2019-12-16/1207164397.PDF"},
    {"current": "001872.SZ", "old": "000022.SZ", "effective": "2018-12-26",
     "last_local_failure": "2018-12-20", "last_old_trade": "2018-12-20",
     "source": "https://static.cninfo.com.cn/finalpage/2018-12-26/1205690369.PDF"},
    {"current": "601360.SH", "old": "601313.SH", "effective": "2018-02-28",
     "last_local_failure": "2018-02-14", "last_old_trade": "2018-02-14",
     "source": "https://static.cninfo.com.cn/finalpage/2018-04-27/1204804713.PDF"},
]
DAILY_FIELDS = ("ts_code", "trade_date", "open", "high", "low", "close", "pre_close", "vol", "amount")


def read(path):
    return json.loads(path.read_text())


def records(con, sql, params=()):
    cur = con.execute(sql, params)
    return [dict(zip([d[0] for d in cur.description], row)) for row in cur.fetchall()]


def prepare(out, db):
    out.mkdir(parents=True, exist_ok=False)
    for sub in ("local", "galaxy", "tushare", "sources"):
        (out / sub).mkdir()
    codes = [x[k] for x in PAIRS for k in ("current", "old")]
    con = duckdb.connect(str(db), read_only=True)
    con.execute("BEGIN TRANSACTION")
    # 固定只读快照：保留源代码日线，不跨代码合并，也不查询巨大的分钟正文表。
    snapshot = {
        "captured_at": evidence.timestamp(), "database_read_only": True,
        "basics": records(con, "SELECT * FROM canonical.stock_basic WHERE ts_code IN (SELECT UNNEST(?))", [codes]),
        "daily": records(con, "SELECT * FROM canonical.stock_daily WHERE ts_code IN (SELECT UNNEST(?)) ORDER BY ts_code,trade_date", [codes]),
        "suspend": records(con, "SELECT * FROM canonical.suspend_daily WHERE ts_code IN (SELECT UNNEST(?)) ORDER BY ts_code,trade_date", [codes]),
        "coverage": records(con, "SELECT * FROM meta.coverage WHERE dataset='stock_1min' AND split_part(unit_key,':',1) IN (SELECT UNNEST(?)) ORDER BY unit_key", [codes]),
        "prior_retry_requests": records(con, "SELECT * FROM meta.request_attempt WHERE run_id='fb02fccb-a748-4e55-a4b5-5196f0d4b003' ORDER BY request_id,attempt"),
    }
    # 按当前仍失败的 Unit 关联最新 Run 的真实 Check，避免混入已修复的旧错误。
    snapshot["latest_failure_checks"] = records(con, """
        WITH latest AS (
            SELECT u.*,row_number() OVER (PARTITION BY u.unit_key ORDER BY r.started_at DESC) AS rn
            FROM meta.run_unit u JOIN meta.run r USING(run_id)
            JOIN meta.coverage c ON c.dataset=u.dataset AND c.unit_key=u.unit_key
            WHERE u.dataset='stock_1min' AND c.status='FAILED'
              AND split_part(u.unit_key,':',1) IN (SELECT UNNEST(?))
        )
        SELECT u.unit_key,u.run_id,u.status,u.reason,v.level,v.rule,v.detail
        FROM latest u JOIN meta.validation_check v ON u.run_id=v.run_id
        WHERE u.rn=1 AND list_contains(u.check_ids::INTEGER[],v.check_id)
        ORDER BY u.unit_key,v.check_id
    """, [codes])
    calendar = [str(r[0]) for r in con.execute("SELECT cal_date FROM canonical.trade_calendar WHERE exchange='SSE' AND is_open ORDER BY cal_date").fetchall()]
    samples = []
    for pair in PAIRS:
        # 首日、首失败日、区间中部、末失败日、改码前末成交日及改码后的相邻交易日。
        dates = {"2013-01-04", "2013-01-07", "2016-06-15", pair["last_local_failure"], pair["last_old_trade"]}
        i = calendar.index(pair["effective"])
        dates.update(calendar[i - 1:i + 3])
        if pair["current"] == "302132.SZ":
            dates.add("2025-01-02")
            # 补查此前正式修复失败的全部 26 日，不只依赖两个端点。
            for request in snapshot["prior_retry_requests"]:
                if request["api_name"] == "AmazingData.MarketData.query_snapshot":
                    params = json.loads(request["params"])
                    number = str(params["start_date"])
                    dates.add(f"{number[:4]}-{number[4:6]}-{number[6:]}")
        samples.extend({"current": pair["current"], "old": pair["old"], "date": day,
                        "effective": pair["effective"]} for day in sorted(dates))
    selected_dates = sorted({r["date"] for r in samples})
    snapshot["daily_coverage"] = records(con, "SELECT * FROM meta.coverage WHERE dataset IN ('stock_daily','suspend_daily','trade_calendar') AND (unit_key IN (SELECT UNNEST(?)) OR unit_key IN (SELECT 'SSE:' || UNNEST(?))) ORDER BY dataset,unit_key", [selected_dates,selected_dates])
    con.execute("COMMIT")
    con.close()
    evidence.write_json(out / "snapshot.json", snapshot)
    evidence.write_json(out / "plan.json", {"prepared_at": evidence.timestamp(), "db": str(db),
        "pairs": PAIRS, "samples": samples, "source_directory": "/mnt/d/BaiduNetdiskDownload/stock_1min",
        "research_only": True, "production_mapping_added": False})
    print("Prepared", len(samples), "pair-days", len(selected_dates), "local dates", flush=True)


def local(out):
    plan = read(out / "plan.json")
    wanted = {x[k][:6] for x in PAIRS for k in ("current", "old")} | {"000001", "600519"}
    con = duckdb.connect()
    summaries = []
    for day in sorted({s["date"] for s in plan["samples"]}):
        path = Path(plan["source_directory"]) / f"{day.replace('-', '')}.parquet"
        result = {"date": day, "source": str(path), "requested_at": evidence.timestamp()}
        if not path.exists():
            result.update(error="SOURCE_FILE_MISSING", records=[])
        else:
            result["bytes"] = path.stat().st_size
            # 同时查裸代码数字，排除后缀/前缀格式导致精确字符串匹配漏检；原值原样留证。
            result["records"] = records(con, "SELECT * FROM read_parquet(?) WHERE regexp_replace(code,'[^0-9]','','g') IN (SELECT UNNEST(?)) ORDER BY code,trade_time", [str(path),sorted(wanted)])
            result["error"] = None
        evidence.write_json(out / "local" / f"{day}.json", result)
        counts = Counter(r["code"] for r in result["records"])
        summaries.append({"date": day, "error": result["error"], "counts": dict(counts)})
        print("Local", day, dict(counts), flush=True)
    con.close()
    evidence.write_json(out / "local_summary.json", summaries)


def tushare(out):
    client = ts_client()
    # 每个代码直接读取所需历史区间，单次不足 5,000 行才接受；不在当前名单筛旧代码。
    for pair in PAIRS:
        for code in (pair["current"], pair["old"]):
            result = ts_query(client, out, code, "daily", {"ts_code": code,
                "start_date": "20130101", "end_date": "20250301"}, DAILY_FIELDS)
            print("Tushare", code, len(result.get("records", [])), result.get("error"), flush=True)


def raw_snapshot(tgw, code, day):
    req = tgw.ReqDefault()
    req.security_code = code[:6]
    req.market_type = getattr(tgw.MarketType, "kSSE" if code.endswith(".SH") else "kSZSE")
    req.date = int(day.replace("-", ""))
    req.begin_time, req.end_time = 92457000, 92530000
    req.data_type, req.level_type = 0, 0
    return evidence.query_async_with_timeout(
        lambda cb: tgw.QuerySnapshot(req, cb, return_df_format=False), 25, f"snapshot {code} {day}")


def galaxy(out):
    plan = read(out / "plan.json")
    for name in PROXY_NAMES:
        os.environ.pop(name, None)
    username, password, host, port = _credentials()
    evidence.SECRETS.update((username, password))
    manifest = {"started_at": evidence.timestamp(), "force_logout": False, "status": "RUNNING"}
    work = out / "sdk_work"
    work.mkdir(exist_ok=False)
    previous, tgw = Path.cwd(), None
    try:
        os.chdir(work)
        ad, tgw, set_cfg = _load_sdk()
        evidence.tgw = tgw
        cfg, mode, spi = set_cfg(username, password, host, port, force_logout=False)
        if not tgw.Login(cfg, mode):
            raise RuntimeError("Galaxy login failed")
        manifest["sdk"] = {"AmazingData": ad.__version__, "tgw": tgw.GetVersion()}
        calendar = ad.BaseData().get_calendar(data_type="str", market="SH", date=20250301)
        if not calendar:
            raise RuntimeError("Empty warmup calendar")
        market_data = ad.MarketData(calendar)
        requests = {(code, s["date"]) for s in plan["samples"] for code in (s["current"], s["old"])}
        # 正常证券同日对照区分全局历史不可得与特定代码不可得，不作为目标证券替代数据。
        requests.update(("000001.SZ", day) for day in {s["date"] for s in plan["samples"]})
        for code, day in sorted(requests, key=lambda r: (r[1], r[0])):
            number = int(day.replace("-", ""))
            kinds = ["day", "minute", "snapshot"]
            pair = next((p for p in PAIRS if code in (p["current"],p["old"])),None)
            if pair:
                # 仅对拟作为替代输入的实际时代代码核验现有正式快照方法，不转换证券标识。
                preferred = pair["old"] if day < pair["effective"] and pair["current"] != "601360.SH" else pair["current"]
                if code == preferred:
                    kinds.append("high_snapshot")
            for kind in kinds:
                path = out / "galaxy" / f"{code}_{day}_{kind}.json"
                if path.exists():
                    continue
                result = {"requested_at": evidence.timestamp(), "request": {"code": code, "date": day,
                          "kind": kind, "auto_complete": 0, "cq_flag": 0}}
                try:
                    if kind == "high_snapshot":
                        request = GalaxyRequest("identity-research", "snapshot", (code,), number, number,
                                                92457000, 92530000)
                        rows, status = _query_snapshot(market_data,request,25)
                        result["response"] = {"accepted":True,"callback_status":status,
                                              "rows":len(rows),"records":rows}
                    elif kind == "snapshot":
                        result["request"].update(begin_time=92457000,end_time=92530000)
                        result["response"] = raw_snapshot(tgw, code, day)
                    else:
                        result["response"] = evidence.query_raw_kline(code, number,
                            ad.constant.Period.day.value if kind == "day" else ad.constant.Period.min1.value,
                            auto_complete=0, timeout=25)
                    result["error"] = None
                except Exception as exc:
                    result["error"] = evidence.redact(f"{type(exc).__name__}: {exc}")
                evidence.write_json(path, result)
                status = result.get("response", {}).get("callback_status")
                # 无数据本身是研究结果；会话/流量熔断或超时则停止，不继续复用失效会话。
                fatal = result.get("error") and (kind != "high_snapshot"
                        or result["error"].startswith(("TimeoutError", "_SessionFailure")))
                if status in {-82, -78, -91} or fatal:
                    raise RuntimeError(f"Galaxy stopped: {status} {result.get('error')}")
            print("Galaxy", code, day, flush=True)
        manifest["status"] = "COMPLETED"
    except Exception as exc:
        manifest.update(status="FAILED",error=evidence.redact(str(exc)))
        raise
    finally:
        if tgw is not None:
            tgw.Close()
        os.chdir(previous)
        shutil.rmtree(work)
        manifest["finished_at"] = evidence.timestamp()
        evidence.write_json(out / "galaxy_manifest.json", manifest)


def bar_stats(payload, code, day, kind):
    """只有成功且身份正确的行情能参与量价对照；空响应不转成零成交。"""
    response = payload.get("response", {})
    result = {"status": response.get("callback_status"), "error": payload.get("error"),
              "rows": len(response.get("records") or [])}
    if (result["error"] or response.get("accepted") is not True
            or result["status"] not in (None, 0) or not result["rows"]):
        return result
    rows = response["records"]
    market = 101 if code.endswith(".SH") else 102
    if any(r["security_code"] != code[:6] or r["market_type"] != market
           or str(r["kline_time"])[:8] != day.replace("-", "") for r in rows):
        raise ValueError("Wrong security/date in raw bars")
    if len({r["kline_time"] for r in rows}) != len(rows) or kind == "day" and len(rows) != 1:
        raise ValueError("Duplicate raw bars")
    rows = sorted(rows,key=lambda r:r["kline_time"])
    # 单位取自既有银河适配契约；研究只聚合原值，不调整价格或重新标识证券。
    result.update(volume_shares=sum(r["volume_trade"] for r in rows)/100,
                  amount_yuan=sum(r["value_trade"] for r in rows)/100000,
                  open=rows[0]["open_price"]/1000000, close=rows[-1]["close_price"]/1000000,
                  high=max(r["high_price"] for r in rows)/1000000,
                  low=min(r["low_price"] for r in rows)/1000000,
                  first=str(rows[0]["kline_time"]),last=str(rows[-1]["kline_time"]))
    return result


def matches_daily(stats, daily):
    # 仅研究量价相符：股数容差 1e-3、金额 2 元、价格 1e-6，不构成新生产容差。
    if "volume_shares" not in stats or daily is None:
        return None
    pairs = [(stats["volume_shares"],daily["vol"]*100,0.001),
             (stats["amount_yuan"],daily["amount"]*1000,2)]
    pairs += [(stats[k],daily[k],0.000001) for k in ("open","high","low","close")]
    return all(math.isclose(a,b,rel_tol=0,abs_tol=tolerance) for a,b,tolerance in pairs)


def auction_check(minute, snapshot):
    """沿用正式适配器单位核对 925/930 守恒；仅证据检查，不构造或发布分钟网格。"""
    response = snapshot.get("response",{})
    if snapshot.get("error") or response.get("callback_status") not in (None,0):
        return "SNAPSHOT_UNAVAILABLE"
    rows = response.get("records") or []
    positive = next((r for r in sorted(rows,key=lambda r:r["trade_time"]) if r["volume"]>0),None)
    if positive is None:
        return "NO_POSITIVE_AUCTION"
    bars = (minute.get("response") or {}).get("records") or []
    first = next((r for r in bars if r["kline_time"]%10000==930),None)
    if first is None:
        return "NO_930"
    # 高层单位回到原始整数后比较，避免浮点取整或跨来源补值影响判断。
    volume = _raw_integer(positive["volume"],VOLUME_SCALE,"volume")
    amount = _raw_integer(positive["amount"],AMOUNT_SCALE,"amount")
    price = _raw_integer(positive["last"],PRICE_SCALE,"last")
    if (volume>first["volume_trade"] or amount>first["value_trade"]
            or not first["low_price"]<=price<=first["high_price"]
            or ((first["volume_trade"]==volume)!=(first["value_trade"]==amount))):
        return "CONFLICT"
    return "PASS"


def analyze(out):
    plan, snapshot = read(out / "plan.json"), read(out / "snapshot.json")
    daily = {(r["ts_code"],r["trade_date"]):r for r in snapshot["daily"]}
    results = []
    for sample in plan["samples"]:
        day = sample["date"]
        for code in (sample["current"],sample["old"]):
            row = {**sample,"request_code":code}
            local_rows = [r for r in read(out / "local" / f"{day}.json")["records"]
                          if ''.join(c for c in r["code"] if c.isdigit()) == code[:6]]
            row.update(local_rows=len(local_rows),local_positive_rows=sum(r["vol"]>0 for r in local_rows))
            target = daily.get((sample["current"],day))
            row["canonical_current_daily"] = target
            row["canonical_old_daily"] = daily.get((sample["old"],day))
            fresh = read(out / "tushare" / f"{code}.json")
            selected = [r for r in fresh.get("records",[]) if r["ts_code"]==code and r["trade_date"]==day.replace('-','')]
            if len(selected)>1:
                raise ValueError("Duplicate Tushare daily key")
            row["fresh_tushare_daily"] = selected[0] if selected else None
            row["fresh_tushare_error"] = fresh.get("error")
            for kind in ("day","minute","snapshot","high_snapshot"):
                p = out / "galaxy" / f"{code}_{day}_{kind}.json"
                payload = read(p) if p.exists() else {"error":"NOT_REQUESTED"}
                if kind in {"snapshot","high_snapshot"}:
                    response = payload.get("response",{})
                    row[kind] = {"status":response.get("callback_status"),"error":payload.get("error"),
                                 "rows":len(response.get("records") or [])}
                else:
                    row[kind] = bar_stats(payload,code,day,kind)
                    row[kind]["matches_canonical_current"] = matches_daily(row[kind],target)
                    # 量额一致与收盘价口径差异分开表达，不将单一 close 差异误判为身份错误。
                    stats = row[kind]
                    if "volume_shares" in stats and target:
                        stats["volume_matches"] = math.isclose(stats["volume_shares"],target["vol"]*100,rel_tol=0,abs_tol=0.001)
                        stats["amount_matches"] = math.isclose(stats["amount_yuan"],target["amount"]*1000,rel_tol=0,abs_tol=2)
                        stats["price_differences"] = {k:{"galaxy":stats[k],"canonical":target[k]}
                            for k in ("open","high","low","close") if not math.isclose(stats[k],target[k],rel_tol=0,abs_tol=0.000001)}
            hp = out / "galaxy" / f"{code}_{day}_high_snapshot.json"
            row["auction_conservation"] = auction_check(
                read(out / "galaxy" / f"{code}_{day}_minute.json"),read(hp)) if hp.exists() else "NOT_CHECKED"
            results.append(row)
    evidence.write_json(out / "comparison.json",results)
    flat = []
    for r in results:
        row = {k:r[k] for k in ("current","old","date","effective","request_code","local_rows","local_positive_rows","auction_conservation")}
        for kind in ("day","minute","snapshot","high_snapshot"):
            row.update({f"{kind}_{k}":v for k,v in r[kind].items()})
        row["canonical_current_vol"] = (r["canonical_current_daily"] or {}).get("vol")
        row["canonical_old_vol"] = (r["canonical_old_daily"] or {}).get("vol")
        row["fresh_tushare_vol"] = (r["fresh_tushare_daily"] or {}).get("vol")
        flat.append(row)
    with (out / "comparison.csv").open("w",newline="",encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in flat for k in r)))
        writer.writeheader(); writer.writerows(flat)
    counts = {}
    for pair in PAIRS:
        checks = [r for r in snapshot["latest_failure_checks"] if r["unit_key"].startswith(pair["current"]+':')]
        rules = {rule:len({r["unit_key"] for r in checks if r["rule"]==rule}) for rule in sorted({r["rule"] for r in checks})}
        counts[pair["current"]] = rules
    summary = {"analyzed_at":evidence.timestamp(),"samples":len(plan["samples"]),
               "request_code_days":len(results),"current_failed_checks":counts}
    retry = [r for r in results if r["current"]=="302132.SZ" and r["request_code"]=="300114.SZ"
             and "2025-01-02"<=r["date"]<="2025-02-14"]
    summary["prior_26_retry_old_code_results"] = {
        "dates":len(retry), "positive_minutes":sum(r["minute"]["rows"]>0 for r in retry),
        "volume_and_amount_match":sum(r["minute"].get("volume_matches") is True
            and r["minute"].get("amount_matches") is True for r in retry),
        "high_snapshot_success":sum(not r["high_snapshot"]["error"] and r["high_snapshot"]["rows"]>0 for r in retry),
        "auction_conservation":dict(Counter(r["auction_conservation"] for r in retry))}
    summary["canonical_old_current_overlap"] = {}
    for pair in PAIRS:
        overlapping = [r for r in snapshot["daily"] if r["ts_code"]==pair["old"]
                       and (pair["current"],r["trade_date"]) in daily]
        fields = ("open","high","low","close","pre_close","change","pct_chg","vol","amount")
        mismatches = sum(any(r[k]!=daily[(pair["current"],r["trade_date"])][k] for k in fields) for r in overlapping)
        summary["canonical_old_current_overlap"][pair["current"]] = {"overlap_days":len(overlapping),"mismatches":mismatches}
    evidence.write_json(out / "summary.json",summary)
    hashes = {str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(out.rglob('*')) if p.is_file() and p.name!='hashes.json'}
    evidence.write_json(out / "hashes.json",hashes)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("prepare","local","tushare","galaxy","analyze"))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--db",type=Path,default=ROOT / "data/warehouse.duckdb")
    args=parser.parse_args()
    out=args.output.resolve()
    if args.phase=='prepare':
        prepare(out,args.db.resolve())
    else:
        {"local":local,"tushare":tushare,"galaxy":galaxy,"analyze":analyze}[args.phase](out)


if __name__=='__main__':
    main()
