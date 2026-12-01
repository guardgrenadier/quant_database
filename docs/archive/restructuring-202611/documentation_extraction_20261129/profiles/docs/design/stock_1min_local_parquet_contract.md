# docs/design/stock_1min_local_parquet_contract.md

## 文档画像

本地日 Parquet 到分钟完整网格的源转换契约，兼含代码映射、源行守恒、已接受风险和多批历史验收记录。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/sources/local-minute-parquet.md` | 文件身份、源 Schema、时间／竞价映射、北交所收盘及盘后、两组守恒 | 第 1–5、7 节 |
| `docs/contracts/datasets/stock_1min.md`；`docs/contracts/serving/stock_1min_with_reference.md` | Scope、状态、参考价及 UNKNOWN 隔离 | 第 6、8 节 |
| `docs/decisions/0003-minute-research-grid.md` | 文件缺行可能变 NO_TRADE 的已接受风险 | 第 9 节 |
| `docs/archive/backfills/`；`docs/archive/implementation-notes/` | 独立库和 2026 年生产 Pilot、批次与后续归因修订 | 第 10 节 |

## 必须让任务发布者知道的事项

守恒只证明已交付行的分类和转换，不能证明源文件没有遗漏成交；每 Run 单日单文件、哈希留身份也不能恢复被覆盖的源文件。北交所收盘多标签择一、15:30 排除，本地 09:30 不重复银河扣减。已登记 UNKNOWN 的特定量额错误仅局部隔离，UNKNOWN 本身仍不可发布；其他错误不自动放行。第 10 节两次编号 22 互为补充，旧 WSL 备份与“无恢复点”是阶段历史。原文自述确认，本次未核查生产、Parquet 或授权。

## 编写时需要连同读取的材料

已读银河提案、北交所收盘研究、历史零量研究和冷热手册；本地 Adapter、测试和原始证据尚未核查。
