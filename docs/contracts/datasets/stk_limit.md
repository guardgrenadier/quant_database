# stk_limit：每日涨跌停源价格

本文整理[专属提案](../../archive/originals/docs/design/stk_limit_ingestion_proposal.md)、[实现说明 §5.9](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)和[质量处置 Spec §7](../../archive/originals/docs/design/ingestion_quality_disposition_spec.md)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。字段 NULL／零值政策存在下述 U1 冲突，未裁决；本页其余范围和机制可独立使用。[探查摘要](../../archive/originals/docs/research/stk-limit-onboarding-summary-2026-10-29.json)与[验收摘要](../../archive/originals/docs/research/stk-limit-ingestion-summary-2026-10-29.json)为历史材料，仅核查结构及样本，未重跑。

## 范围与交付

一行表示供应商报告的证券业务日涨跌停价格及源属性，全市场可含 B 股、基金和停牌证券；不按当前股票、日线或停牌表裁剪。只接受显式有效 ASCII `YYYYMMDD` 起止闭区间，不接受证券、交易所或资产子集；拒绝上海未来日期，当日不保证终态。固定范围内每自然日 SSE 日历成功版本（含休市排除），缺 Coverage 在获取前阻断；同一快照解析开市、休市及成功 Coverage 下缺事实的 UNKNOWN，提交前复核固定版本。

每开市日为全市场 Publication Unit，记录键 `(ts_code, trade_date)`。按日显式请求七字段并以 `limit=3000`、offset 分页：满页 false 续取，短页明确 false 才结束，短页 true 按实际行数前移。缺标记、空页 true、超页、重复整页或请求失败阻断对应日期；跨页重复键由业务验收阻断。请求日／offset 与每次证据保留，缺列和坏类型为准备诊断，不能补列或把已完成获取称为业务成功。源日期必须匹配可信请求日；错日按该日归因，不污染其他日。

## 字段、共同规则与待决范围

`ts_code` 为非空字符串、`trade_date` 为市场本地 DATE；`pre_close`、`up_limit`、`down_limit` 是源价格，`asset_type`、`exchange` 是可空开放字符串。源价格保留证券原报价及精度，接口没有币种字段，不能统一称人民币或擅自换汇。非有限数、负昨收、负下限、政策外非正上限、上下限倒置和重复键均阻断；不强制昨收位于上下限内，不设固定涨跌幅。不从极端价格、零或 NULL 推导无限制或可交易。

完整交付且身份可信的精确 `pre_close=up_limit=down_limit=0` 三零组，在 prepare 将 Candidate 三字段整组置 NULL，Raw 保留三个零，并以 `NULLIFY_INVALID_GROUP` 记录全部键、before／after 和最终证据；其他 ERROR 仍阻断，详见[通用质量处置](../../specs/quality-disposition.md)。政策产生的三个 NULL 与供应商原始 NULL 必须区分，NULL 只表示未知。

### U1：普通源 NULL 与部分零值

- [通用质量 Spec §7](../../archive/originals/docs/design/ingestion_quality_disposition_spec.md)和[专稿开头](../../archive/originals/docs/design/stk_limit_ingestion_proposal.md)笼统说原始 NULL、部分零值阻断。
- 同一[专稿 §2–3、§5–6](../../archive/originals/docs/design/stk_limit_ingestion_proposal.md)及[综合实现 §5.9](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)则分别允许普通 `pre_close` 的 NULL／0 和 `down_limit=0`，保留并告警；专稿记录用户曾确认零下限修订。其逐字段规则将原始 `up_limit`／`down_limit` NULL 阻断，精确三零组生成的 NULL 是另一种情况。
- 静态实现观察：[Adapter](../../../src/quant_data/sources/tushare/stk_limit.py)在处置前拒绝原始上下限 NULL；[Dataset](../../../src/quant_data/datasets/stk_limit.py)对普通昨收 NULL／0 和零下限告警。[测试](../../../tests/test_stk_limit.py)含这些场景。代码与测试是实现证据，不能裁定政策冲突。

需要决定是保留专属逐字段规则并修正宽泛表述，还是另行设计更严格的政策变更；本次整理不选择。U1 影响上述字段的 ERROR／WARNING 裁决，不影响 Scope、分页或整日替换。

## 发布与消费

开市日全市场零行阻断，不清除旧事实或生成成功空版本；完整空交付的 COMPLETE 与业务失败分开。个股无行仅表示本次未报告，不能推断停牌、退市或无限制。合格日完整替换并形成新 Publication，失败保护旧版，其他合格日可在一次事务中发布；重跑可修订所选完整日。参见[Ingestion](../../specs/ingestion.md)、[Meta](../../specs/meta-audit.md)与[研究使用指南](../../guides/data-usage.md)。成功不保证供应商全历史覆盖、跨页同一时点或当日终态。
