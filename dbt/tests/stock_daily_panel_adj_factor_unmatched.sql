{{ config(severity='warn') }}

-- 个股在少数历史日期（如北交所挂牌上市前）可能缺少源复权因子：逐行告警诊断，不填 1、不前向填充。
select ts_code, trade_date
from {{ ref('stock_daily_panel') }}
where adj_factor is null
