# docs/design/stock_1min_cold_hot_migration_spec.md

## 文档画像

空间受限下从同一旧库备份生成候选库及分钟冷文件的首次迁移方案，附 2026-11-26 一次性 REDUCED 豁免和实际切换。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/migrations/` | 标准迁移、复用文件、安装与实际 REDUCED 过程 | 第 2–7 节 |
| `docs/status/production.md`；`docs/proposals/backup-recovery.md` | 旧恢复点、切换和未抽样风险及恢复限制 | 第 4、7 节 |
| `docs/decisions/0006-minute-cold-hot-storage.md` | 全字段门禁与一次性风险权衡 | 第 3、7.1–7.3 节 |

## 必须让任务发布者知道的事项

原文称豁免仅针对指定 2026-11-21 备份、cutoff 和中断候选；全部日期行数加抽样字段不能排除未抽样同数异值，其他表／Meta 全量核对不被豁免。旧 D 冷副本和候选后来清理，不能当现存恢复材料；停写后的完整恢复与新热数据回滚仍未设计。批准、报告和生产路径本次未核查。

## 编写时需要连同读取的材料

已读 `docs/design/stock_1min_cold_hot_storage_spec.md` 与 `docs/operations/stock_1min_cold_hot_runbook.md`；迁移报告、清单及脚本未核查。
