-- 验证日频研究面板宽表与原始股票日线的 (ts_code, trade_date) 严格 1:1 匹配；
-- 任何上游（复权因子、行业归属或未来新增特征）导致重复匹配、丢行或新增键均为 ERROR。
with panel_keys as (
    select ts_code, trade_date, count(*) as rows_per_key
    from {{ ref('stock_daily_panel') }}
    group by ts_code, trade_date
)
select
    coalesce(d.ts_code, p.ts_code) as ts_code,
    coalesce(d.trade_date, p.trade_date) as trade_date,
    p.rows_per_key
from {{ source('canonical', 'stock_daily') }} as d
full outer join panel_keys as p using (ts_code, trade_date)
where d.ts_code is null or p.ts_code is null or p.rows_per_key <> 1
