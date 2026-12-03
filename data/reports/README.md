# 报表与机器附件目录

本目录导航现存报表及已归档资产，分别记录保存位置和时点。状态解释见[日频缺口](../../docs/status/daily-gaps.md)、[分钟缺口](../../docs/status/minute-gaps.md)，历史报告见[报表历史](../../docs/archive/reports/README.md)。报告日期、只读快照和业务截止日不同；数字是各时点事实，不能将目录名当作现时状态。

## 2026-12-03 复权因子比较：已归档

[研究正文](../../docs/archive/research/adj-factor-galaxy-tushare-20261203.md)记录业务截至 12-02 的跨源质量比较；[原 HTML 与 20 个机器附件](../../docs/archive/originals/data/reports/adj_factor_comparison_20261203/README.md)已成组移入原文归档。主探针、辅助脚本、计划及[搬迁哈希清单](../../docs/archive/research/adj-factor-galaxy-tushare-20261203-files.csv)从研究正文进入。原 `data/reports/adj_factor_comparison_20261203/` 为已移出的工作路径，不能再作为历史附件入口。

供应商响应和大型逐行对账仍在被 Git 忽略的 `data/probes/adj_factor_comparison_20261203/`；归档清单不等于已将它们写入版本库或异机备份。

## 2026-11-27 日频：7 个附件

[正文](daily_gap_status_20261127/README.md)快照 11:35:05 +08:00，历史起点 2013-01-01，已结束日尾部截至 11-26；11-27 单列当日。六项股票日频为全市场日期 Unit，指数日线为指数代码日，质量表为记录粒度。

- [当前失败](daily_gap_status_20261127/current_failed_units.csv)、[历史失败](daily_gap_status_20261127/historical_failed_units.csv)：各 Dataset／Unit 的当前和历史审计。
- [原 211 处置](daily_gap_status_20261127/original_211_resolution.csv)、[已发布质量记录](daily_gap_status_20261127/published_quality_records.csv)：旧延期的后续结局与记录级质量残余。
- [未登记日期](daily_gap_status_20261127/unregistered_days.csv)、[未登记 Scope Unit](daily_gap_status_20261127/unregistered_scope_units.csv)：尾部的日期与 Unit 粒度。
- [汇总](daily_gap_status_20261127/summary.json)：快照口径、覆盖和结果；不是重新查询入口。

## 2026-11-27 分钟：4 个附件

[附件入口](minute_gap_status_20261127/README.md)指向[更新后的完整正文](../../docs/archive/originals/data/reports/minute_gap_status_20261125/README.md)：正文虽位于 11-25 目录，更新于 11-27，快照 11:08:23 +08:00，已登记业务历史至 11-19。一个 Unit 为股票日，非 bar。

- [当前未解决 Unit](minute_gap_status_20261127/current_unresolved_units.csv)、[日期汇总](minute_gap_status_20261127/gaps_by_day.csv)、[证券汇总](minute_gap_status_20261127/gaps_by_security.csv)、[摘要](minute_gap_status_20261127/summary.json)。

## 2026-11-25 分钟历史：13 个附件

旧快照 11-25 21:26:49 +08:00、业务截止 11-19；原正文固定于 Git `35f49b02a6a5ec52e423c8d43fb5878ebbb8077c` 的 `data/reports/minute_gap_status_20261125/README.md`。以下是旧数据，不能与更新后的正文混作同一快照。

- 股票日缺口：[CSV](../../docs/archive/originals/data/reports/minute_gap_status_20261125/current_gaps.csv)、[JSON](../../docs/archive/originals/data/reports/minute_gap_status_20261125/current_gaps.json)；错误明细：[CSV](../../docs/archive/originals/data/reports/minute_gap_status_20261125/error_details.csv)、[JSON](../../docs/archive/originals/data/reports/minute_gap_status_20261125/error_details.json)。
- 按日：[CSV](../../docs/archive/originals/data/reports/minute_gap_status_20261125/gaps_by_day.csv)、[JSON](../../docs/archive/originals/data/reports/minute_gap_status_20261125/gaps_by_day.json)；按证券：[CSV](../../docs/archive/originals/data/reports/minute_gap_status_20261125/gaps_by_security.csv)、[JSON](../../docs/archive/originals/data/reports/minute_gap_status_20261125/gaps_by_security.json)。
- [汇总](../../docs/archive/originals/data/reports/minute_gap_status_20261125/summary.json)、[未登记 Unit](../../docs/archive/originals/data/reports/minute_gap_status_20261125/unregistered_units.json)、[当前处置](../../docs/archive/originals/data/reports/minute_gap_status_20261125/current_dispositions.json)、[发布 Schema 失败](../../docs/archive/originals/data/reports/minute_gap_status_20261125/publish_schema_failures.csv)、[竞价守恒诊断](../../docs/archive/originals/data/reports/minute_gap_status_20261125/auction_conservation_diagnosis.json)。错误标签可能同属一个 Unit，不能直接相加。

旧 [analyze.py](../../docs/archive/originals/data/reports/minute_gap_status_20261125/analyze.py) 和 [analysis.log](../../docs/archive/originals/data/reports/minute_gap_status_20261125/analysis.log) 是初始 PENDING 附件：前者仅静态补看旧分类，后者仅一行完成自述；未运行脚本，未修改原覆盖索引，也未把日志视为独立验收。

## 2026-11-12 失败清单：3 个附件

[正文](../../docs/archive/originals/data/reports/daily_failure_units_20261112T111028+0800/README.md)生成于 11:10:28 +08:00，范围 2013-01-01 至 11-12；只含已登记失败／延期，不覆盖未请求范围。股票日期与指数代码日不同粒度，旧 211 个延期后来已发布。

[完整失败／延期](../../docs/archive/originals/data/reports/daily_failure_units_20261112T111028+0800/all_failed_or_deferred_units.csv)、[当时未解决](../../docs/archive/originals/data/reports/daily_failure_units_20261112T111028+0800/current_unresolved_units.csv)、[摘要](../../docs/archive/originals/data/reports/daily_failure_units_20261112T111028+0800/summary.json)。

## 2026-11-13 空间统计：2 个附件

[正文](../../docs/archive/originals/data/reports/storage_usage_20261113T185944+0800/README.md)对应 18:59:44 +08:00 的旧原生库布局；按持久化数据块去重统计，不包含独立备份，也不把未归属块全部称为索引。[逐表 CSV](../../docs/archive/originals/data/reports/storage_usage_20261113T185944+0800/table_sizes.csv) 为表粒度，[JSON](../../docs/archive/originals/data/reports/storage_usage_20261113T185944+0800/storage_usage.json) 保存方法、文件及表统计；不能用它估算当前冷热布局。

2026-12-01 整理时静态核读了 11-12 至 11-27 各组的 29 个 CSV 表头或 JSON 顶层，逐项 SHA-256 与[原提炼索引](../../docs/archive/restructuring-202611/documentation_extraction_20261129/index.csv)一致；未逐行复算统计或打开生产数据。新增 12-03 比较不计入该历史验收数量，其核验见专属研究正文。48 个固定测试夹具、供应商随包资料和原探针不属于本目录；未来物理迁移须先核对脚本及其他消费者的路径，不能只移动附件。
