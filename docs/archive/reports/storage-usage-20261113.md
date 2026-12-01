# 2026-11-13 DuckDB 存储占用报告

[原报告](../originals/data/reports/storage_usage_20261113T185944+0800/README.md)统计于 `2026-11-13T18:59:44.023391+08:00`，是旧原生分钟布局的只读快照；[JSON](../originals/data/reports/storage_usage_20261113T185944+0800/storage_usage.json)和[表级 CSV](../originals/data/reports/storage_usage_20261113T185944+0800/table_sizes.csv)与原报告成组归档。本轮只核查正文、结构与样本，没有打开数据库或重算。

原报告记载文件 86.7449 GiB，分钟表 2,386,339,730 行、数据块 83.5742 GiB。方法为去重持久化 block ID 后乘块大小，包含块内空隙，不包括可单独归属的全部索引与元数据；未归属已用块也不能全部称为 ART 或可释放空间。它不计独立备份，不是当前冷热布局容量或释放承诺。冷热布局选择和一次性迁移范围见[决策](../../decisions/0006-minute-cold-hot-storage.md)及[迁移历史](../migrations/first-cold-hot-20261126.md)。
