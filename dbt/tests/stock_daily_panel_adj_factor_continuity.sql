{{ config(severity='warn') }}

{#
  个股级后复权价格连续性守恒检查（默认 WARN）：
  - 在全历史上按股票计算相邻交易日 LAG，覆盖日常 [P1, T] 重抓导致的 P2 -> P1 接缝及停牌复牌日。
  - 默认只输出最新 5 个交易日内落地的异常（可通过 --vars '{adj_continuity_lookback_days: 0}' 审计全历史）。
  - 同时要求相对偏差 > 0.5% 且折回当日未复权价格的绝对偏差 > 0.02 元，排除低价股除权昨收分位舍入误报。
#}
{% set lookback_days = var('adj_continuity_lookback_days', 5) | int %}

with ordered as (
    select
        ts_code,
        trade_date,
        pre_close,
        adj_factor,
        pre_close_hfq,
        lag(trade_date) over w as prev_trade_date,
        lag(close) over w as prev_close,
        lag(adj_factor) over w as prev_adj_factor,
        lag(close_hfq) over w as prev_close_hfq
    from {{ ref('stock_daily_panel') }}
    window w as (partition by ts_code order by trade_date)
)
{% if lookback_days > 0 %}
, recent_days as (
    select distinct trade_date
    from ordered
    order by trade_date desc
    limit {{ lookback_days }}
)
{% endif %}
select
    o.ts_code,
    o.prev_trade_date,
    o.trade_date,
    o.prev_close,
    o.pre_close,
    o.prev_adj_factor,
    o.adj_factor,
    o.prev_close_hfq,
    o.pre_close_hfq,
    -- 业务守恒：正常除权或普通交易日均应满足 prev_close_hfq ≈ pre_close_hfq。
    abs(o.prev_close_hfq / o.pre_close_hfq - 1.0) as rel_err,
    abs(o.prev_close_hfq / o.adj_factor - o.pre_close) as abs_err_yuan
from ordered as o
{% if lookback_days > 0 %}
join recent_days as r
    on o.trade_date = r.trade_date
{% endif %}
where o.adj_factor is not null
  and o.prev_close_hfq is not null
  and o.pre_close is not null
  and o.pre_close > 0
  and o.pre_close_hfq is not null
  and o.pre_close_hfq > 0
  and abs(o.prev_close_hfq / o.pre_close_hfq - 1.0) > 0.005
  and abs(o.prev_close_hfq / o.adj_factor - o.pre_close) > 0.02
