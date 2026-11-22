# stock_1min 冷热存储运维 Runbook

状态：冷热代码与临时独立库 Pilot 已实现；生产 cutoff、`cold_root`、切换和真实性能验收尚未执行。

依据：[冷热存储 Spec](../design/stock_1min_cold_hot_storage_spec.md)和[首次迁移 Spec](../design/stock_1min_cold_hot_migration_spec.md)。本文不改变分钟业务契约。

## 1. 布局与访问边界

- 下游只读 `canonical.stock_1min`；它是十列逻辑 View。
- 普通 ingestion 只写 `canonical.stock_1min_hot`，目标区间必须整体晚于 `cold_cutoff`。
- 冷文件固定为 `<cold_root>/files/trade_date=YYYY-MM-DD/data.parquet`，物理九列不含 `trade_date`，ZSTD、行组上限 1,048,576，文件内按 `ts_code,bar_time` 排序。
- 冷区 `trade_date <= cold_cutoff`，热区严格晚于 cutoff；View 使用 `UNION ALL`，不去重或自动修复重叠。
- `storage.stock_1min_state` 是唯一新增控制表。没有状态行时是热-only；已有冷热 View 不会被重复初始化重置。
- 旧原生 `canonical.stock_1min` 会被初始化拒绝，必须先走显式迁移。首次启用冷热至少需要一个已验证冷日文件，因为 DuckDB 不接受空 Parquet glob。
- 冷修复、晋级、迁移和 dbt 均按停读写维护窗口执行；不提供冷修复在线原子切换。

生产分钟继续禁止 `--keep-artifacts`，避免 Artifacts 导出完整冷热历史。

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

候选验收完成且旧库处置、WSL 收缩结束后，可使用已有报告执行第二阶段安装（无需重跑全历史导出）：

```bash
uv run --frozen python scripts/migrate_stock_1min_cold_hot.py \
  --install-from-report /path/to/migration-report.json
```

受控 Pilot 也可在首次构建命令末尾追加 `--install` 一次完成。安装只接受不存在的 `final_db_path` 和 `final_cold_root`：同文件系统冷目录原子重命名，跨文件系统逐文件复制并核对大小/SHA-256 与 fsync 后重命名；候选库 `CHECKPOINT` 且核验无 `.wal` 后复制到最终新路径并只读验证。脚本不会覆盖现有生产库，不会删除旧库/备份，也不会收缩 WSL。

报告记录输入身份、全部路径、逐日对账、其他 Canonical 表与 Meta/序列核对、文件清单及哈希、容量、查询和 dbt 结果。真实生产性能、最终切换和旧产物清理均不在当前已完成范围内。
