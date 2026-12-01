# data/reports/minute_gap_status_20261125/README.md

## 文档画像

原 11 月 25 日报告正文更新至 11 月 27 日，汇总分钟冷热切换、amount 冷修复、现存股票日缺口、历史修复、未执行尾部及恢复材料；同目录附件仍是旧时点快照。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/status/minute-gaps.md` | 当前快照口径、互斥缺口分类、逐年与证券分布、未执行尾部 | 开头、「当前缺口互斥分类」「尚未执行的最新尾部」 |
| `docs/status/production.md`；`docs/proposals/backup-recovery.md` | REDUCED 未抽样风险、旧恢复点落后于修复和恢复设计缺口 | 「已完成的冷热切换和 amount 修复」「恢复点与产物清理后的状态」 |
| `docs/archive/backfills/`；`docs/archive/reports/` | 旧基线、历史修复和各阶段诊断 | 「年度缺口和修复量」「已验证的其他修复与源覆盖」 |
| `docs/guides/data-usage.md` | 股票日发布覆盖不等于真实成交分钟完整率，NULL amount 传播 | 开头及「本轮统计验证与附件」 |

## 必须让任务发布者知道的事项

截至 11 月 19 日的 13,214 个已登记缺口与未执行尾部不同；11 月 27 日仍属当日范围。130 个旧 NOT NULL 字样均另有独立交付错误，不能都算物理约束阻断。35 个修复后 37 条 bar 的 amount 仍未知；全历史逐字段对账并未完成。以上均为原文报告，本次未查看生产、原始响应或历史授权。

## 编写时需要连同读取的材料

同目录为 11 月 25 日快照，供历史诊断：`current_gaps.csv`／`current_gaps.json` 为股票日；`error_details.csv`／`error_details.json` 为检查明细；`gaps_by_day.csv`／`.json`、`gaps_by_security.csv`／`.json` 分别按日期和证券汇总；`summary.json` 为统计与 Scope 核验；`auction_conservation_diagnosis.json` 是竞价冲突专项；`publish_schema_failures.csv` 是带写表异常文本的单位；`current_dispositions.json`、`unregistered_units.json` 是当时空列表。数据来自原文所述只读审计与专项响应核对，不是原始响应。CSV 仅读列名及首行；小 JSON 看结构，大 JSON 仅开头；未逐行重算。最新同题附件另见 `data/reports/minute_gap_status_20261127/README.md`；`analyze.py` 和 `analysis.log` 仅在索引登记，未审查执行过程。
