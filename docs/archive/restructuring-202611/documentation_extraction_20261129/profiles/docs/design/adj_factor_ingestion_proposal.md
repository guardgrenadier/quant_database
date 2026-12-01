# docs/design/adj_factor_ingestion_proposal.md

## 文档画像

原始复权因子日集合契约，区分原始因子、动态复权基准和历史修订，并记录真实探查及独立库验收。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/adj_factor.md` | 日集合、分页、正有限值、停牌和显式修订边界 | 第 3–5 节 |
| `docs/guides/data-usage.md` | 基准变化、跨日修订版本与非 PIT 的消费限制 | 第 1、5 节 |
| `docs/archive/research/`；`docs/archive/implementation-notes/` | 20 场景取样、离线重放与真实 CLI | 第 2、6–8 节 |

## 必须让任务发布者知道的事项

前复权基准变化不证明旧原始因子被改写；也不证明供应商从不修订。原始因子可回落，不设单调性门禁；全市场单日成功不证明全历史同一修订。文中自述用户确认，本次未查独立确认或原始证据；合成修订只存在实验副本。

## 编写时需要连同读取的材料

`docs/research/adj-factor-onboarding-summary-2026-10-30.json` 为 20 次请求及探查样本，`docs/research/adj-factor-ingestion-summary-2026-10-30.json` 为后续实现、真实重放及离线注入摘要；本次查看顶层结构和部分样本，未逐项核对或重算。
