# 银河分钟源：交付与转换

依据[分钟接入提案 §6–8 及 2026-11-17 修订](../../archive/originals/docs/design/stock_1min_ingestion_proposal.md)、[Meta Spec §3](../../archive/originals/docs/design/meta_audit_lifecycle_spec.md)、[分钟质量 Spec](../../archive/originals/docs/design/stock_1min_quality_disposition_spec.md)与[历史身份研究](../../archive/originals/docs/research/historical-security-identity-and-minute-coverage-2026-11-17.md)，代码基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。最终网格、状态及政策由[分钟 Dataset](../datasets/stock_1min.md)维护；本文说明源表示和检查前提。

## 请求与交付

只对发布 Scope 中的银河请求子集取数；全天停牌的本地交付不请求。K 线一证券最多十个交易日，未复权 `cq_flag=0`、`auto_complete=0`，请求 09:00–17:00；快照逐日窄窗 09:24:57–09:25:30，每批最多 200 只。请求批次、owners 与最终股票日 Unit 分开；每条源行须可归属目标 Unit或形成明确诊断，不静默丢弃。

普通可补取父请求失败或交付不完整，且没有熔断、会话级或 worker 全局故障时，对父请求全部 owners 发起一层单股单日补取，不递归；父子 attempts 均留审计，被替换父响应的部分行只留证据，不重复进入 Raw。最终交付由未替换父响应及子响应确定；最终失败才阻断受影响 Unit。worker 隔离、恢复和熔断见[源运行机制](../../specs/source-runtime.md)。

K 线源标签是上海本地开始分钟；价格整数除 1,000,000 得元、量除 100 得股、额除 100,000 得元，量必须精确缩放。源字段、类型、证券、日期、请求范围、槽位和量额错误留原值及影响范围；不以空结果推断完整、停牌或零成交。银河样本仅支持供应商自身口径，不证明逐笔权威等价。

## 竞价与扣减

快照时间先归一为上海本地时间，从窗口中为每证券取第一条 `volume>0` 行；09:25 的 OHLC 均取该行 `last`，量额取其竞价累计值。历史样本存在 `open=0` 而 `last` 有效，不能以 open 替代锚点。完整可解析快照无正量为零竞价 WARNING，不生成 925 行。当前批次意外缺席、截断或失败不能当零竞价；仅底层状态明确确认历史快照不可得时可记录 WARNING、无 925 并保留原始 930 量额，不泛化该降级。

有 925 时必须有原始 09:30：925 量额不得超过原始 930 量额，竞价价须在原始 930 高低范围，容差为零。将 925 量额精确扣除 930；余量和余额均正则保留 TRADED，两者均为零则完整网格的 930 为 NO_TRADE，只有一项为零或缺 930 均阻断。930 的 OHLC 保留银河原值，可能包含竞价，净量额与 OHLC 不是同一组成交；本地源不适用此扣减。快照 `pre_close` 的除权参考含义有[样本研究](../../archive/originals/docs/research/galaxy-preclose-exdate-probe-2026-10-26.md)，不外推成所有品种保证。

## 检查前提与源行去向

K 线和快照分别要求完整交付且相关解析成功，才执行依赖该输入的零竞价、空交付／日线冲突或竞价守恒检查；守恒须两边均可用。快照请求失败由获取错误表达，不追加虚假的缺席／零竞价诊断。另一输入中可独立检查的坏值和越界仍要检查，不能因 Unit 已失败而全部跳过；完整可解析空 K 线与正成交日线的真实冲突仍阻断。未执行检查不形成许可。

有效 K 线经单位转换和必要扣减进入成交候选，合法竞价锚点形成 925；无成交槽位仅由 Dataset 在完整证据下构造。错码、错日、越界、坏类型、重复或非法量额关联明确问题，阻断可信影响范围；被补取替代的父响应只作为证据。普通正量源零额的严格条件和未知成交额聚合由[Dataset 政策](../datasets/stock_1min.md#零成交额质量政策及-u2)维护；U2 关于无需扣减的 09:30 是否可处置仍待决，实现当前排除全部 930，不据此改写政策。

## 历史请求代码

北交所使用已发布 [bse_mapping](../datasets/bse_mapping.md)，按 2025-10-09 代码时代分段请求，Scope／owners／Canonical 使用新代码；映射不覆盖所有历史证券。2026-11-17 明确增加下列银河专属路由，生效日前请求旧代码，生效日起请求新代码，响应归属仍为新代码：

| 新代码 | 旧代码 | 新代码生效日 |
|---|---|---|
| 302132.SZ | 300114.SZ | 2025-02-17 |
| 001914.SZ | 000043.SZ | 2019-12-16 |
| 001872.SZ | 000022.SZ | 2018-12-26 |
| 601360.SH | 601313.SH | 2018-02-28 |

跨生效日须按请求代码分段，K 线、快照及补取使用同一归属规则；不由此重写其他 Dataset 或推广成全库身份映射。历史样本与局限见[北交所研究](../../archive/originals/docs/research/galaxy-bj-minute-probe-2026-10-25.md)、[北交所 Pilot](../../archive/originals/docs/research/galaxy-bj-pilot-probe-2026-10-25.md)、[快照研究](../../archive/originals/docs/research/galaxy-snapshot-probe-2026-10-21.md)和[缺口报告](../../archive/originals/docs/operations/stock_1min_2013_2025_gap_report_20261116.md)。这些观察不代表本轮重取、生产修复或所有历史均已验证。
