# 非分钟数据覆盖与缺口快照

**快照时间：2026-11-27 11:35:05.432483 +08:00；追新截止已收盘的 2026-11-26。** 本页整理[原只读报告及附件](../../data/reports/daily_gap_status_20261127/README.md)，不是本轮重新访问生产或更新日期后的核查。历史普查从 2013-01-01 起；13 个非分钟 Dataset 的粒度不同，不能把日期 Unit、指数代码日和证券记录数混成交易日数。

**后续定向更新（2026-12-04）：** SSE 日历已向前补齐至 `2010-01-01`，当前逐日覆盖结果见[生产状态](production.md)及[实施记录](../archive/backfills/trade-calendar-2010-2012-20261204.md)。下文 11-27 的 5,113 日日历统计保留为历史事实，不代表补齐后的当前日历；本次未重做其他 Dataset 的缺口普查。

## 七项主日频

| Dataset | 成功 Unit | Canonical 行 | 成功业务日终点 | 已覆盖历史内部 FAILED／UNKNOWN 或漏登记 |
|---|---:|---:|---|---:|
| suspend_daily | 3,369 | 412,186 | 2026-11-19 | 0 |
| stock_daily | 3,369 | 13,101,056 | 2026-11-19 | 0 |
| stock_st | 3,355 | 399,367 | 2026-10-30 | 0 |
| daily_basic | 3,355 | 12,932,375 | 2026-10-30 | 0 |
| adj_factor | 3,355 | 13,599,719 | 2026-10-30 | 0 |
| stk_limit | 3,355 | 13,376,428 | 2026-10-30 | 0 |
| index_daily | 2,660,515 | 1,772,320 | 2026-10-30 | 0 |

原报告依据当时正式 Scope、成功日历及当前指数快照核查，并报告成功指针及行数对账通过；这是项目发布覆盖，不证明供应商逐证券无遗漏。指数成功代码日中 888,195 个是合法零行版本，只表示本次未报告行情。停复牌稀疏事件也不是完整持续非交易状态库。

截至 11-26，未执行尾部共 **15,153 Dataset/Unit**：suspend_daily 和 stock_daily 各 5 日（11-20 至 11-26）；stock_st、daily_basic、adj_factor、stk_limit 各 19 日，index_daily 为 793 指数 × 19 日＝15,067 代码日（均 11-02 至 11-26）。其中 86 个为全市场日期 Unit；这些范围没有请求或失败记录，不能算作历史执行失败。11-27 日内另有 6 个全市场日期和 793 个指数代码日候选，不含在截止 26 日的尾部内；权重是独立延迟轨。详见[未登记日期](../../data/reports/daily_gap_status_20261127/unregistered_days.csv)与[Scope 明细](../../data/reports/daily_gap_status_20261127/unregistered_scope_units.csv)，指数快照刷新后须重算。

## 历史失败与已发布质量残余

原报告按 Dataset／Unit 去重得到 32,516 个曾失败 Unit，其中 32,511 在该快照已发布、5 个仍失败；旧失败 Run 和错误审计不因新发布而消失。2024 年 index_daily 的 32,298 个旧失败均已发布，其中 14,910 个为合法零行，不能说找回了同数实际行情。[历史失败明细](../../data/reports/daily_gap_status_20261127/historical_failed_units.csv)可区分当前 Coverage 与旧尝试。

[2026-11-12 旧基线](../archive/originals/data/reports/daily_failure_units_20261112T111028+0800/README.md)的 211 个延期／失败 Unit，到本快照全部 PUBLISHED；[恢复对照](../../data/reports/daily_gap_status_20261127/original_211_resolution.csv)保留旧状态及新版本。这不表示缺失真值已补回：成功 Publication 中 330 条证券日记录、810 个字段值仍未知，分别是 stock_daily 的 206 日／236 行／708 个 `pre_close/change/pct_chg`，daily_basic 的 1 日／90 行 `close`，stk_limit 的 4 日／4 行／12 个三价字段。后三者的三零组置 NULL 不表示无限制。[处置明细](../../data/reports/daily_gap_status_20261127/published_quality_records.csv)记录政策和 before／after；330 不是全库所有合法 NULL 的总数。

## 指数权重及参考数据

**指数权重生产初始化更新（2026-12-06）：** 2013 年起至各指数已确认可用边界的 16,629 个候选 Unit 已全部执行：16,199 个 PUBLISHED、8,383,600 行，剩余 430 个 FAILED 全部为中证1000 `2014-10-20` 前的 `-76`；无未登记或 UNKNOWN。权重和下限经用户确认调整为 99.5，44 个辅助字段缺失／零权重占位 Unit 已按确认政策补发并逐字段核对。详见[生产上线验收](../archive/implementation-notes/index-weight-production-20261206.md)。下述 11-27 的 0 行统计仅保留为历史快照。

**指数权重源定向更新（2026-12-04）：** 已重新执行银河单指数单日只读请求。五指数 `2026-10-30` 仍全部为 `-76 / 0 行`，最近已收盘的 `2026-12-03` 也全部为空；最新确认可用日期仅为沪深300的 `2026-09-10` 和其余四指数的 `2026-09-11`，详见[指数权重源可用性状态](index-weight-availability.md)。本次未写生产，不更新下述 11-27 Coverage 统计，也不把固定断点解释为永久不支持。

快照中 `index_weight` 为 0 个成功 Unit、0 行、5 个 FAILED，均为五个支持指数的 2026-10-30，最近两次请求在 11-03，记录 `source.empty`；十条请求审计对应的原响应路径当时均未找到。11-27 原报告未再次请求；当前源状态以段首的 2026-12-04 定向更新为准。2013-01-01 至 11-26 机械展开得到 16,870 理论代码日：5 个失败、16,865 未登记，属于历史尚未初始化，不是已证实应交付的缺口或回填授权。详见[当前失败](../../data/reports/daily_gap_status_20261127/current_failed_units.csv)与[权重契约](../contracts/datasets/index_weight.md)。

SSE 日历 2013-01-01 至 2026-12-31 有 5,113 个自然日成功版本，未来日历不表示未来行情已存在。四个参考 SNAPSHOT 在该时点均 PUBLISHED：`bse_mapping` 248 行（11-19 23:58:36）、`stock_basic` 5,930 行（11-19 23:58:26）、`index_basic` 793 行（11-03 18:16:25）、`index_member_all` 7,928 行（11-03 18:16:37），时间均为上海时间 2026 年。成功与新鲜度不同，不能凭旧快照断定最新名单已同步。

原报告自述的只读检查、范围和局限以其正文为准；本轮只核读正文、CSV 表头和样本及 JSON 顶层，没有重算统计或核验原始响应。追新和延迟权重方法见[日常运维](../operations/daily-incremental.md)，资产身份见[报表目录](../../data/reports/README.md)。
