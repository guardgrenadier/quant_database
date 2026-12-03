# Tushare 官方接口探查（2026-10）

这些是不同日期和范围的历史观察；早期 Schema、Scope 和 Unit 建议不能替代后续正式契约。现行股票、日历与停复牌分别见 [stock_basic](../../contracts/datasets/stock_basic.md)、[trade_calendar](../../contracts/datasets/trade_calendar.md)、[suspend_daily](../../contracts/datasets/suspend_daily.md)。本轮只读正文、摘要结构与样本，没有重新请求供应商或检查原响应。

后续 [2026-12-03 复权因子专项比较](adj-factor-galaxy-tushare-20261203.md)记录了当前源与库内旧值的真实修订差异及银河对照；不将本页早期修订推断当作该次比较的事实依据。

## 股票基础与停复牌：10-13

已删除的正文可通过固定版本 `6c100266ad7ec932b5363465bd43ad9666a332a4` 的 `docs/research/tushare-official-stock-suspend-2026-10-13.md` 读取；[派生摘要](../originals/docs/research/tushare-official-probe-summary-2026-10-13.json)保留 56 次请求结构与文件身份，原响应属于当时本地证据，不因此保证仍存在。正文称 56 次真实请求 HTTP 200／code 0，五状态三交易所合计 5,921 股票；空状态片、UN 缺上市日和特殊标识不能被强制补齐。快照是获取时事实，不证明历史 PIT 或全历史证券无遗漏。

停复牌按日样本允许空集合，但空记录本身不能证明现实没有停牌；长区间 2015／2020 各达 5,000 行并带 `has_more=true`，不能发布为完整范围。`count` 在非空结果中也为零，不能当总量；多段 timing 应保留。原文 §5–6 对快照、日 Unit 和验收给出当时建议；正文自述的后续状态不补造独立批准链。原文引用的 `suspend-daily-ingestion-validation` 正文未找到，不以其他报告冒充。

## 日线与指数：10-14

[原报告](../originals/docs/research/tushare-official-daily-index-2026-10-14.md)及[摘要](../originals/docs/research/tushare-official-daily-index-probe-summary-2026-10-14.json)记录 105 次请求，含 3 次瞬时 SSL 错误及后续重试；字段可被静默裁剪，错误参数可能被忽略，返回范围和终止条件须检查。日线停牌样本为空不等于可由空响应推断状态；复权因子覆盖范围与日线不同。旧文关于除权后历史因子整体改写是当时推断，不能作为已验证的普遍修订规律；当前因子规则以对应 Dataset 契约为准。

当月月末前的单指数权重样本为合法空响应，不证明永久没有权重；全市场分页到至少 12,000 行仍未取尽。指数行情完整样本为 10,519 行，申万 Y／N 分别 5,918／2,006 行；这些是特定请求结果，不是固定阈值。§4 的字段和 Unit 为早期建议。

## 日历：10-16

正文 `docs/research/tushare-official-trade-calendar-2026-10-16.md` 和十请求摘要 `docs/research/tushare-official-trade-calendar-summary-2026-10-16.json` 均只在固定 Git 版本 `6c100266ad7ec932b5363465bd43ad9666a332a4` 读取，未恢复工作树。10 次请求中 SSE／SZSE 2026 各 365 日且样本一致；BSE 参数为空不能解释成全年休市，未来日历可修订，`is_open` 为整数。原文还记载 17 次真实请求在独立库发布 6,209 个自然日并做测试；那是历史自述，不是本轮复验，样本也不证明三市场全历史一致。

## ST 与指数：10-20

[报告](../originals/docs/research/tushare-official-st-index-2026-10-20.md)和[摘要](../originals/docs/research/tushare-official-st-index-summary-2026-10-20.json)记载 176 次 HTTP 尝试：174 成功、2 个预期 offset 边界错误；另有一项人为中断的在途请求无响应，不计入 176。ST 早年零行不能证明无名单；index_basic 全量样本 12,599 条。10-19 指数日线 9,473 行、43 行 close 为 NULL；SSE 休市的 10-05 仍有 2,681 条跨市场指数记录，不能把全供应商范围直接套用 SSE 日历。

权重全市场 15 页共 105,000 行仍 `has_more=true`，offset 超过 100,000 报错，未取尽；另一个小页组人为中断后也不能称完整。单指数单月的 300 行加终止空页是完整实验分片；当月未到月末的零行只是该时点交付为空。申万 Y+N 样本 7,924 行，不能证明完整 PIT。原文 §8 是待确认建议；后续项目限定范围和 Dataset 契约可能不同。
