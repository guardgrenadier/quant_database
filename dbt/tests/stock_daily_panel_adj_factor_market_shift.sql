{#
  市场级复权因子同步微调检查（默认 ERROR 阻断）：
  - 在无除权日（pre_close = prev_close）统计当日发生 adj_factor 变动的股票数。
  - 用于捕获单股 0.5% 阈值无法发现的全市场/板块 1–10 bps 精度切换或公式重标定（如 2026-11-02 接缝）。
  - 默认只输出最新 5 个交易日内落地的异常（可通过 --vars '{adj_continuity_lookback_days: 0}' 审计全历史）。
#}
{% set lookback_days = var('adj_continuity_lookback_days', 5) | int %}

with ordered as (
    select
        ts_code,
        trade_date,
        pre_close,
        adj_factor,
        lag(close) over w as prev_close,
        lag(adj_factor) over w as prev_adj_factor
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
    o.trade_date,
    -- 非除权日同步变动 >= 20 只即判定为供应商口径/精度重标定事件（正常交易日历史均 < 10 只）。
    count(*) filter (
        where o.pre_close = o.prev_close
          and o.adj_factor <> o.prev_adj_factor
    ) as non_ex_changed_stocks,
    count(*) as compared_stocks
from ordered as o
{% if lookback_days > 0 %}
join recent_days as r
    on o.trade_date = r.trade_date
{% endif %}
where o.adj_factor is not null
  and o.prev_adj_factor is not null
  and o.pre_close is not null
  and o.prev_close is not null
group by o.trade_date
having count(*) filter (
    where o.pre_close = o.prev_close
      and o.adj_factor <> o.prev_adj_factor
) >= 20
