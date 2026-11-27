# stock_1min 冷热存储 Spec V1

日期：2026-11-19。状态：**已实现；2026-11-26 已按首次迁移 Spec 第 7 节的 REDUCED 风险例外完成生产切换与真实查询验收**。当前生产为逻辑 View＋热表，冷目录位于 WSL `data/stock_1min_cold`；本次未执行分钟全历史逐行对账，剩余风险及产物见[首次迁移 Spec](stock_1min_cold_hot_migration_spec.md)。

依据：[核心架构](core_design.md)、[技术设计与实现边界](ingestion_v3.2_implementation.md)及既有银河/本地分钟契约。本文只改变分钟数据的物理存储，不改变来源转换、完整网格、状态、Unit 或参考价语义。

## 1. 设计决定与范围

1. `canonical.stock_1min` 成为下游使用的只读 View，逻辑十列不变。
2. 近期数据保存在 DuckDB 原生表 `canonical.stock_1min_hot`。
3. 历史数据保存为按 `trade_date` 分区的 Canonical Parquet，不使用网盘原始文件代替。
4. 冷文件按日生成；晋级操作可以按月批量执行。
5. 个人研究场景继续采用受控串行访问，**不引入长期冷文件版本、ACTIVE/RETIRED 文件表或通用事务性数据湖组件**。
6. 冷修复在停止读写的维护窗口执行，以固定日文件路径、原子替换、旧文件暂存副本和操作日志支持中断回滚。

生产 `cold_root`、首次 cutoff 和热窗口长度是部署参数。初始建议热区保留最近两个自然月，每月晋级一次，但不是业务 invariant。

**生产备份、灾难恢复和数据保留策略不在本文范围，后续单独讨论。** 冷修复操作目录中的旧文件暂存副本只用于该次修复的回滚，不构成生产数据保护方案。

## 2. 目标与不变量

目标：降低存储成本，同时保留下游查询、每日热发布和历史修复能力。

核心 invariant：

1. 逻辑键仍为 `(ts_code, trade_date, bar_time)`，十列类型和所有业务值不变。
2. 冷区为 `trade_date <= cold_cutoff`，热区为 `trade_date > cold_cutoff`；两边不得重叠或留洞。
3. `meta.coverage` 继续表达历史缺口。cutoff 不表示冷区所有 Unit 均已成功。
4. 普通 ingestion 只能写热区；冷区变更只能来自显式冷修复、晋级或迁移流程。
5. 热表业务替换与 Publication/Coverage/RunUnit 仍在同一 DuckDB 事务中提交。
6. 冷晋级只改变物理位置，不创建新 Publication，不改变逻辑行。
7. 冷修复使用新 Run 和新 Publication，失败 Unit 的旧事实保持不变。
8. 外部文件替换与 DuckDB 提交不是同一个原子事务；冷修复必须通过离线操作日志和恢复入口闭合中断状态。

不修改其他 Dataset，不引入新依赖，不改变现有七张审计 Meta 表。

## 3. 存储结构与初始化

```text
canonical.stock_1min                     对外只读 View
├── <cold_root>/files/...                trade_date <= cold_cutoff
└── canonical.stock_1min_hot             trade_date > cold_cutoff

storage.stock_1min_state                 唯一一张存储控制表
meta.*                                   既有审计语义不变
serving.stock_1min_with_reference        继续读取逻辑 View
```

新数据库可先使用热表＋热-only View。分钟 DDL 使用 `CREATE TABLE IF NOT EXISTS` 创建热表，使用 `CREATE VIEW IF NOT EXISTS` 创建热-only View；已有冷热 View 不得因重复 `db.initialize()` 被替换。

`db.initialize()` 对分钟额外检查：

- 逻辑关系必须是 VIEW，`write_table` 必须是 BASE TABLE；
- View 和热表分别符合十列名称、顺序和类型契约；
- 旧原生 `canonical.stock_1min` 必须明确拒绝并要求显式迁移。

DuckDB 1.5.6 探查已确认：已有原生表时，`CREATE VIEW IF NOT EXISTS` 会静默跳过。因此不能只靠 DDL 或逻辑 Schema 对比识别旧布局，也不得向空热表写入而让下游继续读取旧表。

## 4. 日文件与 View

### 4.1 日文件契约

目录固定为：

```text
<cold_root>/
├── files/
│   └── trade_date=2024-04-17/
│       └── data.parquet
└── staging/
    └── <operation_id>/
```

- `trade_date` 是 Hive 分区键，不在 Parquet 主文件中重复保存。
- 主文件包含其余九列：`ts_code, bar_time, status, open, high, low, close, volume, amount`。
- View 将分区键和九列组合为原十列顺序；`trade_date` 为 DATE，`bar_time` 为 TIME，数值精度和可空语义不变。
- 文件内按 `(ts_code, bar_time)` 排序，使用 ZSTD，`ROW_GROUP_SIZE=1_048_576`。
- 一个日文件包含该日当前已发布的全部行；FAILED、UNKNOWN 或从未发布的 Unit 不补造。
- 没有已发布行的日期可以没有文件，业务缺口仍由 Coverage 解释。
- `staging/` 永远不属于查询路径。

V1 使用固定路径 `data.parquet`，不长期保留文件版本。只有冷修复可以在停读写维护窗口替换该文件；其他流程不得修改已晋级日期的文件。

### 4.2 最小 storage Schema

只保留一张表：

```text
storage.stock_1min_state
- singleton        单例约束
- cold_cutoff      当前冷区截止日期
- cold_root        冷文件绝对根目录
- layout_version   日分区及 View 布局版本
- updated_at       最近状态变更时间
```

热-only 数据库可以没有状态行；冷热模式必须恰好一行。

不建立文件表。日常文件验证直接读取日目录、Parquet 元数据和当前 Coverage→Publication 行数，不向七张审计 Meta 增加存储字段。

### 4.3 逻辑 View

View SQL 只由一个分钟存储模块生成：

```sql
CREATE OR REPLACE VIEW canonical.stock_1min AS
SELECT
    ts_code,
    trade_date::DATE AS trade_date,
    bar_time::TIME AS bar_time,
    status,
    open, high, low, close,
    volume::BIGINT AS volume,
    amount::DOUBLE AS amount
FROM read_parquet(
    '<cold_root>/files/*/*.parquet',
    hive_partitioning = true,
    hive_types = {'trade_date': 'DATE'}
)
WHERE trade_date <= DATE '<COLD_CUTOFF>'

UNION ALL

SELECT
    ts_code, trade_date, bar_time, status,
    open, high, low, close, volume, amount
FROM canonical.stock_1min_hot
WHERE trade_date > DATE '<COLD_CUTOFF>';
```

热-only 模式不依赖空 glob；冷热模式始终保留明确 cutoff 边界，不得因暂时没有冷文件而退化成无边界热表 View。

使用 `UNION ALL`，不做去重。cutoff 是 View 中的明确日期常量，便于裁剪冷热分支。

### 4.4 日期范围下推

`read_parquet` 不能接受包含子查询的文件列表，但 V1 不需要动态列表，也不需要显式列出数千个文件。

在 3,200 个日文件的当前 DuckDB 1.5.6 探查中，显式文件列表和上述日期目录 glob 均正确执行范围裁剪：

| 日期条件 | 实际读取文件数 |
|---|---:|
| 1 天 | 1 |
| 31 天 | 31 |
| 365 天 | 365 |

非目标文件只有目录/规划开销，不读取其数据。该探查使用小文件，只证明文件裁剪，不作为生产性能承诺；生产 cold_root 上仍需测试真实范围查询。

下游应使用直接日期条件：

```sql
WHERE trade_date >= DATE '2020-01-01'
  AND trade_date <= DATE '2020-12-31'
```

不要对 `trade_date` 包装不必要的函数。纯冷日期查询还应通过 `EXPLAIN` 确认热分支被裁剪；跨 cutoff 查询才会同时读取冷热两边。

## 5. 写入接口与每日热发布

已确认的最小共享接口：

```text
Dataset.table       = 逻辑读取关系
Dataset.write_table = 可选物理写入关系，默认等于 table
```

分钟 Dataset 使用：

```text
table       = canonical.stock_1min
write_table = canonical.stock_1min_hot
```

Publisher 通过 `getattr(dataset, "write_table", dataset.table)` 选择写入关系；其他 Dataset 和测试夹具无需增加字段。Schema 检查同时覆盖逻辑 View 和热表；Artifacts、dbt 和其他读取方继续使用 `table`。

Runner 只增加关键字参数：

```python
run(..., options, *, publish_fn=publisher.publish)
```

默认路径不变，只有显式 `minute-storage repair` 注入分钟冷发布器，不实现通用存储策略框架。

不增加隐含的 `storage_mode` 业务参数，入口职责明确分离：

- 普通 `ingest stock_1min` 在请求供应商前要求整个目标区间晚于 cutoff；
- `minute-storage repair` 要求目标全部位于冷区，并显式注入冷发布器；
- 冷发布器再次检查目标 Unit 日期，防止越过入口边界；
- 热-only 模式沿用现有行为；冷区或跨 cutoff 的普通请求明确拒绝，不自动拆分或写入热表隐藏行。

后续获取、Candidate、Validator、完整网格和热发布事务保持现状。

## 6. 冷晋级、冷修复与恢复

### 6.1 冷晋级

假设 cutoff 从 `C` 推进到 `D`：

1. 确认无活动分钟 Run、无未完成冷修复，计划范围为 `(C,D]`。
2. 从热表按日导出文件，逐日执行热表与 Parquet 的双向 `EXCEPT ALL`。
3. 新文件可以进入固定日目录；旧 View 的 cutoff 仍为 `C`，因此这些新日期不会提前可见。
4. 在一个 DuckDB 事务中更新 cutoff、重建 View，并删除热表 `trade_date <= D` 的行。
5. 提交后验证冷热边界和逐日行数。

晋级不创建 Publication，不修改 Coverage。文件准备或事务失败时保留旧 cutoff 和全部热行。普通异常应清理本次新建文件；进程中断留下的 `(C,D]` 文件仍不受旧 View 查询，下次 plan/promote 必须识别并重新验证或重建，不得把残留文件当作已晋级事实。

### 6.2 冷修复

冷修复复用现有 Adapter、Dataset、Validator 和审计。冷发布器与现有 Publisher 使用相同调用签名。

`core/publisher.py` 提取公共成功元数据逻辑，供普通热发布和冷发布复用：Scope 许可、Publication/dispositions、Coverage 和 RunUnit 不得维护第二套实现。冷发布器只负责外部日文件协议；依赖复核仍在 DuckDB 发布事务内执行。

每个受影响日期的预期新集合为：

```text
旧日文件中不属于合格 Unit 的行
+ 本次 Candidate 中合格 Unit 的行
```

没有旧文件时以空旧集合处理。阻断或 UNKNOWN Unit 的旧行保持不变。Publication 行数仍是合格 Unit 的 Candidate 行数，不是完整日文件行数。

V1 采用离线替换协议：

1. 停止所有读写和研究进程。
2. 在 staging 生成全部受影响日的新完整文件，并对预期新集合执行逐行验证。
3. 在操作目录保存旧日文件暂存副本及操作日志；日志记录 Run、日期、文件路径和完成阶段。
4. 将验证后的新文件原子替换到固定日路径；一次 Run 的全部文件准备完成后才统一步入提交。
5. 在一个 DuckDB 事务中复核依赖，并复用公共逻辑写 Publication、Coverage 和成功 RunUnit。
6. 提交后验证逻辑 View；操作验收完成前保留旧文件暂存副本。

外部文件替换失败或 DuckDB 事务回滚后，不得把该 Run 当作已提交冷修复。可捕获异常应尽量恢复本次已替换文件；进程强制中断由 `recover` 处理。

### 6.3 中断恢复

新增独立入口：

```text
minute-storage recover
```

它只恢复上次冷修复的文件与 Meta 一致性，不获取新数据。普通分钟 ingestion、repair 和 promote 发现未完成冷修复时必须先拒绝执行并提示 recover；recover 必须先于普通 `audit.reconcile()`，不能只收尾 Run 而留下文件与 Meta 不一致。

recover 根据操作日志和 `meta.publication.run_id` 判断提交点：

- 修复发布事务未提交：用操作目录中的旧文件暂存副本回滚日文件；
- 修复发布事务已提交：保留新文件并完成验证；
- 状态无法确定：停止并报告，不自动选择。

文件恢复并验证后，遗留 Run 才按既有审计规则收尾。V1 的冷修复**不提供在线并发读取下的原子文件切换**；未来若需要在线修复，再单独评估不可变文件版本和清单切换。

## 7. 状态验证

`status/verify` 常规检查：

- 状态行、cutoff、cold_root 和 View 一致；
- 日目录、Hive DATE、九列物理 Schema 和行数合法；
- 冷文件日期不晚于 cutoff，热表不含 cutoff 及之前行；
- 按日比较逻辑行数与当前 Coverage→Publication 的汇总；
- 无 staging 文件进入查询路径，无来源不明的额外日文件；
- 未完成冷修复操作必须显式报告，不能被普通 Run 收尾掩盖；
- 需要时计算完整文件 SHA-256。

迁移、晋级和修复的逐行对账是发布门禁，不能用日后的 `verify` 代替。`verify` 不自动修复异常。

## 8. 代码、脚本与文档范围

新增：

| 文件 | 职责 |
|---|---|
| `datasets/stock_1min_storage.py/.sql` | 单表状态、View、日文件、晋级、冷发布、recover 和验证 |
| `scripts/migrate_stock_1min_cold_hot.py` | 一次性迁移和全历史对账 |
| `tests/test_stock_1min_storage.py` | View、晋级、修复和中断恢复测试 |
| `docs/operations/stock_1min_cold_hot_runbook.md` | 日常运维与异常处理 |

修改：

| 文件 | 调整 |
|---|---|
| `datasets/stock_1min.py/.sql` | 热表、`write_table`、幂等热-only 初始化 |
| `core/models.py` | 说明可选 `write_table`，不要求其他 Dataset 增加字段 |
| `core/publisher.py` | 逻辑/物理写入分离，提取公共成功元数据逻辑 |
| `core/runner.py` | 关键字 `publish_fn` 注入，默认行为不变 |
| `db.py` | 对象类型、View/热表 Schema 检查和旧布局拒绝 |
| `__main__.py` | `minute-storage status/verify/plan-promotion/promote/repair/recover` |
| 现有分钟回填/修复脚本 | 冷区目标改走新修复入口，禁止普通热发布越过 cutoff |
| `scripts/check_environment.py` | 冷热 Parquet/View/dbt 烟测 |
| `dbt/models/sources.yml` | 物理存储说明；模型 SQL 不变 |
| 现有多分钟/dbt 测试 | 写入夹具使用热表，读取仍走逻辑 View |
| 核心架构、实施契约、README 和既有分钟 runbook | 同步逻辑 View、外部冷文件及恢复边界 |

生产分钟继续禁止 `--keep-artifacts`，避免诊断模式导出完整冷历史。

## 9. 首次迁移与验收

空间受限的 D 盘备份迁移路径由[首次迁移 Spec](stock_1min_cold_hot_migration_spec.md)细化；本节保留通用门禁和不变量。

前置条件：回填完成、无活动 Run/WAL、冷修复中断测试已通过、容量充足、旧库保持可用，并由用户确认 cutoff 和 cold_root。

迁移脚本只读旧库并构建独立候选库：

1. 按日导出冷文件；
2. 候选库保留近期热行，复制其他 Canonical、七张 Meta、约束和序列；
3. 建立单表 storage 状态和逻辑 View；
4. 迁移不产生新 Publication；
5. 按交易日执行旧表与候选 View 的双向 `EXCEPT ALL`，并核对 Meta、Coverage、Publication 和序列；
6. 验证冷-only、热-only、跨冷热、日期范围裁剪及 dbt Serving；
7. 在真实 cold_root 上测量单日、单周、单股多年和全历史扫描；
8. 候选库通过全部验收后，才在维护窗口切换生产路径。

旧库保留到新库验收完成，后续处置由用户另行确认。恢复写入后的回滚必须显式处理新热数据，不提供自动反向迁移。

自动化验收至少覆盖：热-only 兼容、重复初始化不重置冷热 View、旧原生表拒绝、十列类型、冷热分支裁剪、冷区写入拒绝、晋级重入与回滚、冷修复部分成功、recover 提交前回滚/提交后保留、dbt、缺文件和哈希错误。

实施顺序：

1. 热表＋逻辑 View＋`write_table`；
2. 单表状态、日文件、View 和 verify；
3. 冷晋级；
4. 冷修复、recover 与中断测试；
5. 真实 Pilot 后再迁移生产。

不得先迁移生产再补冷修复能力。`write_table`、Runner `publish_fn`、recover 和入口门禁已在实施前评审确认；其余实现细节由模块内部决定。
