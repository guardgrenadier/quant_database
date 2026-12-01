# stock_daily：未复权股票日集合

依据[股票日线契约](../../archive/originals/docs/design/stock_daily_ingestion_proposal.md)（含 2026-11-12 质量修订）、[实现说明 §5.8](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)和[质量处置 Spec](../../archive/originals/docs/design/ingestion_quality_disposition_spec.md)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。[历史验收摘要](../../archive/originals/docs/research/daily-ingestion-summary-2026-10-22.json)是当时独立库结果，本文仅核查结构与样本，未重跑。

## 范围和请求

保存 Tushare `daily` 报告的沪深北 A 股未复权日事实，不用当前 `stock_basic` 或停牌表筛历史、不补停牌日价格或零量行。输入仅显式有效 ASCII `YYYYMMDD` 起止日期闭区间，不接受证券、交易所或状态子集；拒绝上海未来日期，允许当日但不承诺终态。

固定区间每个自然日的同库 SSE 日历成功版本，包括休市排除依据；缺 Coverage 在请求前阻断，固定版本下开市日纳入、休市日排除、缺实际日历事实为 UNKNOWN。提交前复核所有版本。每个开市日是全市场 Publication Unit，记录键 `(ts_code, trade_date)`；一次请求只传该交易日并显式请求 11 字段。`has_more` 必须明确 false 且行数低于 6,000，缺标记、触顶或请求失败阻断该日，不使用 `count` 或自动分页；其他日继续。通信与间隔见[源运行机制](../../specs/source-runtime.md)。

## 字段与质量

| 字段 | 含义与单位 |
|---|---|
| `ts_code`、`trade_date` | 非空字符串证券标识和市场本地 DATE，构成逻辑键；重复阻断所属日。 |
| `open`、`high`、`low`、`close` | 必填未复权价格，人民币元，有限且大于零；high／low 必须包住 open、close。 |
| `pre_close` | 除权昨收，元，可为 NULL；非空须有限且非负，不要求等于前一行原始 close。 |
| `change`、`pct_chg` | 涨跌额（元）和涨跌幅（百分数），可为 NULL；非空须有限，可有符号。 |
| `vol`、`amount` | 必填有限非负数，分别为手、千元；分钟数据的量额使用股、元，不能不换算直接比较。 |

源代码和日期严格字符串，数值只接受 JSON 数值或 NULL，拒绝布尔及字符串隐式转换。prepare 按可信请求日核对源日期，错日阻断请求日并保留 Raw，不污染其他日；缺列、非法类型、非有限数及其他坏值均不能变成合法 NULL。

在完整交付、身份可信等[共同前提](../../specs/quality-disposition.md)下，`pre_close`、`change`、`pct_chg` 的源 NULL 按字段政策 `ACCEPT_NULL` 保留，prepare 为每个受影响业务键及字段记录原值、结果与证据；不按 `.BJ` 硬编码，不估算缺值。其他六个行情数值仍必填，处置后任何其他 ERROR 仍阻断。Publication 保存实际生效的处置档案。

## 空集合、修订和解释

开市日全市场零行 ERROR，不能清旧或生成成功空版本；完整空交付的 COMPLETE 与业务非空失败分开表达。个股无行只说明供应商本次未报告，不能自行断定停牌、退市或必然缺失。合格日完整替换，其他日可部分成功，当前普通发布将合格日放入一次事务；失败保护旧数据和成功 Coverage。重跑可发布历史修订，不保证供应商无个股遗漏或当日最终状态。分钟消费与交叉检查见[分钟契约](stock_1min.md)，共同许可与审计见[Ingestion](../../specs/ingestion.md)和[Meta](../../specs/meta-audit.md)。
