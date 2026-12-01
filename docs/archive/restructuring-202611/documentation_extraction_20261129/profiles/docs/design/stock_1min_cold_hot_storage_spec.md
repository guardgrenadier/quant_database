# docs/design/stock_1min_cold_hot_storage_spec.md

## 文档画像

分钟冷热物理布局与发布协议，含已确认的共享接口扩展、晋级、离线修复、recover 和迁移验收；生产状态为 2026-11-26 记录。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/specs/minute-storage.md` | View、九列文件、cutoff、写入、晋级、冷修复和恢复协议 | 第 2–7 节 |
| `docs/reference/ingestion-interfaces.md` | `write_table`、Runner `publish_fn` 的确认边界 | 第 5、8 节 |
| `docs/operations/minute-storage.md`；`docs/reference/cli.md` | status/verify、维护窗口和入口 | 第 6–8 节 |
| `docs/proposals/backup-recovery.md`；`docs/decisions/0006-minute-cold-hot-storage.md` | 文件事务代价和备份设计未决边界 | 第 1、6、9 节 |

## 必须让任务发布者知道的事项

冷区文件存在不保证 Unit 全覆盖；晋级不产生 Publication，冷修复另建版本。外部文件替换与数据库不是同一事务，停读写并在 reconcile 前 recover；普通 verify 不能替代逐行迁移门禁。全文备份与灾难恢复明确不在本 Spec，staging 副本不是长期备份；标准全历史逐行迁移门禁对实际一次性 REDUCED 有明确例外。本次未查代码、原始批准或生产状态。

## 编写时需要连同读取的材料

已读 `docs/design/stock_1min_cold_hot_migration_spec.md` 和 `docs/operations/stock_1min_cold_hot_runbook.md`；所引源码、测试和迁移报告未核查。
