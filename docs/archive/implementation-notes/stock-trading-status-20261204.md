# 股票日频交易状态：实现与生产验收（2026-12-04）

按[正式契约](../../contracts/serving/stock_trading_status.md)完成独立 `serving.stock_trading_status` Table、共享 Coverage 门禁及四项数据测试。未新增 ingestion Dataset、Python 运行框架或 Canonical／Meta 接口；使用标准 dbt-duckdb 全量物化。日历前置见[同日回填记录](../backfills/trade-calendar-2010-2012-20261204.md)。

## 独立库与生产只读预演

真实 dbt 子进程的 8 项独立库集成测试通过（113.532 秒）；补强低价突破和第 119／120 自然日断言后，核心用例定向复验通过（13.786 秒）。测试使用明确的合成夹具，覆盖字段顺序／类型、S／R 分类、20 日三值窗口、上市第 60／61 日、北交所归一化、限价精度与 NULL、历史修订、门禁旧表保护及新旧代码碰撞；不是供应商响应重放。原有面板和分钟 View 回归同批通过。

生产库只读挂载至内存，以同一 SQL 全量预演生成 13,417,027 行，耗时 4.664 秒；键集合及归一化碰撞检查无差异，停牌冲突 40 行、限价突破 88 行，与方案旧探查相符。预检无活动 Run、PENDING Unit、WAL 或待恢复冷修复；沿用已核验的 12-01 恢复材料，未新增或轮换备份。

## 正式生产构建

库：`/home/xindingtian/code/quant_data/data/warehouse.duckdb`。上海时间 `2026-12-04T12:41:30.500621+08:00` 至 `2026-12-04T12:41:49.046268+08:00`，CLI 退出码 0。Invocation：`1af2a163-a82f-40b3-9c26-f566502aca8f`。

```bash
QUANT_DATA_DB="$PWD/data/warehouse.duckdb" \
uv run --frozen --no-sync dbt build --project-dir dbt --profiles-dir dbt \
  --vars '{"trading_status_lookback_days": 0}'
```

实际调用另指定 `--no-use-colors`，并将 `DBT_TARGET_PATH`／`DBT_LOG_PATH` 写至被忽略的 `data/probes/stock_trading_status_20261204/`，准确 argv 与环境覆盖保存在[机器摘要](stock-trading-status-20261204.json)。本次对交易状态的两项 WARN 检查全历史，复权检查仍用原默认近 5 日。

完整命令耗时 18.545 秒，其中新 Table 模型 5.438 秒。环境为 Python 3.13.13、DuckDB 1.5.6、dbt Core 1.12.5、dbt-duckdb 1.11.0，32 个逻辑 CPU、15.5 GiB 内存，dbt Profile 单线程；前置扫描已预热缓存，计时不代表冷缓存性能保证。按本表引用的去重持久化数据块估计为 227,278,848 字节（216.75 MiB），不等于数据库文件的独占增量。

3 个模型均成功，9 项数据测试为 5 PASS、4 WARN，ERROR／SKIP 均为 0。WARN 明细：交易状态停牌冲突 40、限价突破 88；既有面板缺因子 81,947、缺行业 234,927。新表冲突按契约保留 CONFLICT／NULL；原面板两类缺失按其既有契约保留 NULL，本次不补值或改写上游。两项 ERROR（网格与代码碰撞）以及原面板粒度、复权市场级微调检查均通过。

## 发布后独立只读核查

核查时点 `2026-12-04T12:43:17.672193+08:00`。生产对象为 BASE TABLE，25 列顺序与类型完全符合契约，包含 13,417,027 行、3,379 个开市日，范围 `2013-01-04` 至 `2026-12-03`。

| trade_status | 证券日数 |
|---|---:|
| TRADED | 13,057,333 |
| INTRADAY_SUSPENDED | 2,321 |
| SUSPENDED | 345,903 |
| UNTRADED_NO_SUSPEND | 11,430 |
| CONFLICT | 40 |

必填字段 NULL、限价 NULL 不配对、窗口计数越界、价格布尔 NULL 传播错误均为 0；`is_new_stock_60d` 全量非空。`listed_trade_days` 仍有 5,513,369 行合法 NULL，`is_suspended` 有 11,470 行 NULL，`is_suspended_20d` 有 57,053 行 NULL；有成交但有效限价未知为 1,699 行，不以 FALSE 或价格补值替代未知。

9 张 Canonical 输入表、7 张 Meta 表及分钟存储状态的前后行数和行哈希聚合指纹全部相同，未生成 Serving Publication／Coverage。无活动 Run、PENDING、WAL 或待恢复冷修复，分钟存储 status 仍为 OK；本次未扫描或重新验收冷分钟业务行。

保留单份[机器摘要](stock-trading-status-20261204.json)，含输入／Meta 前后指纹、模型／测试 SQL SHA-256、Schema、分布、dbt 节点结果及命令。摘要 SHA-256：`09abdf47ed7d3348a347fcfdbe6b28cc0309f27ab3d8327917054e3865d2d267`。不保留重复的逐证券日导出或新增 reports 目录；完整日志和 dbt target 位于上述被忽略的本地工作目录，不视为永久归档附件。

本次只上线日终派生表和构建门禁，未启用自动调度；Table 在上游修订后须显式重建，日终状态不是历史时点可得数据。标准物化的后续数据测试失败不保证恢复旧表，沿用正式契约的刷新及失败边界。
