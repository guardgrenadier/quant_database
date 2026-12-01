# docs/research/tushare-official-st-index-2026-10-20.md

## 文档画像

五个官方 ST／指数／行业接口的 2026-10-20 研究，含 176 次 HTTP 尝试、分页与跨市场反例，以及未冻结的接入建议。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/research/` | 请求、交付、字段和范围证据及中断说明 | 第 1–2、9 节 |
| `docs/contracts/datasets/stock_st.md`；`docs/contracts/datasets/index_basic.md`；`docs/contracts/datasets/index_daily.md`；`docs/contracts/datasets/index_member_all.md` | 日名单、不同市场、NULL 和 Y/N 观察 | 第 3–5、7 节 |
| `docs/contracts/datasets/index_weight.md` | Tushare 月度权重研究的来源边界；当前银河权重不是同接口 | 第 6 节 |

## 必须让任务发布者知道的事项

Tushare 全市场权重 105,000 行仍未取尽，offset 上限阻断，不可当完整交付；SSE 休市日仍有海外指数是全供应商范围的反例，不能机械套到后来已确认的境内 universe。第 8 节是待确认建议，不是后续已确认代码日 Unit 或银河权重契约；本次未查看原响应或官方资料。

## 编写时需要连同读取的材料

`docs/research/tushare-official-st-index-summary-2026-10-20.json` 含 176 次尝试、按请求和分页组的结构、比较结果及文档来源哈希；是探查机器摘要，原业务行在本地。已解析顶层、列表数量和首项字段，未逐请求核验、重算或读取原响应；其中人为中断分页组及未取尽权重不能写成完整样本。
