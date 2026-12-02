# dbt Serving

本项目使用锁定的 dbt Core 和 dbt-duckdb，在已发布的 Canonical 上建立 `serving` 普通 View。模型语义分别见[日线研究面板](../docs/contracts/serving/stock_daily_panel.md)和[分钟参考价](../docs/contracts/serving/stock_1min_with_reference.md)。

## 环境与执行

从仓库根目录操作。依赖列于 `pyproject.toml` 和 `uv.lock`，新环境按项目入口使用 `uv sync --frozen`；已安装环境可用下列 `--no-sync` 命令。无需 `dbt deps`，未配置外部 dbt 包；dbt 不自动加载 `.env`，也不需要供应商凭据。

`QUANT_DATA_DB` 必须显式指定已有 DuckDB，建议绝对路径。先确认文件存在，避免路径拼错时创建空库；下列路径仅是示例，不表示生产可立即运行：

```bash
export QUANT_DATA_DB="$PWD/data/warehouse.duckdb"
test -f "$QUANT_DATA_DB"
uv run --frozen --no-sync dbt debug --project-dir dbt --profiles-dir dbt
uv run --frozen --no-sync dbt build --project-dir dbt --profiles-dir dbt
# 数据变更后也可显式运行测试；全历史复权连续性体检可将回看窗口设为 0
uv run --frozen --no-sync dbt test --project-dir dbt --profiles-dir dbt
uv run --frozen --no-sync dbt test --project-dir dbt --profiles-dir dbt \
  --vars '{"adj_continuity_lookback_days": 0}'
```

`debug` 检查配置与连接，`build` 执行项目门禁、模型及测试。运行前准备已发布的上游事实；Hook（`require_published_serving_sources`）要求 `index_member_all / SNAPSHOT`、日线实际涉及日期的 `stock_daily` 与 `adj_factor`（以及 `adj_factor` 自身涉及日期）均有成功 Coverage，且 `stock_daily` 与 `adj_factor` 各至少有一个成功日，不自动获取或推断未出现的日期。上游获取参见[正式 CLI](../docs/reference/cli.md)。

Profile 使用 `serving`、单线程和 `Asia/Shanghai`，关闭扩展自动安装；项目关闭匿名统计。Ingestion、dbt、备份和外部研究进程应错开访问同一库，单线程不提供跨进程锁协调。日志和 manifest／run_results 位于 `dbt/logs/` 与 `dbt/target/`，不替代 ingestion Meta。

## 使用与验证边界

```sql
SELECT trade_date, count(*) AS rows, count(adj_factor) AS adj_matched, count(sw_l3_code) AS sw_matched
FROM serving.stock_daily_panel
GROUP BY trade_date ORDER BY trade_date;

SELECT ts_code, trade_date, bar_time, reference_price
FROM serving.stock_1min_with_reference
WHERE trade_date = DATE '2026-10-30';
```

`stock_daily_panel` 的粒度检查与市场级复权因子同步微调检查（默认近 5 个交易日）为 ERROR，行业未匹配、复权因子未匹配及个股级连续性检查（默认近 5 个交易日）为 WARNING；具体公式、阈值与 NULL 规则见[日线研究面板契约](../docs/contracts/serving/stock_daily_panel.md)。分钟参考价包含窗口计算，仅在需要时选用，按日期限制查询。普通 View 查询当前已发布来源，修订可改变历史查询结果，不提供 PIT 或固定历史结果。

`build` 先创建 View 再执行测试：测试失败不保证回滚 View；它不创建 Serving Publication／Coverage，也不提供 ingestion Publisher 的原子发布保证。Hook 是运行时门禁，不是每次查询的实时校验；dbt 不监听 ingestion，需显式重跑验证。

[Serving 实现与验收历史](../docs/archive/implementation-notes/serving-202611.md)区分离线重放与当时真实演示；旧演示库、候选及旧备份已按历史记录删除，不能当作现有环境或恢复材料。本次文档整理未运行 dbt、测试或连接数据库。
