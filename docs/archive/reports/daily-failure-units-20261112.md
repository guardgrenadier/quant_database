# 2026-11-12 日频失败／延期报表

[原报告](../originals/data/reports/daily_failure_units_20261112T111028+0800/README.md)生成于 `2026-11-12T11:10:28.809789+08:00`，业务范围 2013-01-01 至 2026-11-12；[全表 CSV](../originals/data/reports/daily_failure_units_20261112T111028+0800/all_failed_or_deferred_units.csv)、[当时待处理 CSV](../originals/data/reports/daily_failure_units_20261112T111028+0800/current_unresolved_units.csv)与[摘要](../originals/data/reports/daily_failure_units_20261112T111028+0800/summary.json)与原报告成组归档。本文核查原文、CSV 表头／样本及 JSON 结构，没有逐行重算或重验源响应。

原报告以正式失败 Unit 及批准延期台账衔接当前 Coverage，按 Dataset／Unit 去重：32,511 个不同 Unit 中，211 当时 FAILED／延期，32,300 当时已发布；不纳入未请求、无失败 Unit 的空白、OUT_OF_SCOPE、范围外日期或 WARNING。股票是全市场交易日，指数是代码日，异常证券行不等于 Unit；32,298 个已恢复指数代码日不可再与当时 211 个待处理项相加。

后续 [11-27 报告](../../status/daily-gaps.md)记录旧 211 项全部 PUBLISHED，但 330 条记录中字段仍未知，旧 FAILED／PARTIAL 审计没有重写；旧 CSV 的当时状态不应修改成后来的状态。原报告只在生成时检查证据路径，历史 `stock_st@2026-01-14` 的一条源证据路径已缺失；本轮未盘点原始响应。相关延期及后续质量处置见[回填历史](../backfills/daily-rebuild-and-quality-deferrals-2013-2022.md)。
