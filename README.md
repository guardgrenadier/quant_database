# quant_data

个人量化研究数据库：将供应商交付转换为可审计、可修订的标准业务事实，经统一验收后发布 Canonical 与元数据，并通过 dbt Serving 提供研究查询。成功发布表示符合约定交付与验收，不保证供应商现实数据无遗漏或历史 PIT。

当前实现涵盖十四个 Dataset：证券、指数和北交所映射快照（`stock_basic`、`index_basic`、`index_member_all`、`bse_mapping`）；日历和股票日集合（`trade_calendar`、`suspend_daily`、`stock_st`、`stock_daily`、`daily_basic`、`adj_factor`、`stk_limit`）；指数日线与权重（`index_daily`、`index_weight`）；以及银河或本地 Parquet 来源的完整分钟研究网格（`stock_1min`）。日频研究面板（后复权价格与申万行业）及分钟参考价由 Serving View 按需提供；[股票日频交易状态](docs/contracts/serving/stock_trading_status.md)采用全量刷新的 Serving Table。

[五分钟行情](docs/contracts/serving/stock_5min.md)由独立 `minute-5min sync/status/verify` 命令维护按日派生 Parquet 与只读 View，已于 2026-12-05 完成[生产全量验收](docs/archive/implementation-notes/stock-5min-20261205.md)：643,383,024 行、3,379 个日文件，实测 14.6024 GiB。

[日频风险模型](docs/contracts/serving/risk_model.md)提供 41 维暴露、因子收益、特质收益及诊断，由独立 `risk sync/status/verify` 维护，另提供纯函数截面中性化接口。已于 2026-12-05 [生产全量验收](docs/archive/implementation-notes/risk-model-production-20261205.md)：3,105 个交易日、12,420 个文件、1.2185 GiB；维护见[运维手册](docs/operations/risk-model.md)。

## 准备与最小入口

项目声明 Python 3.13 和 uv 锁定依赖；银河 SDK 使用仓库 `vendor/galaxy/` 中的 wheel。按需准备供应商凭据，勿提交或打印凭据。下面以独立路径示意，不代表该库已经存在或授权操作生产：

```bash
uv sync --frozen
uv run --frozen python -m quant_data ingest stock_basic \
  --db data/probes/my-validation/warehouse.duckdb \
  --landing-dir data/probes/my-validation/landing
```

该示例需要 Tushare 凭据并会真实请求和写入指定库；日期型 Dataset、依赖和更多选项见 [CLI 参考](docs/reference/cli.md)。默认数据库为 `data/warehouse.duckdb`，操作前应显式确认路径。Ingestion、dbt 和研究进程按约定错开访问同一库；生产操作及备份须遵守 [AGENTS.md](AGENTS.md)。完整诊断导出仅用于受控独立开发库，生产不使用 `--keep-artifacts`。

## 从这里继续

- [文档总目录](docs/README.md)：架构、各 Dataset 和来源契约、决策及历史。
- [开发维护](docs/CONTRIBUTING.md)与[固定测试夹具](tests/fixtures/README.md)。
- [研究使用](docs/guides/data-usage.md)与 [dbt Serving](dbt/README.md)。
- [日常运维](docs/operations/daily-incremental.md)、[分钟存储维护](docs/operations/minute-storage.md)和[生产状态](docs/status/production.md)：状态有明确快照时点，完整冷热恢复仍待设计。
- [历史与证据](docs/archive/README.md)：旧研究、回填、迁移和验收；原文及附件的归档位置和原路径可追溯。
