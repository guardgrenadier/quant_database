# index_weight：银河指数日权重

依据[接入契约](../../archive/originals/docs/design/index_weight_ingestion_proposal.md)、[实现说明 §5.13](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)和[银河历史探查](../../archive/originals/docs/research/galaxy-amazingdata-interface-probe-2026-10-19.md)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。[2026-11-02 验收摘要](../../archive/originals/docs/research/index-weight-ingestion-summary-2026-11-02.json)仅核查结构及样本，本轮未重跑。

**源可用性更新（2026-12-04）：** 五指数最近已收盘日均返回 `-76 / 0 行`，最新确认可用日期仅至 `2026-09-10`／`09-11`，不能按约一个月延迟解释，详见[指数权重源可用性状态](../../status/index-weight-availability.md)。这是供应商覆盖的时点观察，不改变下述契约，也不证明永久不可取。

## 范围与获取

保存银河 `tgw.QueryThirdInfo / A010200005` 的单指数单日成分权重，不是 Tushare 月度权重。首版仅支持 `000016.SH`、`000300.SH`、`000905.SH`、`000906.SH`、`000852.SH`；其他指数能取得成分不代表有此权重接口。输入为显式有效 ASCII `YYYYMMDD` 起止闭区间，可选择支持名单内的指数子集，拒绝未来日期；不选则五指数。所选代码还须存在于固定的 [index_basic](index_basic.md) 成功快照。

依赖该 SNAPSHOT 和区间每个自然日的 SSE 日历成功版本；缺依赖在获取前阻断。同一快照解析开市、休市与缺事实 UNKNOWN，并在提交前复核所有固定版本。开市的一个 `index_code:YYYY-MM-DD` 是 Publication Unit，记录键 `(index_code, con_code, trade_date)`。不按当前股票名单筛选历史成分。

每 Unit 一次单指数单日请求，权重 worker 内部串行；不使用多日范围响应，因为历史探查曾发现重复及缺失成分而未报错。请求／会话与证据机制见[源运行机制](../../specs/source-runtime.md)。`-76` 标记 INCOMPLETE，空列表或最终零行也不得发布为空版本；获取完成与业务非空验收分别表达，历史空响应不证明现在永久不可取。

## 九列与验收

| 字段 | 规则 |
|---|---|
| `index_code`、`con_code`、`trade_date` | 非空字符串指数与成分代码、市场本地 DATE；源指数及日期必须匹配可信请求。 |
| `total_share` | 必填有限非负数，总股本，单位股；通常须为正数，仅下述完整零权重占位组合允许零值并 WARNING。 |
| `free_share_ratio` | 可空，非空为有限 `[0,100]` 百分数；缺失 WARNING。 |
| `calc_share` | 必填有限非负数，计算股本，单位股；超过总股本 WARNING。 |
| `weight_factor` | 可空辅助字段，非空为有限非负数；缺失 WARNING，不自行反推。 |
| `weight` | 必填有限非负百分数；零权重 WARNING。 |
| `close` | 可空辅助字段，非空为有限正数，保留源收盘价；缺失 WARNING，不跨源或跨日补值。 |

缺字段、坏类型、错指数／日期、空键、重复键、必填缺失、非有限或非法数值均阻断所属 Unit。只有 `total_share=0`、`calc_share=0`、`weight=0`、`weight_factor IS NULL` 且 `close IS NULL` 的完整零权重占位组合允许零总股本，并分别产生占位及零权重 WARNING；其他零总股本记录仍为 ERROR。

每个非空指数日的权重和须在闭区间 `[99.5,100.1]`。用户于 2026-12-06 确认将下限从 99.9 放宽至 99.5，并确认上述辅助字段可空及零权重占位政策；这些调整不单独证明供应商完整或终态。不按固定成分数验收、归一化权重、删除异常行、补行或跨日前向继承。

合格指数日完整替换并形成新 Publication，失败保护旧事实和成功版本，其他合格 Unit 可发布；重跑可修订所选日。共同许可与审计见[Ingestion](../../specs/ingestion.md)和[Meta](../../specs/meta-audit.md)，延迟更新选日的方法见[日常运维](../../operations/daily-incremental.md)。不承诺全历史覆盖、PIT 或已建立自动调度。
