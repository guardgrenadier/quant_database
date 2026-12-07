{{ config(materialized='table') }}

with bounds as (
    select min(trade_date) as first_day, max(trade_date) as last_day
    from {{ source('canonical', 'stock_daily') }}
), all_open_cal as (
    -- 前置日历只参与上市开市日计数；未来日历不进入当日状态。
    select c.cal_date as trade_date, row_number() over (order by c.cal_date) as cal_idx
    from {{ source('canonical', 'trade_calendar') }} as c
    cross join bounds as b
    where c.exchange = 'SSE' and c.is_open and c.cal_date <= b.last_day
), listings as (
    select b.ts_code, b.exchange, b.market, b.list_date, b.delist_date,
        -- 早于已知日历的上市日不能获得精确交易日数；保留 NULL。
        case when b.list_date >= (select min(trade_date) from all_open_cal)
             then (select min(c.cal_idx) from all_open_cal as c where c.trade_date >= b.list_date)
        end as list_cal_idx,
        b.list_date < d.first_day
            or (b.exchange = 'BSE' and b.list_date < date '2021-11-15') as left_truncated
    from {{ source('canonical', 'stock_basic') }} as b
    cross join bounds as d
    where b.exchange in ('SSE', 'SZSE', 'BSE') and b.list_date is not null
), grid as (
    -- 仅在日线区间展开在市网格，北交所从正式开市日起纳入。
    select b.*, c.trade_date, c.cal_idx
    from listings as b
    join all_open_cal as c
        on c.trade_date >= case when b.exchange = 'BSE'
                               then greatest(b.list_date, date '2021-11-15') else b.list_date end
        -- 退市日期为摘牌生效日，上市日包含、退市日排除。
        and c.trade_date < coalesce(b.delist_date, date 'infinity')
    cross join bounds as d
    where c.trade_date >= d.first_day
), suspension as (
    -- 新旧代码先归一化再按证券日聚合；原业务键碰撞由独立 ERROR 测试报告。
    select coalesce(m.n_code, s.ts_code) as ts_code, s.trade_date,
        bool_or(s.suspend_type = 'S' and s.suspend_timing is null) as s_full,
        bool_or(s.suspend_type = 'S' and s.suspend_timing is not null) as s_intraday,
        bool_or(s.suspend_type = 'R') as has_r
    from {{ source('canonical', 'suspend_daily') }} as s
    left join {{ source('canonical', 'bse_mapping') }} as m on s.ts_code = m.o_code
    group by 1, 2
), limits as (
    select coalesce(m.n_code, l.ts_code) as ts_code, l.trade_date, l.up_limit, l.down_limit
    from {{ source('canonical', 'stk_limit') }} as l
    left join {{ source('canonical', 'bse_mapping') }} as m on l.ts_code = m.o_code
), st as (
    select coalesce(m.n_code, s.ts_code) as ts_code, s.trade_date
    from {{ source('canonical', 'stock_st') }} as s
    left join {{ source('canonical', 'bse_mapping') }} as m on s.ts_code = m.o_code
), joined as (
    select g.*, d.open, d.high, d.low, d.close,
        d.ts_code is not null and d.vol > 0 as has_trade,
        -- 已发布稀疏事件日没有匹配记录表示未报告该事件，不让 SQL NULL 改写分类。
        coalesce(s.s_full, false) as s_full, coalesce(s.s_intraday, false) as s_intraday,
        coalesce(s.has_r, false) as has_r,
        l.up_limit, l.down_limit, st.ts_code is not null as is_st
    from grid as g
    left join {{ source('canonical', 'stock_daily') }} as d using (ts_code, trade_date)
    left join suspension as s using (ts_code, trade_date)
    left join limits as l using (ts_code, trade_date)
    left join st using (ts_code, trade_date)
), classified as (
    select *,
        -- 全天 S 与正成交冲突优先；同日 R 解除冲突，盘中临停仍单独表达。
        case when has_trade and s_full and not has_r then 'CONFLICT'
             when has_trade and s_intraday then 'INTRADAY_SUSPENDED'
             when has_trade then 'TRADED'
             when s_full then 'SUSPENDED'
             else 'UNTRADED_NO_SUSPEND' end as trade_status,
        -- 无成交只要求限价非空；有成交再用全天价格区间排除源限价冲突。
        up_limit is not null and down_limit is not null
            and (not has_trade or (high <= up_limit + 1e-6 and low >= down_limit - 1e-6)) as valid_limit,
        (trade_date - list_date)::integer as days_since_list,
        (cal_idx - list_cal_idx + 1)::integer as listed_trade_days
    from joined
), rolled as (
    select *, count(*) over w as window_days,
        count(*) filter (where trade_status in ('SUSPENDED', 'INTRADAY_SUSPENDED')) over w as suspended_count,
        count(*) filter (where not has_trade) over w as untraded_count,
        count(*) filter (where trade_status in ('UNTRADED_NO_SUSPEND', 'CONFLICT')) over w as unknown_count
    from classified
    window w as (partition by ts_code order by trade_date rows between 19 preceding and current row)
)
select ts_code, trade_date, exchange, market, has_trade, trade_status,
    case when trade_status in ('SUSPENDED', 'INTRADAY_SUSPENDED') then true
         when trade_status = 'TRADED' then false end as is_suspended,
    -- 停牌 TRUE 优先于截断或未知；计数跨越网格左界时仍为 NULL。
    case when suspended_count > 0 then true
         when (left_truncated and window_days < 20) or unknown_count > 0 then null
         else false end as is_suspended_20d,
    case when not (left_truncated and window_days < 20) then suspended_count::utinyint end as suspended_days_20d,
    case when not (left_truncated and window_days < 20) then untraded_count::utinyint end as untraded_days_20d,
    case when valid_limit then up_limit end as up_limit,
    case when valid_limit then down_limit end as down_limit,
    -- 触板使用绝对相等容差；无成交或无有效限价时统一保留未知。
    case when has_trade and valid_limit then abs(close - up_limit) <= 1e-6 end as is_up_limit,
    case when has_trade and valid_limit then abs(close - down_limit) <= 1e-6 end as is_down_limit,
    case when has_trade and valid_limit then abs(low - up_limit) <= 1e-6 end as is_one_word_up,
    case when has_trade and valid_limit then abs(high - down_limit) <= 1e-6 end as is_one_word_down,
    case when has_trade and valid_limit then abs(open - up_limit) <= 1e-6 end as is_open_up_limit,
    case when has_trade and valid_limit then abs(open - down_limit) <= 1e-6 end as is_open_down_limit,
    case when has_trade and valid_limit then abs(high - up_limit) <= 1e-6 end as is_touch_up_limit,
    case when has_trade and valid_limit then abs(low - down_limit) <= 1e-6 end as is_touch_down_limit,
    list_date, days_since_list, listed_trade_days,
    -- 冻结三分支：精确交易日数、120 自然日旧股判断、跨日历左界未知。
    case when listed_trade_days is not null then listed_trade_days <= 60
         when days_since_list >= 120 then false end as is_new_stock_60d,
    is_st
from rolled
order by trade_date, ts_code
