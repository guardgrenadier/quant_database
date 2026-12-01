# trade_calendar：SSE 自然日日历

依据 [V3.2 实现说明 §5.4](../../archive/originals/docs/design/ingestion_v3.2_implementation.md) 和基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。历史探查正文及 10 请求摘要保存在 Git 版本 `6c100266ad7ec932b5363465bd43ad9666a332a4` 的 `docs/research/tushare-official-trade-calendar-2026-10-16.md` 和 `docs/research/tushare-official-trade-calendar-summary-2026-10-16.json`；本文只核读摘要结构及样本，历史运行并非本轮验证。

## 范围与请求

首版按已确认的项目选择保存供应商 SSE 日历，供当前沪深北研究共同使用；不复制生成 SZSE／BSE 行，亦不证明三市场全历史安排一致。参数仅为显式 `start_date`、`end_date`，均为有效 ASCII `YYYYMMDD`，闭区间且起点不晚于终点。无上游依赖；Scope 包括范围内每个自然日，包括休市日。记录键 `(exchange, cal_date)`，每个 `SSE:YYYY-MM-DD` 是一个 Publication Unit。

Adapter 按自然年将目标范围拆为请求片，首尾年只请求目标子区间；每片请求四字段，不过滤开市状态、不自动分页。请求片之间起点间隔至少 1.3 秒。片段与发布粒度独立：每片须字段齐全、明确 `has_more=false`，不使用 `count` 推断完整；请求失败或截断影响该片，其他片仍可处理。字段或类型问题作为准备诊断，不把已完成获取改称失败。[Ingestion 机制](../../specs/ingestion.md)定义最终许可与失败保护。

## 字段、转换和验收

| 字段 | 约束与含义 |
|---|---|
| `exchange` | 非空字符串，固定为真实 SSE 交付。 |
| `cal_date` | 非空市场本地 DATE，自然日。 |
| `is_open` | 非空 BOOLEAN；源 JSON 只接受整数或 NULL，准备时仅允许非空整数 0／1，分别转 false／true，不接受布尔、字符串或浮点冒充整数。 |
| `pretrade_date` | 可空市场本地 DATE；非空须严格早于当日，可以引用请求区间之外的日期，不强制证明它已发布且开市。 |

日期文本须为 ASCII 八位且历法有效；非法非空值不能变成合法 NULL。原值保存在 Raw／请求证据。身份检查同时匹配请求标签和目标 Unit：无法可信定位的日期或交易所越界阻断所属请求片段；身份可信时开市标记或前交易日转换错误按日阻断。每个 Unit 必须恰好一行：缺日、重复日及完整空交付都不能发布，不能用周末规则补休市或静默去重。`is_open=false` 是一条成功休市事实，不是零行。

前交易日缺失是 WARNING，保留 NULL；未来日期也告警并保留供应商安排，安排可能修订。按日完整替换，失败日期保留旧事实及成功版本，其他合格日可在同次事务发布；重跑可形成修订版本。下游应固定对应日历成功版本，[审计机制](../../specs/meta-audit.md)记录范围及版本；该契约不保证供应商未来安排终态或全历史无遗漏。
