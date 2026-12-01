# 0004：物理键、分钟时间与参考价位置

**发生时期：** 2026-11-08 确认修订、11-09 重建及后续验证；**补写：2026-11-30**。本页整理历史证据，当前语义分别由[分钟 Dataset](../contracts/datasets/stock_1min.md)、[参考价 Serving](../contracts/serving/stock_1min_with_reference.md)和[分钟存储](../specs/minute-storage.md)维护。

## 已记录调整

[实施说明开头](../archive/originals/docs/design/ingestion_v3.2_implementation.md)和[分钟提案](../archive/originals/docs/design/stock_1min_ingestion_proposal.md)记录：`stock_1min`、`stock_daily`、`daily_basic`、`adj_factor`、`stk_limit`、`index_daily` 不再物化 PRIMARY KEY／ART，逻辑键和 Dataset 唯一性验收仍保留，其他 Canonical 与 Meta 约束不因此改变。分钟 Canonical 改为十列，`bar_time` 为 TIME，`reference_price` 不再物化，转由 Serving View 按需派生。旧结构权威库需完整重建，不能通过初始化假装迁移。

此前分钟网格设计曾物化参考价；当前按股票日、时间顺序用 TRADED close 和当前已发布 `stock_daily.pre_close` 派生。无当日日线行时初值为 NULL，不跨日继承；查询当前 View 的日线修订可改变结果，不固定历史 Publication，也不是 PIT。原实现说明明确指出，只有需要连续参考价的查询才使用该 View，以免普通分钟扫描承担窗口重算。

## 已有证据与限制

[历史回填计划](../archive/originals/docs/operations/historical_backfill_plan_20261103.md)明确标注旧 ART＋reference_price＋TIME_NS 结构下的容量估算在修订后失效，后续应按新 Schema 实测并计入恢复点；它支持容量问题的存在，但不能单独证明所有变更的原始动机。[11-10 续跑记录](../archive/originals/docs/operations/daily_backfill_rebuilt_resume_20261110.md)记载 11-09 重建后的新基线；其中行业 Serving 的等价 JOIN 表达式调整是另一个性能实现记录，不是分钟参考价决策的批准依据。

静态 [分钟 DDL](../../src/quant_data/datasets/stock_1min.sql)与[参考价 SQL](../../dbt/models/stock_1min_with_reference.sql)可对照现行字段与派生行为；旧 `dbt/README.md` 可在固定 Git 版本 `deacfbf965dc2a222804dc3e640c71013f3e486d` 查阅，不依赖后续可能重写的入口。本次未运行 dbt、读取生产或重做当时验收。

## 缺失的历史理由

原文自述用户确认了 11-08 修订，但本轮所读材料不足以还原 TIME 与参考价位置调整的完整原始讨论、逐项成本比较或独立批准链；不从当前 SQL 反推当时的全部理由。事后可观察到，按需 View 将窗口计算放到消费时并使普通读取不必计算，但这不证明它是全部历史动机。缺证不改变已记录的当前规则地位。
