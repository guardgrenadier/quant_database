# docs/research/p1-listing-status-gap-investigation-2026-11-04.md

## 文档画像

对 2013-01-04 十九只证券缺少日线及停复牌记录的专项研究，综合 Tushare 请求、历史公告与待决状态表达选项。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/research/` | 逐只公告、请求与目标日缺失对照 | 「只读供应商对照」「逐只证据」 |
| `docs/status/minute-gaps.md`；`docs/proposals/suspend-daily-quality.md` | 持续非交易状态证据不足及冻结 Scope 的待决选择 | 「接口与项目模型的边界」「后续方案选项」 |
| `docs/contracts/datasets/suspend_daily.md`；`docs/contracts/datasets/stock_1min.md` | 稀疏源停复牌事实不等于完整历史交易资格 | 「结论」「接口与项目模型的边界」 |

## 必须让任务发布者知道的事项

这是 19 只、一个目标日的研究，不是完整历史状态区间库；日线空档本身不证明状态。两种后续建模选项均尚未确认，不得硬编码名单或用 NO_TRADE 消除阻断。研究自述 41 次官方请求、未调用银河，本次未查看原始响应或外部公告。

## 编写时需要连同读取的材料

`docs/research/p1-listing-status-gap-summary-2026-11-04.json` 是逐证券结果、请求和来源的机器摘要，包含来源链接及证据根目录，不是完整状态区间数据库；本次解析顶层与首项，未逐项核验。已只读查看 `scripts/compare_suspension_round1.py:89`，脚本直接读取该 JSON，未来移动须处理运行时路径与身份。
