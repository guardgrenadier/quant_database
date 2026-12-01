# 2026-11-25 分钟缺口旧快照

原正文固定于 Git `35f49b02a6a5ec52e423c8d43fb5878ebbb8077c` 的 `data/reports/minute_gap_status_20261125/README.md`，快照 `2026-11-25T21:26:49.757471+08:00`；当前同路径正文已更新至 11-27，不能用它证明旧报告原始内容。旧附件仍在[原目录](../../../data/reports/minute_gap_status_20261125/)；本次核对各 CSV 表头／样本与 JSON 顶层，未逐行重算或读取原始响应。

旧正文以业务日 2013-01-01 至 2026-11-19 为范围，记载 13,347,966 PUBLISHED、13,209 FAILED、40 UNKNOWN，即 13,249 未发布；覆盖率 99.90084% 是股票日发布覆盖，不是成交分钟完整率。11-20、23、24、25 四个已结束日期另估算 22,320 证券日，依赖不足且未执行，不计入历史失败。

原分类有 35 个最新 publish 阶段 amount NOT NULL 阻断，34 个 Unit 关联零额 WARNING；不能把 Unit 数等同 NULL bar 数。11-26 后[冷修复记录](../backfills/cold-amount-repair-20261126.md)与[11-27 状态](../../status/minute-gaps.md)说明 35 个目标成功、34 Unit／37 bar 留未知成交额。另有 130 个旧错误字符串含 NOT NULL，但同时有独立 `source.request` 和 `source.empty_ambiguous` 错误；旧脚本按物理错误优先分类的方式不能覆盖后来逐 Unit 归因，也不能称其为 130 个纯物理阻断。

旧目录的 [analyze.py](../originals/data/reports/minute_gap_status_20261125/analyze.py) 是一次性历史分析，尾部截止和分类均为 11-25 口径；本轮只静态阅读，不导入或执行。[analysis.log](../originals/data/reports/minute_gap_status_20261125/analysis.log)仅一行完成自述，不是独立证明。564 个竞价失败的[具体分支索引](../originals/data/reports/minute_gap_status_20261125/auction_conservation_diagnosis.json)由原报告记录为有锚点而缺原始 09:30；本轮未重验响应。文件、脚本和旧快照均不被重生成。
