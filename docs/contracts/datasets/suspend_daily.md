# suspend_daily：稀疏停复牌事实

本文依据 [V3.2 实现说明 §5.5](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)、[Dataset](../../../src/quant_data/datasets/suspend_daily.py) 与 [Adapter](../../../src/quant_data/sources/tushare/suspend_daily.py)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。供应商接口为 `suspend_d`，Canonical 只保存其报告的稀疏事件，不补正常交易股票日、不依赖当前股票快照，也不由本 Dataset 推导全天停牌或历史交易资格。

## Scope、依赖与请求

输入只接受显式、有效 ASCII `YYYYMMDD` 起止日期闭区间。区间内每个自然日都需同库 `trade_calendar / SSE:YYYY-MM-DD` 的成功版本，包括用于排除的休市日；缺任一成功 Coverage 时在获取前阻断。固定版本并在同一读取快照解析 Scope：开市日纳入，明确休市日排除，有成功 Coverage 但缺日历事实时为 UNKNOWN。旧成功 Coverage 仍有效时，上游最近一次失败不自动使它不可用。提交前复核所有固定版本，变化则阻断本批次并重新解析 Scope；不自动运行上游。

每个开市日为一个全市场 Publication Unit（`YYYY-MM-DD`），一次请求只传该日期，不筛选证券或 S／R，显式要求四字段。2026-11-06 确认的请求间隔及其账户依据见[源运行机制](../../specs/source-runtime.md)。早于 `2000-01-03` 的目标开市日不请求，以 INCOMPLETE／ERROR 表达，不发布空集合。其他日期请求失败互相隔离；四字段齐全、`has_more=false` 且少于 5,000 行才可确认交付完整，不使用 `count`，不自动分页。

## 字段与验收

| 字段 | 语义 |
|---|---|
| `ts_code` | 非空字符串，保留证券标识和前导零，不要求存在于当前 `stock_basic`。 |
| `trade_date` | 非空市场本地 DATE，须对应可信请求日。 |
| `suspend_type` | 非空字符串，`S` 停牌、`R` 复牌。 |
| `suspend_timing` | 可空字符串；保留完整时段正文，包括多段、跨午休及未知格式；空白清理为 NULL，不拆分。 |

记录键为 `(ts_code, trade_date, suspend_type)`；同一证券同日 S 与 R 可并存，同一三字段键重复（即使 timing 不同）阻断整日。非空 timing 不得为空白。Raw 字段严格按字符串或 NULL 解码，保留请求日；源日期必须与合法请求日相等，错日以可信请求标签归因并阻断该日，不能污染其他日期。空键、非法类型、坏日期、截断和其他转换错误不因过滤后 Candidate 零行而放行。

完整交付且通过统一验收的零记录日可原子替换旧日集合并生成成功版本；只说明本次供应商未报告事件，不证明股票正常交易、事件绝无遗漏或数据已是终态。休市日是范围排除，不发布零行 Coverage。失败日保护旧成功数据及版本；重跑按完整日修订。机制和审计分别见[Ingestion](../../specs/ingestion.md)与[Meta 审计](../../specs/meta-audit.md)。

## 解释边界与研究

S、R 与 timing 原文是供应商报告，不由本表将 NULL timing 改成全天停牌标记；分钟 Dataset 的具体 Scope 解释见[分钟契约](stock_1min.md)。[十九只历史非交易研究](../../archive/originals/docs/research/p1-listing-status-gap-investigation-2026-11-04.md)和[2026-11-17 质量研究](../../archive/originals/docs/research/suspension-daily-quality-round1-2026-11-17.md)表明历史状态及行情存在需要区分的情形：银河明确 0 与空响应不同，正量竞价亦有公告确认交易撤销的反例。这些样本不构成完整历史状态模型或整体准确率估计。

停复牌交叉诊断、发布门禁及新历史状态表达仍是[待评审方案](../../proposals/suspend-daily-quality.md)，没有批准改变现行依赖、Unit 或政策。原文引用的 `docs/research/suspend-daily-ingestion-validation-2026-10-16.md` 在当前树和已查本地可达历史中未找到，不能补造其验收内容。早期官方探查正文位于固定 Git 版本 `6c100266ad7ec932b5363465bd43ad9666a332a4` 的 `docs/research/tushare-official-stock-suspend-2026-10-13.md`；其分页等建议不自动覆盖现行契约。
