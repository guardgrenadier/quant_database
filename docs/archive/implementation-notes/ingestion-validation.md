# Ingestion 实现与验收历史

本文依据[综合实现 §8](../originals/docs/design/ingestion_v3.2_implementation.md)、[Meta Spec](../originals/docs/design/meta_audit_lifecycle_spec.md)、[质量处置 Spec](../originals/docs/design/ingestion_quality_disposition_spec.md)及各 Dataset 专稿。原文自述的测试、独立库与生产记录是历史，不是本次运行；本轮没有运行项目代码、dbt 或测试。旧 `stock_basic` 真实 walkthrough 长期缺失而跳过，不能用其他夹具冒充。

## 统一内核与日频切片

2026-10-18 统一验收修订的记录称重放了 31 份已保存日历／停牌响应，9 次 Runner 流程与修订前数据逐列一致；这是无新供应商请求的离线重放，股票旧样本未复验。Meta 中断收尾、明细 60／365 天、异常归因的历史测试范围见[原 Spec §6–7](../originals/docs/design/meta_audit_lifecycle_spec.md)，不把其测试结果当本轮检查。

10-21–11-02 的各切片分别记录真实信封重放、独立库实时 CLI、重跑和明确离线故障注入：

- [ST](../originals/docs/design/stock_st_ingestion_proposal.md)、[指数快照](../originals/docs/design/index_basic_ingestion_proposal.md)、[申万归属](../originals/docs/design/index_member_all_ingestion_proposal.md)、[北交所映射](../originals/docs/design/bse_mapping_ingestion_proposal.md)各自的完整快照／日集合验证；指数基础的早期全量方案被 10-22 修订，793 是当时样本。
- [股票日线](../originals/docs/design/stock_daily_ingestion_proposal.md)、[指数日线](../originals/docs/design/index_daily_ingestion_proposal.md)、[每日指标](../originals/docs/design/daily_basic_ingestion_proposal.md)、[因子](../originals/docs/design/adj_factor_ingestion_proposal.md)、[涨跌停](../originals/docs/design/stk_limit_ingestion_proposal.md)的分页、零行和失败保护；指数最初四代码真实小范围与后续完整 universe 单日批量验收是两次不同范围。
- [银河权重](../originals/docs/design/index_weight_ingestion_proposal.md)在独立库验证五指数单日；单指数失败为明确无 HTTP 注入，未证明全历史覆盖。

各专稿与对应 `docs/research/*summary*.json` 保存 Run、样本、结果及哈希；本轮核查指定摘要的顶层结构，未逐请求或原响应复验。11-12 质量处置的 211 Unit／330 记录先在独立库离线重放，生产后续结果见[日频状态](../../status/daily-gaps.md)，旧失败审计未被改写。

以下按当时报告分离真实链路和故障注入，数字只限定对应样本：

| 切片及日期 | 当时记录的验证范围与限制 |
|---|---|
| 日历，10-16 | 独立库真实请求 2010–2026，共 6,209 自然日；未来日期告警，不能据此保证未来安排终态。统一验收修订后以保存响应离线重放，非重新请求。 |
| ST，10-21 | 正式链路及既有真实信封重放的范围见 [ST 专稿](../originals/docs/design/stock_st_ingestion_proposal.md) §4；历史零行和当日更新限制不由小样本消除。 |
| 指数基础，10-21／22 | 10-21 为早期方案；简化后独立库两次各 25 个真实请求、793 行，重跑不累加，缺宽基、申万空集和请求失败为离线注入。早期全量方案不能当作当前 Scope。 |
| 股票／指数日线，10-22 | 独立库股票两日 11,131 行、指数四代码两日 6 行及两个零行版本；随后单日完整 universe 批量样本 Raw 463 行、发布 438 行、355 个零行版本。前者不是 793 代码的实时全量验收。 |
| 涨跌停，10-29 | 独立库两次各 11,308 行，零下限告警；完整空集合为离线注入。普通字段 NULL／零值政策冲突仍以 [stk_limit 契约](../../contracts/datasets/stk_limit.md)说明。 |
| 每日指标与复权因子，10-30 | daily_basic 两次各 11,140 行，完整零行及后页失败为离线注入；adj_factor 两次各 11,161 行，另重放六组已保存真实信封，修订及失败用明确注入检验。 |
| 申万归属，11-02 | 独立库两次各九次请求、7,928 行；空历史组、分页失败与闭区间迁移边界由独立实验验证。 |
| 银河权重，11-02 | 独立库真实单日五指数两次各 2,650 行；单指数失败在副本离线注入，不能扩大为全历史实时验收。 |
| 通用质量处置，11-12 | 独立库重放 212 份保存证据，211 Unit 发布 654,204 行、330 条处置；没有本次网络请求，且驱动只捕获实际 Raw／Candidate，不等同完整 walkthrough。 |

历史原文中测试与环境检查的通过数只表示各报告所述时点；原始响应和当时临时库是否仍存在，本次不据摘要推断。

## 分钟切片与质量修订

[分钟提案 §13](../originals/docs/design/stock_1min_ingestion_proposal.md)记录 10-27 独立库全市场 Pilot：并发 2／4 各 5,555 Unit、1,339,379 行；当时 stock_basic 两次真实请求失败，使用已发布快照夹具，其余上游真实取得。11-04 的补取真实样本及 11-06 子集修复、[本地源 §10](../originals/docs/design/stock_1min_local_parquet_contract.md)中的独立／生产阶段应分别读取，不能用 Pilot 证明全历史或把历史测试称为当前通过。

[分钟零额 Spec §7–9](../originals/docs/design/stock_1min_quality_disposition_spec.md)记录独立库真实证据离线重放；后来[冷修复历史](../backfills/cold-amount-repair-20261126.md)是 35 个目标的生产成功路径，故障注入只在独立测试库。政策中的 U1、U2 局部争点按相应 Dataset 契约保留，不在验收历史中裁决。
