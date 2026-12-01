# 2026-11-26 分钟冷区 amount 修复

本页整理[生产验收记录](../originals/docs/operations/stock_1min_cold_amount_repair_20261126.md)；逐日 Run ID、目标和原证据路径留在原文。该次操作针对已批准的冷区目标，不是本轮执行或后续生产授权。[分钟质量政策](../../contracts/datasets/stock_1min.md)维护现行规则，U2 的 09:30 范围仍待决，本历史不裁决。

## 范围与结果

原记录称 2019-11-14 至 2023-06-01 的 35 个股票日分布在 32 日，使用正式银河冷修复产生 32 个 SUCCESS Run、35 个新 Publication、8,435 行；其中 **34 Unit 的 37 个 TRADED bar** 保留未知 amount 并留档，另一个目标正常发布未命中 NULL 政策。股票日、Run 与 bar 不能混算。独立库真实证据验收发生于更早的[11-18 Spec](../originals/docs/design/stock_1min_quality_disposition_spec.md)，与 11-26 生产成功路径分开。

原报告记录受影响 32 日的 34,200,320 行非目标事实九列双向对账无差异；3,306 个非目标日文件哈希不变，热表及旧 Meta 指纹未变，其他 Canonical 仅核行数。独立测试库的九项测试覆盖提交前后恢复及故障，生产没有人为注入中断或损坏。该局部前后保护不证明迁移前后全部未抽样历史全字段相同；[REDUCED 迁移例外](../migrations/first-cold-hot-20261126.md)仍保留。

## 残余与恢复材料

11-27 报告中另有 130 个历史 Unit 的错误文本含 amount NOT NULL，但同时有独立 `source.request` 与 `source.empty_ambiguous` ERROR，不是本批 35 个纯物理约束目标的残余。含未知 amount 的日总额及 VWAP 必须传播未知；不能用部分和补真值。

原文记录的旧冷文件副本和操作日志是冷修复提交点恢复材料，不构成长期备份；旧全库恢复点早于该批修复，不能称为同步副本。完整冷热恢复仍待[设计](../../proposals/backup-recovery.md)，具体状态以有时点[生产状态](../../status/production.md)为准。本次仅整理文字，未读取冷文件、备份或原始响应，也未重复历史测试。
