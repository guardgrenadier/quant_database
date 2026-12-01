# docs/operations/stock_1min_cold_amount_repair_20261126.md

## 文档画像

2026-11-26 正式银河冷修复的专项生产验收，记载 35 个股票日、32 次 Run、非目标数据保护、故障测试与恢复材料。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/status/minute-gaps.md`；`docs/status/production.md` | 修复范围及仍未知成交额、修复前恢复点局限 | 「范围与结果」「恢复产物与修改范围」 |
| `docs/archive/backfills/` | 各日 Run、真实请求、冷文件与 Meta 保护证据 | 「生产样本与冷修复机制验证」「数据保护与最终验收」「逐日结果」 |
| `docs/operations/minute-storage.md` | 冷修复成功路径和提交点恢复案例 | 「故障恢复测试与验收边界」「恢复产物与修改范围」 |

## 必须让任务发布者知道的事项

原文报告 35 个 Unit 均发布，但只有 34 个涉及 37 条未知金额 bar；故障分支在独立测试库验证，生产未注入故障。修改前后对账不证明全历史源数据正确，REDUCED 例外仍在。旧 D 冷副本之后已清理；操作 staging 不等于完整长期备份。本次仅阅读报告，未核查生产、授权、报告附件或运行测试。

## 编写时需要连同读取的材料

`docs/design/stock_1min_quality_disposition_spec.md` 和 `docs/operations/stock_1min_cold_hot_runbook.md` 本次已读；文末列出的 `data/probes/cold_amount_repair_20261126/` 摘要、清单和日志尚未查看。
