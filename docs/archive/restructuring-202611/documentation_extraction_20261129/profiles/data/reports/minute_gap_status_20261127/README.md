# data/reports/minute_gap_status_20261127/README.md

## 文档画像

2026-11-27 分钟缺口附件入口，指向更新于同日的旧目录汇总正文；本页不单独解释统计方法。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/status/minute-gaps.md`；`data/reports/` | 最新摘要和逐股票日、日期及证券附件入口 | 全文及链接 |

## 必须让任务发布者知道的事项

不能因正文存放在 11 月 25 日目录而把两日附件视为相同快照；本次未复核生产数据。

## 编写时需要连同读取的材料

`summary.json` 按顶层记录快照时间、年度、审计、分类及基线对比；`current_unresolved_units.csv` 为股票日及状态／原因；`gaps_by_day.csv` 为日期和状态汇总；`gaps_by_security.csv` 为证券汇总。来自 `data/reports/minute_gap_status_20261125/README.md` 描述的只读 Scope、Coverage 与审计核查，是状态消费者的快照而非原始响应。JSON 仅看顶层键，CSV 仅看列名及首行；未逐行核查或重算。
