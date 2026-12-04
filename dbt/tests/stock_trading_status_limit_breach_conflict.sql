{{ config(severity='warn') }}
{% set lookback_days = var('trading_status_lookback_days', 5) | int %}

-- 保留冲突源限价与实际区间，诊断模型因何置 NULL，不解释为无限制交易。
select s.ts_code, s.trade_date, d.high, d.low, l.up_limit, l.down_limit
from {{ ref('stock_trading_status') }} as s
join {{ source('canonical', 'stock_daily') }} as d using (ts_code, trade_date)
join (
    select coalesce(m.n_code, r.ts_code) as ts_code, r.trade_date, r.up_limit, r.down_limit
    from {{ source('canonical', 'stk_limit') }} as r
    left join {{ source('canonical', 'bse_mapping') }} as m on r.ts_code = m.o_code
) as l using (ts_code, trade_date)
where s.has_trade and l.up_limit is not null and l.down_limit is not null
  and (d.high > l.up_limit + 1e-6 or d.low < l.down_limit - 1e-6)
{% if lookback_days > 0 %}
  and s.trade_date in (
      select distinct trade_date from {{ ref('stock_trading_status') }}
      order by trade_date desc limit {{ lookback_days }}
  )
{% endif %}
