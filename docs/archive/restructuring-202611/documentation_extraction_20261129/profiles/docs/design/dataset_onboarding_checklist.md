# docs/design/dataset_onboarding_checklist.md

## 文档画像

新 Dataset 接入前的通用确认清单，覆盖业务和接口边界、验收、真实证据以及受控独立库 walkthrough。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/CONTRIBUTING.md` | Dataset 接入前应确认的契约、证据和未决项 | 清单表及表后段落 |
| `docs/reference/cli.md` | 完整 walkthrough 的产物选项适用边界 | 文末 |

## 必须让任务发布者知道的事项

获取完成、准备、验收与发布分别表达；真实证据、供应商声明和项目选择须区分。`--keep-artifacts` 只用于规模受控的独立验证库，生产 ingestion、回填、修复与例行运维不使用；涉及冻结架构和共享接口先确认。

## 编写时需要连同读取的材料

原文引用 `docs/design/core_design.md`（本次已读）、`docs/design/ingestion_v3.2_implementation.md`（尚未为此画像核验）及 `AGENTS.md`（本次已读）。
