# docs/design/stock_daily_ingestion_proposal.md

## 文档画像

股票未复权日线契约及 2026-10-22 独立库验收；文首记录 2026-11-12 参考字段受控 NULL 修订。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/stock_daily.md` | 全市场交易日 Unit、日历依赖、单位、非空、源遗漏边界与处置修订 | 开头、第 1–3 节 |
| `docs/decisions/0002-publication-unit-granularity.md` | 整日集合及不强制每证券每日一行的确认记录 | 第 2、5 节 |
| `docs/archive/implementation-notes/` | 实现、真实样本和独立库验收范围 | 第 4–6 节 |

## 必须让任务发布者知道的事项

第 5 节自述用户确认，本次未另查原始确认；停牌个股缺行不自动证明停牌或供应商遗漏。仅三个参考字段经精确政策可接受源 NULL，其余六个数值仍必填。原文称 2026-10-14 旧单日原始文件缺失，新样本不等于旧样本重放；真实验证仅两个交易日。

## 编写时需要连同读取的材料

`docs/research/daily-ingestion-summary-2026-10-22.json` 是股票日线和指数日线共同的独立库验收摘要，包含 Run、依赖、Publication、测试和指数子集标识；本次解析顶层与首项，未逐条核实。另读 `docs/design/ingestion_quality_disposition_spec.md` 的具体政策；旧原始响应及探针未核查。
