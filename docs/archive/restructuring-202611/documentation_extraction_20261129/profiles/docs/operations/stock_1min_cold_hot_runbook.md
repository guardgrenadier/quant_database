# docs/operations/stock_1min_cold_hot_runbook.md

## 文档画像

分钟冷热手册混合通用布局、验证、晋级、冷修复和 recover，以及首次迁移和 2026-11-26 一次性 REDUCED 恢复、切换、清理记录。生产状态是当时自述，并非本次复核。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/operations/minute-storage.md` | 维护窗口、status/verify、plan/promote、repair、recover 的前提和顺序 | 第 1–5 节 |
| `docs/specs/minute-storage.md` | 冷热边界、晋级事务、文件与元数据一致性及恢复判别 | 第 1、3–5 节 |
| `docs/status/production.md`；`docs/proposals/backup-recovery.md` | 当时切换状态、恢复材料与剩余风险线索 | 开头、第 7–8 节 |
| `docs/archive/migrations/`；`docs/decisions/0006-minute-cold-hot-storage.md` | 首次迁移、例外批准和 D 盘清理的历史证据 | 第 6–8 节 |

## 必须让任务发布者知道的事项

- 原文称 REDUCED 仅获当前备份、cutoff 和候选的一次性批准；全日期行数加抽样全字段不证明未抽样字段无差异，其他表和 Meta 的验收范围另有说明。实际批准记录及生产报告本次未检查。
- 第 6 节末的“切换未完成”是较早阶段叙述，第 7–8 节记录后续切换及清理；早期保留的 D 盘冷副本和候选之后已删除，不能当作可用恢复材料。生产全库备份现行路径另受 `AGENTS.md` 约束。
- 冷修复并非在线原子切换；未完成修复先 recover，再收尾审计，身份不明时停止。

## 编写时需要连同读取的材料

原文引用 `docs/design/stock_1min_cold_hot_storage_spec.md`、`stock_1min_cold_hot_migration_spec.md` 和清理记录 `data/probes/cleanup_d_migration_20261126/cleanup.json`；本次未核查这些证据或生产路径。
