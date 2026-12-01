# docs/research/tushare-official-daily-index-2026-10-14.md

## 文档画像

2026-10-14 官方日线、因子、指标、涨跌停、指数及行业接口探查，混合真实请求观察和未冻结的 Schema／Scope 建议。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/research/` | 九接口、分页、无效参数／字段静默处理和真实请求 | 第 1–3 节 |
| `docs/contracts/datasets/stock_daily.md`；`docs/contracts/datasets/adj_factor.md`；`docs/contracts/datasets/daily_basic.md`；`docs/contracts/datasets/stk_limit.md` | 源字段、样本、停牌和交付证据 | 第 3.1–3.4 节 |
| `docs/contracts/datasets/index_basic.md`；`docs/contracts/datasets/index_daily.md`；`docs/contracts/datasets/index_member_all.md`；`docs/contracts/datasets/index_weight.md` | 指数与申万接口样本及待决差异 | 第 3.5–3.9 节 |

## 必须让任务发布者知道的事项

第 4 节是旧建议，不可当正式契约：如按当前股票表重建历史 Scope、指数日 Unit、单独 sw_daily Dataset 等与后来方案不同。第 3.2 节将前复权基准变化说成历史原始因子改写，后续 adj_factor 契约明确区分两者；不能把旧陈述当实证。结果不保证盘后终态、跨页一致或全历史覆盖；本次未检查外部请求。

## 编写时需要连同读取的材料

`docs/research/tushare-official-daily-index-probe-summary-2026-10-14.json` 是 105 次请求的参数、返回结构、结果和原文件哈希摘要，含两轮取证；本次解析顶层和首项，未逐请求核对、重算或访问 `data/probes/`。当前契约以对应 Dataset 专稿为依据。
