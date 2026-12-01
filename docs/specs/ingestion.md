# Ingestion：范围、验收与发布

本文维护通用机制；架构保证见[架构概览](../architecture/overview.md)，字段与零行政策由各 Dataset 契约维护，签名见[接口参考](../reference/ingestion-interfaces.md)。依据是 [V3.2 实现说明 §2–4、§7](../archive/originals/docs/design/ingestion_v3.2_implementation.md) 与[核心架构 §3、§4、§6](../archive/originals/docs/design/core_design.md)，基线为 `deacfbf965dc2a222804dc3e640c71013f3e486d`。

## 依赖和范围

Runner 在同一读取事务内检查所需上游 Coverage 已成功发布，固定实际读取的 Publication 版本并解析 Scope；用于排除范围的上游版本也须记录。依赖缺失时不请求供应商。Scope 区分纳入、合理排除和未知；排除与未知均不发布，未知不是合法空结果。`units` 是完整发布范围，`request_units` 是其中可选的请求子集，不改变验收范围。例如全天停牌的分钟 Unit 可本地完整交付，而不请求银河。无纳入范围时跳过获取和发布。

一个 Publication Unit 是独立完整验收和原子替换的最小业务范围，不等同于一个请求、文件或批次。控制信息与列式业务批次分离，一个批次可包含多个 Unit；Candidate 必须能归属到业务 Unit。

## 获取与准备

Adapter 组织请求并记录各 Unit 的交付状态、请求尝试和证据。COMPLETE 只说明所需请求及已知终止条件完成；FAILED 是请求失败，INCOMPLETE 包括截断或无法确认完整。完成获取不代表解析、质量或发布成功，不能从返回行数反推交付状态。请求证据保存失败在发布前阻断；其余产物失败语义见[审计机制](meta-audit.md)。

prepare 集中解码、映射和标准化 Raw，输出 Candidate 与诊断，保留 Raw。源字段、类型和归属失败须明确记录，不得静默丢行或把非法值转成 NULL 掩盖错误。已批准的精确质量处置可在 prepare 中进行，但须满足完整交付、可信身份和政策前提，在改变原值前留痕；最终仍须完整验收，见[质量处置](quality-disposition.md)。

`None` 表示没有可处理 Candidate，不是合法空集合；零行 Candidate 必须具有明确 Schema，还须结合交付、转换和 Dataset 零行规则判断。仍有未阻断范围而没有 Candidate 是错误。Raw 与 Candidate 在验收及提交或回滚期间保持可访问。

## 统一验收

Validator 综合 Scope、交付、准备诊断、Candidate 和 Dataset 规则，显式给出合格与阻断 Unit，提供唯一发布许可。未声明、FAILED、INCOMPLETE 或有阻断错误的 Unit 不得发布；COMPLETE 不覆盖其他错误。ERROR 按可信影响范围阻断，无法定位时全局阻断；WARNING 留审计而不阻断。已登记 UNKNOWN 可以承载局部诊断但不变成发布目标，Candidate 仍限于纳入范围；影响涉及未登记或排除 Unit 时按全局影响处理并保留原标识。

业务检查需要的输入完整且相关解析成功才执行，前提不足保留根因和影响范围，不生成由缺失输入引起的连带冲突。能独立检查的已返回坏值仍须检查，不能仅因 Unit 已失败就跳过。未执行检查不等于通过，缺少具体原因时交付门禁仍阻断。银河 K 线和快照的具体前提见[银河源契约](../contracts/sources/galaxy-minute.md)；此原则的来源见 [Meta Spec §3](../archive/originals/docs/design/meta_audit_lifecycle_spec.md)。

## 发布和失败保护

Publisher 接收显式合格 Unit 集合，不从 Candidate 的行推断发布范围。普通发布在同一次事务中复核固定的上游版本，按合格 Unit 集合删除旧数据、插入 Candidate，写入 Publication、切换 Coverage 并写成功 Unit 审计，然后提交。版本变化或消失时阻断本批次并要求重新解析范围；事务任一步失败则这些变更一起回滚。部分成功来自验收只放行部分 Unit，不表示每个 Unit 单独提交。

完整验收的合法零行 Unit 仍可删除旧范围并生成零行成功版本；无合格 Unit 不产生成功版本。失败的修订保留旧成功数据和版本指针，本次失败与旧 Coverage 可同时存在。Publication 记录版本及范围，不是历史行快照；成功也不保证供应商数据真实无遗漏或已达终态。

Run 的范围、交付和失败审计分阶段保存，并非整个 Run 一个事务。强制中断后的收尾依据已提交状态，不猜测未记录的过程或自动续跑；详见[审计机制](meta-audit.md)。分钟普通发布写热表；冷文件与 DuckDB 不在同一事务，冷修复及 recover 的提交点协议见[分钟存储](minute-storage.md)。

来源补充：[质量处置 Spec §4–5、§9–11](../archive/originals/docs/design/ingestion_quality_disposition_spec.md)、[分钟提案 §10、§12](../archive/originals/docs/design/stock_1min_ingestion_proposal.md)、[冷热存储 Spec §5–6](../archive/originals/docs/design/stock_1min_cold_hot_storage_spec.md)。本页整理不构成新的运行或生产验收。
