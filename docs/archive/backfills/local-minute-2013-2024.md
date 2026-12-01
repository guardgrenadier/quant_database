# 本地分钟年度回填与交接

本文是历史整理，[本地源转换契约](../../contracts/sources/local-minute-parquet.md)和[分钟 Dataset](../../contracts/datasets/stock_1min.md)维护现行语义；原[执行日志](../originals/docs/operations/local_parquet_2024_2013_backfill_log.md)、[交接](../originals/docs/operations/local_parquet_2024_2013_session_handoff.md)和[年度执行参考](../originals/docs/operations/local_parquet_yearly_backfill_agent_runbook.md)已归档。本次没有运行 CLI、分析脚本或读取业务 Parquet，历史授权不延伸到本轮。

## 2024 首次执行和继续决策

2026-11-11 原授权路径拼写不存在，预检停止且没有产生 Run；用户更正为 `/mnt/d/BaiduNetdiskDownload/stock_1min` 后才恢复。2024-01-02 的 Run 为 PARTIAL：5,095 个股票日发布、240 个失败，其中 239 个北交所集中 `local.daily_conflict`；已发布事实未回滚。用户先允许记录该集中模式后继续；01-03 又出现同一批北交所 `local.auction_not_reported` 及另一证券连续缺源，原停止条件再次触发。随后用户确认已登记的 Unit 质量问题记录后推进；未知规则、守恒失败、全局故障、依赖漂移和资源异常仍停止，Validator 并未降级。

2024 的 242 个开市日各执行一文件一 Run，**全部 PARTIAL 不表示所有股票日失败**：年度 Scope 1,296,795，PUBLISHED 1,288,980、FAILED 7,815，新增 310,711,721 行；失败分类为 daily_conflict 5,751、auction_not_reported 1,997、empty_ambiguous 66、volume_amount 1。原日志逐月列 Run、日期、计数、资源和错误；年度检查通过不等于失败股票日已修复。来源记录有 `request_attempts=0`，这是本地文件运行的正常表现。

原年度验收对其他 Canonical／旧 Meta 和部分既有分钟区间执行了分片双向对账；2025／2026 出现在保护检查中，不表示扩大回填范围。年度结束时 C 盘空间门槛阻止立即轮换；随后记录 D 盘新副本验证后替换旧副本。旧路径、哈希、容量和当时检查只作历史事实，不代表本轮恢复点盘点。

## 后续年度与审计边界

原[年度参考](../originals/docs/operations/local_parquet_yearly_backfill_agent_runbook.md)区分普通 Meta 验收和风险触发的独立对账：日常核对 Scope、Publication、Coverage、依赖、检查及正式两次源身份核查；第三次完整源哈希和非目标旧数据逐字段对照不因普通 PARTIAL 或月末自动触发。只有原文列出的较大损坏风险才要求最小范围独立检查；常规 Meta 检查本身不能宣称证明非目标旧行逐字段不变。

当时明确授权的年度连续执行可登记已知局部失败后继续，但新规则、全局错误、守恒异常等仍停止；缺日频依赖记 SKIPPED，不等于分钟失败，连续缺源文件等按对应熔断边界处理。后续 2013–2023 的实际覆盖与修复时点应查[分钟状态快照](../../status/minute-gaps.md)和[缺口历史](../originals/docs/operations/stock_1min_2013_2025_gap_report_20261116.md)，不以本 2024 交接声称这些年度当时已执行。

生产全库备份及临时文件现在只可写 `/mnt/d/quant_data_backups/`，单恢复点与新副本验证后的删除顺序见 [AGENTS](../../../AGENTS.md)；历史文中的 WSL 路径及专项授权不构成当前操作指引。文档写作未修改源文件或历史证据。
