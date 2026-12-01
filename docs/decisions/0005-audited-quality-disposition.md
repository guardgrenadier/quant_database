# 0005：精确质量处置与发布留档

**发生时期：** 2026-11-07 至 11-12 的日频延期与处置设计，11-18 分钟政策，11-26 冷修复；**补写：2026-11-30**。当前机制由[质量处置 Spec](../specs/quality-disposition.md)维护，本页不决定具体字段争议。

## 问题和历史选择

[2022 停止记录](../archive/originals/docs/operations/daily_backfill_2022_validation_20261107.md)描述完整交付的股票日线因参考字段 NULL 而整日失败。随后[年度计划](../archive/originals/docs/operations/daily_yearly_backfill_plan_20261106.md)记录限定条件的延期授权：整日仍 FAILED、无成功 Publication，保留原错误和证据；它是运维延期，不是允许缺值发布。11-10 的[重建后停止记录](../archive/originals/docs/operations/daily_backfill_rebuilt_resume_20261110.md)另遇 daily_basic close 缺失，后续才获独立限定延期。2015 年两个三零涨跌停日分别获得单日延期；[2014 记录](../archive/originals/docs/operations/daily_backfill_2014_stk_limit_stop_20261111.md)随后记载满足精确条件的同类延期授权，不能倒推先前单日授权覆盖所有日期。

[11-12 通用 Spec](../archive/originals/docs/design/ingestion_quality_disposition_spec.md)将问题描述为：长期延期和重试不能最终处置完整交付、可信身份但部分字段不可用的记录。其记录的选择是精确政策在 prepare 发现并接受或置 NULL，Raw 不变、保留每条 before／after 和来源，最终 Validator 对完整 Candidate 独立给许可；实际生效的档案与成功 Publication 同事务长期保存。它不删行、不估算、不把任意 ERROR 改名为 WARNING，也不增加物理处置阶段或新 Coverage 状态。

## 时间和结果边界

11-12 原 Spec 的 211 Unit／330 处置记录是独立库离线重放验收，原文当时明确未用于生产；不能把这段历史写成当时已生产发布。后续[11-27 日频快照](../status/daily-gaps.md)记录旧 211 个 Unit 已发布，但 330 条记录的未知字段仍为 NULL，旧 FAILED 审计未改写。详见[回填历史](../archive/backfills/daily-rebuild-and-quality-deferrals-2013-2022.md)。

[11-18 分钟 Spec](../archive/originals/docs/design/stock_1min_quality_disposition_spec.md)将严格条件下的正量零额表达为成交额未知，禁止估算或把 NULL 转零；[11-26 冷修复记录](../archive/originals/docs/operations/stock_1min_cold_amount_repair_20261126.md)记载 35 个目标成功，其中 34 个 Unit 的 37 条 bar 留有 NULL 处置。上述历史验收均非本次重跑。

## 取舍与待决

长期 `dispositions` 让已发布版本可追溯实际政策和受影响记录，但不保证完整原响应与版本同寿命，也不补出未知真值。政策外错误或处置后残余 ERROR 保持阻断；失败保护旧事实和版本。历史字段政策的 U1 冲突见[stk_limit 契约](../contracts/datasets/stk_limit.md)，无须扣减的 09:30 范围 U2 见[分钟契约](../contracts/datasets/stock_1min.md)：两者在对应页面保留证据，本记录不裁决。原文自述确认与实现不等于本次独立复核所有原始批准对话。
