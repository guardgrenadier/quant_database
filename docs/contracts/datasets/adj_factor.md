# adj_factor：原始复权因子日集合

依据[已确认接入方案](../../archive/originals/docs/design/adj_factor_ingestion_proposal.md)和[实现说明 §5.11](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。[探查摘要](../../archive/originals/docs/research/adj-factor-onboarding-summary-2026-10-30.json)与[验收摘要](../../archive/originals/docs/research/adj-factor-ingestion-summary-2026-10-30.json)是历史材料；本文仅核其结构和样本，没有重新执行或把离线合成修订称为供应商真实修订。

## 范围、请求与字段

每行保存供应商报告的一个证券和业务日期的原始无量纲因子，不是除权事件、前复权因子或历史首次可得版本。只接受显式有效 ASCII `YYYYMMDD` 起止闭区间，拒绝上海未来日期，允许当日但不保证终态；不接受证券、交易所或状态子集。目标为每个开市日全市场源集合，保留供应商报告的停牌证券，不按当前股票快照、日线或停牌表裁剪。

依赖同库整个自然日范围的 SSE 日历成功版本，包括休市排除；缺 Coverage 在请求前阻断。同一快照固定版本并区分开市 IN_SCOPE、休市 OUT_OF_SCOPE、实际日历事实缺失 UNKNOWN，提交前复核版本。一个交易日为 Publication Unit，业务键 `(ts_code, trade_date)`；分页不是发布粒度。

每开市日显式请求三字段，`limit=3000`、offset 分页：满页 false 仍续取，短页明确 false 才完成，短页 true 按实际行数前移。缺标记、空页 true、超页上限、重复整页或请求失败阻断整个请求日，部分页和证据保留；跨页重复键阻断，不去重。缺列或坏类型是准备诊断，不改写确已完成的获取。严格字符串代码／日期，因子只接受 JSON 数值或 NULL，拒绝布尔和数值字符串；源日期须匹配可信请求日后转 DATE，错日按原请求日隔离。通信和后续间隔见[源运行机制](../../specs/source-runtime.md)。

| 字段 | 规则 |
|---|---|
| `ts_code` | 必填非空字符串，保留源标识。 |
| `trade_date` | 必填市场本地 DATE。 |
| `adj_factor` | 必填 DOUBLE，有限且大于零，保留源值和精度；允许小于 1、大因子及相邻日回落。 |

空键、缺字段、坏类型／日期、错日、NULL／非有限／非正因子、重复键及开市日全市场零行均阻断对应日；不设初值必须为 1、单调性、跳变上限、与日线或当前股票数相等的门禁。停牌日有源因子不代表可交易；个股缺行仅表示本次未报告，不填 1、不前向继承或推算。

## 修订与消费

合格日完整替换，多个合格日按现有事务提交；失败保护旧事实及成功 Coverage，重跑形成新 Publication。显式重抓只修订所选完整日，不自动扫描全历史，也不保证不同日期属于同一供应商修订版本。Publication 不保存历史行镜像或 PIT；通用规则见[Ingestion](../../specs/ingestion.md)和[Meta](../../specs/meta-audit.md)。

设原始价格为 `P(t)`、源因子为 `A(t)`、前复权基准日为 `b`，原方案引用的复权说明使用后复权 `P(t) × A(t)`、前复权 `P(t) × A(t) / A(b)`。基准 `A(b)` 变化可改变历史前复权结果，即使旧日期原始 `A(t)` 未被改写；这不能证明供应商从未修订原始因子。Canonical 不按抓取日或请求终点归一化；缺所需因子时须显式表达，不默认 1。日线后复权输出与连续性检测见[日线研究面板 Serving 契约](../serving/stock_daily_panel.md)；前复权基准选择与严格回测快照仍由消费方自行固化，使用边界见[研究指南](../../guides/data-usage.md)。
