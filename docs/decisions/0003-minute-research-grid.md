# 0003：分钟 Canonical 完整研究网格

**发生时期：** 2026-10-23 研究储备、10-26 分钟方案修订确认，后续本地源风险确认及 11-08 参考价位置修订；**补写：2026-11-30**。当前行为由[分钟 Dataset 契约](../contracts/datasets/stock_1min.md)维护，本页仅整理选择及依据。

## 问题与记录的选择

[分钟方案 §1、§10](../archive/originals/docs/design/stock_1min_ingestion_proposal.md)记录用户需要单一物化完整网格供批量因子读取，并因本地空间约束只存一份行情。银河保持稀疏 `auto_complete=0` 获取，项目在完整交付及状态可确定前提下构造连续槽位，并区分 TRADED、NO_TRADE、SUSPENDED；全天停牌仍在发布 Scope，只从银河请求子集排除。无可靠初始日线参考价时保留 NULL，不跨日继承；特殊半日模板未支持。

该修订明确是 `stock_1min` 对 Canonical 不补造规则的专属例外，不自动扩展其他 Dataset。来源记录区分真实成交、非成交构造值与停牌；09:25 为可选竞价行，09:30 OHLC 与扣减后量额存在不同组成。后来参考价改为 Serving 按需派生，当前 Canonical 不保存它；详见对应契约，不以历史 Schema 取代现行布局。

## 未采用的快照重建路线

[方案储备](../archive/originals/docs/design/stock_1min_snapshot_reserve.md)记录会话中曾讨论从全天快照差分重建分钟并认可常规分钟右闭归桶，随后用户要求撤销该切换、恢复原分钟方案；恢复当时提案不等于自动批准实施。候选 Schema、零成交认证、价格与交易阶段边界没有冻结，未形成正式实现。

[归桶比较](../archive/originals/docs/research/snapshot-minute-reconstruction-2026-10-23.md)和[边界研究](../archive/originals/docs/research/snapshot-minute-boundaries-2026-10-23.md)在有限样本中支持候选右闭归桶，但快照更新归属不等于恢复真实逐笔成交时间；停复牌边界补取曾因活动会话而未进入查询，不可称已验证。早期[快照探查](../archive/originals/docs/research/galaxy-snapshot-probe-2026-10-21.md)的竞价窄窗建议后来与全天快照重建路线分开；详见[历史研究整理](../archive/research/minute-snapshot-reconstruction-20261023.md)。

## 后果与证据边界

[本地源契约 §9](../archive/originals/docs/design/stock_1min_local_parquet_contract.md)明确接受：文件缺失的成交行可能被完整网格构造成 NO_TRADE；两组守恒只能证明已有行的去向与转换等价，不能证明源文件本身无遗漏。边界行缺失、状态冲突和 UNKNOWN 仍须阻断，不能靠补网格消除。空间和批量读取是原文明确记录的理由；未找到其他独立批准链或完整成本比较的部分不作补造。本文不将历史研究样本或原文的验收当成本次重新执行结果。
