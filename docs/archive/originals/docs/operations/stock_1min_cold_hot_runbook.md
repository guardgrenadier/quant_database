# stock_1min 冷热存储运维 Runbook

状态：2026-11-26 已按首次迁移 Spec 第 7 节 REDUCED 例外完成生产切换。当前生产 cutoff 为 `2026-09-30`，冷目录为 WSL `data/stock_1min_cold`，storage status 正常；分钟全历史逐行对账的剩余风险及恢复产物见迁移 Spec。

依据：[冷热存储 Spec](../design/stock_1min_cold_hot_storage_spec.md)和[首次迁移 Spec](../design/stock_1min_cold_hot_migration_spec.md)。本文不改变分钟业务契约。

## 1. 布局与访问边界

- 下游只读 `canonical.stock_1min`；它是十列逻辑 View。
- 普通 ingestion 只写 `canonical.stock_1min_hot`，目标区间必须整体晚于 `cold_cutoff`。
- 冷文件固定为 `<cold_root>/files/trade_date=YYYY-MM-DD/data.parquet`，物理九列不含 `trade_date`，ZSTD、行组上限 1,048,576，文件内按 `ts_code,bar_time` 排序。
- 冷区 `trade_date <= cold_cutoff`，热区严格晚于 cutoff；View 使用 `UNION ALL`，不去重或自动修复重叠。
- `storage.stock_1min_state` 是唯一新增控制表。没有状态行时是热-only；已有冷热 View 不会被重复初始化重置。
- 旧原生 `canonical.stock_1min` 会被初始化拒绝，必须先走显式迁移。首次启用冷热至少需要一个已验证冷日文件，因为 DuckDB 不接受空 Parquet glob。
- 冷修复、晋级、迁移和 dbt 均按停读写维护窗口执行；不提供冷修复在线原子切换。

遵循[全局产物约定](../design/ingestion_v3.2_implementation.md)：生产分钟 ingestion、回填、修复和例行运维继续禁止 `--keep-artifacts`，避免 Artifacts 导出完整冷热历史；完整 walkthrough 仅用于开发新 Dataset pipeline 的规模受控独立库。当前 CLI 不自动识别环境，运维命令必须显式遵守该边界。

## 2. 状态与验证

```bash
uv run --frozen python -m quant_data minute-storage status --db /path/to/warehouse.duckdb
uv run --frozen python -m quant_data minute-storage verify --db /path/to/warehouse.duckdb
# 需要完整文件身份时：
uv run --frozen python -m quant_data minute-storage verify --with-hashes --db /path/to/warehouse.duckdb
```

`verify` 核对状态/View、九列 Schema、Hive DATE、排序/压缩/行组、冷热边界、额外或缺失文件，以及逻辑行数与当前 Coverage→Publication 的逐日汇总。它只报告，不修复。`ATTENTION_REQUIRED` 或 `FAILED` 都不得忽略。

## 3. 冷晋级

先确认无活动分钟 Run、无未完成冷修复，并生成只读计划：

```bash
uv run --frozen python -m quant_data minute-storage plan-promotion \
  --db /path/to/warehouse.duckdb --cutoff YYYY-MM-DD --cold-root /absolute/path/to/cold
```

已有状态时 `--cold-root` 可省略；若提供则必须与状态一致。计划范围为 `(old_cutoff,new_cutoff]`，首次晋级为该 cutoff 之前的全部热行。

复核日期和行数后执行：

```bash
uv run --frozen python -m quant_data minute-storage promote \
  --db /path/to/warehouse.duckdb --cutoff YYYY-MM-DD --cold-root /absolute/path/to/cold
```

逐日文件先经双向 `EXCEPT ALL`，再在一个 DuckDB 事务中更新 cutoff、重建 View 并删除热行。晋级不产生 Publication、不改变 Coverage。普通失败保留旧 cutoff 和热行并清理本次新文件；进程中断残留由下次 plan/promote 重新验证或从热行重建，不能当成已晋级事实。

## 4. 冷修复

整个目标区间必须位于冷区；跨 cutoff 不自动拆分。停止所有读写和研究进程后执行。

银河代码子集示例：

```bash
uv run --frozen python -m quant_data minute-storage repair \
  --db /path/to/warehouse.duckdb --start-date YYYYMMDD --end-date YYYYMMDD \
  --ts-code 000001.SZ --parallel 2 --landing-dir /path/to/landing
```

本地单日 Parquet 示例：

```bash
uv run --frozen python -m quant_data minute-storage repair \
  --db /path/to/warehouse.duckdb --start-date YYYYMMDD --end-date YYYYMMDD \
  --source-parquet /path/to/YYYYMMDD.parquet --landing-dir /path/to/landing
```

本地源不接受 `--parallel` 或 `--ts-code`。Adapter、完整网格、Validator 和审计不变；只有发布器改为冷文件协议。每个受影响日保留非合格 Unit 的旧行，只替换合格 Unit。Publication 行数仍是合格 Candidate 行数，不是整日文件行数，dispositions 随共享元数据逻辑保留。

文件在 staging 完成逐行验证，旧文件副本和操作日志保存在 `staging/<run_id>/`。全部文件替换后才提交 Publication/Coverage/RunUnit；旧副本在操作验收完成前不得删除。

既有本地/银河回填与修复脚本会读取 cutoff：热-only 或纯热请求走原 ingest，纯冷请求走本修复入口，跨区请求停止。

## 5. 中断恢复

发现未完成冷修复时，普通 ingest、repair、promote 和普通 `meta reconcile` 都会拒绝。确认进程已经退出后，首先执行：

```bash
uv run --frozen python -m quant_data minute-storage recover --db /path/to/warehouse.duckdb
```

`recover` 不获取新数据，只处理一个未完成操作：

- 无对应已提交 Publication：用操作目录旧副本恢复日文件；
- Publication 集合与日志完全匹配：保留新文件并核对 SHA-256、Schema、逐行 View 和存储状态；
- 多操作、部分 Publication、路径/cutoff 变化或文件身份不明：停止报告，不自动选择。

文件验证完成后才按既有审计规则收尾遗留 Run。不要先直接运行 `meta reconcile`。

## 6. 首次迁移与路径安装

迁移输入是只读的旧原生库备份；不得在回填未完成、有 RUNNING/WAL 或冷修复能力未验收时开始。以下路径均为显式参数，示例不代表生产授权：

```bash
uv run --frozen python scripts/migrate_stock_1min_cold_hot.py \
  --source-backup /path/to/source-backup.duckdb --cutoff YYYY-MM-DD \
  --export-root /path/to/export-cold --candidate-path /path/to/candidate.duckdb \
  --final-db-path /path/to/final/warehouse.duckdb --final-cold-root /path/to/final/cold \
  --report /path/to/migration-report.json
```

默认只创建独立候选产物，执行逐日全字段对账、其他 Canonical 表与 Meta/序列核对、存储验证、单日/单周/冷热/跨区查询及 dbt build。源备份在前后核对路径、大小和 SHA-256。

若上次迁移在旧库处置前中断，且完整冷日文件已经导出，可在首次构建命令追加 `--reuse-cold-files`，保持 `export_root` 指向既有目录，并为 `candidate_path` 和 `report` 提供全新路径。该模式不会调用日文件导出或改写 Parquet，也不恢复旧候选库 WAL；它拒绝缺失、额外或 staging 文件，重新核对全部文件的物理 Schema、Hive 日期、排序和 SHA-256，再执行与新导出相同的逐日全字段对账、Canonical/Meta/序列、存储、查询和 dbt 门禁。空 staging 目录允许保留到安装阶段清理。只有报告明确记录 `cold_files_reused=true` 且全部验收通过，复用产物才可进入第二阶段。

候选验收完成且旧库处置、WSL 收缩结束后，可使用已有报告执行第二阶段安装（无需重跑全历史导出）：

```bash
uv run --frozen python scripts/migrate_stock_1min_cold_hot.py \
  --install-from-report /path/to/migration-report.json
```

受控 Pilot 也可在首次构建命令末尾追加 `--install` 一次完成。安装只接受不存在的 `final_db_path` 和 `final_cold_root`：同文件系统冷目录原子重命名，跨文件系统逐文件复制并核对大小/SHA-256 与 fsync 后重命名；候选库 `CHECKPOINT` 且核验无 `.wal` 后复制到最终新路径并只读验证。脚本不会覆盖现有生产库，不会删除旧库/备份，也不会收缩 WSL。

报告记录输入身份、全部路径、逐日对账、其他 Canonical 表与 Meta/序列核对、文件清单及哈希、容量、查询和 dbt 结果。真实生产性能、最终切换和旧产物清理均不在当前已完成范围内。

## 7. 一次性 REDUCED 中断恢复（2026-11-26 用户批准）

本节只用于当前备份、cutoff 和中断候选。用户已接受不做分钟全历史逐行对账，以全日期行数及边界/年度抽样对账替代；未抽样日期仍可能存在行数不变但字段值不同的风险。其他 Canonical、七张 Meta 和序列仍执行全量对账。

```bash
uv run --frozen python scripts/migrate_stock_1min_cold_hot.py \
  --recover-reduced-from /path/to/interrupted/candidate.duckdb \
  --source-backup /path/to/source-backup.duckdb --cutoff YYYY-MM-DD \
  --export-root /path/to/existing-export-cold \
  --candidate-path /path/to/new/recovered-candidate.duckdb \
  --final-db-path /path/to/final/warehouse.duckdb \
  --final-cold-root /path/to/final/cold \
  --report /path/to/reduced-acceptance.json
```

恢复入口只在副本上回放 WAL；针对 DuckDB 中断复制可能丢失 `nextval` 位置、WAL 后再次 `nextval` 重开仍可能复位的行为，必要时会事务性重建同名序列到源 START 并恢复原 `publication_id` 默认值，CHECKPOINT 后在只读重开中核对，不修改源库或既有 Publication 行。随后核对全部冷文件及一次 SHA-256 清单、全部逐日行数、抽样全字段、其他 Canonical/Meta/序列、storage、查询和 dbt。成功输出 `OK_WITH_WAIVERS`、`acceptance_mode=REDUCED` 和剩余风险，不代表原完整无损验收通过。普通 `--install-from-report` 会拒绝该报告。

2026-11-26 真实恢复产物为 `/mnt/d/quant_data_cold_hot_migration/attempt-05-reduced/candidate.duckdb`，报告及冷清单分别为同目录 `acceptance.json` 与 `candidate.cold-manifest.json`。报告为 `OK_WITH_WAIVERS`、`installed=false`：3,338 个冷文件、3,369 日计数、31 个抽样全字段、其他 Canonical/Meta 和序列均通过，storage 与 dbt 正常，候选无 WAL。源备份 SHA-256 为 `1b5b7742cb3b6e3c29d1e6d1db44595c5442d65015bad01259f794dc078444bf`；生产旧原生表和 2026-11-21 21:38:11 回填终点未改变。

恢复报告通过后，可执行安装准备：

```bash
uv run --frozen python scripts/migrate_stock_1min_cold_hot.py \
  --stage-reduced-install /path/to/reduced-acceptance.json
```

该入口核对报告与冷清单身份，将冷目录安装到报告指定的 D 盘最终路径，更新候选 View 和 CHECKPOINT，再复制到 WSL 生产目录下的唯一临时候选，完成 storage、代表性查询和 dbt。临时文件名使用 Catalog 安全的字母、数字、下划线与连字符。成功阶段为 `STAGED_REDUCED_D_ROOT`，仍是 `installed=false`、`production_replaced=false`；已有生产库保持字节不变，重复 staging 会拒绝。

2026-11-26 安装准备完成时：D 冷目录为 `/mnt/d/quant_data_cold`，WSL 临时候选为 `data/warehouse-reduced-installing-90e10dc213464146b3248c76fa6069cf.duckdb`。候选无 WAL，storage 与 dbt 通过；当时生产库大小、mtime、旧原生表及回填终点均未改变，报告为 `OK_WITH_WAIVERS`、`installed=false`。

真实 STAGED 报告经用户再次明确确认后，执行生产激活：

```bash
uv run --frozen python scripts/migrate_stock_1min_cold_hot.py \
  --activate-reduced-install /path/to/reduced-acceptance.json
```

激活入口检查候选无 WAL、源备份存在、生产无活动 Run/WAL、候选状态和序列一致，并要求候选与生产同目录、同文件系统。删除旧生产后将候选原子命名为最终路径，只做布局和热区读取检查，输出 `ACTIVE_REDUCED_D_ROOT`、`installed=true`。该操作不自动执行 WSL 收缩。

新生产使用 D 冷目录且用户完成 Windows 侧 WSL 收缩后，执行冷文件搬迁：

```bash
uv run --frozen python scripts/migrate_stock_1min_cold_hot.py \
  --move-reduced-cold-to-wsl /path/to/reduced-acceptance.json
```

搬迁目标固定为生产库同目录 `stock_1min_cold`。入口复制到唯一临时目录，逐文件核对大小和 WSL 目标 SHA-256，原子命名后事务更新生产 cold_root/View，并实际读取最近冷日和首个热日，输出 `ACTIVE_REDUCED_WSL_ROOT`。D 冷源不删除，重复搬迁会拒绝。

2026-11-26 生产激活已完成：报告为 `ACTIVE_REDUCED_D_ROOT`、`installed=true`，临时候选原路径已消费。新生产为逻辑 View＋热表，`cold_root=/mnt/d/quant_data_cold`，storage status 正常；冷日 2026-09-30 返回 1,343,416 行、热日 2026-10-08 返回 1,343,434 行，序列 START 16045027。D 盘源备份和冷目录均保留。

2026-11-26 用户已在 Windows 宿主完成 WSL 收缩，随后 WSL 冷文件搬迁完成。最终报告为 `ACTIVE_REDUCED_WSL_ROOT`、`installed=true`；3,338 个冷文件共 34,731,016,095 字节位于 WSL `data/stock_1min_cold`，生产无 WAL，storage status 正常，序列 START 16045027。D 盘源备份和 `/mnt/d/quant_data_cold` 均保留；不得未经用户确认删除恢复备份或历史产物。


## 8. 用户确认的 D 盘旧产物清理 2026-11-26

2026-11-26 23:49 已经用户明确授权完成清理：删除 `/mnt/d/quant_data_cold` 旧冷副本，以及 `/mnt/d/quant_data_cold_hot_migration/` 下根目录和 attempt-02、attempt-03-reuse、attempt-04-reduced、attempt-05-reduced 的候选数据库及存在的配套 WAL，共 7 个候选文件。历史章节中“D 冷目录和候选仍保留”描述清理前状态，不表示这些路径现在可用于恢复。

实际删除约 49.88 GiB，D 盘可用约 99.67 GiB。原 `/mnt/d/quant_data_backups/warehouse-20261121T231122+0800-before-cold-hot.duckdb` 全库恢复点、网盘 stock_1min 原文件、迁移 acceptance.json、candidate.cold-manifest.json 和现有日志均保留。没有删除或轮换全库备份。

生产仍使用 WSL `data/stock_1min_cold`；数据库文件身份及 3,338 个活动冷文件的大小/修改时间均未改变，正式 storage verify 为 OK。详细白名单、保留项哈希和空间变化见[清理记录](../../../../../data/probes/cleanup_d_migration_20261126/cleanup.json)。
