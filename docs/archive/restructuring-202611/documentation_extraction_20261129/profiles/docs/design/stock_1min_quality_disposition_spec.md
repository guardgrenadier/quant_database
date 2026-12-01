# docs/design/stock_1min_quality_disposition_spec.md

## 文档画像

2026-11-18 银河普通 K 线零成交额专项政策及实现、离线真实证据验收；复用通用质量处置架构。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/stock_1min.md`；`docs/contracts/sources/galaxy-minute.md` | 可置 NULL 的精确前提、政策外阻断、保留源值和 bar 身份 | 第 3–5 节 |
| `docs/specs/quality-disposition.md`；`docs/guides/data-usage.md` | Publication 处置证据与成交额聚合、VWAP 的未知传播 | 第 5–6 节 |
| `docs/archive/implementation-notes/` | 独立库真实样本和测试范围 | 第 7–9 节 |

## 必须让任务发布者知道的事项

仅完整交付、身份/OHLC可信、成交量可精确缩放且不涉及 925/930 扣减时的源零成交额可适用；坏值、不完整或其他 ERROR 仍阻断。原文标题状态称尚未用于生产，但后续 `docs/operations/stock_1min_cold_amount_repair_20261126.md` 自述 35 个目标已正式冷修复并有 37 条 NULL bar，需按时间更新状态而非扩大政策。两份正文已读，独立证据及原始批准未核验。

## 编写时需要连同读取的材料

原文引用 `docs/design/ingestion_quality_disposition_spec.md`、`docs/design/stock_1min_ingestion_proposal.md`；后者本次已读，前者及 `data/probes/stock-1min-quality-disposition-validation-20261118/` 未核查。
