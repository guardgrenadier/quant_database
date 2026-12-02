-- 日频研究面板宽表：以已发布股票日线为唯一事实基准，保持 (ts_code, trade_date) 粒度，
-- 扁平直连原始复权因子与申万归属历史，避免多层 View 嵌套重复扫描 stock_daily。
select
    -- 原始未复权股票日线 11 列：保留未复权价格用于撮合、涨跌停及市值计算。
    d.ts_code,
    d.trade_date,
    d.open,
    d.high,
    d.low,
    d.close,
    d.pre_close,
    d.change,
    d.pct_chg,
    d.vol,
    d.amount,
    -- 原始复权因子及后复权派生 6 列：价格与涨跌额均乘当日 adj_factor。
    -- d.pre_close 已是当日除权昨收，同样乘当日因子以衔接前一日 close_hfq；
    -- 缺因子或原值为 NULL 时自然传播 NULL，不默认填 1、不前向填充；vol 不按总回报因子复权。
    a.adj_factor,
    d.open * a.adj_factor as open_hfq,
    d.high * a.adj_factor as high_hfq,
    d.low * a.adj_factor as low_hfq,
    d.close * a.adj_factor as close_hfq,
    d.pre_close * a.adj_factor as pre_close_hfq,
    d.change * a.adj_factor as change_hfq,
    -- 申万三级行业归属：匹配完整 Y+N 历史，闭区间包含纳入日和剔除日；未匹配保留日线并输出 NULL。
    m.l1_code as sw_l1_code,
    m.l2_code as sw_l2_code,
    m.l3_code as sw_l3_code
from {{ source('canonical', 'stock_daily') }} as d
left join {{ source('canonical', 'adj_factor') }} as a
    on d.ts_code = a.ts_code
    and d.trade_date = a.trade_date
left join {{ source('canonical', 'index_member_all') }} as m
    on d.ts_code = m.ts_code
    and d.trade_date >= m.in_date
    -- NULL 结束日表示无上界；原生无限日期避免 OR 条件退化为块嵌套循环。
    and d.trade_date <= coalesce(m.out_date, date 'infinity')
