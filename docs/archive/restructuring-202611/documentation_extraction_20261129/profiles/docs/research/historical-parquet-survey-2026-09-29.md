# docs/research/historical-parquet-survey-2026-09-29.md

## 文档画像

2026-09-29 网盘历史分钟文件的结构、覆盖元数据和四日抽样观察；并非源转换契约或逐行普查。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/research/` | 按年日文件、Schema、元数据和四日样本 | 「文件与覆盖」「源文件 Schema 与抽样观察」 |
| `docs/contracts/sources/local-minute-parquet.md` | 历史源结构与待进一步验证的时间／数值问题 | 表格及「尚未验证」 |

## 必须让任务发布者知道的事项

抽样不代表所有日文件；与 API 的逐行一致性及证券覆盖当时未验证。原文称原始文件永久保留，但根 README 自述该 `data/raw/` 集合后于 2026-11-03 删除，历史表述不能当当前文件存在证明；本次未检查生产 Parquet。

## 编写时需要连同读取的材料

原文所引 `data/raw/stock_1min/extraction_manifest.json` 为本地历史产物，本次未查看；原文目录与后续正式本地 Parquet 源契约需分别核对。
