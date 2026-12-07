# 生产部署与风险快照

本页保留 11 月 27 日部署与业务状态的历史来源；**当前恢复材料为 2026-12-06 指数权重约束迁移前建立并核验的成对副本**，见“最新恢复材料 2026-12-06”。早期备份和恢复叙述仅记录当时事实，实际操作前仍须重新核查。

## 运维变更 2026-12-07：2026-11 Landing 原始证据归档

为缓解 WSL 磁盘占用，手工将 `data/landing/` 中全部 2026-11 月条目流式打包归档至独立目录 `/mnt/d/quant_data_archives/landing/`（与生产备份目录 `/mnt/d/quant_data_backups/` 隔离），归档验证通过后再删除 WSL 源条目：

- 归档范围：5,625 个顶层条目（5,618 个已完结 `PARTIAL`／`FAILED` Run 目录及 7 个 11 月 `daily-backfill-*` 控制目录与标记文件）、158,335 个文件，原始 11.67 GiB；本地保留 `data/landing/` 目录及 2026-12 月的 95 个近期目录（约 764 MiB）。
- 归档产物与校验：`landing-2026-11.tar.gz`（867,795,556 字节，约 0.81 GiB）、清单 `landing-2026-11.manifest.txt`、校验文件 `landing-2026-11.tar.gz.sha256`（`75eb3160d3241164893f2186f10ddf048549ce9c987a359408edfd6456e9dbe8`）；删除前已全量流式读取压缩包，确认顶层条目数与常规文件数与源清单完全一致。
- 边界与查询方式：未修改 `warehouse.duckdb` 中的业务表或 `meta.*` 审计记录（`meta.run.artifact_dir` 与 `meta.request_attempt.evidence_path` 仍记录原路径），未触动 12-06 恢复点，本次为单次手工运维、并非自动归档 CLI。日后排查 2026-11 月历史 `run_id` 时，可先检索 `landing-2026-11.manifest.txt`，再按单目录提取：`tar -xzf /mnt/d/quant_data_archives/landing/landing-2026-11.tar.gz -C /tmp <run_id>`。

## 最新业务变更 2026-12-06：指数历史权重

[2013 年起五指数历史日权重已上线验收](../archive/implementation-notes/index-weight-production-20261206.md)：范围内 16,629 个候选 Unit 全部执行，16,199 个 PUBLISHED、8,383,600 行，仅剩中证1000早期 430 个 `-76` FAILED；逐 Unit 行数对账和 Canonical 质量检查通过。权重和下限经用户确认调整为 99.5，44 个辅助字段缺失／零权重占位 Unit 已按确认政策补发。近期日度权重仍未恢复，详见[非分钟缺口](daily-gaps.md)和[源可用性](index-weight-availability.md)。

## 最新业务变更 2026-12-05：风险模型

[日频风险模型已逐年全历史上线验收](../archive/implementation-notes/risk-model-production-20261205.md)：覆盖 `2014-02-28` 至当前已发布上游末日 `2026-12-03`，共 3,105 个交易日。四张 `serving.risk_*` View 提供 12,005,056 行暴露、127,305 行因子收益、11,988,023 行特质收益及 3,105 行诊断；12,420 个 Parquet 合计 1.218530803 GiB。

全文件 SHA-256／源指纹／Schema／行数／View 校验为 OK / UP_TO_DATE，dbt 零尾部宽限测试 pass、failures=0。13 项独立全历史检查异常为 0，四个既有单日参考样本全部逐值一致。13 个年度 CLI 加首日试运行累计约 41 分 34 秒，年度进程峰值 RSS 3.24 GiB。

R² 均值为 20.17%、中位数为 18.23%；每日最大风格 VIF 的 95 分位为 3.96、最高为 5.65，分布和九个风格累计系数曲线已留证。25 个受保护对象的行数和行哈希前后相同，分钟／五分钟源文件元数据摘要相同；没有修改采集 Meta 或 Canonical，没有追新 12-01 恢复点。结束时无 RUNNING、PENDING、WAL、待恢复冷修复或风险 staging。日常主链已补入 risk sync／verify，未新增自动调度。

## 业务变更 2026-12-05：五分钟行情

[五分钟行情已全量上线验收](../archive/implementation-notes/stock-5min-20261205.md)：生产 `data/stock_5min/files/` 有 3,379 个日文件，覆盖 `2013-01-04` 至 `2026-12-03` 的 13,403,813 个已发布分钟证券日，共 643,383,024 行；实测 15,679,242,328 字节（14.602432 GiB），满足 `<15 GiB` 历史容量要求。`serving.stock_5min` 为 18 列 View，全文件哈希与源指纹验证为 OK／UP_TO_DATE，独立全局不变量检查异常为 0。

本次另复验既有交易状态表：两项 ERROR 测试通过，WARN 仍为限价冲突 88／停牌冲突 40，表仍有 13,417,027 行。14 张 Canonical 原生表、7 张 Meta、交易状态表和分钟存储状态的行数及行哈希聚合前后相同；源冷文件的路径、大小、修改时间相同，本轮未重算源冷文件内容哈希。结束时无 RUNNING、PENDING、WAL 或未闭合冷修复。日常手册已加入五分钟 sync／verify，未新增自动调度；12-01 恢复点未轮换或追新。

## 业务变更 2026-12-04

[SSE 日历](../archive/backfills/trade-calendar-2010-2012-20261204.md)已补齐至 2010，逐日覆盖无缺口；[日终交易状态 Table](../archive/implementation-notes/stock-trading-status-20261204.md)已构建验收，含 13,417,027 行，ERROR 为 0，已知源冲突保留 WARN。12-01 恢复点未追新。

## 最新恢复材料 2026-12-06

指数权重辅助字段约束迁移前建立并验证了新恢复点 `20261206T123803`；此前恢复点已在新点全部核验通过后删除，不能再作为现存恢复依据。现有一份配套恢复点：

- 数据库：`/mnt/d/quant_data_backups/warehouse-20261206T123803-cold-hot.duckdb`，5,647,118,336 字节，源与副本 SHA-256 一致。
- 冷文件：`/mnt/d/quant_data_backups/stock_1min_cold-20261206T123803/files/`，3,338 个，约 32.35 GiB，独立重读目的哈希全部一致。
- 清单：`/mnt/d/quant_data_backups/recovery-20261206T123803.json`，状态 VERIFIED；同目录有 `RESTORE-20261206T123803.md`。

副本原生表/Meta/序列一致；显式使用 D 盘冷副本的临时分钟 View 核对 3,229,888,330 行、逐日计数和 NULL 成交额样本通过。数据库内部仍保留原 WSL cold_root/View，不能把直接打开副本后的原 View 查询当成 D 冷副本读取。该点包含此前已回填的16,155个指数日，但不包含随后的辅助字段约束迁移及44个 Unit 补发。

这次形成并核验了当时布局的一致数据材料，不代表通用备份 CLI、自动轮换、覆盖恢复、异机灾备或恢复后新数据处理已经完成。执行范围见[指数权重上线记录](../archive/implementation-notes/index-weight-production-20261206.md)；[12-01 单次备份记录](../archive/backups/current-layout-20261201.md)仅保留历史事实，后续默认新副本验证后再删旧副本的边界不变。

## 布局与验收

[分钟状态原报告](../archive/originals/data/reports/minute_gap_status_20261125/README.md)记载 11-26 冷热切换完成，11-27 的生产读取为 `canonical.stock_1min` View，cutoff `2026-09-30`，3,338 个冷日文件在 WSL `data/stock_1min_cold`，较新日期在热表。该时点 verify 为 OK，无待恢复冷修复、RUNNING Run 或 PENDING Unit。此为当时观察，不是今天验证结果。

迁移采用用户对特定备份和中断产物批准的 REDUCED 例外：未抽样历史日期没有与旧库全字段逐行对账，仍有行数相同但值不同的残余风险。它不推广到其他迁移，也不证明全历史数据准确；细节见[迁移历史](../archive/migrations/first-cold-hot-20261126.md)。11-26 的 [amount 冷修复验收](../archive/originals/docs/operations/stock_1min_cold_amount_repair_20261126.md)记录 35 个股票日、32 次成功 Run、新增 8,435 行；生产验收的是成功路径，故障注入来自独立测试库，未消除迁移残余风险。

业务覆盖和缺口分别见[非分钟状态](daily-gaps.md)和[分钟状态](minute-gaps.md)。11-27 手册的覆盖尾部、权重初始化和首次补窗均是当时的门禁输入，不能当作之后已完成；完整顺序见[日常运维](../operations/daily-incremental.md)。

## 历史恢复材料与仍待决的能力

[11-27 日常手册](../archive/originals/docs/operations/daily_incremental_production_runbook.md#23-当前恢复点不是现布局的同等副本)记载唯一全库恢复点是 11-21 的冷热切换前原生库，落后于 35 个修复目标，不包含上述新增 8,435 行及对应成功审计，也不是当前 DuckDB＋外部冷文件布局的同等副本。11-26 清理记录称 D 盘旧冷副本及迁移候选已删除，不能作为现存恢复材料；当时保留的 staging 旧文件仅服务单次操作恢复。上述是 11 月 27 日材料状态；12 月 1 日旧原生备份也已按明确授权删除，现存恢复点见本页最新一节。

首次日常批次前，原手册要求建立并验证当前布局的恢复点；冷文件、清单、cutoff 和 View 需要与数据库一致。现有冷修复 `recover` 不等于完整灾备，也没有通用日常备份 CLI。恢复目标、材料保留及验证方案仍待决定，见[完整恢复待决材料](../proposals/backup-recovery.md)。[11-03 本机演练](../archive/originals/docs/operations/warehouse_backup_restore_20261103.md)是旧阶段原生库临时恢复查询，不证明当前冷热布局、异机恢复或新热写入回滚；其旧 WSL 备份路径不再适用。生产全文件备份边界见 [AGENTS](../../AGENTS.md)。

日常手册提出串行执行、补窗与周期维护，不表示自动调度已启用，也不构成当前生产启动授权。供应商终态、历史完整性和 PIT 均不由成功 Publication 保证。

来源还包括[冷热原手册](../archive/originals/docs/operations/stock_1min_cold_hot_runbook.md) §7–8、[迁移规范](../archive/originals/docs/design/stock_1min_cold_hot_migration_spec.md) §7；旧项目 README 的 11-03 准备状态仅为当时阶段，不能覆盖上述后续记录。
