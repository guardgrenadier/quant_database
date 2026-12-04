-- depends_on: {{ ref('stock_trading_status') }}
-- 逐原业务键检查归一化冲突，S 与 R 并存合法；不能用证券日聚合掩盖双码重叠。
with normalized as (
    {% for dataset in ['suspend_daily', 'stk_limit', 'stock_st'] %}
    select '{{ dataset }}' as dataset, coalesce(m.n_code, r.ts_code) as ts_code, r.trade_date,
        {% if dataset == 'suspend_daily' %}r.suspend_type{% else %}null::varchar{% endif %} as suspend_type
    from {{ source('canonical', dataset) }} as r
    left join {{ source('canonical', 'bse_mapping') }} as m on r.ts_code = m.o_code
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
)
select dataset, ts_code, trade_date, suspend_type, count(*) as rows_per_key
from normalized group by dataset, ts_code, trade_date, suspend_type having count(*) > 1
