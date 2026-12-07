{% macro risk_source_fingerprints() %}
WITH rel_cov AS MATERIALIZED (
    -- 单次下推过滤掉千万级分钟与指数 Coverage，消除后续多次扫描及 OR 块嵌套循环连接。
    SELECT dataset, unit_key, publication_id
    FROM meta.coverage
    WHERE status='PUBLISHED' AND publication_id IS NOT NULL
        AND dataset IN ('stock_basic','index_member_all','trade_calendar',
                        'stock_daily','daily_basic','stock_st','suspend_daily')
), bounds AS (
    SELECT
        (SELECT min(trade_date) FROM canonical.stock_daily) AS first_day,
        (SELECT max(trade_date) FROM canonical.stock_daily) AS last_day,
        (SELECT min(cal_date) FROM canonical.trade_calendar WHERE exchange='SSE') AS first_cal
), natural_days AS (
    SELECT d.day::DATE AS day,
        c.cal_date IS NOT NULL AND v.publication_id IS NOT NULL AS ready
    FROM bounds b, generate_series(b.first_cal, b.last_day, INTERVAL 1 DAY) d(day)
    LEFT JOIN canonical.trade_calendar c ON c.exchange='SSE' AND c.cal_date=d.day::DATE
    LEFT JOIN rel_cov v ON v.dataset='trade_calendar'
        AND v.unit_key='SSE:' || d.day::DATE::VARCHAR
    WHERE b.first_cal IS NOT NULL AND b.last_day IS NOT NULL
), calendar_ready AS (
    -- 前置及目标日历必须逐自然日成功，不能由日期端点猜测完整性。
    SELECT day, bool_and(ready) OVER (ORDER BY day ROWS UNBOUNDED PRECEDING) AS ready
    FROM natural_days
), all_open AS (
    SELECT cal_date AS trade_date, row_number() OVER (ORDER BY cal_date) AS cal_idx
    FROM canonical.trade_calendar, bounds
    WHERE exchange='SSE' AND is_open AND cal_date<=last_day
), grid AS (
    SELECT *, row_number() OVER (ORDER BY trade_date) AS rn FROM all_open, bounds
    WHERE trade_date>=first_day
), snapshot_ready AS (
    SELECT count(DISTINCT dataset)=2 AS ready FROM rel_cov
    WHERE dataset IN ('stock_basic','index_member_all') AND unit_key='SNAPSHOT'
), intervals AS (
    -- 行业 out_date 仍含当日，证券 delist_date 已是首个不在市日，统一表达退出生效日。
    SELECT i.in_date AS start_day, i.out_date+1 AS exit_day,
        sha256(i.ts_code || ':' || i.l1_code) AS token
    FROM canonical.index_member_all i JOIN canonical.stock_basic b USING(ts_code)
    WHERE b.exchange IN ('SSE','SZSE')
    UNION ALL
    SELECT list_date, delist_date, sha256(ts_code || ':' || exchange || ':' || list_date::VARCHAR)
    FROM canonical.stock_basic WHERE exchange IN ('SSE','SZSE') AND list_date IS NOT NULL
), events AS (
    SELECT start_day AS day, token FROM intervals
    UNION ALL SELECT exit_day, token FROM intervals WHERE exit_day IS NOT NULL
), points AS (
    SELECT day, ('0x'||substr(token,1,16))::UBIGINT h0,
        ('0x'||substr(token,17,16))::UBIGINT h1,
        ('0x'||substr(token,33,16))::UBIGINT h2,
        ('0x'||substr(token,49,16))::UBIGINT h3 FROM events
    UNION ALL SELECT trade_date,0::UBIGINT,0::UBIGINT,0::UBIGINT,0::UBIGINT FROM grid
), grouped AS (
    SELECT day, bit_xor(h0) h0,bit_xor(h1) h1,bit_xor(h2) h2,bit_xor(h3) h3
    FROM points GROUP BY day
), prefixes AS (
    SELECT day, bit_xor(h0) OVER w h0,bit_xor(h1) OVER w h1,
        bit_xor(h2) OVER w h2,bit_xor(h3) OVER w h3
    FROM grouped WINDOW w AS (ORDER BY day ROWS UNBOUNDED PRECEDING)
), daily_cov AS (
    -- 先把日历 SSE:YYYY-MM-DD 归一为纯日期键，保证与 grid 的连接走纯等值 Hash Join。
    SELECT
        CASE WHEN dataset='trade_calendar' THEN substr(unit_key,5) ELSE unit_key END AS day_key,
        dataset, publication_id
    FROM rel_cov
    WHERE dataset IN ('stock_daily','daily_basic','stock_st','suspend_daily')
       OR (dataset='trade_calendar' AND starts_with(unit_key,'SSE:'))
), publications AS (
    SELECT day_key, count(DISTINCT dataset)=5 AS ready,
        string_agg(dataset || ':' || publication_id::VARCHAR, chr(10) ORDER BY dataset) ids
    FROM daily_cov
    GROUP BY day_key
), daily AS (
    SELECT g.trade_date,g.rn,g.cal_idx,
        coalesce(p.ready,FALSE) AND cr.ready AND s.ready AS upstream_ok,
        sha256('RISK_CNE5_SW1_V1' || ':' || g.trade_date::VARCHAR || ':' || g.cal_idx::VARCHAR
            || ':' || g.rn::VARCHAR || ':' || coalesce(p.ids,'') || ':' || h0::VARCHAR
            || ':' || h1::VARCHAR || ':' || h2::VARCHAR || ':' || h3::VARCHAR) token
    FROM grid g JOIN prefixes x ON g.trade_date=x.day
    LEFT JOIN publications p ON p.day_key=g.trade_date::VARCHAR
    JOIN calendar_ready cr ON cr.day=g.trade_date
    CROSS JOIN snapshot_ready s
), hashed AS (
    SELECT *, ('0x'||substr(token,1,16))::UBIGINT h0,('0x'||substr(token,17,16))::UBIGINT h1,
        ('0x'||substr(token,33,16))::UBIGINT h2,('0x'||substr(token,49,16))::UBIGINT h3
    FROM daily
)
SELECT trade_date,rn,cal_idx,upstream_ok,
    CASE WHEN count(*) OVER w=275 AND bool_and(upstream_ok) OVER w THEN
        lpad(hex(bit_xor(h0) OVER w),16,'0') || lpad(hex(bit_xor(h1) OVER w),16,'0') ||
        lpad(hex(bit_xor(h2) OVER w),16,'0') || lpad(hex(bit_xor(h3) OVER w),16,'0') END source_fingerprint
FROM hashed WINDOW w AS (ORDER BY rn ROWS BETWEEN 274 PRECEDING AND CURRENT ROW)
ORDER BY trade_date
{% endmacro %}
