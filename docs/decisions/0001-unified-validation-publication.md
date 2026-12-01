# 0001：统一验收与显式发布许可

**发生时期：** V3.1.1 冻结稿至 V3.2 统一验收修订之间；现有材料未定位完整原始讨论日期。**补写：2026-11-30。** 本页是历史整理，不新增规范；当前职责与规则分别由[架构](../architecture/overview.md)和[Ingestion 机制](../specs/ingestion.md)维护。

## 问题与已有证据

系统需要区分供应商是否完成交付、源记录能否标准化、业务范围是否合格，以及事务是否真正提交；请求成功或 Candidate 有行都不能单独证明发布许可。合法空集合也可能需要清除旧范围，所以发布目标不能从数据行推导。

[V3.1.1 冻结稿 §7–10、§13](../archive/originals/docs/design/个人量化数据库架构冻结稿_V3.1.1_增量修订版.md)记录源侧和 Canonical 侧两个检查执行位置：前者检查请求范围、截断及交付，后者检查标准化数据、键及业务规则；当时已要求显式合格 Unit、失败保护、原子更新以及暂存数据生命周期。其[归档附录](../archive/originals/docs/design/archive/core_design_v3.1.1.md)记录二十项旧 invariant 与 V3.2 表述的对应。

[V3.2 核心架构 §2–4、§6](../archive/originals/docs/design/core_design.md)自述架构和 invariant 已确认：Adapter 获取并集中准备 Candidate 与诊断，Validator 综合 Scope、交付、转换诊断和 Dataset 规则产生唯一显式许可，Publisher 只替换合格范围并提交成功元数据。获取、准备、验收与提交各自表达；ERROR 按可信影响阻断，未执行检查不等于通过。源侧问题仍在能发现的位置记录，统一的是最终发布裁决，而非把所有检查推迟到最后。

## 已记录的选择和后果

Dataset 维护业务范围、键、零行及验收规则；Adapter 维护源交付和转换；Publisher 不从 Candidate 行反推目标。[实施说明 §2–4](../archive/originals/docs/design/ingestion_v3.2_implementation.md)及静态 Runner 反映当前阶段接口和一次事务发布多个合格 Unit 的实现；部分成功来自许可集合，不表示每个 Unit 各自提交。失败保留旧数据与成功指针，完整合法零行可形成版本。接入新 Dataset 时[清单](../archive/originals/docs/design/dataset_onboarding_checklist.md)要求分别明确获取证据、准备和验收。

2026-11-12 的[质量处置 Spec §5](../archive/originals/docs/design/ingestion_quality_disposition_spec.md)进一步记录：精确获批处置在 prepare 留痕，最终 Candidate 仍须完整 validate，禁止验收后修改再直接发布；没有新增物理处置阶段。Publication 是成功变更范围而非历史行快照，交付契约也不保证真实世界无遗漏。

## 证据缺失与事后分析

现有材料可以对照前后职责，但未找到最初统一验收讨论的完整原始动机和独立批准链；核心架构的“已确认”是原文自述，不能由本页补造会话内容或批准日期。事后观察，显式汇总可使交付错误和零行与发布目标共同判断；这只是对现有结构的分析，不声称是当时唯一设计动机。缺证不改变现行架构地位，也不要求重新批准当前机制。
