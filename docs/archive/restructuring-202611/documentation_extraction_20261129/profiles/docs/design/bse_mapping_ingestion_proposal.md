# docs/design/bse_mapping_ingestion_proposal.md

## 文档画像

北交所新旧代码映射完整快照的独立 Dataset 契约、实现及 2026-10-27 独立库真实验收。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/bse_mapping.md` | 映射事实与双键约束、单次交付上限、非空及整快照失败保护 | 第 1–3 节 |
| `docs/contracts/sources/galaxy-minute.md`；`docs/contracts/datasets/stock_1min.md` | 分钟请求身份与 Canonical 代码映射的上游契约 | 第 1 节；关联分钟提案 |
| `docs/archive/implementation-notes/` | 临时库离线测试与两次真实独立库运行 | 第 4–5 节 |

## 必须让任务发布者知道的事项

原文称旧探查 JSON 当时已缺失，未假称重放；另有后续正式 CLI 两次真实验收记录。完整性要求明确 `has_more=false` 且低于 1000 行；触顶须重新确认契约，不能自动分页。该快照不构成证券生命周期或全部历史身份模型。本次未核验外部响应、源码或历史批准。

## 编写时需要连同读取的材料

本文引用 `docs/design/stock_1min_ingestion_proposal.md` 的关系可结合其 Scope；独立验收证据位于原文所述 `data/probes/minute-ingestion-validation-20261027T013030/`，本次未查看。
