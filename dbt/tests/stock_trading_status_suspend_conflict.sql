{{ config(severity='warn') }}
{% set lookback_days = var('trading_status_lookback_days', 5) | int %}

-- 回看只约束告警输出，不截断模型的滚动计算。
select ts_code, trade_date, trade_status
from {{ ref('stock_trading_status') }}
where trade_status = 'CONFLICT'
{% if lookback_days > 0 %}
  and trade_date in (
      select distinct trade_date from {{ ref('stock_trading_status') }}
      order by trade_date desc limit {{ lookback_days }}
  )
{% endif %}
