# docs/design/archive/core_design_v3.1.1.md

## 文档画像

2026-10-13 V3.1.1 架构冻结稿归档，保存职责、旧式两位置校验、数据传递与 20 条 invariant；附录是 10 月 16 日整理的 V3.2 对照。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/superseded-designs/` | 初版架构、模拟验证与历史边界 | 一至十五节 |
| `docs/architecture/overview.md`；`docs/decisions/0001-unified-validation-publication.md` | 原 20 项 invariant 与后续语义对照线索 | 十、十三节及附录 |

## 必须让任务发布者知道的事项

正文是旧版本：Source/Canonical 两位置、单 Scope 和分钟原生表不能不经确认直接作为现行实现。第十五节仅自述三个模拟案例完成，真实 API 与 DuckDB 原型当时未验证；早期供应商历史覆盖主张不等于已证。与同目录外中文文件正文实际比对一致，归档版仅增加历史提示和对照附录；未逐项裁定附录与现行规范的对应。

## 编写时需要连同读取的材料

本次已读 `docs/design/core_design.md` 和 V3.1.1 中文原稿；真实历史确认与附录对应证据未查。
