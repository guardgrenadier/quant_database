# daily_basic：股票每日指标

依据[接入契约及 2026-11-12 修订](../../archive/originals/docs/design/daily_basic_ingestion_proposal.md)、[实现说明 §5.10](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)和[质量处置 Spec](../../archive/originals/docs/design/ingestion_quality_disposition_spec.md)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。两个 2026-10-30 摘要分别记录[接入探查](../../archive/originals/docs/research/daily-basic-onboarding-summary-2026-10-30.json)与[实现验收](../../archive/originals/docs/research/daily-basic-ingestion-summary-2026-10-30.json)，其旧 close 必填口径由后续明确修订；本文仅核查摘要结构及样本，未重跑。

## 范围与获取

每行是供应商报告的证券日收盘价、换手、估值、分红、股本和市值指标，不是财务报表或财务 PIT。输入仅允许显式有效 ASCII `YYYYMMDD` 起止闭区间，不允许证券、交易所或状态子集；拒绝上海未来日期，当日可请求但不保证终态。不用当前股票名单或其他事实裁剪、补造历史。

同库逐自然日固定 SSE 日历成功版本，包括休市排除；缺版本在获取前阻断，固定版本下开市纳入、休市排除、实际日历事实缺失为 UNKNOWN，发布前复核全部版本。每个开市日为全市场 Publication Unit，记录键 `(ts_code, trade_date)`。每次按日请求默认 18 字段，`limit=3000`、offset 分页：满页 false 仍续取，短页明确 false 才终止，短页 true 按实际行数前移。缺标记、空页 true、超页上限、重复整页或请求失败阻断该日；部分重复键在统一验收阻断，不去重。各页留证，坏列／类型与完成状态分开；错日期按可信请求日归因，不能污染其他日。[源运行机制](../../specs/source-runtime.md)记录通信与后续间隔。

## 18 字段与单位

`ts_code` 是非空字符串，`trade_date` 是必填市场本地 DATE；其余 16 列均为 DOUBLE 且可合法 NULL，非空值须有限。源字段必须齐全，数值只接受 JSON 数值或 NULL，不把布尔、字符串数值、非法类型或缺列当合法 NULL。

| 字段 | 非空时规则及含义 |
|---|---|
| `close` | 未复权收盘价，须大于零；源 NULL 按精确政策留 `ACCEPT_NULL` 档案。 |
| `turnover_rate`、`turnover_rate_f` | 非负百分数，分别为供应商换手和自由流通换手口径，不设 100 上限。 |
| `volume_ratio` | 非负量比；NULL 不重算。 |
| `pe`、`pe_ttm`、`pb`、`ps`、`ps_ttm` | 有符号有限估值，允许 NULL，不强制为正。 |
| `dv_ratio`、`dv_ttm` | 非负百分数，分别为供应商上年派现和近十二个月口径；NULL 不代表不分红。 |
| `total_share`、`float_share`、`free_share` | 非负股本，单位万股。 |
| `total_mv`、`circ_mv` | 非负总市值及流通市值，单位万元。 |

保留百分数、万股和万元原单位及小数，不除以 100、填零、前向继承或按价格乘股本改写市值。完整交付且身份可信时，close 源 NULL 在 prepare 记录全部受影响键、原值、结果与证据；非 NULL close 仍须有限且为正，其他 ERROR 不因此降级，见[通用处置](../../specs/quality-disposition.md)。`free_share > float_share`、`float_share > total_share`、`circ_mv > total_mv` 分别按日计数 WARNING，仅两侧非空时比较，不修正源值。

## 发布与边界

空键、重复证券日、分页／交付不完整、错日、坏值、非有限数、非负字段负值及非 NULL close 非正均阻断所属日；开市日全市场零行也阻断，不清除旧数据。完整空响应可标 COMPLETE，但不因此获发布许可；个股缺行仅表示本次未报告。合格日按完整日替换，同内容重跑形成新版本，失败保留旧事实及 Coverage；[Ingestion](../../specs/ingestion.md)和[Meta](../../specs/meta-audit.md)维护事务和审计。成功不保证历史覆盖、当日终态或财务信息当时可知。

非默认 `limit_status` 在历史样本中与同日行情存在语义冲突，首版未接入；不能当作已发布字段或自行重建。历史 2000 年样本也不是精确覆盖起点。
