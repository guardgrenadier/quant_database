# Ingestion 接口参考

本文描述当前实现的调用面；架构保证、验收许可和失败保护分别以[架构概览](../architecture/overview.md)、[Ingestion 规范](../specs/ingestion.md)为准，审计对象见 [Meta 审计](../specs/meta-audit.md)。这不是新增接口授权。

## 控制模型

定义见 [`core/models.py`](../../src/quant_data/core/models.py)。业务行以 Polars DataFrame 传递，控制信息使用具名模型：

| 模型 | 用途 |
|---|---|
| `Scope` / `ScopeReason` | `units` 是发布范围，`out_of_scope` 和 `unknown` 保留原因；各决策互斥。`request_units=None` 表示请求全部纳入范围，空 tuple 表示没有外部请求，非空时须为唯一子集。 |
| `DependencyRef` / `DependencyPin` | 标识所需 Dataset 和 Unit，以及实际固定的成功 publication。 |
| `RequestAttempt` / `UnitDelivery` / `Delivery` | 请求证据、各 Unit 获取状态及 Raw frame；COMPLETE 表示获取完成，不等于业务验收通过。frame 为 None 与有 Schema 的零行表不同。 |
| `Check` / `ValidationResult` | ERROR 或 WARNING、影响范围及诊断；`units=None` 表示全局，空影响集合无效。验收返回明确的 passed 与 blocked Unit。 |
| `Publication` / `UnitResult` / `RunResult` / `RunOptions` | 成功版本、执行结果和产物状态，以及落盘位置和保留选项。产物导出失败与发布事务结果分开。 |

这些 dataclass 冻结属性赋值，但内部 dict 和 DataFrame 并不因此深度不可变。控制信息序列化不会展开 DataFrame，业务数据作为列式产物处理。

## Dataset 与 SourceAdapter

`Dataset` Protocol 声明 `name`、逻辑读取关系 `table`、`schema`、`ddl`、`record_key`，以及以下方法：

| 方法 | 输入与结果 |
|---|---|
| `dependencies(params, con)` | 返回 `DependencyRef` 集合；可在同一读取事务内根据已发布日历派生实际依赖。 |
| `resolve_scope(params, pins, con)` | 基于固定版本和连接读取确定 `Scope`。 |
| `unit_key_sql(alias)` | 返回记录所属 Unit 的 SQL 表达式，供集合操作使用。 |
| `validate_candidate(con, candidate_relation, scope)` | 对临时 Candidate 关系执行专属业务检查，返回 `Check` 集合。 |

`SourceAdapter.fetch(scope, artifacts)` 返回 `Delivery`；`prepare(delivery, scope, con, pins)` 返回 Candidate DataFrame 或 None 及准备阶段检查。准备阶段需要读取上游时，使用显式连接和 pins 并先复核版本，不通过隐式连接或可变状态绕过。它不颁发发布许可。

共享签名的来源是[分钟提案](../archive/originals/docs/design/stock_1min_ingestion_proposal.md) §10 决议 #24、#27 和 §12–13：前者增加请求子集和 prepare 的连接／固定版本，后者允许在同一事务派生开市日依赖；两者均仍使用统一 pin/recheck。

## 阶段与写入接缝

[`runner.run`](../../src/quant_data/core/runner.py) 在读取事务内调用 dependencies、固定版本和 resolve_scope；有纳入 Unit 时调用 fetch、prepare，再交给 [`validation.validate`](../../src/quant_data/core/validation.py) 汇总交付、Schema、范围与业务检查。Validator 返回的 passed_units 才传给发布器；失败诊断先记账。详细规则见 Ingestion 规范。

`table` 是逻辑读取关系。普通 [`publisher.publish`](../../src/quant_data/core/publisher.py) 使用可选 `write_table` 作为物理写目标；未声明时回退 `table`。`write_table` 不是 Dataset Protocol 的必填属性。Runner 的关键字参数 `publish_fn` 默认为普通发布器，可注入同签名的冷发布函数；这与选择物理写表是两个不同接缝。冷发布使用 [`stock_1min_storage.publish_cold`](../../src/quant_data/datasets/stock_1min_storage.py)，并复用成功元数据写入；文件和数据库的提交边界及恢复协议见[分钟存储规范](../specs/minute-storage.md)，不能将二者描述成同一数据库事务。

Runner 返回 `RunResult`，普通异常被记录并汇总；发布后产物处理单独报告。当前为单连接、单内存批次，不提供通用跨 Run 自动恢复或调度。`_scope_units` 和 Candidate 临时关系的生命周期由当前 Runner/Validator 协作维护，不是外部长期接口。

## 来源与核读范围

[V3.2 实施记录](../archive/originals/docs/design/ingestion_v3.2_implementation.md) 一至三、[冷热存储原规范](../archive/originals/docs/design/stock_1min_cold_hot_storage_spec.md) §5、§8；静态实现还包括 [`deps.py`](../../src/quant_data/core/deps.py)、[`publisher.py`](../../src/quant_data/core/publisher.py)，及 [Ingestion 测试](../../tests/test_ingestion.py)、[冷热测试](../../tests/test_stock_1min_storage.py)。这些是代码和测试源码的观察，本轮未运行测试或业务流程。
