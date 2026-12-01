# docs/design/ingestion_quality_disposition_spec.md

## 文档画像

2026-11-12 通用受控质量处置及可追溯发布 Spec，含三项日频政策、Meta 扩展、实施及独立库验收；文首生产状态是当时记录。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/specs/quality-disposition.md`；`docs/specs/ingestion.md` | 完整交付与可信身份前提、prepare 处置、最终独立验收、原子留档及失败保护 | 第 2–6、9–11 节 |
| `docs/contracts/datasets/stock_daily.md`；`docs/contracts/datasets/daily_basic.md`；`docs/contracts/datasets/stk_limit.md` | 三项精确政策、字段和政策外异常 | 第 7 节 |
| `docs/specs/meta-audit.md`；`docs/guides/data-usage.md` | Publication 长期留档与完整原始证据留存范围、下游 NULL 消费 | 第 8–10 节 |
| `docs/decisions/0005-audited-quality-disposition.md`；`docs/archive/implementation-notes/` | 政策取舍和独立库证据 | 第 1–3、12、14 节 |

## 必须让任务发布者知道的事项

不完整交付不能用质量处置放行；原始 NULL 与政策产生的 NULL 须区分，其他 ERROR 仍阻断。Publication 长期留档不承诺完整原始响应永久可重放。第 7 节政策受精确条件限制，不等于所有字段 NULL 都合法。

原文称 211 项独立库验收后尚未用于生产；`data/reports/daily_gap_status_20261127/README.md` 自述这些目标后来已发布，但留有未知字段。本次已读两份正文，未核查历史授权、原始证据或生产状态。

## 编写时需要连同读取的材料

原文引用三个 Dataset 契约与 `data/probes/quality-disposition-validation-20261112/`；本次未核查。`docs/design/core_design.md`、`meta_audit_lifecycle_spec.md` 及分钟专属质量 Spec 已读。
