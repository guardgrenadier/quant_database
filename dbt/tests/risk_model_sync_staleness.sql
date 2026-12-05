{{ config(severity='warn') }}

{% if execute %}
    {% set initialized = run_query("select count(*) from information_schema.tables where table_schema='storage' and table_name='risk_model_day'").rows[0][0] %}
{% else %}
    {% set initialized = 0 %}
{% endif %}

{% if initialized %}
-- 仅在风险模型已初始化的库运行，不让独立 Serving 夹具新增业务依赖。
with sources as (
    {{ risk_source_fingerprints() }}
), available as (
    select * from sources where rn>=275 and source_fingerprint is not null
), bounds as (
    select max(trade_date) max_day from storage.risk_model_day
), missing_or_stale as (
    select s.trade_date,case
        when d.trade_date is null then 'MISSING_HISTORICAL'
        else 'STALE_FINGERPRINT' end as reason
    from available s cross join bounds b left join storage.risk_model_day d using(trade_date)
    where s.trade_date<=b.max_day and (d.trade_date is null or d.source_fingerprint<>s.source_fingerprint)
), unavailable as (
    select d.trade_date,'UPSTREAM_UNAVAILABLE' as reason
    from storage.risk_model_day d left join available s using(trade_date)
    where s.trade_date is null
), tail as (
    select s.trade_date,row_number() over(order by s.trade_date desc) tail_rank
    from available s cross join bounds b
    where s.trade_date>coalesce(b.max_day,date '-infinity')
)
select * from missing_or_stale union all select * from unavailable
union all select trade_date,'TAIL_BEHIND' from tail
where tail_rank>{{ var('risk_sync_tail_grace_days',2) }}
{% else %}
select cast(null as date) trade_date,cast(null as varchar) reason where false
{% endif %}
