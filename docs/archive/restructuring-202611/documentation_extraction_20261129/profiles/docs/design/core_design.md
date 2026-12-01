# docs/design/core_design.md

## 文档画像

2026-11-22 核心架构与 invariant 入口，描述十四个切片、职责、业务概念、统一验收发布、技术分工及追溯期限，兼述分钟冷热存储专例。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/architecture/overview.md` | 系统边界、模块职责、概念、数据流及七项可靠性保证 | 一至六节 |
| `docs/specs/ingestion.md`；`docs/specs/meta-audit.md` | 固定依赖、最终发布许可、旧版本保护、空集合及审计期限 | 三、四、六节及文末 |
| `docs/specs/minute-storage.md`；`docs/contracts/datasets/stock_1min.md` | 分钟完整网格专例、逻辑 View 与冷修复边界 | 五、六节 |
| `docs/decisions/0001-unified-validation-publication.md`；`docs/decisions/0002-publication-unit-granularity.md` | 职责和现行 Unit 选择的证据入口 | 二至四节 |

## 必须让任务发布者知道的事项

- 本文自述核心架构与 invariant 已确认；本次实际查看本文，没有单独核验历史批准。获取完成、转换成功、验收许可和提交成功分别表达；Publication 不等于历史数据快照。
- 成功发布保证符合约定的供应商交付及验收，并不保证真实业务无遗漏或当日终态。分钟网格例外不得扩展到其他 Dataset；质量处置需精确符合已批准政策及长期留痕。

## 编写时需要连同读取的材料

原文链接 `docs/design/ingestion_v3.2_implementation.md`、`meta_audit_lifecycle_spec.md`、各 Dataset 契约、质量处置与冷热存储 Spec；本次已读审计 Spec，其余引用尚未为本画像核验。
