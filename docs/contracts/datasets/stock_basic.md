# stock_basic：股票基础信息完整快照

本契约整理自[实现说明 §5.1–5.3](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)及 [Dataset 定义](../../../src/quant_data/datasets/stock_basic.py)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。历史官方探查正文固定于 Git 版本 `6c100266ad7ec932b5363465bd43ad9666a332a4` 的 `docs/research/tushare-official-stock-suspend-2026-10-13.md`；[探查摘要](../../archive/originals/docs/research/tushare-official-probe-summary-2026-10-13.json)是 2026-10-13 的历史汇总，不是本轮重新取得的响应。

## 范围与交付

`canonical.stock_basic` 表达抓取时最新的供应商证券基础信息，一只 `ts_code` 一行；不接受日期、证券或其他子集参数，没有已发布上游依赖。唯一 Scope 和 Publication Unit 均为 `SNAPSHOT`。请求五种上市状态 `L/D/P/G/UN` 与 `SSE/SZSE/BSE` 三交易所的全部 15 个组合，显式请求 17 字段，串行获取；各分片不是独立发布单位。

每个成功分片须具有完整字段、`has_more=false` 且行数低于 6,000；缺标记、true、触及上限或请求失败阻断整个快照，不用 `count` 或固定股票数量证明完整，不自动分页。完整空分片可能合法，但整体必须至少有一条 `L`。请求失败或截断停止后续分片；字段／Raw 类型错误记录准备诊断，继续获取剩余计划但最终仍阻断快照。[源运行机制](../../specs/source-runtime.md)说明通信和请求证据。

Raw 保留请求状态和交易所标签，字段按名称重排并严格解码为字符串或 NULL；prepare 清理首尾空白、将空描述转 NULL，严格解析 `YYYYMMDD` 日期并检查请求归属。非法日期或类型不是合法 NULL；不静默去重、补属性或修改证券身份。Candidate 仅含下列 17 列。

## 字段与验收

| 字段 | 类型及语义 |
|---|---|
| `ts_code` | 字符串，非空且全快照唯一；含交易所后缀的业务键，保留历史特殊代码。 |
| `symbol`、`name` | 非空字符串；代码保留前导零，独立于 `ts_code`，不由其推导。 |
| `exchange`、`list_status` | 非空，分别限 `SSE/SZSE/BSE` 与 `L/D/P/G/UN`，并核对请求分片。 |
| `list_date` | 市场本地 DATE；L、D、P 必填，G、UN 可空。 |
| `delist_date` | 市场本地 DATE；D 必填，其他状态可空；两日期均有时不得早于上市日期。 |
| `area`、`industry`、`market` | 可空字符串；地域、行业和板块是供应商当前属性，不补历史值，market 不设封闭枚举。 |
| `fullname`、`enname`、`cnspell` | 可空字符串，分别为全称、英文名及拼音缩写。 |
| `curr_type` | 可空字符串，供应商货币代码。 |
| `is_hs` | 可空；非空限 `N/H/S`，NULL 不等于 N。 |
| `act_name`、`act_ent_type` | 可空字符串，实控人名称与性质。 |

错误包括缺关键字段、约束枚举非法、日期非法或条件必填缺失、退市早于上市、重复 `ts_code`、没有 L，以及未完成交付或转换。未来上市／退市日期、`ts_code` 前缀与 `symbol` 不同及可选属性缺失为 WARNING；未来退市日期不因其未来而删除。错误作用于整个单一快照；当前没有与旧快照数量突变的告警或独立完整性证明。

## 发布、修订与使用边界

全部分片、准备与业务验收合格后，Publisher 按唯一 Unit 整表原子替换并更新成功元数据；相同内容重跑也形成新 Publication。任何失败保护旧成功数据和版本。许可、事务与审计详见[统一机制](../../specs/ingestion.md)和[审计](../../specs/meta-audit.md)。

当前属性不是历史每日快照或 PIT，不能据当前名单、名称或行业倒推出历史状态；15 次请求也不保证处于供应商同一时点。成功只表示满足已知交付与验收契约，不保证覆盖所有曾上市证券。历史真实 walkthrough 已缺失，不能用其他固定夹具冒充；研究消费见[使用指南](../../guides/data-usage.md)。
