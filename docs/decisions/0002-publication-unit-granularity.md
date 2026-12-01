# 0002：Publication Unit 与请求批次分离

**发生时期：** V3.2 架构及 2026-10 至 11 月各 Dataset 接入／修订；**补写：2026-11-30**。本文整理已记录选择，当前规则由各 Dataset 契约和[Ingestion](../specs/ingestion.md)维护。

## 问题与选择

[核心架构 §3](../archive/originals/docs/design/core_design.md)将 Publication Unit 定义为可独立完整验收、原子替换的最小业务范围；它与请求、批次和文件组织独立，一个 Candidate 可以包含多个 Unit。发布目标必须显式表达，合法零行不依赖数据行反推。

| 已记录粒度 | Dataset | 来源与边界 |
|---|---|---|
| 完整快照 | stock_basic、index_basic、index_member_all、bse_mapping | 多请求共同交付单一 SNAPSHOT；[归属方案](../archive/originals/docs/design/index_member_all_ingestion_proposal.md)指出 Y→N、历史更正和删除可能一起发生，单刷 Y 或只追加最大日期不能同步完整变化。 |
| 交易所自然日 | trade_calendar | 每日恰有一条开／休市事实；按年请求不改变逐日发布，见[实施说明 §5.4](../archive/originals/docs/design/ingestion_v3.2_implementation.md)。 |
| 全市场交易日 | suspend_daily、stock_st、stock_daily、daily_basic、adj_factor、stk_limit | 以完整日集合作替换边界，各自零行政策不同；[股票日线方案](../archive/originals/docs/design/stock_daily_ingestion_proposal.md)明确当前股票快照不足以可靠重建历史应有证券全集。 |
| 指数代码日 | index_daily、index_weight | 代码日独立完整验收；[指数日线方案](../archive/originals/docs/design/index_daily_ingestion_proposal.md)允许固定 universe 内完整零行，仅表示本次供应商未报告；权重不允许空集合。 |
| 股票日 | stock_1min | [分钟方案](../archive/originals/docs/design/stock_1min_ingestion_proposal.md)将完整网格和验收归于单股单日，全天停牌仍可作为本地交付的发布 Unit。 |

2026-10-22 指数日线申万请求由逐代码调整为单日批量，允许 Raw 合法超集并审计排除；宽基仍按代码年片。该调整不改变代码日 Unit，也不把一次请求的失败自动转成其他宽基失败。完整细节见[指数日线契约](../contracts/datasets/index_daily.md)。

## 后果与证据界限

一次 Run 可以只放行部分 Unit；当前普通 Publisher 将合格集合放在一次事务中，不能说每 Unit 分别提交。请求数、数据行、Unit 和日期数是不同量纲，不应混加。各契约对零行、排除和未知分别规定；成功 Coverage 不证明真实业务无遗漏或供应商终态。

原文记录了上述项目选择及部分背景，但没有为每个 Dataset 保存完整原始权衡或独立批准链。不能据当前粒度补造未记录的动机；选择地位以各原文为依据，而非由本页补充批准。这里对解耦带来批量请求与局部验收能力的描述属于事后观察。
