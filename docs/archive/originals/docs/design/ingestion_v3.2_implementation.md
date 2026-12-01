# 个人量化数据库技术设计与实现边界 V3.2

**更新：2026-11-22｜范围：统一验收与质量处置内核、十四个正式 Dataset、分钟冷热存储、本地分钟源与两个 dbt Serving View**

2026-11-12 新增 prepare 内质量处置和 `publication.dispositions` 长期档案；validate 仍是唯一最终发布许可，未增加物理处置阶段或 Meta 表。详见[质量处置与可追溯发布 Spec](ingestion_quality_disposition_spec.md)。

2026-11-18 银河分钟新增精确零成交额处置：普通正量 K 线可保留为 `TRADED + amount=NULL`，完整网格不再把该 NULL 转为零，Canonical amount 相应可空；09:30 竞价扣减和政策外量额错误仍阻断。受影响股票日的成交额聚合必须传播未知。详见[分钟质量处置 Spec](stock_1min_quality_disposition_spec.md)。

本文说明已落地的模型、接口、执行机制和能力边界，与[核心架构](core_design.md)配套。内容依据当前代码；不重新定义冻结的架构与 invariant，也不把规划中的 Dataset 或 Serving 写成已实现能力。后续实现变化时同步更新对应章节。

2026-11-08 物理存储修订：`stock_1min/stock_daily/daily_basic/adj_factor/stk_limit/index_daily` 只保留逻辑键与 Dataset 唯一性验收，不物化 PRIMARY KEY/ART；其他 Canonical 和 Meta 约束不变。分钟 Canonical 为十列，bar_time=TIME，reference_price 由 `serving.stock_1min_with_reference` 按需派生。旧结构权威库必须完整重建后才能使用新 Schema。

## 一、实现范围与代码地图

正式入口已有 `stock_basic` 完整快照、SSE `trade_calendar`、`suspend_daily` 停复牌、`stock_st` 名单、`index_basic` 目标指数快照、`index_member_all` 申万行业归属完整快照、`stock_daily` 未复权股票日线、`daily_basic` 每日指标、`adj_factor` 原始复权因子、`index_daily` universe 内指数日线、`stk_limit` 每日涨跌停价格及 `bse_mapping` 北交所代码映射，均使用官方 Tushare；`stock_1min` 支持银河 K 线/快照及网盘本地日 Parquet 两种来源并构造完整研究网格，`index_weight` 使用银河第三方资讯保存五宽基日权重。快照与日历无已发布上游依赖；日集合依赖成功 SSE 日历，指数日线和指数权重另固定 index_basic，分钟另固定 suspend_daily、stock_daily、stock_basic 与 bse_mapping。零行由各 Dataset 自己定义，均复用统一验收和原子发布内核。

| 位置 | 职责与边界 |
|---|---|
| [`__main__.py`](../../../../../src/quant_data/__main__.py) | CLI、凭据加载、显式装配 Dataset / Adapter / Client，持有单一连接 |
| [`db.py`](../../../../../src/quant_data/db.py) | 初始化、事务、标识符引用、Arrow 关系注册；不自动迁移旧库 |
| [`core/models.py`](../../../../../src/quant_data/core/models.py) | 跨模块控制模型与 Dataset / SourceAdapter Protocol |
| [`core/runner.py`](../../../../../src/quant_data/core/runner.py)、[`deps.py`](../../../../../src/quant_data/core/deps.py) | 编排各阶段、固定与复核上游版本，不解释股票业务规则 |
| [`core/validation.py`](../../../../../src/quant_data/core/validation.py) | 交付、Schema、Unit 归属与检查影响汇总，给出发布许可 |
| [`core/publisher.py`](../../../../../src/quant_data/core/publisher.py) | 按许可 Unit 集合替换数据并提交成功元数据 |
| [`core/audit.py`](../../../../../src/quant_data/core/audit.py)、[`artifacts.py`](../../../../../src/quant_data/core/artifacts.py) | 分阶段审计与产物管理；原始证据、可选导出各有不同失败语义 |
| [`datasets/stock_basic.py`](../../../../../src/quant_data/datasets/stock_basic.py)、[DDL](../../../../../src/quant_data/datasets/stock_basic.sql) | 股票业务契约、验收规则及数据库约束 |
| [`datasets/trade_calendar.py`](../../../../../src/quant_data/datasets/trade_calendar.py)、[DDL](../../../../../src/quant_data/datasets/trade_calendar.sql) | SSE 自然日范围、逐日唯一事实与前交易日约束 |
| [`datasets/suspend_daily.py`](../../../../../src/quant_data/datasets/suspend_daily.py)、[DDL](../../../../../src/quant_data/datasets/suspend_daily.sql) | 固定 SSE 日历依赖、解析开闭市 Scope、停复牌稀疏日契约 |
| [`datasets/stock_st.py`](../../../../../src/quant_data/datasets/stock_st.py)、[DDL](../../../../../src/quant_data/datasets/stock_st.sql) | ST 日名单、上海日期边界、非空政策及描述缺失告警 |
| [`datasets/index_basic.py`](../../../../../src/quant_data/datasets/index_basic.py)、[DDL](../../../../../src/quant_data/datasets/index_basic.sql) | 宽基白名单、申万过滤集合非空及基础属性验收 |
| [`datasets/stock_daily.py`](../../../../../src/quant_data/datasets/stock_daily.py)、[DDL](../../../../../src/quant_data/datasets/stock_daily.sql) | 股票全市场交易日、未复权11列、开市日非空 |
| [`datasets/daily_basic.py`](../../../../../src/quant_data/datasets/daily_basic.py)、[DDL](../../../../../src/quant_data/datasets/daily_basic.sql) | 默认18字段每日指标、合法 NULL/有符号估值、股本与市值关系告警 |
| [`datasets/adj_factor.py`](../../../../../src/quant_data/datasets/adj_factor.py)、[DDL](../../../../../src/quant_data/datasets/adj_factor.sql) | 原始三字段复权因子、有限正数、全市场按日替换 |
| [`datasets/stk_limit.py`](../../../../../src/quant_data/datasets/stk_limit.py)、[DDL](../../../../../src/quant_data/datasets/stk_limit.sql) | 全市场日涨跌停价格七字段、源昨收 NULL/0、开市日非空 |
| [`datasets/index_daily.py`](../../../../../src/quant_data/datasets/index_daily.py)、[DDL](../../../../../src/quant_data/datasets/index_daily.sql) | 固定 universe 代码日、受限子集、合法零行 |
| [`datasets/index_weight.py`](../../../../../src/quant_data/datasets/index_weight.py)、[DDL](../../../../../src/quant_data/datasets/index_weight.sql) | 五宽基九列日权重、指数日非空、唯一键与权重和验收 |
| [`datasets/index_member_all.py`](../../../../../src/quant_data/datasets/index_member_all.py)、[DDL](../../../../../src/quant_data/datasets/index_member_all.sql) | 申万 Y+N 完整归属快照、包含结束日的闭区间验收 |
| [`datasets/daily.py`](../../../../../src/quant_data/datasets/daily.py) | 两种日线共用字段、日期／日历读取、数值规则的普通函数 |
| [`datasets/bse_mapping.py`](../../../../../src/quant_data/datasets/bse_mapping.py)、[DDL](../../../../../src/quant_data/datasets/bse_mapping.sql) | BJ 新旧代码完整快照、双键唯一与非空契约 |
| [`datasets/stock_1min.py`](../../../../../src/quant_data/datasets/stock_1min.py)、[DDL](../../../../../src/quant_data/datasets/stock_1min.sql) | 发布/请求 Scope、完整槽位、状态及参考价验收；逻辑 View 与热表写入分离 |
| [`datasets/stock_1min_storage.py`](../../../../../src/quant_data/datasets/stock_1min_storage.py)、[DDL](../../../../../src/quant_data/datasets/stock_1min_storage.sql) | 单表存储状态、冷日 Parquet、冷热 View、晋级、冷发布、recover 与验证 |
| [`sources/tushare/client.py`](../../../../../src/quant_data/sources/tushare/client.py)、[`stock_basic.py`](../../../../../src/quant_data/sources/tushare/stock_basic.py) | 通用供应商通信与股票专属交付适配 |
| [`sources/tushare/trade_calendar.py`](../../../../../src/quant_data/sources/tushare/trade_calendar.py) | 按年请求、逐日交付影响与日历类型标准化 |
| [`sources/tushare/suspend_daily.py`](../../../../../src/quant_data/sources/tushare/suspend_daily.py) | 逐交易日全市场获取，源日期归属与字符串标准化 |
| [`sources/tushare/stock_st.py`](../../../../../src/quant_data/sources/tushare/stock_st.py) | ST 全市场逐日获取、1,000 行交付边界与源日期隔离 |
| [`sources/tushare/index_basic.py`](../../../../../src/quant_data/sources/tushare/index_basic.py) | 宽基逐代码及申万按类别／发布方获取、请求身份核对与集中准备 |
| [`sources/tushare/stock_daily.py`](../../../../../src/quant_data/sources/tushare/stock_daily.py)、[`index_daily.py`](../../../../../src/quant_data/sources/tushare/index_daily.py) | 股票逐日、宽基逐代码年片、申万逐日获取，可信范围核对、申万 scope 筛选及字段／单位映射 |
| [`sources/tushare/daily.py`](../../../../../src/quant_data/sources/tushare/daily.py) | 日线严格字符串及 JSON 数值解码普通函数 |
| [`sources/tushare/daily_basic.py`](../../../../../src/quant_data/sources/tushare/daily_basic.py) | 每日指标专属分页、可信请求日归属，复用已有严格解码 |
| [`sources/tushare/adj_factor.py`](../../../../../src/quant_data/sources/tushare/adj_factor.py) | 原始因子专属逐日分页、请求日隔离，不归一化或跨日填值 |
| [`sources/tushare/stk_limit.py`](../../../../../src/quant_data/sources/tushare/stk_limit.py) | 逐日专属分页、终止/进度证据、请求日隔离与严格七字段准备 |
| [`sources/tushare/bse_mapping.py`](../../../../../src/quant_data/sources/tushare/bse_mapping.py) | 单次完整映射请求、严格字符串与日期标准化 |
| [`sources/tushare/index_member_all.py`](../../../../../src/quant_data/sources/tushare/index_member_all.py) | Y/N 分别分页、可信状态核对与严格日期准备，共同交付完整快照 |
| [`sources/galaxy/client.py`](../../../../../src/quant_data/sources/galaxy/client.py)、[`worker.py`](../../../../../src/quant_data/sources/galaxy/worker.py) | 银河单会话 worker、并发/超时/熔断、当前 Run 多波次证据恢复及补取标记 |
| [`sources/galaxy/stock_1min.py`](../../../../../src/quant_data/sources/galaxy/stock_1min.py) | 分钟/快照批量交付、单股单日补取及银河专属 930 扣减 |
| [`sources/local/stock_1min.py`](../../../../../src/quant_data/sources/local/stock_1min.py) | 单日 Parquet 身份复核、严格 Raw 分类、旧代码到新代码归一化、时间映射、竞价/收盘转换及两组守恒检查 |
| [`sources/stock_1min_common.py`](../../../../../src/quant_data/sources/stock_1min_common.py) | 两种分钟源共用的停牌区间、完整网格、状态和参考价构造 |
| [`sources/galaxy/index_weight.py`](../../../../../src/quant_data/sources/galaxy/index_weight.py) | 单指数单日第三方资讯交付、严格九列解码、请求身份核对与标准化 |
| [`dbt/`](../../../../../dbt/README.md) | 项目内连接配置、来源发布状态 Hook、日线申万行业与分钟参考价 View 及粒度/未匹配 SQL 测试 |

采用对象组合与普通函数。Protocol 表达现有接口，不要求具体类继承；没有 Dataset 注册框架、通用分页框架或规则 DSL。

## 二、控制模型与数据形态

### 2.1 控制模型

共享模型使用 `frozen=True, slots=True` 的 dataclass，控制集合使用 tuple。冻结限制对象字段重新赋值，不意味着内部 dict 或 DataFrame 深度不可变。

| 模型 | 主要内容与语义 |
|---|---|
| `Scope` / `ScopeReason` | `units` 为发布 IN_SCOPE，`request_units` 为可选供应商请求子集；`out_of_scope` / `unknown` 保存 Unit 与原因。请求子集默认等于发布范围，不得越出 `units` |
| `DependencyRef` / `DependencyPin` | 上游 `(dataset, unit_key)` 及本次实际使用的 `publication_id` |
| `RequestAttempt` | 一个逻辑请求的一次 HTTP 尝试：参数、字段、时间、返回标记、错误及证据路径，不含业务行 |
| `UnitDelivery` | Unit 的 `COMPLETE` / `FAILED` / `INCOMPLETE` 获取状态及关联请求 ID；不表示转换或验收成功 |
| `Delivery` | Raw `frame`、Unit 获取状态、全部尝试和诊断；获取完成但 Raw 解码失败时也可无表，须有明确 ERROR |
| `Check` | `level`、`rule`、`stage`、影响 `units`、`detail`；ERROR 阻断，WARNING 留审计 |
| `ValidationResult` | 显式 `passed_units` / `blocked_units` 及检查，与 Candidate 行是否存在无关 |
| `Publication` / `UnitResult` | 成功发布的 Unit、版本和行数；本次 Unit 的状态与阶段 |
| `RunOptions` / `RunResult` | 运行选项；运行结局、Unit、成功版本、全局错误及独立产物状态 |

`Check.units=None` 表示全局影响，空 tuple 非法。局部检查可以关联 IN_SCOPE 或本次 Scope 已登记的 UNKNOWN；只有影响集合内的 IN_SCOPE 进入阻断结果，UNKNOWN 保持不发布。影响集合含有 OUT_OF_SCOPE 或未登记 Unit 时，Validator 仍将其规范化为全局影响并保留原标识。`blocked_units(units, checks, *, unknown_units=())` 允许调用者显式传入已登记 UNKNOWN；省略时沿用原行为。Candidate 仍严格限于 IN_SCOPE。WARNING 始终不阻断。

`control_data()` 只序列化控制信息，拒绝直接展开 DataFrame；序列化 Delivery 时仅保留控制信息和行数。业务数据不塞入 Run JSON 或审计摘要。

### 2.2 业务数据

```text
供应商 JSON 信封 ──→ 严格 Arrow 类型 ──→ Polars Raw ──→ Polars Candidate
       │                                                │
       └── 即时保存脱敏证据 JSON                         ▼
                                             Arrow 注册 → DuckDB 临时表
                                                        │
                                                SQL 验收与事务发布
```

Landing 是暂存阶段：当前处理对象是 `Delivery.frame` 中的内存 Raw 表；每次尝试另存 JSON 证据，主流程不读取这些文件组表。银河 worker 因会话故障更换进程时，Adapter 内部必须从本 Run 证据恢复已完成响应与 Unit 归因，这是明确的受控例外。

一个批次可含多个 Unit。`Dataset.unit_key_sql(alias)` 根据业务字段或表达式映射 Unit，不要求 Candidate 增加物理 `unit_id` 列。Scope.units 形成 `_scope_units` 临时关系，验收与发布通过 JOIN 判断归属；request_units 只用于获取计划，不缩小发布范围。全天停牌 Unit 可以 `request_ids=()` 的 COMPLETE 本地交付。

空表必须有明确 Schema；`None` 表示没有可处理表，不能替代合法零行 Candidate。当前每个 Run 使用单个内存 Raw/Candidate 批次，尚无分块或超内存执行。

严格 Raw 解码仍在读取响应时完成，失败记为 prepare 阶段的 `source.fields` / `source.types` 诊断，原值留在请求信封；不把字段或类型错误改写成请求失败。COMPLETE 只表达请求计划与终止条件完成，FAILED 表达请求失败，INCOMPLETE 表达截断、无法确认结束或超出已知覆盖。任何状态都不能替代准备与业务验收。

## 三、模块接口与调用约定

| 接口 | 输入 → 输出 / 责任 |
|---|---|
| `Dataset` 属性 | `name`、逻辑读取 `table`、可选物理 `write_table`（默认等于 table）、Polars `schema`、`ddl`、`record_key` |
| `dependencies(params, con)` | 参数及同一事务连接 → 所需上游范围 `tuple[DependencyRef, ...]`；可按已发布日历派生开市日依赖 |
| `resolve_scope(params, pins, con)` | 参数、固定版本及同快照连接 → `Scope`，包含发布 Unit 与可选请求子集 |
| `unit_key_sql(alias)` | SQL 表别名 → 记录所属 Unit 的 SQL 表达式 |
| `validate_candidate(con, candidate_relation, scope)` | 标准化关系及 Scope → 业务 `Check` tuple |
| `Adapter.fetch(scope, artifacts)` | 发布 Scope、请求子集及证据写入对象 → `Delivery` |
| `Adapter.prepare(delivery, scope, con, pins)` | 原始交付、固定版本及同连接 → `(Candidate 或 None, 准备诊断 tuple)`；需要时先复核 pins 再读取上游 |
| `validation.validate(con, dataset, scope, delivery, candidate, preparation_checks)` | Scope、获取证据、Candidate、准备诊断及 Dataset 规则 → 唯一的 `ValidationResult` 发布许可 |
| `Client.query(api_name, params, fields, *, request_id, on_attempt)` | 请求与逐次回调 → 完整信封；终态失败抛异常 |
| `runner.run(..., options, *, publish_fn=publisher.publish)` | 同一连接及显式实例 → `RunResult`；只有分钟冷修复注入专属发布器 |
| `publisher.publish(con, dataset, candidate, passed_units, pins, run_id)` | Candidate 关系名、发布许可及依赖版本 → 已提交 `Publication` tuple |

Dataset 的写入政策目前体现为 Unit 归属和通用 Publisher 的完整替换，没有独立 `write_policy` 配置。`record_key` 描述业务键；通用 Validator 不自动根据它检查唯一性，具体 Dataset 规则与 DDL 负责落实。

Validator 与 Publisher 复用同次运行创建的 `candidate` / `_scope_units` 临时关系，依赖同一连接及阶段顺序。它们是内核内部调用接口，不能只传一个任意 DataFrame 就独立完成发布。

`fetch + prepare` 替换旧 Adapter 两阶段检查/转换入口，不保留兼容包装。复用现有模型、Canonical Schema、Meta 布局及 CLI 参数，不引入准备结果类或规则配置框架。

## 四、执行流程与事务

### 4.1 正常路径

1. **初始化与登记**：检查已有 Meta 布局，建表并核对 Canonical 列名、顺序和类型；独立 CLI 在取得读写连接后收尾遗留 RUNNING，再登记新 Run 与唯一产物路径。普通 Runner 调用不触发收尾。连接时区设为 `Asia/Shanghai`。
2. **依赖与 Scope**：同一读取事务内检查所需范围已有 PUBLISHED Coverage，固定版本、解析 Scope，并记录范围决策和依赖。缺少依赖时不请求供应商；没有 IN_SCOPE Unit 时跳过获取与发布。
3. **获取**：Adapter 调用 Client；每次尝试即时写证据。fetch 返回后，Runner 批量写请求与获取审计，拒绝重复或越界的 Unit，保留 Raw 与诊断。
4. **集中准备**：只调用一次 prepare，输出 Candidate 与准备诊断；即使全部转换失败或没有 Candidate 也送入统一验收，不按行数提前放行。准备产物同时展示 Raw 解码时已发现的 prepare 诊断。
5. **统一验收**：合并获取与准备诊断，要求明确 COMPLETE、Candidate Schema 一致、记录归属合法，并调用 Dataset 业务规则。全部范围已阻断时不强行执行业务验收；部分成功仍使用原 Scope，业务 ERROR 仅影响已阻断范围时不重复记录。获取无详细原因的缺失/失败状态必须补充门禁诊断。
6. **发布与收尾**：先保存检查和失败 Unit，再将合格 Unit 交给 Publisher。发布完成后依据持久化 Unit 状态结束 Run，处理产物并释放临时关系。

未声明、FAILED 或 INCOMPLETE 的 Unit 均被阻断；有错误诊断的 COMPLETE Unit 同样不能发布。仍有未阻断范围却没有 Candidate 也是 ERROR。合法空响应与坏值全部被隔离后的 Candidate 都可能零行，必须结合证据和规则区分；检查未执行不等于通过。

### 4.2 发布事务

所有合格 Unit 在当前实现中进入**同一次发布事务**：

```text
复核依赖版本 → DELETE 合格 Unit 的旧数据 → INSERT 这些 Unit 的 Candidate
    → 写 Publication → 切换 Coverage → 写成功 Unit 审计 → COMMIT
```

Scope 外的发布许可被拒绝；没有合格 Unit 时不修改业务数据，也不生成成功版本。依赖的任何固定版本变化或消失都会阻断当前批次，要求重新运行并解析 Scope，不自动重新评估。

发布按集合执行 DELETE / INSERT / GROUP BY，元数据通过列式控制关系批量写入，不为每个 Unit 循环 SELECT / UPSERT。行数以合格 Unit 为左表关联统计，因此零行 Unit 仍能删除旧范围并获得新版本。版本使用实际 `RETURNING` 结果，不假定顺序或编号连续；回滚允许序列号有空隙。

事务中任一步失败，Canonical、Publication、Coverage 和成功 Unit 审计全部回滚。部分成功来自验收阶段只放行部分 Unit；当前一次发布事务中的合格 Unit 不会各自独立提交。

分钟普通发布写 `stock_1min_hot`。显式 `minute-storage repair` 注入冷发布器：完整新日文件先在 staging 与预期集合双向对账，再备份旧文件、原子替换，最后在一个 DuckDB 事务内复核依赖并调用 `publisher.write_success_metadata`。Scope 许可、Publication/dispositions、Coverage 和 RunUnit 只有这一份公共实现。外部文件与 DuckDB 不可能同事务，提交前失败恢复旧文件，提交后验证失败保留新文件；两者都可由 `recover` 按日志及实际 Publication 闭合。冷晋级只更新物理位置，不创建 Publication。

### 4.3 失败与生命周期

整个 Run 不处于一个大事务中：范围、交付、检查与失败审计分阶段保存，成功数据及成功元数据由发布事务保护。Runner 捕获普通执行异常，标记本次未发布的 IN_SCOPE Unit 并汇总结果；已提交成功 Unit 不反写成失败。

Raw/Candidate 在验收、发布提交或回滚期间保持可访问，正常收尾时在诊断导出之后释放连接级临时关系。进程强制退出可能留下 RUNNING / PENDING；下一次独立 CLI 或 `meta reconcile` 按已提交审计收尾，不依据业务行或暂存文件猜测成功，也不自动续跑。若分钟操作日志表明冷修复未完成，必须先 `minute-storage recover` 闭合文件与 Publication，再允许普通 reconcile。每个 Run 一次事务，只将 PENDING Unit 转为失败，保留最后已记录阶段、既有错误、范围决策与成功发布，旧 Run 不覆盖更新的 Coverage。中断构成 Run 级错误，有成功 Unit 即为 PARTIAL，否则 FAILED；全部已发布但未汇总也为 PARTIAL。

`reconciled_at` 和此时的 `finished_at` 表示收尾关闭时间，不是准确的进程死亡时间。未入库的请求与检查不补造，遗留证据不在收尾时删除，孤儿 worker 治理不包含在此能力中。

## 五、正式 Dataset 契约

### 5.1 stock_basic 范围与语义

| 项目 | 当前约定 |
|---|---|
| Canonical | `canonical.stock_basic`，一条 `ts_code` 一行 |
| Scope / Unit | 唯一 `SNAPSHOT`，无上游依赖；拒绝任何子集参数 |
| 获取范围 | `L / D / P / G / UN` 五种状态 × `SSE / SZSE / BSE` 三交易所 |
| 写入政策 | 全部请求、源与业务验收通过后，整表原子替换；相同内容重跑也产生新版本 |
| 时间语义 | 抓取时最新基础信息，上市/退市日期为市场本地 DATE；不代表历史每日快照或 PIT 数据 |

完整 17 列、可空规则和数据库约束以[正式 DDL](../../../../../src/quant_data/datasets/stock_basic.sql)及 [Dataset Schema](../../../../../src/quant_data/datasets/stock_basic.py)为准。`ts_code` / `symbol` 独立保留为字符串；仅 `list_date` / `delist_date` 转为 DATE，其余字段为字符串。

### 5.2 获取与标准化

- 官方 HTTPS JSON POST，显式请求全部 17 字段。15 个请求串行执行，逻辑请求起始间隔至少 1.3 秒；请求失败或截断后停止后续分片。字段/Raw 类型错误独立记为准备诊断，继续完成剩余获取计划，但仍阻断整个快照。
- Client 默认超时 40 秒、最多 3 次尝试。仅超时、HTTP 429 和 5xx 重试；权限、供应商业务码、坏信封及其他连接错误直接失败。重试等待支持 `Retry-After` 秒数或 HTTP 日期，超过 60 秒或非法值明确失败。
- Client 校验成功信封、唯一字段名、行列宽度与布尔 `has_more`；Adapter 按字段名重排，要求 17 列齐全、`has_more=False` 且行数低于 6,000。缺少标记、标记为 true 或触及上限均阻断，不使用 `count` 推断完整性，不自动分页。
- Arrow String 严格拒绝非字符串非 NULL 的业务值，避免数字隐式转码。Raw 为 17 列字符串加 `_requested_status` / `_requested_exchange`；prepare 一次清理文本后核对请求范围。
- prepare 中两列日期各解析一次、格式掩码各计算一次，再复用结果识别 ASCII 八位格式与历法错误。合法 NULL 按 Dataset 条件必填验收，非法值不作为 NULL 放行；任意准备错误阻断整个快照。Candidate 只选回 17 列，不去重、不补属性、不改写证券标识。

### 5.3 业务验收

| 级别 | 规则 |
|---|---|
| ERROR | `ts_code` / `symbol` / `name` 非空；exchange、list_status 必填且属于约定枚举；非空 is_hs 为 N/H/S |
| ERROR | L/D/P 必须有上市日期；D 必须有退市日期；两日期存在时退市不得早于上市 |
| ERROR | `ts_code` 全快照唯一；快照至少有一条 L，防止空响应清空整表 |
| WARNING | 未来上市/退市日期、ts_code 前缀与 symbol 不同、可选描述属性缺失 |

因此 UN/G 可以缺上市日期，L 可以带已公告的未来退市日期，历史特殊代码及 symbol 映射差异保留。通用机制允许零行发布，股票契约自身拒绝没有 L 的快照，两者职责不同。

上述交付契约来自[官方接口探查](../../../../research/tushare-official-stock-suspend-2026-10-13.md)。成功只表示满足已知交付及验收规则，不证明供应商覆盖所有曾上市证券，也不证明 15 次请求处于供应商同一时点快照。当前未实现与旧快照比较数量突变的告警或独立业务完整性证明。

### 5.4 trade_calendar 范围与语义

用户确认首版只获取 SSE，作为当前沪深北研究的共同日历。Canonical 保存真实 SSE 行，不生成 SZSE/BSE 替代行，也不独立证明三市场全历史安排一致。后续 Scope 应读取并固定 `trade_calendar / SSE:YYYY-MM-DD` 的成功版本。

| 项目 | 当前约定 |
|---|---|
| Canonical / 主键 | `canonical.trade_calendar` / `(exchange, cal_date)` |
| 字段 | exchange 字符串固定 SSE；cal_date DATE；is_open BOOLEAN；pretrade_date 可空 DATE，完整约束见 [DDL](../../../../../src/quant_data/datasets/trade_calendar.sql) |
| Scope / Unit | 显式 start_date / end_date 闭区间的每个自然日，包括休市；Unit 为 `SSE:YYYY-MM-DD`，无上游依赖 |
| 获取 | 按自然年拆请求片段，首尾年只取目标子区间；显式四字段、不传 is_open 过滤；片段之间至少间隔 1.3 秒 |
| Raw / Candidate | Raw 为三列字符串、一列整数 is_open 及请求标签；Candidate 为四列正式类型，不依赖返回列顺序或日期排序 |
| 发布 | 按日完整替换，每 Unit 恰好一行；is_open=false 是成功休市事实，零行日历不能发布 |

每片要求字段齐全及 has_more=false，不使用 count；请求失败、截断、非约定 JSON 类型或无法定位的日期/交易所越界阻断该请求片段。后两类属于准备诊断，不改写 COMPLETE。prepare 的日期与交易所身份核对同时匹配请求标签和目标 Unit，防止错误年度记录污染另一个合格年度。缺日和重复日统一由 Dataset 的 `calendar.one_row` 判断，移除重复的源缺日扫描。

prepare 清理文本一次，两列日期各解析一次。cal_date / 非空 pretrade_date 要求 ASCII 八位有效日期；JSON is_open 只接受整数或 NULL，准备时再要求非空 0/1。可定位的日期/开市标记转换失败按日 ERROR，不能通过 NULL 或 false 补造事实；这些行不进入 Candidate，Raw/信封保留原值。合法空前交易日仍保留 NULL 并告警。有值须早于 cal_date，允许引用区间外日期；未强制验证其指向成功开市事实。未来日历保留并告警，不承诺安排不修订。

按日规则支持缺失、重复、修订失败及旧 Coverage 保护；发布事务和 Meta 布局保持不变。原交付探查及真实运行见[交易日历报告](../../../../research/tushare-official-trade-calendar-2026-10-16.md)，反映修订前实现。

### 5.5 suspend_daily 范围与语义

供应商接口为 `suspend_d`，内部表为 `canonical.suspend_daily`。只存供应商报告的稀疏事实，不补正常交易股票日，不依赖当前 stock_basic，不推导全天停牌或可交易状态。

| 项目 | 当前约定 |
|---|---|
| 字段 / 主键 | ts_code 字符串、trade_date DATE、suspend_type S/R、可空 suspend_timing 字符串；键为 `(ts_code, trade_date, suspend_type)`，见 [DDL](../../../../../src/quant_data/datasets/suspend_daily.sql) |
| 输入与依赖 | 显式 start_date / end_date 闭区间；每个自然日都要求同库 `trade_calendar / SSE:YYYY-MM-DD` 的 PUBLISHED 版本，缺一即在获取前阻断 Run |
| Scope | 在固定版本的同一事务读取日历事实；开市日 IN_SCOPE，休市日 OUT_OF_SCOPE；若成功 Coverage 下实际缺事实则 UNKNOWN |
| Unit / 写入 | ISO 交易日 `YYYY-MM-DD`；全市场整日替换，完整零行同样写成功版本并删除旧集合；休市日不请求、不生成停复牌 Coverage |
| 获取 | 每个 IN_SCOPE 日一次全市场请求，只传 trade_date、显式四字段；串行间隔 1.3 秒，失败继续其他日期 |
| Raw / Candidate | Raw 为四列字符串加 `_requested_date`；Candidate 为四列正式类型，多 Unit 共享一张表 |

源侧要求四字段齐全、has_more=false 且低于 5,000 行，不使用 count、不自动分页。早于官方历史起点 2000-01-03 的目标开市日为 ERROR / INCOMPLETE，不请求或发布空集合。严格 Arrow String 拒绝数字代码等隐式转码；请求、类型或截断失败只阻断对应请求日。源日期去首尾空白后必须等于请求的合法 YYYYMMDD，NULL、七位、非法历法或其他日期均为 ERROR，影响按可信请求标签定位。

prepare 清理文本后只计算一次日期匹配掩码，复用于诊断和安全过滤；只对匹配的合法日期进行一次 DATE 转换。错日期行按可信请求标签 ERROR，原始值保留在 Raw/信封；这些行不进入 Candidate，防止污染其他 Unit 或引发全局解析失败。同请求日保留下来的正常行仍受整日阻断，不能部分发布该日。不去重、不拆分 timing。

业务 ERROR 包括空键、类型非 S/R、非空白时段要求及三字段键重复。同键不同 timing 也阻断整日；同日同证券的 S 与 R 可以同时存在。时段正文（含未知格式）和 NULL 保留，不以 NULL 直接生成全天停牌标记。完整零行的意义仅为该次供应商未报告事件，不承诺历史绝无遗漏或当日数据终态。

依赖审计包含休市日，因为排除决策同样使用了这些版本；发布前任何固定日历版本变化都阻断当前批次并要求重算 Scope。上游最近一次执行失败不阻止使用其仍有效的旧 PUBLISHED 数据。不自动触发日历或传播失效。原真实运行与限制见[落地记录](../../../../research/suspend-daily-ingestion-validation-2026-10-16.md)；本轮只调整 Adapter 准备接口与统一验收，不改日期依赖或写入语义。

### 5.6 stock_st 范围与语义

正式实现、Schema、SSE 日历依赖、零行阻断、按日替换、获取/准备/验收规则及独立库验证记录集中维护于 [stock_st 文档](stock_st_ingestion_proposal.md)。沿用现有接口与 Meta，CLI 使用显式日期闭区间，未来日期拒绝；与停复牌的零行发布政策分别定义。

### 5.7 index_basic 范围与语义

正式 Schema、目标范围、交付、验收及独立库记录集中维护于 [index_basic 文档](index_basic_ingestion_proposal.md)。保留 13 字段及 ts_code 主键；目标为 24 个白名单宽基，加 category=行业指数、publisher=上海申银万国证券研究所有限公司对应的申万集合。暂不纳入国证系列，无上游依赖，单 SNAPSHOT 整表替换，不接受任意子集参数。

每个宽基一次 ts_code 请求，申万一次 category/publisher 请求，均只调用 index_basic；删除分类辅助查询、全量分页、集合关联及选择审计。要求 has_more=false 且低于 8,000 行，触顶阻断，不自动分页，count 不参与判断。Raw 只有 13 个源字段及可信 `_requested_code` 标签；准备时核对请求身份后解析日期，不二次筛选。

缺列／类型错误独立记准备诊断，不改写确已完成的获取。宽基缺代码、申万集合零行、非法日期和非有限基点阻断；零基点合法，负值告警，不约束基期早于发布日。申万包括历史／终止记录，不再检查 SW2021 各层完整性。无迁移或兼容模式，没有新增共享接口、Meta 或框架。

### 5.8 stock_daily 与 index_daily

两个 Dataset 的键均为 (ts_code,trade_date)，11列 Schema；股票 open/high/low/close/vol/amount 必填，pre_close/change/pct_chg 允许合法 NULL并由 prepare 留 `ACCEPT_NULL` 档案，指数允许部分NULL。量额统一手／千元，申万 pct_change→pct_chg、vol×100、amount×10，pre_close 明确保留NULL，不从其他事实派生。共享普通字段／日历／数值规则和解码函数，没有新增框架或控制模型。

stock_daily 逐开市日请求 daily 全市场，低于6,000行且 false 标记才获取完成；整日零行阻断，不借当前股票表或停牌集裁历史。index_daily 固定 index_basic / SNAPSHOT 及全部日历版本，以代码日为 Unit；宽基按代码自然年请求 index_daily，申万每天一次 sw_daily(trade_date)，默认单日25个逻辑请求。允许 universe 内 --ts-code 子集；申万 Raw 超集按固定 scope 筛选并记录 source.scope_excluded，范围外原值仍留证。无效代码参数仍在获取前拒绝，不按 list_date/exp_date 裁历史。完整零行可替换旧代码日并形成成功版本，只表示本次供应商未报告行情。

错日／错代码按可信请求范围隔离，源字段／类型／转换问题与 COMPLETE 分别表达；四价齐全才检查 OHLC。申万日请求失败／截断／范围错误阻断当日所有目标申万 Unit，宽基及其他日仍可验收发布；合法范围外申万行不构成 ERROR。缺依赖在获取前阻断，提交前复核 universe 和日历（含排除日）。详见[股票日线契约](stock_daily_ingestion_proposal.md)和[指数日线契约](index_daily_ingestion_proposal.md)。

### 5.9 stk_limit 每日涨跌停价格

全市场七字段、逻辑键 `(ts_code,trade_date)`（不物化 ART）、按交易日完整替换，仅依赖 SSE 日历；不以当前股票名单、日线或停牌表裁剪历史。普通 pre_close NULL/0 原样保存并按日告警；asset_type/exchange 为可空开放字符串。原始上下限 NULL 在 prepare 阻断；仅精确 `pre_close=up_limit=down_limit=0` 组在 Candidate 整组置 NULL并留 `NULLIFY_INVALID_GROUP` 档案，其他非 NULL 值域和上下限顺序不变。NULL 不表示无限制，极端源值不改写。

Adapter 每日以 limit=3000、offset=0 开始分页。短页且 has_more=false 才完成；满页 false 也续取尾页，短页 true 按实际行数前移。缺标记、空页 true、超请求上限或重复页为 INCOMPLETE；请求失败为 FAILED。重复页签名按字段名及无序行内容生成；跨页部分重复业务键由 Dataset 验收。原始信封与 Raw 的请求日/offset 标签保留；缺列或类型错误是准备诊断，不改写已完成的获取状态。

开市日整日零行阻断并保护旧版；休市排除。故障只影响可信请求日，合格日期复用现有一次事务发布。没有新共享控制模型或通用分页框架。完整契约与验收见 [stk_limit 提案](stk_limit_ingestion_proposal.md)。

### 5.10 daily_basic 每日指标

默认18字段、逻辑键 `(ts_code,trade_date)`（不物化 ART）、全市场按交易日完整替换，仅依赖 SSE 日历；不通过当前股票名单或其他表补造、筛选历史事实。close 与其他15个指标允许合法 NULL，close 源 NULL 由 prepare 留 `ACCEPT_NULL` 档案，非 NULL close 有限且为正；估值保留有符号有限值，换手/量比/股息率/股本/市值为非负。股本万股、市值万元、百分数均保留源口径，不重算、不填零或前向继承。free_share>float_share、float_share>total_share、circ_mv>total_mv 按日及关系计数告警，NULL 不参与比较。

逐日 limit=3000 专属分页，与 stk_limit 使用相同终止/进度政策；获取状态和准备诊断分开表达。源数值解码复用现有 daily.raw_frame，Raw 保留请求日与 offset；错日按可信请求日隔离。开市日整日零行阻断，失败保护旧事实与版本，合格日复用原有原子发布。非默认 limit_status 因历史语义冲突暂缓接入，无财务 PIT 保证。共享 Protocol 不变，Meta 仅扩展 Publication 处置档案。完整契约见 [daily_basic 文档](daily_basic_ingestion_proposal.md)。

### 5.11 adj_factor 原始复权因子

三字段、逻辑键 `(ts_code,trade_date)`（不物化 ART）、按交易日完整替换，仅依赖 SSE 日历；保留源报告的停牌证券，不按股票快照或日线裁剪。adj_factor 必填、有限且>0，允许小于1、大因子和相邻日回落，不设单调性或跨表数量门禁。缺因子不填1、不前向继承，不按抓取日或 end_date 归一化。

每页3000，专属分页终止及重复页政策沿用已落地日集合；严格解码复用 daily.raw_frame，源日期按可信请求日隔离。整日零行阻断，失败保护旧版，合格日复用原有发布事务。显式重抓只修订选中完整日，不保证全历史同一供应商修订版本或 PIT；前后复权 Serving 及基准选择独立。无共享接口/内核/Meta 改造。完整契约见 [adj_factor 文档](adj_factor_ingestion_proposal.md)。

### 5.12 index_member_all 申万行业归属

保存 11 字段及 `(l3_code,ts_code,in_date)` 业务键，无上游依赖，拒绝日期/证券/行业子集；Y/N 分别获取后统一验收，单 SNAPSHOT 整表替换。两组各自必须非空，任一组失败保护整个旧版。代码、in_date、is_new 必填，名称可空并告警；Y 结束日为空、N 非空，结束日不能早于开始日。

用户基于 2,006 对相邻归属均为旧 out_date 早于新 in_date 的证据，确认 out_date 包含当天。闭区间允许单日归属，拒绝同一股票区间重叠；允许历史断档，早于 1990 年的日期保留并告警，不按当前基础表补造或裁剪历史。

每页 1,000，满页 false 续取，短页明确 false 才完成；无序重复页、缺标记及空页 true 等阻断，严格字符串解码及日期诊断与 COMPLETE 分开表达。每次刷新同步迁移、历史修订和删除；日常建议每日运行，但不新增调度、PIT 或 Serving。共享接口、内核及 Meta 未变。完整规则见 [index_member_all 方案](index_member_all_ingestion_proposal.md)。

### 5.13 index_weight 银河每日指数权重

保存银河 `QueryThirdInfo / A010200005` 的九列日权重，主键 `(index_code,con_code,trade_date)`，首版仅支持 000016/000300/000905/000906/000852.SH。输入为显式日期闭区间，可重复 --index-code 选择子集；依赖固定 index_basic / SNAPSHOT 和逐自然日 SSE 日历。开市指数日 IN_SCOPE，Unit 为 `index_code:YYYY-MM-DD`，按日完整替换，不使用当前股票名单裁剪成分。

每个 Unit 一次单指数单日请求，内部串行；不使用已实测会重复及缺行的多日范围响应。Raw 保留底层 `TOTAL_SHR/FREE_SHR_RATIO/CALC_SHR` 等字段及请求标签，Candidate 映射为九列 Canonical；股本为股、比例及权重为百分数，不换算、不归一化或补造。只有 free_share_ratio 可空。

`-76`、空集合、缺字段、坏类型、错代码/日期、重复键、非法数值及权重和超出 `[99.9,100.1]` 均阻断所属指数日并保护旧版；free_share_ratio 缺失、零权重及 calc_share>total_share 为 WARNING。纯权重 worker 不预热高层日历，分钟2/4并行政策不变。共享 Protocol、Runner、Validator、Publisher 和 Meta 未改，未新增调度、PIT 或全历史覆盖承诺。完整契约及真实验收见 [index_weight 文档](index_weight_ingestion_proposal.md)。

## 六、元数据与状态语义

七张表的完整定义见 [`core/meta.sql`](../../../../../src/quant_data/core/meta.sql)。

| 表 / 主键 | 内容与用途 |
|---|---|
| `meta.run` / run_id | 参数、起止时间、Run 状态、计数摘要、全局错误与失败阶段、产物状态；reconciled_at、audit_state、audit_archive_path 描述中断收尾和明细生命周期 |
| `meta.run_unit` / run_id + dataset + unit_key | 本次 Scope 决策与原因、交付状态、执行状态与阶段、请求/检查引用、成功行数与版本 |
| `meta.run_dependency` / run_id + upstream_dataset + upstream_unit | Scope 实际使用的上游成功版本 |
| `meta.request_attempt` / run_id + request_id + attempt | 每次 HTTP 尝试的控制信息与原始证据路径，重试各占一行 |
| `meta.validation_check` / run_id + check_id | 每项检查只存一次，units 为 NULL 表示全局影响 |
| `meta.publication` / publication_id | 一次成功 Unit 替换的 dataset、unit_key、row_count、run_id、发布时间；`dispositions` 长期保存该版本全部记录级质量处置，无处置为 `[]` |
| `meta.coverage` / dataset + unit_key | 当前权威状态与成功版本指针 |

`run_unit.request_ids` 关联逻辑请求，各次尝试由 attempt 区分；`check_ids` 关联共享检查。`run.summary` 仅存 scope_counts、unit_counts、request_attempts 和 check_counts，不复制业务记录或全部检查详情。

需要分别阅读四类状态：

| 层次 | 状态及解释 |
|---|---|
| Scope 决策 | IN_SCOPE 应获取验收；OUT_OF_SCOPE 合理排除；UNKNOWN 无法确定 |
| 获取状态 | COMPLETE 请求及终止条件完成，仍可能有准备/业务错误；FAILED 请求/协议失败；INCOMPLETE 截断、无法确认结束或超出已知覆盖；均不等于发布状态 |
| Unit 执行 | IN_SCOPE 从 PENDING 变为 FAILED 或 PUBLISHED；排除/未知分别记录 OUT_OF_SCOPE / UNKNOWN |
| Coverage | PENDING / FAILED / UNKNOWN / PUBLISHED；只有 PUBLISHED 携带成功版本，排除范围不写 Coverage |

新运行不能用 PENDING / FAILED / UNKNOWN 覆盖已有 PUBLISHED Coverage。例如，本次 Unit 可以 FAILED，而 Coverage 仍 PUBLISHED 并指向旧成功数据。

Run 初始为 RUNNING；结束时，有失败、未知、待处理 Unit 或全局异常，且已有成功 Unit，则为 PARTIAL，否则 FAILED；没有上述问题为 SUCCESS。OUT_OF_SCOPE 不算失败，因此 SUCCESS 本身不保证发布了数据：全部排除或空 Scope 可以成功且无 Publication。

Publication 记录的是成功变更范围，Canonical 仅保留当前事实；没有历史行镜像、按 publication_id 查询旧数据或通用 CDC 能力。

Run、Publication、Coverage 和 Run Dependency 长期保留；Run Unit、Request Attempt、Validation Check 在线保留 60 天，之后按 Run 整体归档为 Parquet，Run 结束满 365 天允许过期。独立 `meta retain --db ...` 默认预览，`--apply` 才执行；RUNNING 排除，不改变历史 summary。归档先校验文件，再事务删除在线明细并切换 ARCHIVED；过期先标 EXPIRED，再删除文件，路径保留以便失败重试。`audit_state` 独立于业务结局和 Landing 状态。详见 [Meta 审计 Spec](meta_audit_lifecycle_spec.md)。

分钟 Adapter 分别确定 K 线、快照的完整交付与解析成功范围，再执行依赖它们的比较。获取失败不再追加快照缺失、日线冲突或竞价守恒等连带错误；另一输入上可独立执行的源检查保留，完整空交付的真实冲突仍阻断。没有新增共享检查模型或 SKIPPED 日志。

本地分钟源固定一日一文件一 Run，读取同一份文件字节计算 SHA-256 并解码 Raw。路径、大小、哈希、行数和 `NETDISK_END_MINUTE_V1` 进入长期保留的 Run params；request_attempt 为空。Adapter 在 prepare 返回 `local.row_accounting`、`local.traded_equivalence` 及其他源专属 Check，由统一 Validator 决定发布许可。通过 Coverage → Publication → Run 即可追溯当前 Canonical 的本地输入，不增加 Meta 表。已在 Scope 明确登记为 UNKNOWN 的 Unit 不再因其源行越出 IN_SCOPE 而额外生成全局 `local.scope_conflict`；该 Unit 保持 UNKNOWN 且不发布，其他正常 Unit 不受污染，未识别代码及其他源错误仍按原政策阻断。完整规则及风险见[本地 Parquet 转换契约](stock_1min_local_parquet_contract.md)。

2026-11-18 起，本地 `local.volume_amount` 对代码和目标日期可信且已登记 UNKNOWN 的 Unit 保留局部 ERROR，不再升级为全局影响。准备阶段及核心验收使用一致归属集合，其他 IN_SCOPE 继续执行日线、边界、正量等价和 Dataset 检查。局部检查引用可关联 UNKNOWN，全局检查仍只关联 IN_SCOPE。UNKNOWN 不生成 Candidate 或新 Publication，旧成功版本受保护；本轮未扩展其他源错误的隔离政策。

2026-11-05 起北交所 Scope/Canonical 全历史统一使用 bse_mapping.n_code。本地新代码直接保留、旧代码映射为新代码；银河 Adapter 在改代码前用 o_code 组织 K 线/快照及补取请求，响应和 owners 统一回 n_code，跨迁移日分段。stock_daily、停牌和 reference_price 均直接使用新代码，不做反向映射。2026-11-07 起全天停牌增加最小例外：R 单独不解除 S+NULL，只有 R 同日且 stock_daily.vol>0 才进入正常请求集合；无日线的 S+R 维持全天停牌，没有 R 的正成交冲突仍为 UNKNOWN。2026-11-11 起两种分钟来源共用多段 `H:MM[:SS]` 停牌解析，原区间必须正向；开始秒向上、结束秒向下取完整分钟后排序取并集，不足一个完整分钟的区间不产生 SUSPENDED 槽位。

## 七、证据、诊断产物与清理

每个 Run 使用独立 `<landing-dir>/<run_id>/`，拒绝覆盖旧目录。

| 内容 | 保存时机与失败语义 |
|---|---|
| 原始请求证据 | 每次 HTTP 尝试结束即时写脱敏 JSON，不保存 token 请求体；证据写失败在发布前阻断获取 |
| 请求与检查审计 | fetch 返回后及验收阶段批量写 Meta；不是逐次 HTTP 尝试即时写库，因此进程中断时不保证 Meta 已有全部尝试 |
| 可选阶段导出 | `--keep-artifacts` 下导出；故障记录为 export_errors，影响诊断完整性，不撤销已提交发布 |
| 目录清理 | 默认仅 SUCCESS 清理；FAILED / PARTIAL 保留已有证据。清理故障为 CLEANUP_FAILED，业务状态独立保留 |

保留模式包含 scope、pins、请求信封、获取控制、Raw/Candidate Parquet + CSV + Schema、`preparation.json` 准备诊断、统一验收、发布和结果。prepare 文件替代旧源检查文件，并纳入产物完整性要求；Raw 解码时发现的准备诊断也集中展示，最终 Meta 中每项仅存一次。旧运行产物不改写。`stages/scope`、`validation`、`published`、`finished` 导出七张 Meta 表，published 另导出 Canonical；这些快照包含当时全表内容，不仅限本次 Run。

目录 README 提供阅读顺序，manifest 保存完整性、错误及文件 SHA-256。`artifacts_complete=True` 要求成功且关键导出齐全；失败、阶段未执行或导出故障可为 false，默认非保留模式为 null。检查诊断结果时结合 RunResult、Meta 与 manifest；证据路径是否仍有效还需结合 CLEANED / RETAINED / CLEANUP_FAILED 状态。

暂存目录不承担长期备份或历史版本库职责；不自动扫描、清理崩溃遗留或历史目录。

`--keep-artifacts` 的全局使用约定是：**仅在开发新 Dataset ingestion pipeline 时，于规模受控的独立验证库和专用 Landing 中使用。** 所有生产 ingestion、回填、修复、例行运维及既有 Dataset 的日常运行一律不传，不因 Dataset 不同而设例外。当前 CLI 不推断开发或生产环境，该边界由调用方和运维命令执行；原始请求证据的即时写入以及 FAILED / PARTIAL 的证据保留不受此开关控制。

发布阶段导出的是整张 Canonical，另有四轮完整 Meta 和 Raw/Candidate 双格式导出，并非只保存当前 Unit。`stock_1min` 的风险尤其突出：冷热逻辑 View 会导出完整冷热历史；单独强调这一点不表示其他 Dataset 可在生产使用该参数。Manifest 使用流式 SHA-256 只限制哈希内存，不减少这些导出的耗时、I/O 和磁盘占用。各 Dataset proposal、研究报告和既往运维日志中的命令记录当时的开发或执行事实，不覆盖当前使用约定。

### 后续 TODO：`keep-artifacts` 边界与导出成本

- [ ] **评审开发专用门禁和诊断导出范围（尚未实施，当前行为不变）。** 考虑增加显式开发模式或独立库安全确认，避免仅凭数据库路径猜测环境；将本次 Run 的轻量诊断与整表 Canonical 快照分离，评估按目标范围导出、独立显式全表选项、资源预算及冷历史导出防护。默认关闭、原始请求证据即时写入、FAILED / PARTIAL 证据保留和导出故障不撤销已提交发布等语义保持不变；涉及共享 CLI、`RunOptions` 或 `Artifacts` 契约的修改先评审，并同步必要测试与现行文档。

## 八、运行与验证

项目使用 Python 3.13 与 uv 锁定依赖，主要库为 Polars、DuckDB、PyArrow、dbt-duckdb、python-dotenv。仓库根目录 `.env` 的 `TUSHARE_TOKEN` 优先于环境变量，正式 Client 只访问官方端点。

```bash
uv sync --frozen
uv run --frozen python -m quant_data ingest stock_basic --db data/warehouse_v3_2.duckdb

# 保留完整诊断，或通过脚本创建独立观察库与产物目录
uv run --frozen python -m quant_data ingest stock_basic \
  --db data/probes/new/warehouse.duckdb --landing-dir data/probes/new/landing --keep-artifacts
uv run --frozen python scripts/capture_stock_basic_walkthrough.py

uv run --frozen python -m quant_data ingest trade_calendar \
  --start-date 20100101 --end-date 20261231 --db data/warehouse_v3_2.duckdb

# 停复牌须在同一库先发布相应日期区间的 SSE 日历
uv run --frozen python -m quant_data ingest suspend_daily \
  --start-date 20200309 --end-date 20200315 --db data/warehouse_v3_2.duckdb

uv run --frozen python -m unittest discover -s tests -v
```

CLI 默认库路径仍为 `data/warehouse.duckdb`，landing_root 默认为 `data/landing`。已有旧 Meta 或 Canonical 列布局不兼容时明确报错，不自动迁移或删除原库；初始化不是完整 DDL 约束差异迁移工具。

CLI 输出 RunResult JSON，业务 SUCCESS 返回 0，FAILED / PARTIAL 返回 1；诊断不完整独立表达，可能仍返回 0。walkthrough 脚本额外要求 `artifacts_complete=True`，否则返回非零。

trade_calendar / suspend_daily / stock_st / stock_daily / daily_basic / adj_factor / index_daily / index_weight / stk_limit / stock_1min 必须提供 `--start-date` / `--end-date`（ASCII YYYYMMDD）；stock_basic / index_basic / index_member_all / bse_mapping 拒绝日期过滤。--ts-code 可用于 index_daily 及银河 stock_1min，可重复；指数只能选择已发布 universe，股票分钟先解析固定完整 Scope 再筛选显式代码，未在市或 UNKNOWN 不得绕过。--index-code 仅用于 index_weight、可重复且只能选择五个支持指数；不改变其他股票 Dataset 的全市场日集合政策。stock_1min 的 `--source-parquet` 显式选择本地来源，要求起止同日且文件名匹配 YYYYMMDD.parquet，不接受 --parallel 或 --ts-code，也不要求银河凭据。

2026-10-16 验证：47 项测试中 46 项通过，1 项因本地股票真实响应样本缺失跳过。新增 11 项停复牌场景覆盖跨 Dataset 日历依赖、休市排除、实际事实缺失 UNKNOWN、零行替换、错日隔离、键冲突、已排除日修订后的版本复核、回滚与 CLI。其余测试覆盖股票、日历、通用机制与诊断故障。100 / 5,000 Unit 的机制测试 SQL 调用数均为 28，后者处理约 120 万行；这不等同于正式分钟 ingestion 的性能验收。环境脚本的正式 DDL、Arrow/Parquet 和 dbt View 检查通过。

2026-10-18 统一验收修订：52 项测试中 51 项通过，1 项旧股票真实样本重放因本地样本缺失跳过；环境烟测通过。新增场景验证同一空 Candidate 在获取失败、未知、转换失败时阻断，完整空交付才可发布；验证合法 NULL 与非法日期、Raw 原值保留、COMPLETE 与准备失败独立、准备产物及日历缺日仅产生一处业务诊断。批量机制 SQL 调用数仍为 28。

本轮未重新请求供应商；重放 2026-10-16 保存的真实响应，日历 6,209 行、停复牌 1,463 行及各次 Candidate 与修订前逐列一致。对照获取 31 份已保存响应（17 份广区间日历、14 份停复牌及其上游日历），重跑 9 次正式 Runner 流程；股票真实样本等价性仍未复验。新观察库与产物位于 `data/probes/unified-acceptance-replay-20261018T005400153706/`，`summary.json` 记录结果；此处为离线重放验证，重放 Client 不进入生产代码。

正式日历 CLI 在独立验证库完成 2010-01-01–2026-12-31 的真实运行：17 个请求、6,209 条事实及同数量的成功 Publication / Coverage（开市 4,128 天、休市 2,081 天），无 ERROR，未来 76 日保留告警。产物完整，60 个清单文件的 SHA-256 与发布后 Canonical 快照核对通过。运行与库路径见[报告](../../../../research/tushare-official-trade-calendar-2026-10-16.md)。

2026-10-22 index_basic 简化：7 项必要测试及真实源记录重放通过；全套 72 项中 71 项通过，1 项既有股票真实样本缺失跳过，环境烟测通过。正式 CLI 在独立库两次各发 25 个请求并发布 793 条事实（24 宽基＋769 申万），逐字段一致、不累加；宽基缺失、申万零行、请求失败三次离线注入均保护旧事实与成功指针，340 个产物文件哈希核对通过。生产代码减少 87 行，详见 [index_basic 验收记录](index_basic_ingestion_proposal.md#5-运行与验收)。

2026-10-22 日线接入：新增10项链路测试通过，全套82项中81通过、1项既有股票样本缺失跳过，环境烟测通过。独立库正式 CLI 股票两日11,131行、指数四代码两日6行及2个零行版本，重跑一致不累加；沪深300在2002年的发布前回填成功。越界代码0请求，两次明确离线注入保护旧版，476个产物文件哈希核对通过。指数实时验收为 universe 内子集，未声称793代码全部实时下载；见[验收摘要](../research/daily-ingestion-summary-2026-10-22.json)。

2026-10-22 申万批量修订：默认单日完整793代码 universe 已真实验证为24次宽基＋1次申万请求，Raw463行、发布438行及355个零行版本、明确排除25行；重跑一致。申万日失败注入保护769个申万Unit旧版，24宽基仍可发布。全套84项中83通过、1项旧样本缺失跳过，环境烟测通过，316个清单文件哈希通过；见[批量验收摘要](../research/index-daily-batch-summary-2026-10-22.json)。此前四代码子集记录为首次逐代码策略的历史验收。

2026-10-27 BJ 映射与分钟接入：新增 bse_mapping 完整快照、银河 worker 与 stock_1min 完整研究网格，并扩展 request_units、dependencies(params,con) 和 prepare(con/pins)。全套 122 项测试中 121 项通过、1 项既有股票真实样本缺失跳过，环境烟测通过。bse_mapping 两次真实发布均为 248 条且重跑不累加。2026-09-03 全市场分钟 Pilot 在独立库以并行 2 和 4 各成功一次：每次 5,555 个 Unit、1,339,379 行、0 ERROR，50 个正常竞价零成交 WARNING；两次 Canonical SHA-256 一致。全部日线 Unit 的分钟成交量一致，成交额在日线舍入精度内一致。真实库位于 `data/probes/minute-ingestion-validation-20261027T013030/`，未写默认权威库；stock_basic 因两次 SSL EOF 改用既有已发布快照夹具，其余上游均由正式 CLI 获取。

2026-11-04 分钟批量失败补取：K 线一股最多十日、快照一日最多二百股的主策略不变；普通可补取失败对父请求全部 owners 做一层单股单日补取，熔断和会话级故障不启动补取。Galaxy 响应增加补取标记，Client 支持同 Run 多波次证据恢复，最终只由未替换父响应和子响应决定 Unit 交付，父子 attempts 均保留。全套 191 项测试中 190 项通过、1 项既有样本缺失跳过，环境烟测通过。独立库真实复现四股票快照 None：父批次后 4 个补取请求中 3 只正常股票各发布 241 行，`000018.SZ` 单独失败，证明不再整批连带阻断。证据位于 `data/probes/minute-retry-validation-20261104/`，未写默认权威库。

2026-10-29 stk_limit 接入：新增全市场七字段、逐日专属分页、零下限保留告警，复用已有共享接口和内核。初版全套 141 项中 140 通过、1 项旧样本缺失跳过；用户确认零下限修订后，9 项专属链路测试再次全部通过。最终独立库真实 CLI 在 2026-10-23–26 两次各发布 11,308 行，重跑一致，每次零下限告警 1 项、无 ERROR；源/Raw/Candidate/Canonical 与 138 个产物哈希核对通过。完整零行离线注入保护旧事实及版本。详见 [stk_limit 验收记录](stk_limit_ingestion_proposal.md#6-验收记录)。

2026-10-30 daily_basic 接入：默认18字段、专属逐日分页、合法 NULL/有符号估值保留，股本及市值关系按日告警；复用日历和严格解码函数，共享接口及内核未变。新增9项通过，全套150项中149通过、1项旧样本缺失跳过，环境检查通过。独立库真实 CLI 在2026-10-28–29 两次各发布11,140行，重跑一致、无 ERROR、每个日期各3条股本关系异常源行计入告警。源/Raw/Candidate/Canonical 及230个产物哈希核对通过，完整零行和第二页失败的明确离线注入验证旧版保护与部分成功。详见 [daily_basic 验收记录](daily_basic_ingestion_proposal.md#8-实现验收记录)。

2026-10-30 adj_factor 接入：保存原始三字段、专属逐日分页，仅依赖日历，因子有限正数，不归一化、不设单调性门禁。新增9项通过，全套159项中158通过、1项旧样本缺失跳过，环境检查通过。六组真实信封重放6524行覆盖全市场、历史、停牌、沪深北事件及因子回落；独立库真实 CLI 在2026-10-28–29 两次各发布11,161行，逐字段一致，无 ERROR/WARNING。完整零行、后页失败和同键因子修订的明确离线注入验证旧版保护、部分成功与选中日替换，275个产物哈希核对通过。未修改共享接口、内核或 Meta。详见 [adj_factor 验收记录](adj_factor_ingestion_proposal.md#8-实现验收记录)。

2026-11-02 index_member_all 接入：申万最新与历史归属以 Y/N 分别分页、单 SNAPSHOT 原子替换，按用户确认将 out_date 解释为包含当天。新增 9 项链路测试通过，全套 168 项中 167 通过、1 项既有样本缺失跳过，环境检查通过。独立库正式 CLI 两次各 9 请求、7,928 行，事实一致不累加，9 条异常早日期保留并汇总告警。原始响应/Raw/Candidate/Canonical 及 256 个产物哈希核对通过；独立实验副本验证历史组零行、后页失败保护整表，以及合成分类迁移的闭区间边界。共享接口、内核与 Meta 未变，未新增调度或 Serving。详见 [index_member_all 验收](index_member_all_ingestion_proposal.md#7-实现验收记录)。

2026-11-02 index_weight 接入：新增五宽基九列日权重、单指数单日 QueryThirdInfo、串行银河执行和专属 Adapter，复用固定上游、统一验收与原子发布。29 项目标测试通过，全套 185 项中184通过、1项既有样本缺失跳过。独立库正式 CLI 在2026-09-07两次各发5个请求、发布2,650行，重跑逐字段一致不累加；源/Raw/Candidate/Canonical 及208个产物哈希核对通过。数据库副本明确离线注入单指数失败，其他四指数发布成功，失败指数旧事实和成功指针不变。未写默认权威库、未下载全历史。详见 [index_weight 验收](index_weight_ingestion_proposal.md#5-验收记录)。

2026-11-05～06 本地分钟源及统一新代码：新增单日 Parquet Adapter、显式 --source-parquet、源行去向和正量等价检查；北交所 Scope/Canonical 全历史使用 n_code，银河仅请求层路由 o_code。本地 17 项及银河 23 项测试通过，全套 208 项中 207 通过、1 项既有样本缺失跳过，环境检查通过。真实北交所边界通过。2026-02-02～04-17 受控生产回填已验收，最近 22 日全部 SUCCESS、零失败 Unit，生产分钟共 65,284,067 行；此前 13 个质量缺口保留待统一处理。成功 Unit 全字段一致，旧事实和旧 Meta 不变，前后恢复点均核验。完整 Run、WARNING、缺口和备份见[本地 Parquet 验收记录](stock_1min_local_parquet_contract.md#10-实现与验收记录)。

2026-11-06 银河股票日子集：新增可重复 `--ts-code`，仅在固定完整 Scope 内筛选银河请求和发布 Unit，本地 Parquet 不接受子集。新增 2 项测试，全套 210 项中 209 通过、1 项既有样本跳过。独立库及生产各发布 9 个目标 Unit、2,177 行，逐字段一致，非目标旧事实和旧 Meta 不变。2026-01-05～04-17 当前共 89,920,352 行，剩余 7 个 Unit 缺口；全库分钟共 91,671,745 行。最终验收后，经用户授权删除全部备份、Landing 和本次执行产物，库内 Meta 保留，当前无恢复点。

## 九、当前边界与后续接入

| 方面 | 当前边界 |
|---|---|
| 正式 Dataset | stock_basic、SSE trade_calendar、suspend_daily、stock_st、index_basic、index_member_all、stock_daily、daily_basic、adj_factor、index_daily、index_weight、stk_limit、bse_mapping 与 stock_1min |
| 依赖管理 | 检查已有成功版本，准备和发布前复核；不自动运行上游或传播失效 |
| 执行与数据规模 | 单连接、单内存批次；Tushare 串行请求，银河分钟单会话 worker 并行 2/4、指数权重串行，本地分钟一日一文件一 Run；仅银河支持当前 Run 的证据恢复，不支持通用跨 Run 恢复、超内存流式处理或分布式执行 |
| 并发 | Ingestion、dbt、外部研究进程按运行约定错开访问同一文件；未实现锁协调服务 |
| Serving | 已提供 dbt 日线申万行业与分钟参考价 View，按日期匹配并保留 NULL；无独立成功版本、原子测试发布或 PIT 镜像 |
| 历史与运维 | 未实现 PIT、全面历史版本、自动备份恢复、调度、补数规划或增量修订重算 |

后续接入 Dataset 时，先确认 Schema / Record Key、依赖与 Scope、Unit、完整替换范围、零行语义、交付证明及 ERROR / WARNING 规则，再实现专属 Dataset 与 Adapter。沿用现有内核；需要改变共享接口或冻结语义时，先提出方案确认。

V3.1.1 的[原始设计稿](个人量化数据库架构冻结稿_V3.1.1_增量修订版.md)和[归档及 invariant 对照](archive/core_design_v3.1.1.md)作为历史参考。其中“尚未验证”等进度及早期供应商假设不作为当前能力说明；当前实现以本文及代码为依据，架构约束以核心架构为准，发现冲突时需显式讨论。

## 十、dbt Serving：行业特征与分钟参考价

`serving.stock_daily_with_sw_industry` 在同库 stock_daily 的 11 列上追加 sw_l1_code/sw_l2_code/sw_l3_code。按证券和包含 out_date 当天的闭区间 LEFT JOIN 完整 index_member_all，不筛 is_new、不展开日历、不补历史断档。结果键仍为代码日；未匹配保留三列 NULL 并告警，多重匹配通过粒度测试失败。

2026-11-08 新增 `serving.stock_1min_with_reference`：保留分钟 Canonical 十列，按 ts_code+trade_date 分区、bar_time 排序，以 TRADED close 向前继承并用当前 stock_daily.pre_close 初始化，追加 reference_price。它不固定历史 publication_id，日线修订可改变派生结果；只有需要连续参考价的查询才使用该 View，避免让普通分钟扫描承担窗口重算。

项目路径为 dbt/，profiles 从显式 QUANT_DATA_DB 读取路径，输出 serving、单线程、上海时区。on-run-start 要求行业 SNAPSHOT 及日线实际日期已有成功 Coverage，缺上游阻断且不自动获取。普通 View 随来源修订更新；构建后数据测试不提供 ingestion Publisher 的原子提交语义，不新增 Serving Publication 或 Coverage。调用方继续按运行约定错开同文件的 ingestion、dbt 与研究进程。

2026-11-02 环境复用已安装 dbt-core 1.12.5、dbt-duckdb 1.11.0、DuckDB 1.5.6，无新下载/安装，77 个 distribution 前后相同，pyproject.toml/uv.lock 未改。新增 3 项 dbt 子进程链路测试通过；全套 171 项中 170 通过、1 项旧样本缺失跳过。独立新库重放既有真实日历、日线和行业响应后，dbt debug/build 均通过，2026-10-21 日线 5,568 行全部匹配，结果行数相同，来源事实与成功元数据未改，主库哈希不变。当时检查的 data/warehouse_v3_2.duckdb 缺行业表且 Meta 缺审计生命周期三字段，不自动迁移或部署。

安装/下载清单及命令见 [dbt README](../../../../../dbt/README.md)，设计与验收边界见 [Serving 方案](stock_daily_sw_industry_serving.md)。

随后用户授权准备实时演示并确认备份替换旧 `data/warehouse.duckdb`：该路径现为当前结构，保存 2026-10-29～30 的 11,141 条日线及 7,928 条申万归属，正式 dbt build 在最终路径通过，全部日线匹配。旧库的 stock_basic 5,921 行及审计完整保存在带时间戳的本地备份中；不迁移旧 Meta，也不将旧审计拼接进新库。下载共 12 次 HTTP，软件依赖不变，数据库及备份不入 Git。详见 [实时库验收](../research/dbt-warehouse-live-validation-2026-11-02.json)。
