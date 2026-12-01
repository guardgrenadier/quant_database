# 生产部署与风险快照

本页汇编已有记录，并非 2026-11-30 重新盘点。分钟报告的只读快照为 **2026-11-27 11:08:23 +08:00**；日常手册的部署基线为 **11-27 08:26**。实际操作前必须重新核查；本轮未访问生产库、文件或备份。

## 布局与验收

[分钟状态原报告](../archive/originals/data/reports/minute_gap_status_20261125/README.md)记载 11-26 冷热切换完成，11-27 的生产读取为 `canonical.stock_1min` View，cutoff `2026-09-30`，3,338 个冷日文件在 WSL `data/stock_1min_cold`，较新日期在热表。该时点 verify 为 OK，无待恢复冷修复、RUNNING Run 或 PENDING Unit。此为当时观察，不是今天验证结果。

迁移采用用户对特定备份和中断产物批准的 REDUCED 例外：未抽样历史日期没有与旧库全字段逐行对账，仍有行数相同但值不同的残余风险。它不推广到其他迁移，也不证明全历史数据准确；细节见[迁移历史](../archive/migrations/first-cold-hot-20261126.md)。11-26 的 [amount 冷修复验收](../archive/originals/docs/operations/stock_1min_cold_amount_repair_20261126.md)记录 35 个股票日、32 次成功 Run、新增 8,435 行；生产验收的是成功路径，故障注入来自独立测试库，未消除迁移残余风险。

业务覆盖和缺口分别见[非分钟状态](daily-gaps.md)和[分钟状态](minute-gaps.md)。11-27 手册的覆盖尾部、权重初始化和首次补窗均是当时的门禁输入，不能当作之后已完成；完整顺序见[日常运维](../operations/daily-incremental.md)。

## 恢复材料与启用障碍

[11-27 日常手册](../archive/originals/docs/operations/daily_incremental_production_runbook.md#23-当前恢复点不是现布局的同等副本)记载唯一全库恢复点是 11-21 的冷热切换前原生库，落后于 35 个修复目标，不包含上述新增 8,435 行及对应成功审计，也不是当前 DuckDB＋外部冷文件布局的同等副本。11-26 清理记录称 D 盘旧冷副本及迁移候选已删除，不能作为现存恢复材料；当时保留的 staging 旧文件仅服务单次操作恢复。上述身份与存在性本轮未重新核实。

首次日常批次前，原手册要求建立并验证当前布局的恢复点；冷文件、清单、cutoff 和 View 需要与数据库一致。现有冷修复 `recover` 不等于完整灾备，也没有通用日常备份 CLI。恢复目标、材料保留及验证方案仍待决定，见[完整恢复待决材料](../proposals/backup-recovery.md)。[11-03 本机演练](../archive/originals/docs/operations/warehouse_backup_restore_20261103.md)是旧阶段原生库临时恢复查询，不证明当前冷热布局、异机恢复或新热写入回滚；其旧 WSL 备份路径不再适用。生产全文件备份边界见 [AGENTS](../../AGENTS.md)。

日常手册提出串行执行、补窗与周期维护，不表示自动调度已启用，也不构成当前生产启动授权。供应商终态、历史完整性和 PIT 均不由成功 Publication 保证。

来源还包括[冷热原手册](../archive/originals/docs/operations/stock_1min_cold_hot_runbook.md) §7–8、[迁移规范](../archive/originals/docs/design/stock_1min_cold_hot_migration_spec.md) §7；旧项目 README 的 11-03 准备状态仅为当时阶段，不能覆盖上述后续记录。
