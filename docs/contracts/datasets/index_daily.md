# index_daily：固定 universe 指数日行情

依据[指数日线契约](../../archive/originals/docs/design/index_daily_ingestion_proposal.md)及[实现说明 §5.8](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。[首次验收摘要](../../archive/originals/docs/research/daily-ingestion-summary-2026-10-22.json)与[批量策略摘要](../../archive/originals/docs/research/index-daily-batch-summary-2026-10-22.json)是不同历史验收；本文核查结构及样本，未重新运行。

## 范围与请求

保存固定 [index_basic](index_basic.md) universe 内的供应商指数日行情，不合并同名不同代码、不补前收盘或停牌行。输入为显式有效 ASCII `YYYYMMDD` 起止闭区间，拒绝上海未来日期；可重复选择已发布 universe 内的代码，越界代码获取前拒绝，不选则全部。固定 `index_basic / SNAPSHOT` 和区间每自然日 SSE 日历成功版本，包括休市排除依据；缺依赖在获取前阻断。开市代码日纳入、休市排除，缺日历事实或不支持的代码路由为 UNKNOWN；提交前复核所有版本。不按基础表的 `list_date`、`base_date` 或 `exp_date` 裁剪历史，当前 universe 不是完整历史全集。

Publication Unit 是 `ts_code:YYYY-MM-DD`，记录键 `(ts_code, trade_date)`。宽基按代码自然年请求 `index_daily`；申万按开市日一次请求 `sw_daily(trade_date)`，该请求关联当日所有选中申万代码日。当前完整单日目标为 24 个宽基请求加一个申万请求，子集没有申万时不发该请求。请求批次不改变代码日发布粒度。宽基年片必须明确 `has_more=false` 且少于 8,000 行，申万日表须 false 且少于 4,000；不自动分页。失败影响可信请求片段：申万日表失败影响该日所有选中申万 Unit，其他宽基及日期仍可验收。通信及路由限频见[源运行机制](../../specs/source-runtime.md)。

## 字段、转换与验收

Canonical 11 列：`ts_code` 非空字符串、`trade_date` 必填市场本地 DATE；`open/high/low/close/pre_close/change/pct_chg/vol/amount` 为可空 DOUBLE。点位按源值，涨跌幅为百分数，成交量统一为手、成交额统一为千元。

宽基 `index_daily` 的字段和单位直接保留；申万 `sw_daily` 的 `pct_change` 映射为 `pct_chg`，`vol` 万股乘 100 得手，`amount` 万元乘 10 得千元；其不提供 `pre_close`，明确产生结构性 NULL，不从历史或涨跌额推导。其余必需源列缺失是错误，不能用结构性 NULL 掩盖。

Raw 保留源字段、单位与可信请求标签。宽基检查请求代码和区间；申万检查 `.SI` 代码及请求日，合法但不在选中 Scope 的申万行留 Raw，并以 `source.scope_excluded` 记录请求与排除行数。非法代码或日期仍阻断该申万请求影响范围，不能借筛选隐藏。

非空数值须有限；非空四价为正，`pre_close` 可为零，量额非负，四价齐全才检查高低与开收盘关系。九个数值全 NULL、空键、重复键、坏类型或范围错误阻断受影响 Unit；部分合法 NULL 保留。单位统一不证明各指数族经济口径完全可比。

## 空集合与修订

完整交付、字段齐全、无阻断准备错误且通过验收的代码日可零行发布，删除该代码日旧行并生成零行 Publication；含义仅为本次供应商未报告，不证明没有交易或历史永久无行情。申万零行由完整日表没有该目标代码表达；失败、截断或转换失败不能冒充合法零行，休市排除也不发布零行。

合格代码日完整替换、同内容重跑形成新版本，失败保护旧版本；universe 或日历版本变化时阻断重算，不自动删除脱离当前 universe 的历史行情。共同许可和审计见[Ingestion](../../specs/ingestion.md)与[Meta](../../specs/meta-audit.md)，粒度历史见[决策记录](../../decisions/0002-publication-unit-granularity.md)。成功不保证供应商终态、完整历史或 PIT。
