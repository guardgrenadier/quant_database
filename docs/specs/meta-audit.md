# Meta 审计与生命周期

本文依据 [Meta 审计 Spec](../archive/originals/docs/design/meta_audit_lifecycle_spec.md)（2026-10-29）、[实现说明 §6–7](../archive/originals/docs/design/ingestion_v3.2_implementation.md) 和[质量处置 Spec §9–10](../archive/originals/docs/design/ingestion_quality_disposition_spec.md)，整理基线 `deacfbf965dc2a222804dc3e640c71013f3e486d` 的机制。发布许可与事务见[Ingestion](ingestion.md)。

## 对象与状态

| 对象 | 用途 |
|---|---|
| Run | 参数、时间、结局、计数摘要、全局错误、产物和审计生命周期状态 |
| Run Unit | 本次范围决策、交付、执行阶段和结局、请求／检查引用及成功版本 |
| Run Dependency | Scope 实际使用的上游 Unit 与版本 |
| Request Attempt | 每次尝试的控制信息和证据路径；逻辑请求的重试分别记录 |
| Validation Check | 检查只存一次，Unit 的 check_ids 关联；NULL 影响范围为全局 |
| Publication | 每个成功 Unit 的版本、行数、Run 和实际生效的处置档案 |
| Coverage | 当前范围的权威状态和成功版本指针 |

Run Unit 的 request_ids 关联逻辑请求，attempt 区分每次尝试；业务失败原因应通过 check_ids 查检查，不能假定 Unit 的 error 包含所有原因。依赖解析前失败可能没有逐 Unit 明细。Run summary 保存当时计数，不复制业务行。

Scope 的 IN_SCOPE、OUT_OF_SCOPE、UNKNOWN；获取的 COMPLETE、FAILED、INCOMPLETE；Unit 的 PENDING、FAILED、PUBLISHED；Coverage 的 PENDING、FAILED、UNKNOWN、PUBLISHED 是不同层次。排除范围不写 Coverage。新失败或未知不能覆盖已有 PUBLISHED 指针，因此本次失败与旧成功数据并存。Run 有失败、未知、待处理或全局异常且已有成功 Unit 为 PARTIAL，否则 FAILED；没有这些问题为 SUCCESS。全排除或空 Scope 可以 SUCCESS 而无 Publication。

Publication 是成功变更范围而非历史行镜像；不能以版本号查询完整旧行，也不提供通用 CDC。`dispositions` 随成功 Publication 长期保存实际生效的记录级处置，无处置为 `[]`；它不等于完整原响应永久保留。[质量处置](quality-disposition.md)维护具体机制。

## 中断收尾

独立 CLI 取得读写连接后、新 Run 登记前，或独立维护入口可收尾遗留 RUNNING；普通 Runner 和只读访问不触发，也不按运行时长猜测死亡。只依据已提交 Meta：保留成功 Unit、版本及 Coverage，保留失败原因、排除／未知决策；PENDING 转 FAILED 并保留最后已记录阶段。旧 Run 不得覆盖更新的 Coverage。每个 Run 的收尾事务可重试，不恢复请求、自动发布或补造未入库检查，也不删除遗留证据。

中断是 Run 级错误：已有成功 Unit 为 PARTIAL，否则 FAILED；即便全部 Unit 已发布但 Run 尚未汇总，仍为 PARTIAL。`reconciled_at` 和此时 `finished_at` 是审计关闭时间，不是准确死亡时刻。冷修复未闭合时须先按[分钟存储协议](minute-storage.md) recover，再进行普通 reconcile；孤儿 worker 治理不属于收尾能力。

## 证据和诊断产物

每次请求尝试结束即时写脱敏证据，写入失败在发布前阻断。请求与检查审计按阶段批量入库，进程中断时不保证已经记录全部尝试。原始证据、可选导出和目录清理各有独立结局：可选导出失败不撤销已提交发布；默认 SUCCESS 清理，FAILED／PARTIAL 保留已有证据，清理失败单独报告。产物状态不等于 Run 业务状态或 Meta 归档状态。

`keep-artifacts` 仅用于开发新 Dataset 时规模受控的独立验证库和专用 Landing；生产、回填、修复、例行运维和既有 Dataset 日常运行不使用。该选项导出全表而非仅本次 Unit，分钟逻辑 View 包含冷热历史。暂存目录不承担长期备份或历史版本库职责。检查依赖输入完整与解析成功的原则见 [Ingestion](ingestion.md)；银河特定条件见[银河源契约](../contracts/sources/galaxy-minute.md)，并非通用 Meta 检查框架。

## 留存与退出

Coverage、Publication、Run、Run Dependency 长期保留。Run Unit、Request Attempt 和 Validation Check 按 Run 整体退出，以保持关联：未满 60 天在线，满 60 天可归档，满 365 天可过期。两期限都从 `finished_at` 算，中断 Run 从审计关闭时算；365 天是总时长，不是归档后另加一年。RUNNING 不进入候选，重跑不改写历史 summary 或提前清理旧明细。

归档先导出三表，校验可读性、Schema、行数和摘要，形成清单并放到最终位置；之后才在事务中删除在线明细并登记 ARCHIVED 和路径。文件失败不删在线记录；文件就位而事务未提交时，重试核验后继续。过期先在事务中标 EXPIRED，再删文件，保留路径以重试删除；ARCHIVED 文件意外缺失必须报告。`audit_state` 独立于业务结局和 Landing 状态。维护入口默认预览、显式应用才修改，命令参数见[CLI 参考](../reference/cli.md)。

历史性能调整及其验证范围见[审计关联优化记录](../archive/originals/docs/operations/ingestion_performance_optimization_20261106.md)；原文的历史验证不代表本轮重新执行。
