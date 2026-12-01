# stock_st：全市场 ST 每日名单

依据[首版契约](../../archive/originals/docs/design/stock_st_ingestion_proposal.md)、[实现说明 §5.6](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)和[官方接口历史探查 §3](../../archive/originals/docs/research/tushare-official-st-index-2026-10-20.md)，代码基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。[2026-10-21 机器摘要](../../archive/originals/docs/research/stock-st-ingestion-summary-2026-10-21.json)记录历史独立库验收；本文仅核查其结构及样本，未重跑或重验原响应。

## 业务范围与依赖

每条记录表示供应商当日全市场 ST 名单中的一只证券，是每日名单而非新增／撤销事件；历史名称和标签保留，不从名称推导 ST／*ST 分类，也不补正常证券行。只接受显式有效 ASCII `YYYYMMDD` 起止日期闭区间，不接受证券、交易所或类型子集；终点不得晚于上海当日，当日名单只表示抓取时点，不保证固定时刻后终态。

目标区间每个自然日均需同库 SSE 日历成功版本，包括休市排除依据；缺版本在请求前阻断。固定版本并在同一快照读取事实：开市日纳入，休市日排除，成功 Coverage 下缺实际日历事实为 UNKNOWN。提交前复核固定版本，不自动运行上游或传播失效。历史名单不按当前 `stock_basic` 筛除。

## 请求、字段和验收

每个开市日是一个全市场 Publication Unit，ISO 日期为标识。每 Unit 一次 `stock_st` 请求，仅传日期并显式请求五字段；早于 `2000-01-01` 的目标开市日以 INCOMPLETE／ERROR 处理，不请求、不发布。每次交付须 `has_more=false`、行数低于 1,000 且五字段齐全；缺标记、true、触顶或请求失败阻断对应日期，不按 `count` 推断完整或自动分页。串行间隔的后续调整见[源运行机制](../../specs/source-runtime.md)。

| 字段 | 类型和规则 |
|---|---|
| `ts_code` | 非空字符串，保留完整标识及前导零。 |
| `trade_date` | 非空市场本地 DATE，须匹配可信请求日。 |
| `type` | 非空字符串，首版仅 `ST`；新类型阻断，不能由名称重新分类。 |
| `name`、`type_name` | 可空字符串，缺失 WARNING；保留历史名称和原标签，不以当前名称或固定中文值补齐。 |

记录键 `(ts_code, trade_date)`；同键不同名称、标签或类型也阻断该日，不去重。Raw 保留严格字符串／NULL 及请求日期；prepare 清理文本、将空描述转 NULL，并严格核对源日期后转 DATE。缺列不等于可空，错日按可信请求日归因，不能将记录归入另一个目标日。其他坏类型、缺关键字段及未知类型均为 ERROR；不设固定名单数量或未经证据支持的波动阈值。

## 零行与发布

开市日完整空响应可为 COMPLETE 并产生明确五列空 Candidate，但业务验收阻断零行，不清除旧名单或生成成功版本。原因是早期覆盖缺口使真实空名单与供应商未覆盖无法可靠区分；这项首版政策不宣称每个开市日客观必有 ST。休市日排除，不请求、不生成成功 Coverage，也不自动清除旧事实。

合格日按日完整替换，相同内容重跑也有新 Publication；失败保护旧事实及版本，其他合格日可发布，当前普通发布的合格日同属一个事务。成功不保证早期历史无遗漏、名单终态或历史时点可知。共同许可与审计见[Ingestion](../../specs/ingestion.md)和[Meta 审计](../../specs/meta-audit.md)。
