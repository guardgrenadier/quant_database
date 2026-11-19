# 生产 DuckDB 存储占用分析

统计时间：2026-11-13T18:59:44.023391+08:00；引擎：DuckDB 1.5.6。

数据库：`/home/xindingtian/code/quant_data/data/warehouse.duckdb`。文件大小 93,141,610,496 bytes（86.7449 GiB）。

分钟表包含 2,386,339,730 行，数据块占 83.5742 GiB，占文件 96.34%，每行约 37.60 bytes。

## 各表数据块

按持久化 block_id 和 additional_block_ids 去重，乘以 262,144 bytes 块大小。此次无跨表共享数据块。包含块内空隙，属于已压缩数据块占用，不能理解为有效字段字节数；不含各表 ART 索引、行组元数据、删除信息和数据库目录等未归属开销。常量列可能只存在于元数据中，因此空表或少量数据不代表完全无存储开销。

| 表 | 精确行数 | 数据块占用 | 索引数（含约束索引） |
|---|---:|---:|---:|
| `canonical.stock_1min` | 2,386,339,730 | 83.5742 GiB | 0 |
| `canonical.daily_basic` | 12,932,375 | 633.25 MiB | 0 |
| `canonical.stock_daily` | 13,023,044 | 337.00 MiB | 0 |
| `meta.run_unit` | 14,055,221 | 200.75 MiB | 1 |
| `meta.coverage` | 12,636,566 | 151.00 MiB | 1 |
| `canonical.stk_limit` | 13,376,428 | 131.25 MiB | 0 |
| `meta.publication` | 12,588,505 | 106.75 MiB | 1 |
| `meta.validation_check` | 527,670 | 77.25 MiB | 1 |
| `canonical.adj_factor` | 13,599,719 | 59.75 MiB | 0 |
| `canonical.index_daily` | 1,772,320 | 46.00 MiB | 0 |
| `meta.request_attempt` | 54,223 | 5.50 MiB | 1 |
| `canonical.stock_st` | 399,367 | 2.25 MiB | 1 |
| `canonical.suspend_daily` | 412,079 | 2.00 MiB | 1 |
| `meta.run` | 3,566 | 2.00 MiB | 1 |
| `canonical.stock_basic` | 5,926 | 0.75 MiB | 1 |
| `meta.run_dependency` | 47,281 | 0.75 MiB | 1 |
| `canonical.index_member_all` | 7,928 | 0.50 MiB | 1 |
| `canonical.bse_mapping` | 248 | 0.25 MiB | 2 |
| `canonical.index_basic` | 793 | 0.25 MiB | 1 |
| `canonical.trade_calendar` | 5,113 | 0.25 MiB | 1 |
| `canonical.index_weight` | 0 | 0.00 MiB | 1 |

## 文件总量对账

| 类别 | 大小 | 占文件 |
|---|---:|---:|
| 各表数据块合计 | 87,337.5000 MiB | 98.3234% |
| 未归属的已用块（索引、存储元数据等） | 1,401.0000 MiB | 1.5772% |
| 空闲块 | 88.2500 MiB | 0.0994% |
| 文件头 | 0.0117 MiB | 0.0000% |

两张 Serving 均为普通 View，无独立物化数据。WAL 为零；RUNNING Run 为零。

此统计没有逐表拆分 ART 索引和元数据；未归属已用块不能全部称作索引，也不能当成可释放空间。生产备份属于独立文件，不计入上述生产库文件总量。

使用 read_only=True；统计前后生产文件长度与 mtime 均未变化。未修改项目代码、数据库内容、共享接口或架构；仅新增本目录 JSON、CSV 和 Markdown 分析报告。

方法参考：[DuckDB 官方数据库大小与存储信息文档](https://www.duckdb.org/docs/1.5/configuration/pragmas)。
