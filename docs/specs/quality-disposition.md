# 质量处置与可追溯发布

本文整理[通用质量处置 Spec](../archive/originals/docs/design/ingestion_quality_disposition_spec.md) §2–6、§8–11 和[分钟质量处置 Spec](../archive/originals/docs/design/stock_1min_quality_disposition_spec.md) §2、§5，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。字段政策由对应 Dataset 契约维护；本文维护共同机制。发布阶段和许可见[Ingestion](ingestion.md)。

## 前提与流程

交付失败、截断或完整性未知不能以质量处置绕过；数据库、事务、证据写入或进程中断也不是供应商质量问题。只有交付 COMPLETE、请求与记录身份可信、业务日期和 Unit 归属明确，且原值在转换前被发现并精确匹配已批准问题签名时，才可在 prepare 中受控接受、置 NULL，或按明确批准的政策排除汇总行、调整行业切换端点。Raw 保持不变，每条受影响记录及字段都要可解释；其他规则继续执行，任何残余 ERROR 都阻断该 Unit。

签名至少结合 Dataset、原规则、Unit 和记录键、字段、源值条件与政策前提，宽泛规则名不足以授权处置。Dataset 定义政策和最终值域，Adapter 执行确定性转换并记录发现与动作；Validator 对最终 Candidate 执行完整验收，仍是唯一发布许可来源。不得先验收、再修改 Candidate 而直接发布。

这是 prepare 内的逻辑职责，不增加物理处置阶段、Coverage 状态或自动修复循环。不允许静默删行、去重、补零、跨日推算或未经批准的跨源补值；未知异常保持 ERROR，不能按异常比例或数量随意降级。历史 FAILED Run 不被改写，后续运行产生新结果。

## 获批动作

2026-12-13 批准的 `SHORTEN_PREVIOUS_INTERVAL` 仅用于[申万行业同日切换](../contracts/datasets/index_member_all.md#同日切换2026-12-13-确认)。按新段纳入日确定旧段最后一个有效自然日，同时保存两段来源。不得据此调整其他日期或放宽闭区间验收。

`ACCEPT_NULL` 接受政策内的源缺失，不改变该值；`NULLIFY_INVALID_GROUP` 将精确匹配的一组不可用值置为未知，保留 before／after；分钟专属政策使用 `NULLIFY_INVALID_AMOUNT`。原始 NULL 和政策生成 NULL 必须在转换前区分；置 NULL 不表示零、无交易或其他推断出的业务状态。下游须显式处理未知值，Coverage 成功不保证每个字段可用。

2026-12-07 批准的 `EXCLUDE_DAILY_SUMMARY` 仅用于[银河沪深 15:00 全天汇总签名](../contracts/sources/galaxy-minute.md#沪深-1500-全天汇总行排除2026-12-07-确认)：六字段在原始整数上与其余合法分钟精确匹配后，整行不进入 Candidate，`after=NULL` 表示记录不存在；before、原始值及匹配聚合使用源整数单位保存。该动作不授权其他删行、去重或异常忽略，审计和成功版本档案沿用现有机制。

具体政策见 [stock_daily](../contracts/datasets/stock_daily.md)、[daily_basic](../contracts/datasets/daily_basic.md)、[stk_limit](../contracts/datasets/stk_limit.md) 和 [stock_1min](../contracts/datasets/stock_1min.md)。涨跌停源值规则存在 U1 文字冲突，分钟无需竞价扣减的 09:30 范围存在 U2 未决；上述专页保留对应证据，本机制不裁决或扩大政策。

## 记录与事务

每项处置记录政策名、版本、动作、源规则与可选检查 ID，列出全部受影响记录的业务键、字段及 before／after，并关联实际消费响应的 request_id、attempt 与证据 SHA-256。补取替换父响应时应引用最终用于 Raw 的响应；不能只保存样例或总数。prepare 的发现与处置通过检查留痕，Publisher 从同一事实生成成功 Unit 的档案，不重新决定政策。

成功版本的 `publication.dispositions` 与 Canonical、Coverage 及成功元数据在同一事务提交；无处置为 `[]`。失败或回滚不产生成功档案，旧事实和版本受保护，其他合格 Unit 仍可发布。政策变更不改写已有 Publication。审计对象和留存期限见[Meta 审计](meta-audit.md)：处置档案长期保留，但原始响应不因此承诺与 Publication 同寿命或可永久重放。
