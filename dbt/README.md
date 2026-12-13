# dbt Serving

本项目使用锁定的 dbt Core 和 dbt-duckdb，在已发布的 Canonical 上建立 `serving` View 与 Table。模型语义见[日线研究面板](../docs/contracts/serving/stock_daily_panel.md)、[分钟参考价](../docs/contracts/serving/stock_1min_with_reference.md)及[日终交易状态](../docs/contracts/serving/stock_trading_status.md)。

[五分钟行情](../docs/contracts/serving/stock_5min.md)由独立 Python CLI `minute-5min sync/status/verify` 维护，2026-12-05 已完成全量生产验收；`dbt build` 不构建或刷新它。日常同库操作保持串行。行业刷新失败时，只要分钟、日线及存储门禁就绪，仍独立执行五分钟 sync／verify，见[日常增量手册](../docs/operations/daily-incremental.md)。

[日频风险模型](../docs/contracts/serving/risk_model.md)同样由独立 `risk sync` 计算，已于 2026-12-05 [生产全量验收](../docs/archive/implementation-notes/risk-model-production-20261205.md)。新增 `risk_model_sync_staleness` 仅检测上游指纹过期、内部缺日、尾部滞后与已登记日失去上游窗口，严重级别为 WARN；未初始化风险状态表时返回空集。尾部默认宽限 `risk_sync_tail_grace_days: 2` 个开市日，传 `0` 严格核查至最新日；历史异常不宽限。全局 Hook 仍照常执行，不因只选择风险测试而跳过其他 Serving 依赖。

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

`debug` 检查配置与连接，`build` 执行项目门禁、模型及测试。运行前准备已发布的上游事实；共享 Hook（`require_published_serving_sources`）检查三份快照、逐自然日的前置日历，以及网格区间内五张日频表的成功 Coverage；具体范围见[交易状态契约](../docs/contracts/serving/stock_trading_status.md)。选择单个模型也执行此门禁，不自动获取上游。上游获取参见[正式 CLI](../docs/reference/cli.md)。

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

`stock_trading_status` 使用标准 `table` 物化，每次 `build` 全量重建；上游修订后必须重建才生效。两项冲突 WARN 共用 `trading_status_lookback_days`，默认最近 5 个交易日，`<= 0` 时检查全历史，不影响模型窗口计算。首次验收／历史修订体检可执行：

```bash
uv run --frozen --no-sync dbt test --project-dir dbt --profiles-dir dbt \
  --select stock_trading_status --vars '{"trading_status_lookback_days": 0}'
```

`build` 先创建模型再执行测试：测试失败不保证恢复原 View／Table；它不创建 Serving Publication／Coverage，也不提供 ingestion Publisher 的原子发布保证。Hook 是运行时门禁，不是每次查询的实时校验；dbt 不监听 ingestion，需显式重跑验证。

[Serving 实现与验收历史](../docs/archive/implementation-notes/serving-202611.md)区分离线重放与当时真实演示；旧演示库、候选及旧备份已按历史记录删除，不能当作现有环境或恢复材料。2026-12-04 的交易状态实现、独立库测试及生产验收见[实施记录](../docs/archive/implementation-notes/stock-trading-status-20261204.md)。
