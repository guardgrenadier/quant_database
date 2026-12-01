# bse_mapping：北交所新旧代码映射

依据[接入契约](../../archive/originals/docs/design/bse_mapping_ingestion_proposal.md)、[分钟设计](../../archive/originals/docs/design/stock_1min_ingestion_proposal.md)及代码基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。旧探查 JSON 曾缺失；专稿另记 2026-10-27 独立库正式 CLI 验收，不能把二者混成旧 JSON 已重放或本轮重新验收。

## 范围与交付

本表保存供应商报告的北交所股票新旧代码映射，一行一对映射，不是行情、每日状态、完整证券生命周期或永久证券 ID。无上游依赖，拒绝日期或代码子集；唯一 Scope 和 Publication Unit 为 `SNAPSHOT`。Adapter 对 `bse_mapping` 发一次无过滤请求，显式请求四字段，按名称重排并保留每次尝试证据。

只有 `has_more=false` 且行数严格少于 1,000 才确认完成；标记缺失／true 或触顶为 INCOMPLETE 并阻断，不使用 `count` 或自动分页。请求失败为 FAILED；缺列和严格类型失败作为准备诊断，不改写已完成交付。完整空响应可有明确四列 Schema 和 COMPLETE，但业务验收仍阻断空快照。

## 字段与验收

| 字段 | 规则 |
|---|---|
| `name` | 必填非空字符串，保留供应商名称。 |
| `o_code` | 必填非空字符串，以 `.BJ` 结尾，业务主键且全快照唯一。 |
| `n_code` | 必填非空字符串，以 `.BJ` 结尾，独立全快照唯一，须不同于 `o_code`。 |
| `list_date` | 必填市场本地 DATE；保留证券原始上市日，不是新旧代码切换日。 |

Raw 严格接收字符串／NULL，不将数字或布尔隐式转为代码。prepare 清理文本首尾空白，严格检查日期 ASCII 八位及历法；坏日期不能变成 NULL 放行。不去重、修正代码或借其他表补行。任一缺字段、类型错误、空值、后缀错误、两码相同、重复旧码／新码或空集合均阻断整个快照。

验收通过后整表原子替换并更新成功版本，重跑形成新 Publication；获取、准备、验收或事务失败保留旧事实与 Coverage，见[Ingestion](../../specs/ingestion.md)和[Meta](../../specs/meta-audit.md)。成功表示满足当前供应商交付契约，不保证完整历史身份或 PIT。

分钟 Scope 和 Canonical 全历史使用 `n_code`，银河改代码前的 `o_code` 仅用于源请求路由，响应与归属统一回新代码；本地旧代码亦映射为新代码。具体行为由[分钟契约](stock_1min.md)及[银河源契约](../sources/galaxy-minute.md)维护；生产映射来自固定的已发布快照，不用探针 JSON 代替。
