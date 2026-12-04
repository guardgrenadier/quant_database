{% macro require_published_serving_sources() %}
    {% set daily = source('canonical', 'stock_daily') %}
    {% set calendar = source('canonical', 'trade_calendar') %}
    {% set coverage = source('meta', 'coverage') %}
    {% if execute %}
        {% set query %}
            with bounds as (
                select min(trade_date) as first_day, max(trade_date) as last_day from {{ daily }}
            ), required as (
                -- 共享快照门禁同时服务日线面板与交易状态表，不自动获取上游。
                select dataset, 'SNAPSHOT' as unit_key
                from (values ('stock_basic'), ('bse_mapping'), ('index_member_all')) as s(dataset)
                union
                -- 前置日历须逐自然日发布，不能仅靠日期端点推断连续性。
                select 'trade_calendar', 'SSE:' || strftime(d.day, '%Y-%m-%d')
                from bounds as b
                cross join generate_series(
                    least((select min(cal_date) from {{ calendar }}), b.first_day),
                    b.last_day, interval 1 day
                ) as d(day)
                union
                -- 五张日频表仅要求状态网格内开市日，不要求前置日历区间的行情。
                select s.dataset, strftime(c.cal_date, '%Y-%m-%d')
                from {{ calendar }} as c
                cross join bounds as b
                cross join (values ('stock_daily'), ('adj_factor'), ('suspend_daily'), ('stk_limit'), ('stock_st')) as s(dataset)
                where c.exchange = 'SSE' and c.is_open and c.cal_date between b.first_day and b.last_day
                {% for dataset in ['stock_daily', 'adj_factor', 'suspend_daily', 'stk_limit', 'stock_st'] %}
                union
                -- 业务表自身日期也须登记成功版本，包括网格区间外的已存事实。
                select distinct '{{ dataset }}', strftime(trade_date, '%Y-%m-%d')
                from {{ source('canonical', dataset) }}
                {% endfor %}
                {% for dataset in ['stock_daily', 'adj_factor'] %}
                union
                -- 沿用已有成功日要求，不能从空业务表推断 Dataset 已接入。
                select '{{ dataset }}', '<no published day>'
                where not exists (
                    select 1 from {{ coverage }}
                    where dataset = '{{ dataset }}' and status = 'PUBLISHED' and publication_id is not null
                )
                {% endfor %}
            ), missing as (
                select r.dataset, r.unit_key
                from required as r
                left join {{ coverage }} as c
                    on r.dataset = c.dataset and r.unit_key = c.unit_key
                    and c.status = 'PUBLISHED' and c.publication_id is not null
                where c.dataset is null
                union all
                -- 成功 Coverage 下也须有日历事实，缺行不能静默缩短网格。
                select 'trade_calendar', r.unit_key
                from required as r
                left join {{ calendar }} as c
                    on c.exchange = 'SSE' and r.unit_key = 'SSE:' || strftime(c.cal_date, '%Y-%m-%d')
                where r.dataset = 'trade_calendar' and c.cal_date is null
            )
            select dataset, count(distinct unit_key) as missing_units, min(unit_key) as example_unit
            from missing group by dataset
        {% endset %}
        {% set missing = run_query(query) %}
        {% if missing | length %}
            {{ exceptions.raise_compiler_error('Upstream data not published: ' ~ missing.rows | list) }}
        {% endif %}
    {% endif %}
    -- 只读门禁，不能创建成功元数据或触发供应商请求。
    select 1
{% endmacro %}
