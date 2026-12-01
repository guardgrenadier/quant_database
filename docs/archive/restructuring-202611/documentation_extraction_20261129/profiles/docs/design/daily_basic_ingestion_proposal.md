# docs/design/daily_basic_ingestion_proposal.md

## 文档画像

每日指标首版接入证据、用户确认的契约、分页与独立库验收；开头追加 2026-11-12 close 源 NULL 的受控处置修订。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/daily_basic.md` | 指标含义与单位、日历依赖、逐日 Unit、分页、空值和关系检查 | 第 2–5 节及开头修订 |
| `docs/specs/quality-disposition.md`；`docs/guides/data-usage.md` | close 源 NULL 的精确政策和按 Coverage 解读指标 | 开头、第 5 节 |
| `docs/archive/research/`；`docs/archive/implementation-notes/` | 18 字段、历史 limit_status 冲突的样本调查及验收 | 第 1、6–8 节 |

## 必须让任务发布者知道的事项

文中第 3 节末“close 业务必填”仍是首版描述，与开头和第 5 节的后续 NULL 处置修订并存，须按时间和政策条件处理；不应把其他缺列或非法值视作可接受 NULL。历史 limit_status 与日线冲突是有范围的样本观察，暂缓接入，不推断全历史边界。原文自述用户确认，本次未查原始确认或探针；单日对照不构成全历史门禁。

## 编写时需要连同读取的材料

`docs/research/daily-basic-onboarding-summary-2026-10-30.json` 为 15 次取样、字段和历史状态对照的研究摘要，当时尚未正式发布；`docs/research/daily-basic-ingestion-summary-2026-10-30.json` 是之后实现、真实样本重放及独立库验证摘要。均含案例、测试和证据根路径，非原始响应；本次解析顶层及部分样本，未逐项或重算。
