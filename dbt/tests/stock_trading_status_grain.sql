-- 独立计算期望证券日集合，同时检查错键、缺键和重复，不能仅靠总数抵消。
with expected as (
    select b.ts_code, c.cal_date as trade_date
    from {{ source('canonical', 'stock_basic') }} as b
    join {{ source('canonical', 'trade_calendar') }} as c
        on c.exchange = 'SSE' and c.is_open
        and c.cal_date >= case when b.exchange = 'BSE'
                              then greatest(b.list_date, date '2021-11-15') else b.list_date end
        -- 独立期望集合也按退市生效日排除，不能把旧的边界多行当作合格。
        and c.cal_date < coalesce(b.delist_date, date 'infinity')
    where b.exchange in ('SSE', 'SZSE', 'BSE') and b.list_date is not null
      and c.cal_date between (select min(trade_date) from {{ source('canonical', 'stock_daily') }})
                         and (select max(trade_date) from {{ source('canonical', 'stock_daily') }})
), actual as (
    select ts_code, trade_date, count(*) as rows_per_key
    from {{ ref('stock_trading_status') }} group by ts_code, trade_date
)
select coalesce(e.ts_code, a.ts_code) as ts_code, coalesce(e.trade_date, a.trade_date) as trade_date,
    a.rows_per_key
from expected as e full outer join actual as a using (ts_code, trade_date)
where e.ts_code is null or a.ts_code is null or a.rows_per_key <> 1
