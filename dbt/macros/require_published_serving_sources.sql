{% macro require_published_serving_sources() %}
    {#
      Serving 构建前统一 Coverage 门禁：
      - 申万行业快照（index_member_all / SNAPSHOT）必须已成功发布；
      - 日线实际涉及的每个业务日期在 stock_daily 与 adj_factor 下均须有成功发布，
        防止将未接入或失败日期的缺因子/缺分类误渲染为合法 NULL；
      - adj_factor 自身涉及的每个业务日期也须有成功发布，且 stock_daily 与 adj_factor 均至少有一个成功日。
    #}
    {% set daily = source('canonical', 'stock_daily') %}
    {% set adj = source('canonical', 'adj_factor') %}
    {% set coverage = source('meta', 'coverage') %}
    {% if execute %}
        {% set query %}
            with required as (
                select 'index_member_all' as dataset, 'SNAPSHOT' as unit_key
                union all
                select distinct 'stock_daily', strftime(trade_date, '%Y-%m-%d')
                from {{ daily }}
                union all
                -- 日线涉及的每个交易日均须有已发布的 adj_factor Coverage，不能把未抓因子日当成合法缺因子。
                select distinct 'adj_factor', strftime(trade_date, '%Y-%m-%d')
                from {{ daily }}
                union all
                -- 防止 adj_factor 表内混入未登记成功 Coverage 的业务日期。
                select distinct 'adj_factor', strftime(trade_date, '%Y-%m-%d')
                from {{ adj }}
                union all
                -- 空业务表也必须已接入，不能从零行结果反推上游成功。
                select 'stock_daily', '<no published day>'
                where not exists (
                    select 1 from {{ coverage }}
                    where dataset = 'stock_daily' and status = 'PUBLISHED' and publication_id is not null
                )
                union all
                select 'adj_factor', '<no published day>'
                where not exists (
                    select 1 from {{ coverage }}
                    where dataset = 'adj_factor' and status = 'PUBLISHED' and publication_id is not null
                )
            )
            select r.dataset, count(*) as missing_units, min(r.unit_key) as example_unit
            from required as r
            left join {{ coverage }} as c
                on r.dataset = c.dataset and r.unit_key = c.unit_key
                and c.status = 'PUBLISHED' and c.publication_id is not null
            where c.dataset is null
            group by r.dataset
        {% endset %}
        {% set missing = run_query(query) %}
        {% if missing | length %}
            {{ exceptions.raise_compiler_error('Upstream data not published: ' ~ missing.rows | list) }}
        {% endif %}
    {% endif %}
    -- Hook 只检查已有发布，不写 Canonical/Meta，不自动运行上游。
    select 1
{% endmacro %}
