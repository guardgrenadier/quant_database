-- 阶段零先对齐北交所边界；只有真实成交参与 OHLC，未知成交额不被 SUM 忽略。
WITH aligned AS (
    SELECT * EXCLUDE (bar_time), bar_time AS original_time,
        CASE WHEN ends_with(ts_code, '.BJ') AND bar_time = TIME '11:30' THEN TIME '11:29'
             WHEN ends_with(ts_code, '.BJ') AND bar_time = TIME '15:00' THEN TIME '14:59'
             ELSE bar_time END AS bar_time
    FROM _five_minutes
), stage_zero AS (
    SELECT ts_code, bar_time,
        CASE WHEN count(*) FILTER (WHERE status = 'TRADED') > 0 THEN 'TRADED'
             WHEN count(*) FILTER (WHERE status = 'NO_TRADE') > 0 THEN 'NO_TRADE'
             ELSE 'SUSPENDED' END AS status,
        first(open ORDER BY original_time) FILTER (WHERE status = 'TRADED') AS open,
        max(high) FILTER (WHERE status = 'TRADED') AS high,
        min(low) FILTER (WHERE status = 'TRADED') AS low,
        last(close ORDER BY original_time) FILTER (WHERE status = 'TRADED') AS close,
        sum(volume)::BIGINT AS volume,
        CASE WHEN count(*) FILTER (WHERE status = 'TRADED' AND amount IS NULL) > 0
             THEN NULL ELSE sum(amount) END AS amount
    FROM aligned GROUP BY ts_code, bar_time
), priced AS (
    SELECT m.*, d.pre_close,
        coalesce(last_value(CASE WHEN status = 'TRADED' THEN close END IGNORE NULLS) OVER (
            PARTITION BY m.ts_code ORDER BY bar_time ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ), d.pre_close) AS ref_price
    FROM stage_zero m LEFT JOIN _five_pre_close d USING (ts_code)
), previous AS (
    SELECT *, lag(ref_price, 1, pre_close) OVER (PARTITION BY ts_code ORDER BY bar_time) AS prev_ref
    FROM priced
), stage_one AS (
    -- 有 09:25 时剥离其开盘跳空；无竞价成交时，连续时段的初始锚点仍为 pre_close。
    -- TWAP/RV 的资格在首槽合并之前固定，竞价成交不能使停牌分钟取得统计资格。
    SELECT *, bar_time >= TIME '09:30' AND status <> 'SUSPENDED' AS eligible,
        CASE WHEN status <> 'TRADED' THEN 0
             WHEN prev_ref IS NULL THEN NULL
             WHEN close > prev_ref THEN volume
             WHEN close < prev_ref THEN -volume ELSE 0 END AS signed_volume,
        CASE WHEN bar_time >= TIME '09:30' AND status <> 'SUSPENDED'
                  AND ref_price > 0 AND prev_ref > 0
             THEN ln(ref_price / prev_ref) END AS r_1m
    FROM previous
), stage_two AS (
    -- 首槽的包络、量额和成交计数合并竞价；统计量仍携带阶段一的资格和未知标记。
    SELECT ts_code, CASE WHEN bar_time = TIME '09:25' THEN TIME '09:30' ELSE bar_time END AS slot_time,
        CASE WHEN count(*) FILTER (WHERE status = 'TRADED') > 0 THEN 'TRADED'
             WHEN count(*) FILTER (WHERE status = 'NO_TRADE') > 0 THEN 'NO_TRADE'
             ELSE 'SUSPENDED' END AS status,
        first(open ORDER BY bar_time) FILTER (WHERE status = 'TRADED') AS open,
        max(high) FILTER (WHERE status = 'TRADED') AS high,
        min(low) FILTER (WHERE status = 'TRADED') AS low,
        last(close ORDER BY bar_time) FILTER (WHERE status = 'TRADED') AS close,
        last(ref_price ORDER BY bar_time) AS ref_price,
        sum(volume)::BIGINT AS volume,
        CASE WHEN count(*) FILTER (WHERE signed_volume IS NULL) > 0
             THEN NULL ELSE sum(signed_volume)::BIGINT END AS signed_volume,
        CASE WHEN count(*) FILTER (WHERE status = 'TRADED' AND amount IS NULL) > 0
             THEN NULL ELSE sum(amount) END AS amount,
        count(*) FILTER (WHERE eligible) AS eligible_count,
        count(*) FILTER (WHERE eligible AND ref_price IS NULL) AS unknown_ref_count,
        sum(ref_price) FILTER (WHERE eligible) AS ref_sum,
        count(*) FILTER (WHERE eligible AND r_1m IS NULL) AS unknown_return_count,
        sum(r_1m * r_1m) FILTER (WHERE eligible) AS rv_sum,
        sum(CASE WHEN r_1m > 0 THEN r_1m * r_1m ELSE 0 END) FILTER (WHERE eligible) AS rv_up_sum
    FROM stage_one GROUP BY ts_code, slot_time
), buckets AS (
    SELECT *, make_time(hour(slot_time), minute(slot_time) - minute(slot_time) % 5, 0) AS bar_time,
        minute(slot_time) % 5 AS slot_offset
    FROM stage_two
)
SELECT ts_code, bar_time,
    CASE WHEN count(*) FILTER (WHERE status = 'TRADED') > 0 THEN 'TRADED'
         WHEN count(*) FILTER (WHERE status = 'NO_TRADE') > 0 THEN 'NO_TRADE'
         ELSE 'SUSPENDED' END AS status,
    first(open ORDER BY slot_time) FILTER (WHERE status = 'TRADED') AS open,
    max(high) FILTER (WHERE status = 'TRADED') AS high,
    min(low) FILTER (WHERE status = 'TRADED') AS low,
    last(close ORDER BY slot_time) FILTER (WHERE status = 'TRADED') AS close,
    CASE WHEN count(*) FILTER (WHERE status = 'TRADED') = 0
         THEN last(ref_price ORDER BY slot_time) END AS non_traded_ref,
    CASE WHEN sum(eligible_count) = 0 OR sum(unknown_ref_count) > 0 THEN NULL
         ELSE round(sum(ref_sum) / sum(eligible_count), 4)::FLOAT END AS twap_1m,
    sum(volume)::BIGINT AS volume,
    CASE WHEN count(*) FILTER (WHERE signed_volume IS NULL) > 0
         THEN NULL ELSE sum(signed_volume)::BIGINT END AS signed_volume,
    CASE WHEN count(*) FILTER (WHERE status = 'TRADED' AND amount IS NULL) > 0
         THEN NULL ELSE sum(amount) END AS amount,
    CASE WHEN sum(eligible_count) = 0 OR sum(unknown_return_count) > 0 THEN NULL
         ELSE sum(rv_sum)::FLOAT END AS rv_1m,
    CASE WHEN sum(eligible_count) = 0 OR sum(unknown_return_count) > 0 THEN NULL
         ELSE sum(rv_up_sum)::FLOAT END AS rv_up_1m,
    (arg_max(slot_offset, high ORDER BY slot_offset) FILTER (WHERE status = 'TRADED')
        - arg_min(slot_offset, low ORDER BY slot_offset) FILTER (WHERE status = 'TRADED'))::TINYINT AS hl_order,
    (count(*) FILTER (WHERE status = 'TRADED'))::UTINYINT AS traded_bar_cnt
FROM buckets GROUP BY ts_code, bar_time ORDER BY ts_code, bar_time
