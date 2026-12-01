# docs/design/index_daily_ingestion_proposal.md

## 文档画像

指数日线的代码日契约、两来源标准化、零行政策，以及逐代码获取到申万单日批量的修订与验收。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/index_daily.md` | 固定 universe、代码日 Unit、依赖、源单位／NULL、合法零行及失败保护 | 第 2–4 节 |
| `docs/decisions/0002-publication-unit-granularity.md` | 请求批次改变但独立代码日发布粒度不变的记录 | 第 6、8 节 |
| `docs/archive/implementation-notes/` | 四代码小区间和完整 universe 单日两次验收 | 第 7–8 节 |

## 必须让任务发布者知道的事项

仅完整交付且检查合格的代码日可零行发布并清旧，这只表示供应商本次未报告行情；请求失败、截断或转换错误不可冒充空集合。申万超集的合法范围外行保留 Raw 并审计排除，非法行不能借筛选隐藏；结构性 NULL 与缺交付字段不同。原文自述用户确认，本次未另查原始批准或运行证据；完整 universe 真实验证仅单日，非全历史。

## 编写时需要连同读取的材料

`docs/research/index-daily-batch-summary-2026-10-22.json` 为新版申万按日批量的 Run、单日 universe、逐代码比较和测试摘要；本次解析顶层与样本，未核对全部运行及原始响应。较早四代码小区间共享摘要 `docs/research/daily-ingestion-summary-2026-10-22.json` 映射到 `stock_daily` 画像，不能与新版请求规模混同。
