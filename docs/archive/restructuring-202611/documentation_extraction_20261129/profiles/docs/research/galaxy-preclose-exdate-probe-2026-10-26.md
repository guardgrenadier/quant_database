# docs/research/galaxy-preclose-exdate-probe-2026-10-26.md

## 文档画像

银河快照 pre_close 除权语义研究，以 5 个除权股票日及 6 个普通日对照日线、因子和分红，区分直接观察与推断。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/sources/galaxy-minute.md`；`docs/contracts/serving/stock_1min_with_reference.md` | 除权参考昨收与未复权成交价的口径区别及样本 | 「结论」「样本与逐样本数值关系」 |
| `docs/archive/research/` | 证据形态、对照及未测范围 | 「原始值、缩放与时间」「实测事实 vs 推断」 |

## 必须让任务发布者知道的事项

样本支持除权参考价解释，但交易所口径和分位舍入在文中仍是推断，未覆盖全部年份或品种；不应升级为全市场已证明 invariant。不能以快照 pre_close 必等于上一日原始 close 作为除权日门禁。本次未读取证据、执行计算或查供应商。
