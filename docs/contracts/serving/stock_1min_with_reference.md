# 分钟行情与参考价

本文是 `serving.stock_1min_with_reference` 的输出契约。分钟事实由 [stock_1min Dataset](../datasets/stock_1min.md) 维护，当日日线由 [stock_daily Dataset](../datasets/stock_daily.md) 维护；本页只规定派生输出。

## 输入与输出

输入为逻辑 `canonical.stock_1min` 与当前发布的 `canonical.stock_daily`，按 `ts_code` 和 `trade_date` 左连接。输出保留分钟 Canonical 的十列 `ts_code, trade_date, bar_time, status, open, high, low, close, volume, amount`，并追加 `reference_price`；粒度仍为股票、交易日、分钟。十列原样输出，包括合法的 `amount=NULL`，不把未知金额转成零或部分总额。分钟状态、金额聚合及 U2 的未决边界见分钟 Dataset 契约。

## 参考价

按股票和交易日分区，按 `bar_time` 升序，取到当前行（含当前行）为止最近一次 `status='TRADED'` 的非空 `close`；未出现时回退到同股票、同日的 `stock_daily.pre_close`。当天日线无行或该值为空，且尚无可用成交收盘价时，参考价为 NULL。成交后非成交或停牌行可继承最近成交价；不使用未来成交向前反填，也不读取前一日 Canonical Unit。Canonical 不物化 `reference_price`。

例如当日初值为 10，首个成交 close 为 11，则成交前参考价为 10，成交行及随后的非成交行参考价为 11；若无初值，成交前为 NULL。参考价是估值辅助值，不能将非成交行解释为真实成交。

## 版本与查询

这是普通 View，查询使用当前发布的日线；日线 `pre_close` 修订可改变尚无当日成交价的派生结果。它不固定历史 publication，也不提供 PIT 快照或独立的 Serving 原子发布保证。分钟构造和验收使用当时固定的上游版本，与查询时动态使用当前日线的语义须区分。

窗口计算有成本，只有需要连续参考价时才选用此 View；普通分钟扫描可直接使用 Canonical。尽量提供直接的日期谓词，并依据[分钟存储规范](../../specs/minute-storage.md)理解冷热裁剪；历史小样本观察不构成所有查询的性能保证。dbt 环境与使用见 [dbt 入口](../../../dbt/README.md)。

## 依据

- [分钟接入提案](../../archive/originals/docs/design/stock_1min_ingestion_proposal.md) §4、§7.4、§10（2026-11-08 存储修订及后续质量修订）；[本地分钟契约](../../archive/originals/docs/design/stock_1min_local_parquet_contract.md) §6.3。
- [实施记录](../../archive/originals/docs/design/ingestion_v3.2_implementation.md) §十、[冷热存储规范原文](../../archive/originals/docs/design/stock_1min_cold_hot_storage_spec.md) §4.4。
- [模型 SQL](../../../dbt/models/stock_1min_with_reference.sql)、[模型字段与检查](../../../dbt/models/schema.yml)、[Serving 测试源码](../../../tests/test_dbt_serving.py)；以上为静态核读，本轮未执行 dbt 或测试。
