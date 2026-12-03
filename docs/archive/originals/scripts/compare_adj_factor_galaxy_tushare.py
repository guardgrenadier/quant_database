"""可丢弃的只读质量探查；真实响应落 probes，统计附件落 reports，不发布数据。

已归档为 2026-12-03 研究工具；复算输出到 data/reports 原工作目录，不覆盖归档快照。
用法：python docs/archive/originals/scripts/compare_adj_factor_galaxy_tushare.py {collect-tushare,collect-galaxy,analyze}
银河取底层事件表以保留空响应和错误码，避免高层 SDK 的填 1、前填和 HDF5 缓存。
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
import hashlib
import json
import math
import os
from pathlib import Path
import threading
import time
from zoneinfo import ZoneInfo

import duckdb
from dotenv import dotenv_values

from quant_data.sources.tushare.client import TushareClient

ROOT = Path(__file__).resolve().parents[4]
RAW = ROOT / 'data/probes/adj_factor_comparison_20261203'
OUT = ROOT / 'data/reports/adj_factor_comparison_20261203'
END = '2026-12-02'


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str, allow_nan=False) + '\n')


def connection():
    # 生产边界：只读连接，无全文件复制、写回或 Canonical 补值。
    con = duckdb.connect(str(ROOT / 'data/warehouse.duckdb'), read_only=True)
    con.execute('SET threads=4')
    con.execute("SET memory_limit='3GB'")
    con.execute("SET temp_directory='" + str(RAW / 'query_spill') + "'")
    return con


def samples(con):
    """固定代表样本 + 分市场/上市状态的确定性抽样 + 库内严重异常股。"""
    selected = {'000001.SZ', '600519.SH', '000596.SZ', '688256.SH', '001298.SZ',
                '920037.BJ', '920662.BJ', '920021.BJ', '300104.SZ', '600401.SH',
                '002168.SZ', '300819.SZ', '688981.SH', '920000.BJ',
                '000022.SZ', '001872.SZ', '000043.SZ', '001914.SZ', '300114.SZ', '302132.SZ',
                '000010.SZ', '000509.SZ', '000670.SZ', '600688.SH', '600871.SH', '600610.SH', '600733.SH'}
    rows = con.execute('''select ts_code from (
        select ts_code,row_number() over(partition by right(ts_code,2),list_status order by md5(ts_code)) n
        from canonical.stock_basic) where n<=8''').fetchall()
    selected.update(r[0] for r in rows)
    rows = con.execute('''with x as(
        select d.ts_code,d.pre_close,a.adj_factor,lag(d.close) over w pc,lag(a.adj_factor) over w pa
        from canonical.stock_daily d left join canonical.adj_factor a using(ts_code,trade_date)
        window w as(partition by ts_code order by trade_date))
        select ts_code from x where pre_close>0 and pa>0 and adj_factor>0
        group by ts_code order by max(abs(pc*pa/adj_factor/pre_close-1)) desc limit 30''').fetchall()
    selected.update(r[0] for r in rows)
    return sorted(selected)


def collect_tushare():
    con = connection()
    codes = samples(con)
    days = {'20130104', '20131231', '20170630', '20180817', '20180820', '20201231',
            '20210107', '20220530', '20230601', '20240625', '20240626', '20250630',
            '20260417', '20260508', '20260626', '20260717', '20260903', '20261029',
            '20261030', '20261102', '20261120', '20261123', '20261124', '20261202'}
    days.update(r[0] for r in con.execute('''select strftime(max(trade_date),'%Y%m%d')
        from canonical.adj_factor group by year(trade_date)''').fetchall())
    save(RAW / 'sample_plan.json', {'codes': codes, 'days': sorted(days), 'end': END,
                                  'selection': 'fixed + 8 per exchange/status by md5 + 30 largest continuity-error codes'})
    client = TushareClient(dotenv_values(ROOT / '.env')['TUSHARE_TOKEN'], timeout=25, attempts=2)
    last = 0.0

    def fetch(label, params):
        nonlocal last
        path = RAW / f'tushare_{label}.json'
        if path.exists():
            return
        pages, offset, seen = [], 0, set()
        while True:
            time.sleep(max(0, 0.15 - (time.monotonic() - last)))
            last = time.monotonic()
            p = dict(params, limit=3000, offset=offset)
            # 原始证据不含 token；分页完整性遵循现有 Adapter 的满页续取规则。
            body = client.query('adj_factor', p, ('ts_code', 'trade_date', 'adj_factor'),
                                request_id=f'{label}-{offset}', on_attempt=lambda a, b: None)
            data = body['data']
            pages.append({'params': p, 'received_at': datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
                          'response': body})
            n = len(data['items'])
            signature = hashlib.sha256(json.dumps(data['items'], sort_keys=True).encode()).hexdigest()
            if type(data.get('has_more')) is not bool or (n and signature in seen) or (not n and data['has_more']):
                save(path.with_suffix('.incomplete.json'), pages)
                raise ValueError(f'incomplete pagination: {label}')
            seen.add(signature)
            if n < 3000 and not data['has_more']:
                break
            offset += n
        save(path, pages)
        print(label, sum(len(p['response']['data']['items']) for p in pages), flush=True)

    for day in sorted(days):
        fetch(f'day_{day}', {'trade_date': day})
    for code in codes:
        for start, end in [('19900101', '20121231'), ('20130101', '20191231'), ('20200101', '20261202')]:
            fetch(f'{code}_{start}_{end}', {'ts_code': code, 'start_date': start, 'end_date': end})
    # 补查全部上市后严重告警的两个实际交易端点，不以代表样本替代异常归因。
    pairs = con.execute('''with a as (''' + ORDERED + ''')
        select ts_code,prev_date,trade_date from a where post_listing_pair
        and abs(prev_close*prev_factor/adj_factor/pre_close-1)>0.005
        and abs(prev_close*prev_factor/adj_factor-pre_close)>0.02 order by ts_code,trade_date''').fetchall()
    for code, start, end in pairs:
        start, end = start.strftime('%Y%m%d'), end.strftime('%Y%m%d')
        fetch(f'pair_{code}_{start}_{end}', {'ts_code': code, 'start_date': start, 'end_date': end})


def collect_galaxy():
    from quant_data.sources.galaxy.worker import _credentials, PROXY_NAMES
    for name in PROXY_NAMES:
        os.environ.pop(name, None)
    import tgw
    from AmazingData.login.tgw_login import set_cfg
    username, password, host, port = _credentials()
    cfg, mode, _ = set_cfg(username, password, host, port, force_logout=False)
    started = time.monotonic()
    if not tgw.Login(cfg, mode):
        save(RAW / 'galaxy_status.json', {'state': 'LOGIN_FAILED', 'elapsed_seconds': time.monotonic()-started})
        raise RuntimeError('Galaxy login failed; no synthetic or cached factor data substituted')
    con = connection()
    # 全历史代码集合包括退市股；北交所新旧标识分别请求，不在 Raw 中拼接成一只股票。
    codes = [r[0] for r in con.execute('''select ts_code from canonical.adj_factor
        union select ts_code from canonical.stock_daily union select o_code from canonical.bse_mapping
        union select n_code from canonical.bse_mapping order by 1''').fetchall()]
    save(RAW / 'galaxy_plan.json', {'codes': codes, 'interface': 'QueryExFactorTable',
                                  'parallel': 4, 'minimum_request_seconds': 0.15})
    try:
        def fetch(code):
            path = RAW / f'galaxy_{code}.json'
            if path.exists():
                return
            state, done = {}, threading.Event()

            def callback(rows, status):
                state.update(rows=rows, status=status)
                done.set()

            begin = time.monotonic()
            accepted, immediate = tgw.QueryExFactorTable(code.split('.')[0], query_spi=callback, return_df_format=False)
            # 请求失败/超时必须显式保留，不能伪装成无除权事件。
            if accepted is not True:
                state.update(rows=None, status=immediate)
            elif not done.wait(30):
                state.update(rows=None, status='TIMEOUT')
            save(path, {'code': code, 'accepted': accepted, 'immediate_error': immediate, **state,
                        'received_at': datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
                        'elapsed_seconds': time.monotonic()-begin})
            if state['status'] in (-82, -78, -91, 'TIMEOUT'):
                raise RuntimeError(f'Galaxy circuit/timeout at {code}')
            time.sleep(max(0, 0.15 - (time.monotonic()-begin)))
        # 探查使用现有 Client 已支持的并发上限 4；每批结束后检查熔断再调度下一批。
        with ThreadPoolExecutor(max_workers=4) as pool:
            for i in range(0, len(codes), 4):
                list(pool.map(fetch, codes[i:i+4]))
                if i % 100 == 0:
                    print('galaxy', min(i+4, len(codes)), '/', len(codes), flush=True)
        save(RAW / 'galaxy_status.json', {'state': 'COMPLETE', 'requested_codes': len(codes)})
    finally:
        tgw.Close()


ORDERED = '''select d.ts_code,d.trade_date,d.close,d.pre_close,a.adj_factor,s.name,s.list_date,s.list_status,
    lag(d.close) over w prev_close, lag(d.trade_date) over w prev_date,
    lag(a.adj_factor) over w prev_factor,
    lag(d.trade_date) over w >= s.list_date and d.trade_date>s.list_date as post_listing_pair
    from canonical.stock_daily d left join canonical.adj_factor a using(ts_code,trade_date)
    left join canonical.stock_basic s using(ts_code)
    window w as(partition by d.ts_code order by d.trade_date)'''


def analyze():
    con = connection()
    # 全量分析仅物化相关日线/因子投影到连接内临时表；不扫描分钟冷文件。
    con.execute('create temp view ordered as ' + ORDERED)
    con.execute('''create temp table audit as select *,
        prev_close*prev_factor/adj_factor as implied_pre_close,
        abs(prev_close*prev_factor/adj_factor/pre_close-1) as rel_error,
        abs(prev_close*prev_factor/adj_factor-pre_close) as yuan_error,
        prev_close=pre_close and adj_factor<>prev_factor as nonaction_change
        from ordered''')

    def records(sql):
        cursor = con.execute(sql)
        return [dict(zip([d[0] for d in cursor.description], row)) for row in cursor.fetchall()]

    def csv(name, sql):
        # 大型逐行证据留在忽略版本管理的 probes；报告目录只保留汇总与异常清单。
        directory = RAW if name in ('current_revisions', 'galaxy_vs_stored_ratio_differences') else OUT
        con.sql(sql).write_csv(str(directory / f'{name}.csv'))

    summary = {'as_of': datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
               'production_read_only': True, 'business_end': END}
    summary['factor_table'] = records('''select count(*) row_count,count(distinct ts_code) codes,
        min(trade_date) first_date,max(trade_date) last_date,
        count(*) filter(where adj_factor is null or not isfinite(adj_factor) or adj_factor<=0) invalid,
        min(adj_factor) min_factor,max(adj_factor) max_factor from canonical.adj_factor''')
    summary['by_market'] = records('''select right(ts_code,2) market,count(*) daily_rows,
        count(*) filter(where adj_factor is null) missing,
        count(*) filter(where adj_factor is null and trade_date>=list_date) missing_on_after_listing,
        count(*) filter(where adj_factor is null and list_date is null) missing_unknown_listing,
        count(*) filter(where rel_error>0.005 and yuan_error>0.02) continuity_flags,
        count(*) filter(where rel_error>0.005 and yuan_error>0.02 and post_listing_pair) post_listing_flags,
        count(*) filter(where nonaction_change) nonaction_changes
        from audit group by 1 order by 1''')
    csv('continuity_flags', '''select ts_code,name,prev_date,trade_date,list_date,post_listing_pair,
        prev_close,pre_close,prev_factor,adj_factor,implied_pre_close,rel_error,yuan_error
        from audit where rel_error>0.005 and yuan_error>0.02 order by rel_error desc''')
    csv('missing_factors', '''select ts_code,name,trade_date,list_date,close
        from audit where adj_factor is null order by ts_code,trade_date''')
    csv('nonaction_changes_by_day', '''select trade_date,right(ts_code,2) market,count(*) row_count,
        max(abs(adj_factor/prev_factor-1)) max_relative_factor_change
        from audit where nonaction_change group by 1,2 order by row_count desc''')
    summary['major_shift_days'] = records('''select trade_date,count(*) stocks,
        count(*) filter(where right(ts_code,2)='BJ') bj_stocks,
        max(abs(adj_factor/prev_factor-1)) max_relative_factor_change
        from audit where nonaction_change group by 1 order by stocks desc limit 10''')
    summary['continuity_by_year'] = records('''select year(trade_date) as calendar_year,
        count(*) filter(where rel_error>0.005 and yuan_error>0.02) flags,
        count(*) filter(where rel_error>0.005 and yuan_error>0.02 and post_listing_pair) post_listing_flags
        from audit group by 1 order by 1''')
    # 当前接口样本与库内旧值分开，避免将供应商历史修订误判为跨供应商分歧。
    current, seen, day_keys = [], {}, set()
    for path in sorted(RAW.glob('tushare_*.json')):
        for page in json.loads(path.read_text()):
            data = page['response']['data']
            for item in data['items']:
                row = dict(zip(data['fields'], item))
                key = (row['ts_code'], row['trade_date'])
                if path.name.startswith('tushare_day_'):
                    day_keys.add(key)
                if key in seen and seen[key] != row['adj_factor']:
                    raise ValueError(f'conflicting current responses: {key}')
                seen[key] = row['adj_factor']
    for (code, day), value in seen.items():
        current.append({'ts_code': code, 'trade_date': date.fromisoformat(f'{day[:4]}-{day[4:6]}-{day[6:]}'),
                        'current_factor': value})
    if current:
        import pyarrow as pa
        con.register('current_raw', pa.Table.from_pylist(current))
        con.execute('create temp table current as select * from current_raw')
        con.register('current_day_raw', pa.Table.from_pylist([
            row for row in current if (row['ts_code'], row['trade_date'].strftime('%Y%m%d')) in day_keys]))
        full_days = json.loads((RAW / 'sample_plan.json').read_text())['days']
        full_days_sql = ','.join("date '" + f'{d[:4]}-{d[4:6]}-{d[6:]}' + "'" for d in full_days)
        csv('current_key_changes', '''select coalesce(c.ts_code,a.ts_code) ts_code,
            coalesce(c.trade_date,a.trade_date) trade_date,
            case when c.ts_code is null then 'STORED_ONLY' else 'CURRENT_ONLY' end difference
            from current_day_raw c full join canonical.adj_factor a using(ts_code,trade_date)
            where (c.ts_code is null or a.ts_code is null) and coalesce(c.trade_date,a.trade_date) in ('''
            + full_days_sql + ') order by trade_date,ts_code')
        summary['current_vs_stored'] = records('''select right(c.ts_code,2) market,count(*) common_rows,
            count(*) filter(where c.current_factor<>a.adj_factor) changed_rows,
            count(distinct c.ts_code) codes,
            max(abs(c.current_factor/a.adj_factor-1)) max_relative_change
            from current c join canonical.adj_factor a using(ts_code,trade_date) group by 1 order by 1''')
        csv('current_vs_stored_by_day', '''select c.trade_date,right(c.ts_code,2) market,count(*) common_rows,
            count(*) filter(where c.current_factor<>a.adj_factor) changed_rows,
            max(abs(c.current_factor/a.adj_factor-1)) max_relative_change
            from current c join canonical.adj_factor a using(ts_code,trade_date) group by 1,2 order by 1,2''')
        csv('current_revisions', '''select c.*,a.adj_factor stored_factor,c.current_factor/a.adj_factor-1 relative_change
            from current c join canonical.adj_factor a using(ts_code,trade_date)
            where c.current_factor<>a.adj_factor order by abs(relative_change) desc''')
        # 仅在相邻两个实际交易日的当前源因子都获取时判断连续性，不把样本间隔当作相邻日。
        # 先固定当日匹配再连前日，避免优化器先按代码展开两个完整历史集合。
        con.execute('''create temp table current_matched as select a.*,c.current_factor
            from audit a join current c using(ts_code,trade_date)''')
        con.execute('''create temp table current_audit as select a.*,p.current_factor current_prev_factor,
            abs(a.prev_close*p.current_factor/a.current_factor/a.pre_close-1) current_rel_error,
            abs(a.prev_close*p.current_factor/a.current_factor-a.pre_close) current_yuan_error
            from current_matched a
            join current p on p.ts_code=a.ts_code and p.trade_date=a.prev_date''')
        summary['current_continuity'] = records('''select right(ts_code,2) market,count(*) comparable_pairs,
            count(*) filter(where rel_error>0.005 and yuan_error>0.02) stored_flags,
            count(*) filter(where current_rel_error>0.005 and current_yuan_error>0.02) current_flags,
            count(*) filter(where current_rel_error>0.005 and current_yuan_error>0.02 and post_listing_pair) current_post_listing_flags
            from current_audit group by 1 order by 1''')
        csv('current_continuity_flags', '''select * from current_audit
            where current_rel_error>0.005 and current_yuan_error>0.02 order by current_rel_error desc''')
        summary['current_missing_covered'] = records('''select count(*) original_missing,
            count(*) filter(where c.current_factor is not null) now_reported
            from audit a left join current c using(ts_code,trade_date) where a.adj_factor is null''')
        csv('revision_examples', '''select ts_code,trade_date,prev_date,prev_close,pre_close,adj_factor,prev_factor,
            current_factor,current_prev_factor,rel_error,current_rel_error from current_audit
            where ts_code in ('920662.BJ','920021.BJ','000001.SZ','600519.SH') and trade_date between '2026-10-28' and '2026-11-04'
            order by ts_code,trade_date''')
    galaxy_files = list(RAW.glob('galaxy_*.BJ.json')) + list(RAW.glob('galaxy_*.SH.json')) + list(RAW.glob('galaxy_*.SZ.json'))
    summary['galaxy_responses'] = len(galaxy_files)
    status = RAW / 'galaxy_status.json'
    summary['galaxy_status'] = json.loads(status.read_text()) if status.exists() else {'state': 'NOT_COLLECTED'}
    if galaxy_files:
        analyze_galaxy(con, summary, galaxy_files, records, csv)
    # 研究计数也必须保持日线 1:1 粒度，重复连接不能被解释为覆盖率或异常数量。
    daily_rows = con.execute('select count(*) from canonical.stock_daily').fetchone()[0]
    assert sum(r['daily_rows'] for r in summary['by_market']) == daily_rows
    if 'galaxy_coverage_and_continuity' in summary:
        assert sum(r['daily_rows'] for r in summary['galaxy_coverage_and_continuity']) == daily_rows
    save(OUT / 'summary.json', summary)
    # 哈希清单固定本次响应；研究附件不是数据库备份。
    save(OUT / 'evidence_manifest.json', {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
         for p in sorted(RAW.glob('*.json'))})
    print(json.dumps(summary, ensure_ascii=False, default=str, indent=2))


def analyze_galaxy(con, summary, paths, records, csv):
    import pyarrow as pa
    events, responses = [], []
    for path in sorted(paths):
        body = json.loads(path.read_text())
        code, rows = body['code'], body['rows'] or []
        responses.append({'ts_code': code, 'status': str(body['status']), 'event_count': len(rows),
                          'success': body['accepted'] is True and body['status'] in (None, 0),
                          'elapsed_seconds': body['elapsed_seconds']})
        # 外部边界：仅明确成功的原始事件参与比较；错误/空集合不补 IPO 基点或 1。
        if body['accepted'] is not True or body['status'] not in (None, 0):
            continue
        for row in rows:
            day = str(row['ex_date'])
            events.append({'ts_code': code, 'source_code': row['inner_code'],
                           'trade_date': date.fromisoformat(f'{day[:4]}-{day[4:6]}-{day[6:]}'),
                           'ex_factor': row['ex_factor'], 'galaxy_factor': row['cum_factor']})
    con.register('galaxy_responses_raw', pa.Table.from_pylist(responses))
    summary['galaxy_response_status'] = records('''select right(ts_code,2) market,status,success,
        count(*) codes,sum(event_count) event_count from galaxy_responses_raw group by 1,2,3 order by 1,2''')
    if not events:
        return
    con.register('galaxy_events_raw', pa.Table.from_pylist(events))
    csv('galaxy_bse_alias_coverage', '''with e as(select ts_code,min(trade_date) first_event,
        max(trade_date) last_event,count(*) event_count from galaxy_events_raw group by 1)
        select m.*,o.status old_status,n.status new_status,eo.first_event old_first_event,
        en.first_event new_first_event,eo.event_count old_events,en.event_count new_events
        from canonical.bse_mapping m left join galaxy_responses_raw o on m.o_code=o.ts_code
        left join galaxy_responses_raw n on m.n_code=n.ts_code
        left join e eo on m.o_code=eo.ts_code left join e en on m.n_code=en.ts_code
        order by m.n_code''')
    summary['galaxy_event_integrity'] = records('''select count(*) event_count,count(distinct ts_code) codes,
        count(*) filter(where ts_code<>source_code) identity_mismatches,
        count(*) filter(where galaxy_factor<=0 or not isfinite(galaxy_factor) or ex_factor<=0 or not isfinite(ex_factor)) invalid_factors,
        min(trade_date) first_event,max(trade_date) last_event from galaxy_events_raw''')
    summary['galaxy_bse_history'] = records('''with x as(select ts_code,min(trade_date) first_event
        from galaxy_events_raw where right(ts_code,2)='BJ' group by 1)
        select count(*) codes,count(*) filter(where first_event=date '2025-06-26') first_event_on_code_switch,
        min(first_event) earliest_first_event,max(first_event) latest_first_event from x''')
    csv('galaxy_response_status', 'select * from galaxy_responses_raw order by ts_code')
    csv('galaxy_event_duplicates', '''select ts_code,trade_date,count(*) event_count,
        min(galaxy_factor) min_factor,max(galaxy_factor) max_factor
        from galaxy_events_raw group by 1,2 having count(*)>1 order by 1,2''')
    # 研究投影：同代码最后一个生效事件扩展到实际日线；不跨北交所旧/新代码拼接。
    # 精确重复事件在附件显式报告；冲突键或标识/数值错误的整只股票均排除比较。
    con.execute('''create temp table galaxy_events as select distinct * from galaxy_events_raw
        where ts_code not in(
          select ts_code from galaxy_events_raw where ts_code<>source_code or galaxy_factor<=0
              or not isfinite(galaxy_factor) or ex_factor<=0 or not isfinite(ex_factor)
          union select ts_code from galaxy_events_raw group by ts_code,trade_date
              having min(galaxy_factor)<>max(galaxy_factor))''')
    csv('galaxy_event_factor_inconsistencies', '''with e as(select *,lag(galaxy_factor) over w prev_cum,
        lag(trade_date) over w prev_event from galaxy_events window w as(partition by ts_code order by trade_date))
        select *,abs(galaxy_factor/prev_cum/ex_factor-1) rel_error from e
        where prev_cum>0 and abs(galaxy_factor/prev_cum/ex_factor-1)>0.00001 order by rel_error desc''')
    con.execute('''create temp table galaxy_expanded as select a.ts_code,a.trade_date,e.trade_date source_event_date,
        e.galaxy_factor from canonical.stock_daily a asof left join galaxy_events e
        on a.ts_code=e.ts_code and a.trade_date>=e.trade_date''')
    con.execute('''create temp table galaxy_pairs as select *,lag(galaxy_factor) over(
        partition by ts_code order by trade_date) prev_galaxy_factor from galaxy_expanded''')
    con.execute('''create temp view galaxy_audit as select a.*,g.galaxy_factor,g.prev_galaxy_factor,g.source_event_date,
        abs(a.prev_close*g.prev_galaxy_factor/g.galaxy_factor/a.pre_close-1) galaxy_rel_error,
        abs(a.prev_close*g.prev_galaxy_factor/g.galaxy_factor-a.pre_close) galaxy_yuan_error,
        abs((g.galaxy_factor/g.prev_galaxy_factor)/(a.adj_factor/a.prev_factor)-1) ratio_difference
        from audit a join galaxy_pairs g using(ts_code,trade_date)''')
    summary['galaxy_coverage_and_continuity'] = records('''select right(ts_code,2) market,count(*) daily_rows,
        count(*) filter(where galaxy_factor is null) galaxy_missing,
        count(*) filter(where galaxy_factor is null and trade_date>=list_date) galaxy_missing_on_after_listing,
        count(*) filter(where galaxy_factor is null and list_date is null) galaxy_missing_unknown_listing,
        count(*) filter(where galaxy_factor is not null and prev_galaxy_factor is not null) galaxy_pairs,
        count(*) filter(where galaxy_rel_error>0.005 and galaxy_yuan_error>0.02) galaxy_flags,
        count(*) filter(where galaxy_rel_error>0.005 and galaxy_yuan_error>0.02 and post_listing_pair) galaxy_post_listing_flags,
        count(*) filter(where ratio_difference>0.0001) ratio_diff_gt_1bp,
        count(*) filter(where ratio_difference>0.005) ratio_diff_gt_50bp
        from galaxy_audit group by 1 order by 1''')
    csv('galaxy_continuity_flags', '''select ts_code,name,prev_date,trade_date,list_date,post_listing_pair,
        prev_close,pre_close,galaxy_factor,prev_galaxy_factor,source_event_date,galaxy_rel_error,galaxy_yuan_error,
        adj_factor,prev_factor,rel_error from galaxy_audit
        where galaxy_rel_error>0.005 and galaxy_yuan_error>0.02 order by galaxy_rel_error desc''')
    csv('galaxy_missing_by_code', '''select ts_code,name,list_date,count(*) missing_days,
        count(*) filter(where trade_date>=list_date) missing_on_after_listing,
        min(trade_date) first_missing,max(trade_date) last_missing
        from galaxy_audit where galaxy_factor is null group by 1,2,3 order by missing_days desc''')
    csv('galaxy_vs_stored_ratio_differences', '''select ts_code,name,prev_date,trade_date,post_listing_pair,
        prev_close,pre_close,adj_factor,prev_factor,galaxy_factor,prev_galaxy_factor,ratio_difference,
        rel_error,galaxy_rel_error from galaxy_audit where ratio_difference>0.0001 order by ratio_difference desc''')
    if con.execute("select count(*) from information_schema.tables where table_name='current_audit'").fetchone()[0]:
        con.execute('''create temp table current_galaxy as select c.ts_code,c.trade_date,c.prev_date,c.pre_close,c.prev_close,
            c.post_listing_pair,c.current_factor,c.current_prev_factor,c.current_rel_error,c.current_yuan_error,
            g.galaxy_factor,g.prev_galaxy_factor,g.galaxy_rel_error,g.galaxy_yuan_error,
            abs((g.galaxy_factor/g.prev_galaxy_factor)/(c.current_factor/c.current_prev_factor)-1) ratio_difference
            from current_audit c join galaxy_audit g using(ts_code,trade_date)''')
        summary['galaxy_vs_current'] = records('''select right(ts_code,2) market,count(*) current_pairs,
            count(*) filter(where galaxy_factor is not null and prev_galaxy_factor is not null) common_pairs,
            count(*) filter(where ratio_difference>0.00001) diff_gt_0_1bp,
            count(*) filter(where ratio_difference>0.0001) diff_gt_1bp,
            count(*) filter(where ratio_difference>0.0005) diff_gt_5bp,
            count(*) filter(where ratio_difference>0.005) diff_gt_50bp,
            count(*) filter(where current_rel_error>0.005 and current_yuan_error>0.02 and post_listing_pair and galaxy_factor is not null and prev_galaxy_factor is not null) current_flags_common_post_listing,
            count(*) filter(where galaxy_rel_error>0.005 and galaxy_yuan_error>0.02 and post_listing_pair) galaxy_flags_common_post_listing
            from current_galaxy group by 1 order by 1''')
        csv('galaxy_vs_current_scale_by_code', '''select ts_code,count(*) common_pairs,
            min(trade_date) first_date,max(trade_date) last_date,
            min(current_factor/galaxy_factor) min_scale,max(current_factor/galaxy_factor) max_scale,
            max(current_factor/galaxy_factor)/min(current_factor/galaxy_factor)-1 scale_range,
            max(ratio_difference) max_daily_ratio_difference
            from current_galaxy where galaxy_factor>0 and prev_galaxy_factor>0 group by 1 order by 1''')
        csv('galaxy_vs_current_ratio_differences', '''select * from current_galaxy
            where ratio_difference>0.0001 order by ratio_difference desc''')
        csv('galaxy_vs_current_examples', '''select * from current_galaxy where
            (ts_code,trade_date) in (('600519.SH',date '2026-06-26'),('000596.SZ',date '2026-07-17'),
            ('688256.SH',date '2026-05-08'),('001298.SZ',date '2026-04-17'),('920037.BJ',date '2026-05-08'),
            ('920662.BJ',date '2026-11-02')) order by ts_code,trade_date''')


def self_check():
    # 关键判据：不同累计基点不影响相邻收益，跨批次缩放变化会产生伪收益。
    assert math.isclose((1.2/1.1), (12/11))
    assert math.isclose(10*2/2, 10)
    assert not math.isclose(10*2/1, 10)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['collect-tushare', 'collect-galaxy', 'analyze', 'self-check'])
    phase = parser.parse_args().phase
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    self_check()
    if phase == 'collect-tushare':
        collect_tushare()
    elif phase == 'collect-galaxy':
        collect_galaxy()
    elif phase == 'analyze':
        analyze()
