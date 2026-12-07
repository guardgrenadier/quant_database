"""已发布沪深在市行情输入、无嵌套市场基准及固定市场开市日滚动描述符。"""

from datetime import date

import numpy as np
import polars as pl


def load_panel(con, start, end):
    """行业连接不裁剪行情历史；状态公式与正式日频状态表一致。"""
    return con.execute("""
        WITH cal AS (
            SELECT cal_date, row_number() OVER (ORDER BY cal_date) cal_idx
            FROM canonical.trade_calendar WHERE exchange='SSE' AND is_open
        ), listings AS (
            SELECT b.*, CASE WHEN b.list_date>=(SELECT min(cal_date) FROM cal)
                THEN (SELECT min(cal_idx) FROM cal WHERE cal_date>=b.list_date) END list_idx
            FROM canonical.stock_basic b WHERE exchange IN ('SSE','SZSE') AND list_date IS NOT NULL
        ), susp AS (
            SELECT ts_code,trade_date,
                bool_or(suspend_type='S' AND suspend_timing IS NULL) s_full,
                bool_or(suspend_type='S' AND suspend_timing IS NOT NULL) s_intraday,
                bool_or(suspend_type='R') has_r
            FROM canonical.suspend_daily WHERE trade_date BETWEEN ?::DATE AND ?::DATE GROUP BY 1,2
        ), facts AS (
            SELECT d.ts_code,d.trade_date,d.vol,db.total_mv,db.circ_mv,db.turnover_rate,
                db.pb,db.pe_ttm,db.dv_ttm,i.l1_code sw_l1_code,
                CASE WHEN d.vol>0 AND d.pre_close>0 AND d.close>0 THEN d.close/d.pre_close-1 END raw_return,
                st.ts_code IS NOT NULL is_st,
                -- 全天 S 无 R 优先冲突，随后盘中临停；同日 S+R 正成交允许正常交易。
                d.vol>0 AND NOT (coalesce(s.s_full,false) AND NOT coalesce(s.has_r,false))
                    AND NOT coalesce(s.s_intraday,false) normal_trade,
                coalesce(c.cal_idx-b.list_idx+1>120,d.trade_date-b.list_date>=200) old_enough
            FROM canonical.stock_daily d JOIN listings b USING(ts_code)
            JOIN cal c ON c.cal_date=d.trade_date
            LEFT JOIN canonical.daily_basic db USING(ts_code,trade_date)
            LEFT JOIN canonical.index_member_all i ON i.ts_code=d.ts_code AND d.trade_date>=i.in_date
                AND d.trade_date<=coalesce(i.out_date,DATE 'infinity')
            LEFT JOIN susp s ON s.ts_code=d.ts_code AND s.trade_date=d.trade_date
            LEFT JOIN canonical.stock_st st ON st.ts_code=d.ts_code AND st.trade_date=d.trade_date
            WHERE d.trade_date BETWEEN ?::DATE AND ?::DATE AND d.trade_date>=b.list_date
                -- 退市生效日已不在市；不以当前 list_status 回溯裁掉退市前行情。
                AND d.trade_date<coalesce(b.delist_date,DATE 'infinity')
        ) SELECT *, normal_trade AND NOT is_st AND old_enough AND circ_mv>0 market_eligible
        FROM facts ORDER BY ts_code,trade_date
    """, [start, end, start, end]).pl()


def _rolling_sum(values, window, half_life=None):
    """固定有限窗口直接卷积；权重按市场日衰减，不压缩停牌日位置。"""
    kernel = np.ones(window) if half_life is None else 0.5**(np.arange(window)/half_life)
    return np.convolve(values, kernel, mode='full')[:len(values)]


def _moments(values, valid, window, half_life):
    weights = _rolling_sum(valid.astype(float), window, half_life)
    total = _rolling_sum(np.where(valid, values, 0), window, half_life)
    mean = np.divide(total, weights, out=np.full_like(total, np.nan), where=weights>0)
    square = _rolling_sum(np.where(valid, values**2, 0), window, half_life)
    variance = np.divide(square, weights, out=np.full_like(total, np.nan), where=weights>0)-mean**2
    return mean, np.maximum(variance, 0), weights


def describe(panel, days, *, first_output):
    """按证券计算向量化有限滚动窗口，输出稀疏行情行上的原始描述符。"""
    dates = list(days)
    index = {day: i for i, day in enumerate(dates)}
    date_map = pl.DataFrame({'trade_date': list(map(date.fromisoformat, dates)),
                             '__next': list(map(date.fromisoformat, dates[1:]))+[None]},
                            schema={'trade_date':pl.Date, '__next':pl.Date})
    previous = panel.filter(pl.col('market_eligible')).select('ts_code','trade_date','circ_mv').join(date_map, on='trade_date')
    market = previous.drop('trade_date').rename({'__next':'trade_date', 'circ_mv':'__prev_cap'}).join(
        panel.select('ts_code','trade_date','raw_return').drop_nulls(), on=['ts_code','trade_date'], how='inner')
    market = market.group_by('trade_date').agg(
        ((pl.col('__prev_cap')*pl.col('raw_return')).sum()/pl.col('__prev_cap').sum()).alias('market_return'))
    market_array = np.full(len(dates), np.nan)
    for day, value in market.iter_rows():
        market_array[index[day.isoformat()]] = value
    # 只要求目标暴露和昨日暴露实际消费的市场日期；局部加载首日无前日输入。
    needed_start = max(1, index[first_output]-252)
    if not np.isfinite(market_array[needed_start:]).all():
        missing = [dates[j] for j in range(needed_start,len(dates)) if not np.isfinite(market_array[j])]
        raise ValueError(f'empty market return pool: {missing[:5]}')
    outputs = []
    for (code,), group in panel.partition_by('ts_code', as_dict=True, maintain_order=True).items():
        positions = np.array([index[d.isoformat()] for d in group['trade_date']])
        ret = np.full(len(dates), np.nan)
        ret[positions] = group['raw_return'].to_numpy()
        valid = np.isfinite(ret)
        traded = np.zeros(len(dates), dtype=bool)
        traded[positions] = group['vol'].to_numpy()>0
        paired = valid & np.isfinite(market_array)
        beta_count = _rolling_sum(paired.astype(float),252)
        mean_r,var_r,_ = _moments(ret,paired,252,63)
        mean_m,var_m,weight = _moments(market_array,paired,252,63)
        cross = _rolling_sum(np.where(paired,ret*market_array,0),252,63)
        cov = np.divide(cross,weight,out=np.full_like(weight,np.nan),where=weight>0)-mean_r*mean_m
        # 有效样本不足是可填充冷启动，样本足够但市场方差退化才阻断。
        used = np.arange(len(dates))>=index[first_output]-1
        if np.any(used & (beta_count>=63) & (var_m<=1e-18)):
            raise ValueError(f'{code}: zero market variance in beta window')
        beta = np.divide(cov,var_m,out=np.full_like(cov,np.nan),where=var_m>1e-18)
        beta[beta_count<63] = np.nan
        hsigma = np.sqrt(np.maximum(var_r-beta**2*var_m,0))
        log_ret = np.full_like(ret,np.nan)
        log_ret[valid] = np.log1p(ret[valid])
        momentum,_v,_w = _moments(log_ret,valid,252,126)
        momentum[_rolling_sum(valid.astype(float),252)<63] = np.nan
        momentum = np.r_[np.full(21,np.nan),momentum][:len(dates)]*252
        excess = ret-market_array
        _mu,dastd,_w = _moments(excess,paired,252,42)
        dastd = np.sqrt(dastd)
        dastd[beta_count<63] = np.nan
        # CMRA 按固定市场日块求累计对数超额，不将缺失观测移动到相邻月份。
        log_excess = np.zeros(len(dates))
        log_excess[paired] = np.log1p(ret[paired])-np.log1p(market_array[paired])
        extrema = np.stack([np.zeros(len(dates))]+[_rolling_sum(log_excess,21*k) for k in range(1,13)])
        cmra = extrema.max(axis=0)-extrema.min(axis=0)
        cmra[beta_count<63] = np.nan
        turnover = np.full(len(dates),np.nan)
        turnover[positions] = group['turnover_rate'].to_numpy()/100
        if np.any(turnover<0) or (group['dv_ttm']<0).any():
            raise ValueError(f'{code}: negative turnover/dividend input')
        valid_to = traded & np.isfinite(turnover)
        liquidity = {}
        for name,window,minimum in [('stom',21,10),('stoq',63,30),('stoa',252,63)]:
            cnt = _rolling_sum(valid_to.astype(float),window)
            total = _rolling_sum(np.where(valid_to,turnover,0),window)
            avg = np.divide(total,cnt,out=np.full_like(total,np.nan),where=cnt>=minimum)
            liquidity[name] = np.log(np.maximum(21*avg,1e-8))[positions]
        additions = dict(beta=beta[positions], momentum=momentum[positions], dastd=dastd[positions],
                         cmra=cmra[positions],hsigma=hsigma[positions],
                         traded_252d=_rolling_sum(traded.astype(float),252)[positions],**liquidity)
        outputs.append(group.with_columns([pl.Series(name,values).fill_nan(None) for name,values in additions.items()]))
    if not outputs:
        raise ValueError('no stock panel rows')
    return pl.concat(outputs).sort('trade_date','ts_code')
