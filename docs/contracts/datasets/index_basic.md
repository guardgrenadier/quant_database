# index_basic：目标指数基础快照

依据[已修订契约](../../archive/originals/docs/design/index_basic_ingestion_proposal.md)和[实现说明 §5.7](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。[2026-10-20 研究](../../archive/originals/docs/research/tushare-official-st-index-2026-10-20.md)及[旧验收摘要](../../archive/originals/docs/research/index-basic-ingestion-summary-2026-10-21.json)记录较早全量方案；已由 2026-10-22 的目标范围修订取代。[修订后摘要](../../archive/originals/docs/research/index-basic-simple-summary-2026-10-22.json)记录的 793 行是当时样本，不是固定目标数量；本文未重跑历史验收。

## 目标和获取

一条记录是供应商抓取时该指数的当前基础属性，不是行情、成分、权重或历史每日快照。目标为 [Dataset 白名单](../../../src/quant_data/datasets/index_basic.py)中 24 个宽基代码，加上供应商按 `category=行业指数`、`publisher=上海申银万国证券研究所有限公司` 报告的申万集合。申万包含符合条件的历史／终止记录，不以 `exp_date` 排除；不按 SW2021 层级补造或保证每层完整，暂不纳入国证系列。

不接受日期、市场或代码子集参数，无已发布上游依赖；唯一 Scope 和 Publication Unit 为 `SNAPSHOT`。24 个宽基各按代码请求一次，申万按类别与发布方请求一次，均只调用 `index_basic`、显式请求 13 字段。请求起点间隔至少 1.3 秒；每个响应必须 `has_more=false`、少于 8,000 行，缺标记、true 或触顶均阻断，不按 `count` 判断完整、不自动分页或降级分片。请求异常或不完整停止后续获取；缺列／类型诊断不改写确已完成的获取，仍完成剩余计划但阻断快照。

## 字段和验收

记录键为 `ts_code`，全快照唯一。Raw 保留 13 个源字段与可信请求代码标签；宽基返回代码必须匹配请求，申万记录必须匹配请求类别与发布方，错误不能靠本地筛除掩盖。文本严格解码并去首尾空白，空串转 NULL；三个日期严格解析 ASCII 八位及历法，不把非法值转为合法 NULL。基点只接受 JSON 数值或 NULL，不接受布尔或字符串数值。

| 字段 | 类型与规则 |
|---|---|
| `ts_code`、`name`、`market`、`publisher`、`category` | 必填非空字符串；分类与发布方是开放属性，不额外设全局枚举。 |
| `fullname`、`weight_rule`、`desc` | 可空字符串；缺失汇总 WARNING。 |
| `index_type` | 可空字符串；正常 NULL 不单独告警。 |
| `base_date`、`list_date` | 可空 DATE；缺失告警。 |
| `exp_date` | 可空 DATE；正常 NULL 不单独告警。 |
| `base_point` | 可空 DOUBLE；不换算、不舍入，零合法，负值告警，非有限值阻断。 |

任何白名单代码缺失、申万集合零行、重复代码、缺必填、非法日期、错误请求范围、非有限基点或其他交付／转换 ERROR 均阻断整个快照。未来日期及 `exp_date` 早于基日或发布日期告警；不要求 `base_date <= list_date`。不检查固定申万总数或层级数量。完整空响应可保有 Schema 并记 COMPLETE，但缺宽基和申万非空验收仍阻断。

## 发布与边界

全部请求和验收合格后整表原子替换，清除不再属于目标范围的旧记录；相同内容重跑也形成新 Publication，失败保护旧事实与 Coverage。下游的 [index_daily](index_daily.md)、[index_weight](index_weight.md) 按自身契约固定该快照版本；通用许可与审计见[Ingestion](../../specs/ingestion.md)和[Meta](../../specs/meta-audit.md)。成功不证明供应商现实全集、跨请求同一时点、历史 PIT 或申万各层完整，也不证明未出现的代码历史上不存在。
