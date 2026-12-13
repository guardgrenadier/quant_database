# index_member_all：申万行业归属完整快照

依据[接入方案](../../archive/originals/docs/design/index_member_all_ingestion_proposal.md)和[实现说明 §5.12](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)，代码基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。[历史验收摘要](../../archive/originals/docs/research/index-member-all-ingestion-summary-2026-11-02.json)区分真实请求与离线注入；本文只核读摘要结构和样本，没有重新执行验证，合成迁移不代表真实供应商事件。

## 对象与范围

一行是供应商当前报告的一段股票申万一、二、三级行业归属；完整快照合并最新 `Y` 和历史 `N`。业务日期不是本项目观察时间，当前表含历史日期也不意味着保存了历次抓取镜像或历史当时可知的 PIT 数据。拒绝股票、行业、日期等子集参数，无股票、指数或日历上游依赖；整个 Y＋N 集合是唯一 `SNAPSHOT` Publication Unit，记录键 `(l3_code, ts_code, in_date)`。

分别显式请求 Y 和 N 全部 11 字段，每页 1,000，不传证券或行业过滤。满页即使 `has_more=false` 仍续取；短页且明确 false 才终止，短页 true 按实际行数前移。缺标记、空页 true、超页上限、无序内容重复整页或请求失败阻断完整快照；部分重复由业务键检查发现。Raw 保留请求状态及 offset，返回 `is_new` 必须匹配请求。请求完成和缺列／坏类型准备诊断分别表达，不补列、不隐式转码或用当前股票名单裁剪历史。

## 字段与区间验收

| 字段 | 规则 |
|---|---|
| `l1_code`、`l2_code`、`l3_code`、`ts_code` | 必填非空字符串，分别表示三级行业代码及证券代码，不限制代码前缀。 |
| `l1_name`、`l2_name`、`l3_name`、`name` | 可空字符串，缺失汇总 WARNING；不以当前名称覆盖历史。 |
| `in_date` | 必填 DATE；早于 1990-01-01 保留并告警，不改成上市日。 |
| `out_date` | 可空 DATE，表示标准化后最后一个有效自然日。Y 须为空、N 须非空，有值不得早于 `in_date`。仅下述同日切换政策可调整源值。 |
| `is_new` | 必填 Y／N，表示归属是否结束，不表示证券上市状态。 |

日期须为严格 ASCII 八位有效日期或合法 NULL，坏值不可转 NULL 放行。项目已确认有效期为闭区间 `[in_date, out_date]`，结束日包含当天，NULL 表示未报告结束；单日归属合法。同一股票的闭区间不得重叠，包含嵌套区间；允许断档，不前向填充。跨页／跨状态重复键、任一组零行、状态与日期冲突、身份或转换错误均阻断整快照。

端点选择依据是 2026-11-02 所核的 2,006 对相邻归属中旧结束日均早于新开始日，加上用户确认。[供应商文档](https://tushare.pro/document/2?doc_id=335)未明确保证端点包含当天。闭区间和下述切换日归属均为项目口径。

## 同日切换（2026-12-13 确认）

**切换日归新行业。** 完整 Y＋N 交付且两组均非空，字段、请求状态、记录身份、业务键唯一性和日期顺序均可信时，prepare 在原始日期上按股票、纳入日排序。仅对同时满足以下条件的相邻两段应用 `index_member_all.same_day_switch` v1。

- 旧段为 N，新段可为 Y 或 N。两段一级、二级代码分别相同，三级代码不同。
- 旧 `in_date < D`，旧 `out_date = D =` 新 `in_date`，新结束日为空或晚于 D。恰好这两段覆盖 D，不能有更早的长区间或第三段同时命中。
- 旧段 `out_date` 调整为 D 前一个**自然日**，允许缩短后只剩一天。新纳入日及两段业务键不变。所有切换按同一份源记录识别，不依赖交易日历，不填补断档。

Raw 保持原值。先按[质量处置机制](../../specs/quality-disposition.md)记录 WARNING `index_member_all.same_day_switch`，动作 `SHORTEN_PREVIOUS_INTERVAL`，原规则 `index_member_all.interval_overlap`。每对依次记录旧段结束日调整前后值、新段纳入日依据、两段业务键、上级行业代码、状态及各自的请求、尝试号与证据 SHA-256。成功后随 `meta.publication.dispositions` 长期保存。统一验收仍按闭区间检查全部 Candidate，跨一级或二级、同三级、同起点、多日重叠、嵌套、三重覆盖等残余冲突均阻断整快照。

首次观察来自 2026-12-13 失败 Run `eac7cf38-f63a-4806-aef2-eee67a1f2d27`。按该政策，`688691.SH` 的 `850816.SI` 源结束日 2026-09-24 标准化为 2026-09-23，`850814.SI` 仍从 2026-09-24 生效。政策适用于所有匹配记录，历史失败 Run 保持原结局。

## 发布与消费边界

Y、N 完整交付且统一验收通过后整表原子替换，历史更正、状态迁移及删除随完整刷新同步；失败保留旧事实和成功版本，相同内容重跑形成新 Publication。多页及两状态为独立远端请求，没有同一时点快照令牌；本地原子提交不证明远端所有页同一时点，也无法发现所有并发变化造成的遗漏。每日盘后刷新是原方案建议频率，不表示已建立调度或保证供应商时效。消费闭区间及缺失语义见[日线研究面板 Serving 契约](../serving/stock_daily_panel.md)；共同机制见[Ingestion](../../specs/ingestion.md)和[Meta](../../specs/meta-audit.md)。
