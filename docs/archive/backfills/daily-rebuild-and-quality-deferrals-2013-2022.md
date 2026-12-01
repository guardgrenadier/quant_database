# 日频重建后扫描、延期与 211 项基线

本文按 2026-11-07 至 11-12 的原始运维记录整理历史，后续发布情况截至 11-27 的报告另行衔接。列入清单的原文和附件已归档，历史控制目录只按原记录引用；本页不是生产执行授权。本轮没有读取生产、运行脚本或重做验收。

## 停止、延期和重建后恢复

[年度计划](../originals/docs/operations/daily_yearly_backfill_plan_20261106.md)记载用户授权 2023→2013 连续逐年扫描；新业务 ERROR 触发停止。2022-09 的[停止记录](../originals/docs/operations/daily_backfill_2022_validation_20261107.md)中，完整交付的 `920570.BJ@2022-09-13` 三个参考字段为 NULL，整日 FAILED；同年已成功范围保留，尚未执行范围不能当作失败。用户随后仅允许完整交付、身份可信、唯一相应错误且 NULL 仅属于指定三字段的 stock_daily 整日延期，仍不发布或改规则。[2022 扫描](../originals/docs/operations/daily_backfill_2022_scan_20261107.md)有 9 个延期日（其中同日多条源异常只算一个 Unit），[2021 扫描](../originals/docs/operations/daily_backfill_2021_scan_20261107.md)有 12 个延期日，均是 `SCANNED_WITH_GAPS`。

[2020 最初停止](../originals/docs/operations/daily_backfill_2020_validation_20261107.md)与[重建后续跑](../originals/docs/operations/daily_backfill_rebuilt_resume_20261110.md)记录重建基线变化和新 `daily_basic.close` 缺失硬错误；其后用户另批准符合精确条件的整日延期。原 FAILED、PARTIAL、请求证据和未发布事实在当时保留；后来质量政策不能倒写为当时已经放行。

[2015 停止记录](../originals/docs/operations/daily_backfill_2015_stk_limit_stop_20261110.md)记载 `2015-08-18` 与 `2015-06-12` 两次各自单日批准，前一次不能自动覆盖后一天；[2014 停止记录](../originals/docs/operations/daily_backfill_2014_stk_limit_stop_20261111.md)记录随后批准完整交付、身份可信、唯一 `stk_limit.sign` 且所有触发记录三价均为零的同类延期。此授权仍使整日 FAILED、不改正式规则；其他错误继续停止。

用户暂停时，2019-08 的 adj_factor 正式 Run 已 SUCCESS，但协调记录仍为 STARTING；[交接](../originals/docs/operations/daily_backfill_fresh_agent_handoff_20261110.md)要求核对并衔接，而非重抓。最低可用内存与完整监督耗时未记录，不能填零冒充观测；[最终记录](../originals/docs/operations/daily_backfill_campaign_2013_complete_20261111.md)记载后来完成衔接，并区分外部分钟任务造成的新基线。

## 各年阶段结果

以下是各原报告的年度目标及当时验收状态；`SCANNED_WITH_GAPS` 只表示扫描及非豁免检查完成，延期仍失败，不是完整覆盖。股票日 Unit、指数代码日 Unit、源异常行和 Run 是不同粒度。行业未匹配仅统计已发布股票行情，保留 NULL；WARNING 为检查数，可能关联相同业务行。

| 年度报告 | 目标 Unit | 成功 Unit | 延期 Unit | 已发布行 | 行业未匹配行 |
|---|---:|---:|---:|---:|---:|
| [2022](../originals/docs/operations/daily_backfill_2022_scan_20261107.md) | 193,358 | 193,349 | 9 | 4,862,555 | 10,478 |
| [2021](../originals/docs/operations/daily_backfill_2021_scan_20261107.md) | 194,157 | 194,145 | 12 | 4,485,886 | 21,706 |
| [2020](../originals/docs/operations/daily_backfill_2020_rebuilt_scan_20261109.md) | 194,157 | 194,129 | 28 | 3,960,160 | 25,836 |
| [2019](../originals/docs/operations/daily_backfill_2019_rebuilt_scan_20261109.md) | 194,956 | 194,950 | 6 | 3,764,997 | 24,616 |
| [2018](../originals/docs/operations/daily_backfill_2018_rebuilt_scan_20261109.md) | 194,157 | 194,140 | 17 | 3,542,081 | 22,716 |
| [2017](../originals/docs/operations/daily_backfill_2017_rebuilt_scan_20261109.md) | 194,956 | 194,923 | 33 | 3,247,010 | 25,468 |
| [2016](../originals/docs/operations/daily_backfill_2016_rebuilt_scan_20261109.md) | 194,956 | 194,911 | 45 | 2,828,204 | 23,406 |
| [2015](../originals/docs/operations/daily_backfill_2015_rebuilt_scan_20261109.md) | 194,956 | 194,906 | 50 | 2,618,449 | 16,782 |
| [2014](../originals/docs/operations/daily_backfill_2014_rebuilt_scan_20261109.md) | 195,755 | 195,744 | 11 | 2,561,631 | 18,186 |
| [2013](../originals/docs/operations/daily_backfill_2013_rebuilt_scan_20261109.md) | 190,162 | 190,162 | 0 | 2,481,070 | 19,543 |

2020 的 194,129 个成功 Unit 中复用 193,022、新增 1,107；行业未匹配 25,836 行中已有 5,816。2013 的 799 个 `2013-01-04` 成功 Unit 经核对复用，未重抓。各年度原文保留逐月进度、异常证券／字段／Run、WARNING、行业明细路径及非豁免检查；部分 Landing 附件可能不再存在，本页没有重新盘点或把源记录行数累加成 Unit 数。

原记录描述已发布子集的 Coverage／Publication、旧事实和历史 Meta 保护、Serving 原字段／粒度及年度 dbt 检查；重建后分钟完整摘要在连续区段首尾检查，中间只查结构、计数和 Meta，不应说每月全分钟逐行对账。年度滚动备份哈希与旧 WSL 路径是当时事实，不是现存恢复点；后续生产全库备份必须遵守 [AGENTS](../../../AGENTS.md) 的 D 盘路径及先验证新副本再删除旧副本的顺序。

## 211 个延期与后续受控发布

[11-11 最终交接](../originals/docs/operations/daily_backfill_campaign_2013_complete_20261111.md)列出 211 个不同 Dataset／日期 Unit：stock_daily 206、daily_basic 1、stk_limit 4；具体日期、证券、源证据和 Run 在原文及其控制目录清单，不能以台账行数替代 Unit 数。2013 自身无延期，整体仍为 `SCANNED_WITH_GAPS`。

之后[质量处置机制](../../specs/quality-disposition.md)以获批精确政策重新验收发布；[11-27 状态](../../status/daily-gaps.md)记录旧 211 项已全部 PUBLISHED，但 330 条证券日记录的 810 个字段值仍未知，历史失败审计没有重写。三零组字段规则的 U1 争点见[对应契约](../../contracts/datasets/stk_limit.md)，历史决策见[处置记录](../../decisions/0005-audited-quality-disposition.md)。11-12 的[失败基线](../originals/data/reports/daily_failure_units_20261112T111028+0800/README.md)是当时快照，不是现在待办；[报表历史整理](../reports/daily-failure-units-20261112.md)负责其导航。
