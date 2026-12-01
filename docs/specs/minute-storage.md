# 股票分钟冷热存储协议

本文依据[冷热存储 Spec §1–7](../archive/originals/docs/design/stock_1min_cold_hot_storage_spec.md)、[首次迁移 Spec](../archive/originals/docs/design/stock_1min_cold_hot_migration_spec.md) 和[历史运维手册](../archive/originals/docs/operations/stock_1min_cold_hot_runbook.md)，整理基线 `deacfbf965dc2a222804dc3e640c71013f3e486d` 的物理机制。业务网格和字段语义见[分钟 Dataset 契约](../contracts/datasets/stock_1min.md)，操作顺序见[分钟运维](../operations/minute-storage.md)。

## 布局与边界

`canonical.stock_1min` 是下游只读的十列逻辑 View，热事实在 `canonical.stock_1min_hot`，冷事实为按日 Canonical Parquet。冷区日期小于等于 cutoff，热区严格大于 cutoff，View 用 `UNION ALL` 而不去重；两个区间不能重叠或留洞。cutoff 和文件存在不表示所有 Unit 成功，缺口仍由 Coverage 解释。热-only 布局不依赖空文件 glob；冷热模式状态由 `storage.stock_1min_state` 记录 cutoff、绝对 cold_root、布局版本和更新时间。旧原生逻辑表必须显式迁移，不能靠重复初始化静默覆盖。

日文件路径为 `<cold_root>/files/trade_date=YYYY-MM-DD/data.parquet`。分区键 `trade_date` 不写入文件，九列为 `ts_code, bar_time, status, open, high, low, close, volume, amount`；View 恢复十列及 DATE／TIME 类型。文件按 `(ts_code, bar_time)` 排序，ZSTD 压缩，行组大小 1,048,576。文件包含该日当前已发布行，不补造 FAILED、UNKNOWN 或未发布 Unit；无已发布行的日期可没有文件。staging 不在查询路径。

普通 ingestion 仅写热表，目标须整体晚于 cutoff；冷区由显式修复处理，跨边界不自动拆分。逻辑读取关系与物理写入关系的接口见[接口参考](../reference/ingestion-interfaces.md)。冷热布局不改变 Publication Unit 或分钟业务事实。

## 晋级

晋级将 cutoff 从 C 推进至 D：确认没有活动分钟 Run 或未完成冷修复后，按日从热表生成 `(C,D]` 文件，并与热表双向 `EXCEPT ALL` 对账。旧 View 的 cutoff 使预先就位的新文件暂不可见。随后在一个 DuckDB 事务内更新 cutoff、重建 View 并删除对应热行，再验证边界和逐日行数。晋级只改变物理位置，不新建 Publication 或改变 Coverage。准备或提交失败保留旧 cutoff 和热行；中断留下的文件须在重试时验证或重建，不能直接视为已晋级。

## 冷修复与 recover

冷修复在停止读写的窗口复用 Adapter、Dataset、Validator 和审计，以新 Run 为合格 Unit 生成新 Publication；失败 Unit 的旧行保留。每个受影响日的新集合是旧文件中不属于合格 Unit 的行，加上合格 Unit 的 Candidate。Publication 行数是合格 Candidate 行数，而非整日文件行数。

先在 staging 建立并逐行验证全部新日文件，保存旧文件暂存副本与记录 Run、日期、路径和阶段的操作日志；再原子替换固定路径，最后在 DuckDB 事务中复核依赖并写入共享成功元数据。文件替换与数据库提交不是同一事务，不提供并发读取下的在线原子切换。旧文件暂存副本是本次操作回滚材料，不是长期备份。

未完成修复须先 recover，再进行普通 reconcile 或其他分钟操作。recover 依据日志与该 Run 的 Publication 判断提交点：未提交则恢复旧文件；已提交且集合匹配则保留并验证新文件；多项未完成、部分 Publication、路径或 cutoff 变化、文件身份不明等情况停止并报告。文件验证后才收尾遗留 Run；提交后不可用旧副本覆盖已发布事实。

## 验证与恢复边界

常规 status／verify 检查状态与 View、日期分区、物理 Schema、文件组织、冷热边界、额外或缺失文件、未完成操作及逐日行数与 Coverage→Publication 的对应；可按需计算文件哈希。它只报告，不自动修复。晋级、修复及标准迁移所需的逐行全字段对账不能由常规 verify 代替。

首次迁移的 REDUCED 是针对指定旧备份、cutoff 和候选的一次性风险例外，不是常规门禁；行数与抽样不能排除未抽样的同数异值。历史记录见[首次迁移整理](../archive/migrations/first-cold-hot-20261126.md)。完整 DuckDB 加冷文件一致恢复、材料保留和恢复验证仍需[单独设计](../proposals/backup-recovery.md)，本协议不声称已具备完整灾备。
