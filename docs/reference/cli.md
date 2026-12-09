# 正式 CLI 参考

本文按 [CLI 源码](../../src/quant_data/__main__.py)整理；原有入口基线为 `deacfbf965dc2a222804dc3e640c71013f3e486d`，`minute-5min` 于 2026-12-04 新增，2026-12-05 已完成[生产全量验收](../archive/implementation-notes/stock-5min-20261205.md)，未使用供应商凭据。入口为 `uv run --frozen python -m quant_data`；各 Dataset 的语义、依赖与业务边界见对应契约，操作顺序见[日常运维](../operations/daily-incremental.md)和[分钟存储运维](../operations/minute-storage.md)。

## ingest

`ingest DATASET` 支持 `stock_basic`、`trade_calendar`、`suspend_daily`、`stock_st`、`index_basic`、`stock_daily`、`index_daily`、`bse_mapping`、`stock_1min`、`stk_limit`、`daily_basic`、`adj_factor`、`index_member_all`、`index_weight`。

| 参数 | 适用与默认 |
|---|---|
| `--db PATH` | 默认 `data/warehouse.duckdb`。 |
| `--landing-dir PATH` | 默认 `data/landing`。 |
| `--keep-artifacts` | 技术上可保留完整阶段产物；只在开发新 Dataset 管线、规模受控的独立验证库与专用 Landing 使用，生产 ingestion、回填、修复、日常运行禁止使用。 |
| `--start-date YYYYMMDD --end-date YYYYMMDD` | `trade_calendar`、`suspend_daily`、`stock_st`、`stock_daily`、`index_daily`、`stock_1min`、`stk_limit`、`daily_basic`、`adj_factor`、`index_weight` 必须同时提供；四个快照 `stock_basic`、`index_basic`、`bse_mapping`、`index_member_all` 不接受日期过滤。日期有效性及未来边界由各 Dataset 检查。 |
| `--ts-code CODE` | 可重复；仅 `index_daily` 和银河 `stock_1min`，必须符合各自固定 Scope／universe；本地分钟源不接受。 |
| `--index-code CODE` | 可重复，仅 `index_weight` 的支持指数。 |
| `--parallel 2\|4` | 仅银河 `stock_1min`；省略默认 2。本地文件不接受，权重固定串行。 |
| `--source-parquet PATH` | 仅本地 `stock_1min`；起止同日，文件名须为与起始日期相同的 `YYYYMMDD.parquet`，不得同时传 `--parallel` 或 `--ts-code`。 |

Tushare Dataset 使用 `TUSHARE_TOKEN`；银河分钟及权重使用 `AD_USERNAME`、`AD_PASSWORD`。项目 `.env` 中非空值优先于同名环境变量；本地分钟源不要求供应商凭据。凭据不应放入文档或输出。依赖不会自动执行；旧 Meta／Canonical 布局不自动迁移。

## meta

`meta reconcile --db PATH` 对已有库收尾遗留 RUNNING，不重新获取或发布；未完成冷修复须先 recover。`meta retain --db PATH [--archive-dir PATH] [--apply]` 默认预览留存候选，`--apply` 执行归档、过期和删除重试；默认目录为数据库同目录 `<库名>.audit`。均要求已有库和兼容 Meta，不需供应商凭据。留存细节见[Meta 审计](../specs/meta-audit.md)。

## minute-storage

下列命令均须 `--db PATH` 指向已有库：

| 子命令 | 参数与用途 |
|---|---|
| `status` | 只读查看布局状态。 |
| `verify` | 只读验证，`--with-hashes` 额外计算冷文件 SHA-256。 |
| `plan-promotion` | 只读计划；须 `--cutoff YYYY-MM-DD` 或 `YYYYMMDD`，首次另须 `--cold-root PATH`，已有状态时给定路径须一致。 |
| `promote` | 接受相同 cutoff／cold-root 参数，执行冷晋级。 |
| `repair` | 须 `--start-date`、`--end-date`，目标全在冷区；接受 `--landing-dir`、`--keep-artifacts`、银河 `--parallel 2\|4` 和可重复 `--ts-code`，或 `--source-parquet` 单日文件。后者不得同时指定并行或代码，文件名和日期须匹配。生产禁用 `--keep-artifacts`。 |
| `recover` | 闭合上次冷修复，不获取新数据；恢复前后条件见运维手册。 |

冷热文件和 DuckDB 不在同一事务，冷修复须停读写；上述入口不是完整冷热灾备。生产 DuckDB 全文件备份及临时文件路径和顺序受 [AGENTS](../../AGENTS.md) 约束，CLI 没有通用完整备份／恢复子命令。

## minute-5min

从已发布分钟事实生成[五分钟 Serving](../contracts/serving/stock_5min.md)，不请求供应商、不新增采集 Publication，也不随 `dbt build` 运行。以下命令均须 `--db PATH` 指向已有兼容库：

| 子命令 | 参数与用途 |
|---|---|
| `sync` | 可选 `--root DIR`，首次默认 `data/stock_5min`，之后省略沿用登记目录、显式指定必须一致。可选成对的 `--start-date YYYYMMDD --end-date YYYYMMDD` 闭区间；省略则包含所有已发布日、登记日及合法磁盘孤儿日。 |
| `status` | 只读报告配置、文件/登记天数、行数、View、`stale_or_missing_days` 和 `orphan_files`。 |
| `verify` | 只读校验当前源指纹、文件集合/Schema/编码/行数及完整 View 定义；`--with-hashes` 另核对全部文件 SHA-256。 |

`sync` 先拒绝活动分钟 Run 与未闭合冷修复，清空派生 staging，遇到 files 中未知路径立即停止。缺失/过期/元数据异常及有上游的孤儿日从已发布输入重算，无上游的旧日或合法孤儿删除；不直接补登文件。重算按日提交，后续日期失败不撤销此前已完成日期。只读命令不初始化、不清理暂存；未初始化或有差异的 `status` 为 `ATTENTION_REQUIRED`，`verify` 为 `FAILED`，均返回 1。

未变日期的 `sync/status` 不扫描全文件哈希，同行数的内容差异须使用 `verify --with-hashes` 检测；确认损坏后移走该派生文件再 sync 重建。命令与其他同库写操作错开运行，生产全量构建仍需独立验收，不因代码已就绪而自动执行。

## risk

从七项已发布输入生成[日频风险模型](../contracts/serving/risk_model.md)，不请求供应商，也不写采集 Meta。均要求 `--db PATH` 指向已有兼容库。

| 子命令 | 参数与用途 |
|---|---|
| `sync` | 可选 `--root DIR`，首次默认 `data/risk_model`，之后沿用登记目录；可选成对 `--start-date YYYYMMDD --end-date YYYYMMDD` 闭区间，省略时扫描全部可算日、登记日与合法残留。普通模式检查指纹、Schema、行数；`--with-hashes` 另核对内容 SHA-256，并整日修复失配文件。 |
| `status` | 只读报告配置、已同步区间、历史过期、尾部待追新、上游不可用、孤儿日期、文件和 View 异常。未初始化或有差异返回 `ATTENTION_REQUIRED`。 |
| `verify` | 始终检查全库四表文件、行数、源指纹和 View 定义；`--with-hashes` 另核对文件内容。失败返回 `FAILED`。 |

风险 CLI 尚无“仅更新指纹”或自动判断数值等价的子命令。大范围历史指纹过期时，先按[风险影响分析与迁移](../operations/risk-model.md#历史指纹过期的影响分析与迁移)检查；限定日期参数仅约束重算范围，不能代替范围外日期的等价性证明或指纹迁移。

任一文件缺失或异常都从已发布上游重建整日四份文件。Coverage 缺失或已登记日失去完整窗口时保护旧文件与状态，未知路径／链接硬阻断；四文件及数据库提交不构成单点原子发布，同步及中断修复期间必须停读写，包括直接 Parquet 扫描。只读检查不初始化、不清理 staging。故障处理与生产授权边界见[风险模型运维](../operations/risk-model.md)。

## 输出和退出

正常 ingest 与 repair 输出 RunResult JSON；业务 `SUCCESS` 返回 0，`FAILED`／`PARTIAL` 返回 1，诊断产物不完整独立表达，可能业务成功但诊断不完整。维护入口输出 JSON，成功返回 0，失败或非 OK 状态返回 1；参数解析错误由 argparse 返回 2。具体字段和状态语义见[接口参考](ingestion-interfaces.md)及[Meta 审计](../specs/meta-audit.md)。此处列出能力不构成生产执行授权或状态验收。
