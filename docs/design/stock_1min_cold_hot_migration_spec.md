# stock_1min 首次冷热迁移 Spec：空间受限路径

状态：**标准完整迁移流程保留；本次实际生产迁移已于 2026-11-26 按第 7 节 REDUCED 例外完成**。本次 cutoff 为 `2026-09-30`，最终生产库为 `data/warehouse.duckdb`，最终冷目录为 WSL `data/stock_1min_cold`；剩余风险及恢复产物见第 7 节。

本文细化[冷热存储主 Spec](stock_1min_cold_hot_storage_spec.md)第 9 节，解决 C/WSL 空间不足以同时保留旧大库和冷文件的问题。既有 D 盘全量备份只作为本次迁移输入；本文不制定生产备份、保留或灾难恢复政策。

## 1. 目标与边界

从同一份已核验备份生成一套一致的迁移产物：

- 小型候选 DuckDB：其他 Canonical、七张 Meta、约束/序列和 cutoff 之后的分钟热数据；
- 按日 Canonical Parquet：只包含 cutoff 及之前的分钟冷数据。

候选库与冷文件验收通过后，才允许处置 WSL 旧库并收缩虚拟磁盘。迁移不重新获取来源、不修复业务质量、不产生新 Publication，也不改变 Coverage、Unit 或十列业务语义。

## 2. 输入与产物

迁移命令需要显式提供：

| 参数 | 含义 |
|---|---|
| `source_backup` | D 盘既有全量备份，整个迁移只读 |
| `cutoff` | 冷区截止日期 |
| `export_root` | D 盘临时冷文件目录，不属于旧生产查询路径 |
| `candidate_path` | 候选 DuckDB 路径，优先位于 D 盘 |
| `final_db_path` | WSL 内最终生产库路径 |
| `final_cold_root` | 最终冷目录，可位于 D 盘或 WSL |

候选库和全部冷文件必须来自同一个 `source_backup`。备份身份至少记录路径、大小和 SHA-256；若备份与当前生产的最终回填状态不一致，停止迁移，不混合不同版本。

```text
source_backup
├── trade_date <= cutoff → export_root 下的按日冷文件
└── 其他 Canonical + Meta + 约束/序列 + trade_date > cutoff 分钟
                          → candidate_path
```

候选库不再保存冷历史的 DuckDB 原生行，分钟结构为逻辑 View、`stock_1min_hot` 和单表 storage 状态。

## 3. 迁移流程

### 3.1 预检

1. 分钟回填完成，停止相关读写，无活动 Run/WAL。
2. 核验备份可读、身份和最终回填状态；记录迁移参数。
3. 确认冷修复、recover 和冷热自动化验收已通过。
4. 导出后根据实际冷文件、候选库和运行余量重新核算 C/D 容量；容量不足不得进入旧库处置。

### 3.2 导出冷文件并构建候选库

1. 从备份按日读取 `canonical.stock_1min`，调用分钟存储模块的公共日文件写入能力生成 `export_root`。
2. 使用当前正式 DDL 新建候选库，复制其他 Canonical、七张 Meta、约束和序列，并只保留 cutoff 之后的分钟热行。
3. 建立 storage 状态和暂时指向 `export_root` 的逻辑 View；初始化与迁移不得新增 Publication。
4. 按交易日执行备份旧表与候选 View 的双向 `EXCEPT ALL`，同时覆盖冷文件和热表；核对十列类型、可空语义、逐日行数、Meta 和序列。
5. 记录每个冷文件的大小和 SHA-256，并完成冷-only、热-only、跨冷热、日期裁剪、dbt Serving 及真实 D 盘读取性能验证。

真实旧库可能仍保留 2026-11-18 零成交额处置前的 `amount NOT NULL` 物理约束。迁移允许将该旧约束放宽为当前正式契约要求的可空 `amount`，但不得改写既有业务值；候选可空性、源可空性及逐日双向集合对账共同构成验收证据。

若旧库处置前的迁移在完整冷文件导出后中断，可在同一入口显式使用 `--reuse-cold-files`。该模式只读复用既有 `export_root`，但必须使用全新的候选库和报告，不恢复旧候选 WAL。它先拒绝缺失、额外或 staging 文件，并重新核对全部日文件的物理 Schema、Hive 日期、排序和 SHA-256；空 staging 目录不属于未完成文件。随后仍须执行本节全部逐日集合对账、Canonical/Meta/序列、存储、查询和 dbt 门禁，不得用手工报告代替验收。

上述逐日全字段对账是迁移门禁；不得只凭文件生成成功或聚合行数宣称等价。

### 3.3 释放 WSL 并安装候选库

1. 候选库与冷文件整体验收通过后，由用户明确确认旧库处置。
2. 不需要先 DELETE 旧库冷行；以候选库替代旧大库，避免依赖原地 DELETE/VACUUM 的回收效果。
3. 关闭所有相关连接，再执行旧库处置和 WSL 虚拟磁盘收缩；分别核验实际文件大小和宿主释放空间。
4. 候选库关闭且无 WAL 后，从 D 盘复制到 `final_db_path` 的临时路径，核对 SHA-256并只读打开验证，再在 WSL 同文件系统内原子命名。

### 3.4 冷文件最终落点

**方案 A：留在 D 盘。**

- 在 D 盘同文件系统内将已验证目录命名为最终 `final_cold_root`；
- 更新候选库 storage 状态和 View；
- 验证最终路径、行数、边界和查询性能。

**方案 B：迁入 WSL。**

- 复制到 WSL 临时冷目录，逐文件核对大小和 SHA-256；
- 在 WSL 同文件系统内完成目录切换，再事务更新 `cold_root` 和 View；
- 验证最终行数、边界、dbt 和代表性查询。

D 盘到 WSL 的跨文件系统移动实际是复制＋删除，不得直接对活动查询目录执行。若文件和候选库身份均未改变，最终落点验证不重复全历史逐行对账；任何哈希或身份变化都必须停止并重新验证。

### 3.5 最终切换

只有在最终数据库路径和最终冷目录共同通过 `status/verify`、dbt 与代表性查询后，才恢复生产读写。旧生产路径的替换是显式维护动作，不由迁移脚本静默完成。

## 4. 失败与回滚边界

- 旧库处置前失败：停止迁移，旧生产保持完整，不自动清理迁移产物。
- 旧库处置后失败：保持停读写；D 盘备份、冷文件和候选库是恢复依据，不启动普通 ingestion 继续写候选库。
- 冷文件迁移失败：不得让 View 指向不完整的 WSL 目录；仍可使用已验证的 D 盘集合完成诊断。
- 文件缺失、哈希不符、Meta 差异或提交点不明：停止并报告，不自动选择修复。
- 正式恢复写入后的回滚必须显式处理新热数据，不提供自动反向迁移。

## 5. 代码复用与范围

一次性入口为 `scripts/migrate_stock_1min_cold_hot.py`，负责上述编排、候选库复制、路径安装和迁移报告。

日文件 Schema、排序、压缩、staging、读取和验证必须复用 `datasets/stock_1min_storage.py`；后续冷晋级使用同一实现。不得在迁移脚本中另写一套 Parquet 转换规则，也不为本次移动引入通用文件搬迁框架。

备份数据已是 Canonical，因此迁移不经过 Source Adapter、Runner 或业务 Publisher；无损门禁由源表与候选 View 的逐日集合对账承担。

## 6. 验收与清理

迁移报告至少记录：备份身份、全部路径和 cutoff、逐日对账、Meta/序列核对、冷文件清单与哈希、实际容量、D/WSL 最终落点、查询与 dbt 结果、所有中断或失败。

只有在最终生产验收完成后，才可由用户另行确认旧库、D 盘临时冷文件和候选副本的清理。任何临时目录都不得进入正式 View 的查询路径。

## 7. 一次性 REDUCED 恢复与迁移例外（2026-11-26）

状态：用户已明确批准本节风险豁免及后续迁移顺序；恢复、安装准备、生产激活及 WSL 冷文件搬迁入口均已实现并通过 Pilot。`attempt-05-reduced` 已于 2026-11-26 完成 REDUCED 恢复、安装准备、真实生产激活、用户宿主侧 WSL 收缩及 WSL 冷文件搬迁，最终报告为 `ACTIVE_REDUCED_WSL_ROOT`、`installed=true`。最终生产 cold_root 为 WSL `data/stock_1min_cold`，storage status 正常且无 WAL；D 盘源备份保留，旧 D 冷副本及迁移候选库已于当日经用户确认清理，详见[运维清理记录](../operations/stock_1min_cold_hot_runbook.md#8-用户确认的-d-盘旧产物清理-2026-11-26)。本节只适用于 2026-11-21 指定备份、`cutoff=2026-09-30` 和本次中断产物，不构成其他 Dataset 或后续迁移的通用政策。

### 7.1 豁免与保留边界

本方案只豁免 `stock_1min` 全历史逐行双向 `EXCEPT ALL`。剩余风险是未抽样日期可能存在行数不变但字段值不同的问题，简化验收无法保证发现。用户已明确接受该风险。

仍保留：源备份前后路径/大小/SHA-256、精确冷文件集合、全部冷文件一次 SHA-256 清单、逐交易日行数、冷热边界、边界及确定性抽样日全字段对账、其他 Canonical 和七张 Meta 的全量集合对账、Publication 序列、storage verify、dbt、代表性查询以及文件复制后的大小/SHA-256。不得将本例外扩大为取消其他 Canonical/Meta 对账或生产最终验收。

### 7.2 最小恢复入口

一次性入口仍为 `scripts/migrate_stock_1min_cold_hot.py`。`--recover-reduced-from` 指定中断候选库，其他业务参数与正常构建相同；`export_root` 必须已存在，`candidate_path`、报告和清单必须是全新路径，不得与 `--install`、`--reuse-cold-files` 或 `--install-from-report` 组合。

入口只复制中断数据库及其 WAL，在新副本上回放 WAL、CHECKPOINT 并确认无 WAL，原中断产物保持不动。DuckDB 中断复制可能丢失 `nextval` 的未落盘位置，而 WAL 后再次调用 `nextval` 也可能只在当前连接内有效。因此入口必须在必要时于恢复副本内事务性重建同名 Publication 序列到源 START 并恢复原 `publication_id` 默认值，再次 CHECKPOINT 并在只读重开后核对；不得只比较同一连接内的瞬时序列状态，也不得修改源库或既有 Publication 行。

恢复后依次执行：

1. 检查候选 storage 状态、cutoff、cold_root、逻辑 View、热表和可空 `amount`。
2. 核对全部冷日集合及 staging；全部文件检查物理 Schema、压缩、行组和 SHA-256，只有抽样日执行全行排序检查。
3. 分别汇总源表与候选逻辑 View 的逐交易日行数，要求所有日期完全一致，并与 Parquet 元数据行数交叉核对。
4. 对最早冷日、cutoff、最早/最新热日、每年第一个和最后一个有数据交易日及本次中断定向日 `2024-08-08` 执行全字段双向 `EXCEPT ALL` 和排序检查；样本不证明未抽样日期的逐行等价。
5. 对其他 Canonical、七张 Meta 和 Publication 序列执行完整对账。
6. 执行 storage verify、冷/热/跨区、单日、单周、单股历史和全历史查询以及 dbt build。

### 7.3 REDUCED 报告、安装准备与普通安装隔离

恢复报告必须记录 `status=OK_WITH_WAIVERS`、`acceptance_mode=REDUCED`、豁免项、替代检查、剩余风险、恢复副本与源身份、冷清单身份、逐日行数、抽样结果、其他表对账、查询和 dbt。初始阶段为 `RECOVERED_REDUCED_CANDIDATE` 且 `installed=false`。

普通 `--install-from-report` 只接受原 `status=OK`，必须拒绝 REDUCED 报告。`--stage-reduced-install` 是唯一允许的 REDUCED 安装准备入口：它核对报告和冷清单身份，安装 D 盘最终冷目录、更新候选 View、CHECKPOINT，再复制到 WSL 同目录的唯一临时候选并完成 storage、查询和 dbt。临时文件名必须避免点前缀及多段点号，防止 dbt 把名称解析为错误 Catalog。

准备成功后的阶段为 `STAGED_REDUCED_D_ROOT`，仍保持 `installed=false`、`production_replaced=false`。已存在的最终生产路径必须保持字节不变，重复 staging 必须拒绝；不得手工改写报告状态或直接覆盖生产库。

### 7.4 已批准的生产迁移顺序

1. 安装准备已实现：将通过 REDUCED 验收的候选库指向 D 盘最终冷目录 `/mnt/d/quant_data_cold`，完成只读验证。
2. 安装准备已实现：候选库关闭且无 WAL 后复制到 WSL 临时路径，核对 SHA-256，并完成 dbt 和代表性查询；旧生产保持完整。
3. 生产激活已于 2026-11-26 经用户明确确认后执行：旧生产库已处置，候选已原子命名为 `data/warehouse.duckdb`；无 WAL、源备份、状态/序列及冷热读取均通过，报告为 `ACTIVE_REDUCED_D_ROOT`。
4. WSL 收缩已于 2026-11-26 由用户在 Windows 宿主完成；该步骤不提供自动代码。D 盘源备份继续作为唯一旧库恢复依据。
5. WSL 冷文件搬迁已于 2026-11-26 完成：将冷文件复制到 WSL 临时目录，逐文件核对大小/SHA-256，完整后原子命名为 `data/stock_1min_cold`，事务更新生产 cold_root 和 View，并通过逻辑 View 读取最近冷日和首个热日；最终报告为 `ACTIVE_REDUCED_WSL_ROOT`。

任何安装失败均保持停读写；D 盘备份和冷文件不得自动清理，恢复写入后的回滚仍须显式处理新热数据。生产激活完成、WSL 搬迁前，`cold_root=/mnt/d/quant_data_cold`，3,338 个冷日文件和 41,685,502 个热行可读，Publication 序列 START 16045027；临时候选原路径已消费。搬迁后的当前生产 cold_root 为 WSL `data/stock_1min_cold`。其后已完成[35 个股票日冷修复验收](../operations/stock_1min_cold_amount_repair_20261126.md)，并经用户确认删除旧 D 冷副本及迁移候选库；D 盘全库源备份仍保留。
