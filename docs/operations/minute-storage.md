# 分钟冷热存储维护

本手册组织已有操作；参数与退出码见 [CLI 参考](../reference/cli.md)，文件格式、事务和恢复机制以[分钟存储规范](../specs/minute-storage.md)为准。当前时点的部署风险见[生产状态](../status/production.md)。

## 准备与检查

下游读取 `canonical.stock_1min` 逻辑 View；普通 ingestion 写热表，目标须全部晚于 cutoff。冷区日期不晚于 cutoff，跨界请求先人工拆分。View 不去重；不能直接把冷文件与热表混合改写当作维护。冷晋级、修复、迁移和 dbt 使用停读写维护窗口，先确认无其他 ingestion、研究、备份或活动分钟 Run；WAL、文件或操作身份不明时停止并调查。生产分钟操作不使用 `--keep-artifacts`。

用 `minute-storage status` 确认状态、cutoff、路径及 pending repairs，再用 `verify` 检查 View、文件布局、冷热边界和逐日 Coverage／Publication 行数；需要文件身份时加 `--with-hashes`。`ATTENTION_REQUIRED` 或 `FAILED` 须处理，verify 只报告不修复。它不是迁移或晋级时全字段双向对账的替代品。

## 晋级与冷修复

晋级前确认无未完成冷修复，计划的目标日没有未解决的分钟失败／未知；执行 `plan-promotion`，核对日期、行数、cutoff 和 cold_root，再在维护窗口执行 `promote`，随后 `verify`。已有状态时指定的 cold_root 必须一致；首次需指定。计划范围为旧 cutoff 之后至新 cutoff（含）之间；首次为 cutoff 之前的热数据。文件逐日对账后才事务更新 cutoff、View 和热表，晋级不创建 Publication 或修复业务缺口。进程中断遗留的新文件不能作为已晋级事实，须按计划重新验证或重建。

冷区修订使用 `repair`，整个区间须在冷区；银河可按股票代码筛选，本地 Parquet 必须为单日且不接受代码子集或并行参数。获取、准备和验收仍走同一流程，合格 Unit 替换，未合格 Unit 的旧行保留；逐日完整新文件在 staging 校验后替换，元数据再提交。旧文件暂存副本及日志在操作验收完成前保留，它们是操作恢复材料，不是长期恢复点。

## 未完成操作

确认相关进程退出后，存在未完成冷修复时先执行 `minute-storage recover`，文件闭合并验证后才进行普通 `meta reconcile`；不要先收尾 Run 或手工选择文件。recover 不请求新数据：

- 无对应已提交 Publication：依据操作日志和旧文件暂存副本恢复提交前状态。
- Publication 集合与日志完整一致：保留新文件，核对身份和存储状态。
- 多个未完成操作、部分 Publication、cutoff／路径变化或文件身份不明：保留现场并报告，不自动选择。

提交后的验证故障不能用旧文件反向覆盖已发布元数据。[2026-11-26 冷 amount 修复记录](../archive/originals/docs/operations/stock_1min_cold_amount_repair_20261126.md#故障恢复测试与验收边界)区分了独立测试库故障分支与生产成功路径；那不是本轮复测。完整 DuckDB 与冷文件一致备份和灾难恢复尚未形成已验证方案，见[待决材料](../proposals/backup-recovery.md)。生产全库备份及临时文件遵守 [AGENTS](../../AGENTS.md) 的 D 盘目录和安全轮换顺序；旧文件暂存不替代它。

首次迁移及一次性 REDUCED 例外只作为[历史记录](../archive/migrations/first-cold-hot-20261126.md)，不推广为常规维护授权。

依据：[原冷热运维手册](../archive/originals/docs/operations/stock_1min_cold_hot_runbook.md) §1–5、[冷热设计](../archive/originals/docs/design/stock_1min_cold_hot_storage_spec.md) §6–8、[原日常手册](../archive/originals/docs/operations/daily_incremental_production_runbook.md) §4、8、10；静态核对 [storage 实现](../../src/quant_data/datasets/stock_1min_storage.py)、[CLI](../../src/quant_data/__main__.py)及[测试源码](../../tests/test_stock_1min_storage.py)。本轮没有执行命令或测试。
