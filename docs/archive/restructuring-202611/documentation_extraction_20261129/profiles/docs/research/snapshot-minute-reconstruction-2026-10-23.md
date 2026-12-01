# docs/research/snapshot-minute-reconstruction-2026-10-23.md

## 文档画像

银河快照重建分钟的离线归桶比较及候选字段讨论；原文明确是撤销接入修改后的方案储备，不是现行实现或授权。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/research/`；`docs/archive/superseded-designs/` | 三种归桶对照、稀疏快照和未决边界 | 第 1–4 节 |
| `docs/decisions/0003-minute-research-grid.md` | 当时讨论和未采用路线的证据线索 | 开头、第 4 节 |

## 必须让任务发布者知道的事项

六证券单日只比内部 1,398 分钟，不验证 OHLC 或阶段边界；右闭样本较优不等于恢复逐笔真实时间，也不证明源交付完整。无增量的桶不自动等于经过包围证据认证的零成交，稀疏正增量的分钟归属仍有未知。文中 Schema 和候选价格政策未冻结；本次未查看本地实验或 Parquet。

## 编写时需要连同读取的材料

已读 `docs/research/snapshot-minute-boundaries-2026-10-23.md` 和 `docs/design/stock_1min_snapshot_reserve.md`；本地比较摘要未核查。
