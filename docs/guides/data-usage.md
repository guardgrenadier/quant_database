# 研究数据使用

研究前先确认目标 Dataset、业务日期和 Unit 的 Coverage，再检查所需字段是否可用；有行、无行和成功状态是不同问题。[日频状态](../status/daily-gaps.md)与[分钟状态](../status/minute-gaps.md)是各自 2026-11-27 的历史快照，不是实时查询结果。查询需与 ingestion、dbt 和维护错开访问同一数据库；本页示例未在本轮执行。

## 查询与缺失

`canonical` 提供已发布事实，例如 `canonical.stock_daily`、`canonical.adj_factor` 和只读逻辑 View `canonical.stock_1min`；需要后复权价格与申万行业代码时读取[日线研究面板 View](../contracts/serving/stock_daily_panel.md)，需要连续参考价时读取[分钟参考价 View](../contracts/serving/stock_1min_with_reference.md)。dbt 环境与构建见 [dbt 入口](../../dbt/README.md)。

```sql
SELECT dataset, unit_key, status, publication_id
FROM meta.coverage
WHERE dataset = 'suspend_daily' AND unit_key = '2026-10-30';

SELECT ts_code, trade_date, close, adj_factor, close_hfq, sw_l1_code, sw_l2_code, sw_l3_code
FROM serving.stock_daily_panel
WHERE trade_date = DATE '2026-10-30';
```

Unit 格式和粒度依 Dataset 而异；上例停复牌是全市场日期，分钟是股票日，指数日线是代码日。成功 Coverage 加完整交付且该 Dataset 允许零行时，空集合可代表成功发布；稀疏停复牌某证券无行仅表示供应商未报告事件，不证明可交易。未执行无 Coverage、UNKNOWN 无法确定范围、FAILED 本次失败、合法空发布是不同情形。失败的修订可保留旧成功 Coverage 和事实，需同时看本次 Run，不能只看旧指针。PUBLISHED 只表示满足约定交付和验收，不保证现实绝无遗漏或当日终态。

## 日终交易状态

[交易状态 Table](../contracts/serving/stock_trading_status.md)覆盖在市证券日网格，停牌无日线时也可直接查询。上游修订后须 `dbt build` 才刷新；这是日终研究结果，开盘／触板和限价有效性也可能使用全天行情，不能作为当日开盘时已知的输入。

保留所有日线时使用 `LEFT JOIN`；只纳入状态网格时按需用 `INNER JOIN`。北交所开市前挂牌日线等网格外记录没有状态，三值状态的 NULL 保留未知：

```sql
SELECT p.ts_code, p.trade_date, p.close, s.trade_status, s.is_st,
       s.is_suspended_20d, s.is_new_stock_60d
FROM serving.stock_daily_panel AS p
LEFT JOIN serving.stock_trading_status AS s USING (ts_code, trade_date)
WHERE p.trade_date = DATE '2026-12-03';
```

## 分钟和量额

[分钟契约](../contracts/datasets/stock_1min.md)区分 `TRADED` 实际成交、`NO_TRADE` 构造的无成交槽位、`SUSPENDED` 已确定不可交易；NO_TRADE 不单独证明连续可撮合。09:25 是可选开盘竞价；银河 09:30 的 OHLC 可能包含竞价影响，量额为扣减竞价后的连续竞价净额，不能假定其与 OHLC 描述同一组成交。本地源不重复扣减；源文件未报告的行被补成 NO_TRADE 的剩余风险见[本地源契约](../contracts/sources/local-minute-parquet.md)。

含 `TRADED + amount IS NULL` 的股票日，完整成交额和依赖它的 VWAP 必须未知。以下以股数为分母，在数据满足目标 Unit 覆盖的前提下显式传播未知，且零成交量不计算 VWAP：

```sql
WITH daily AS (
  SELECT ts_code, trade_date, sum(volume) AS volume,
         CASE WHEN count(*) FILTER (WHERE status = 'TRADED' AND amount IS NULL) > 0
              THEN NULL ELSE sum(amount) END AS amount
  FROM canonical.stock_1min
  WHERE trade_date = DATE '2026-10-30'
  GROUP BY ts_code, trade_date
)
SELECT ts_code, trade_date, volume, amount,
       CASE WHEN amount IS NULL OR volume = 0 THEN NULL ELSE amount / volume END AS vwap
FROM daily;
```

普通 `sum(amount)` 会忽略 NULL，得到的部分和不能称完整日金额；对缺失或失败 Unit，聚合也不能凭已有行证明完整。参考价 View 原样保留 amount，使用当前日线初值和当日已发生的成交价，不固定历史版本。

[五分钟行情](../contracts/serving/stock_5min.md)提供每个已发布分钟证券日固定 48 根的包络与特征，由 `minute-5min sync` 按日维护。读取前用 `minute-5min verify` 确认与当前上游版本同步；它不随普通 View 查询或 `dbt build` 自动刷新。直接扫描 Parquet 时，目录恢复 `trade_date`，并按契约派生 `reference_price/vwap`。需要固定训练样本时，在同步完成后读取，单日原子替换不等于多日快照。

## 修订、身份与字段

日线和分钟价格未复权。[原始复权因子](../contracts/datasets/adj_factor.md)按源值保存；采用基准 b 的前复权可表达为 `P(t) * A(t) / A(b)`，基准变化会改变结果，即使旧日期原始因子未改；缺因子不能默认为 1。显式重跑会修订目标范围，Publication 是成功版本和范围的记录，不是可恢复的历史行镜像。行业 View 使用当前归属历史，缺归属保留 NULL；当前股票快照的名称、属性和上市日期不构成历史 PIT，北交所代码统一规则也不等于永久证券 ID。

[涨跌停契约](../contracts/datasets/stk_limit.md)的 U1 尚待决定：通用质量 Spec 的宽泛原始 NULL／部分零值阻断表述，与专稿逐字段允许普通昨收 NULL／0 和零下限并告警之间存在冲突；代码是实现观察，不裁决政策。不要把 NULL 或零推断为无限制。分钟 U2 同样待决：质量 Spec 排除需要竞价扣减的零额，当前实现排除所有 09:30；无 925 且无需扣减时的政策范围尚未确认。其他严格质量条件和消费时未知传播仍适用，详见对应契约。

依据：[核心架构](../archive/originals/docs/design/core_design.md)三、六，[分钟质量 Spec](../archive/originals/docs/design/stock_1min_quality_disposition_spec.md) §6，[质量处置 Spec](../archive/originals/docs/design/ingestion_quality_disposition_spec.md) §8，[分钟提案](../archive/originals/docs/design/stock_1min_ingestion_proposal.md) §4、7.4 和[复权提案](../archive/originals/docs/design/adj_factor_ingestion_proposal.md) §1、5。示例只说明方法，不代表本次实测结果。
