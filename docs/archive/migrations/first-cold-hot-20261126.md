# 首次分钟冷热迁移与清理（2026-11-26）

本页整理[迁移 Spec](../originals/docs/design/stock_1min_cold_hot_migration_spec.md)、[冷热手册 §6–8](../originals/docs/operations/stock_1min_cold_hot_runbook.md)和[冷热 Spec §9](../originals/docs/design/stock_1min_cold_hot_storage_spec.md)。旧原文已归档，一次性脚本仍在原目录；静态查看[脚本](../../../scripts/migrate_stock_1min_cold_hot.py)及[独立库测试](../../../tests/test_stock_1min_migration.py)，没有运行迁移、查看生产文件或重验历史报告。

## 标准设计

空间受限时，以同一已核验旧原生库备份构建候选 DuckDB 和按日冷 Parquet：候选保留 cutoff 后热行、其他 Canonical、七张 Meta、约束和序列，逻辑 View 合并冷热。迁移不重新取数、不产生 Publication 或改变 Coverage。标准门禁是按交易日对旧表和候选 View 的十列双向 `EXCEPT ALL`、其他表／Meta／序列对账、冷文件身份及存储、查询和 dbt 检查；行数一致不能替代全字段对账。旧库处置和最终路径安装是分开的维护动作。

## 11-26 一次性 REDUCED 与安装

针对 **2026-11-21 指定旧备份、cutoff 2026-09-30 和本次中断候选**，原文记录用户明确接受豁免分钟全历史逐行对账，以全日期行数和边界／年度确定性抽样全字段代替；其他 Canonical、七张 Meta 和序列没有豁免。原报告称核对 3,338 个冷文件、3,369 日计数及 31 个抽样日，并执行文件清单哈希、存储、查询和 dbt。未抽样日期仍可能有行数相同但值不同，`OK_WITH_WAIVERS` 不是完整无损证明；普通安装入口拒绝 REDUCED 报告。

恢复后的候选阶段为 `RECOVERED_REDUCED_CANDIDATE`、`installed=false`；安装准备 `STAGED_REDUCED_D_ROOT` 仍为 `installed=false`、`production_replaced=false`，旧生产当时未替换。用户再次确认后激活为 `ACTIVE_REDUCED_D_ROOT`、`installed=true`；宿主侧 WSL 收缩之后，冷文件复制、逐文件大小／哈希核验、目录切换和 View 更新，报告为 `ACTIVE_REDUCED_WSL_ROOT`。这些阶段是原文自述的历史验收，不代表本轮重验。

## 清理和恢复边界

[手册 §8](../originals/docs/operations/stock_1min_cold_hot_runbook.md)记录 11-26 用户另行授权删除旧 D 冷副本及迁移候选数据库／WAL；因此早期“仍保留”是清理前状态。原报告称旧原生全库备份及迁移清单、日志保留；它早于后续 [35 Unit 冷修复](../backfills/cold-amount-repair-20261126.md)，不是同步当前布局恢复点。恢复后新热写入如何回滚尚未设计，操作 staging 也不是完整备份；见[待决恢复设计](../../proposals/backup-recovery.md)。

本页不授予删除或备份权限。当前生产 DuckDB 全文件备份及临时文件路径、单恢复点和安全轮换以 [AGENTS](../../../AGENTS.md) 为准；状态仅按[有时点生产页](../../status/production.md)及原文标注，不以文档整理日期冒充重新盘点。
