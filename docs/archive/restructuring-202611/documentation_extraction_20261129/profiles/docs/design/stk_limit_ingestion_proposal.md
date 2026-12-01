# docs/design/stk_limit_ingestion_proposal.md

## 文档画像

涨跌停价格全市场日集合契约，包含零下限修订、三零组受控 NULL 政策及分阶段独立库验收。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/stk_limit.md` | 日 Unit、全市场范围、源价格、分页、零值和字段检查 | 第 2–3 节及开头修订 |
| `docs/specs/quality-disposition.md`；`docs/decisions/0005-audited-quality-disposition.md` | 三零组处置与历史验收冲突修订 | 开头、第 3、6 节 |
| `docs/archive/implementation-notes/` | 修订前 PARTIAL、后来独立库验收和离线注入 | 第 6 节 |

## 必须让任务发布者知道的事项

零下限可保留并告警，不代表无限制；精确三零组按政策整组置 NULL，不能推导交易状态。开头笼统说“原始 NULL … 仍阻断”，但第 2–3 节允许普通 `pre_close` 源 NULL、仅原始上下限 NULL 阻断，须按字段结合质量 Spec 核对，不能自行消解。原文自述用户确认，未另查确认记录或原始响应；单日样本不证明历史覆盖。

## 编写时需要连同读取的材料

`docs/research/stk-limit-onboarding-summary-2026-10-29.json` 为 10 次探查、分页及样本摘要，`docs/research/stk-limit-ingestion-summary-2026-10-29.json` 为后续验证、最初冲突及契约修订摘要；本次查看顶层结构和部分样本，未逐项核对。
