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
| `delist_date` | 市场本地 DATE，退市／摘牌生效日，即该市场首个不在市日；D 必填，其他状态可空；两日期均有时不得早于上市日期。 |
| `area`、`industry`、`market` | 可空字符串；地域、行业和板块是供应商当前属性，不补历史值，market 不设封闭枚举。 |
| `fullname`、`enname`、`cnspell` | 可空字符串，分别为全称、英文名及拼音缩写。 |
| `curr_type` | 可空字符串，供应商货币代码。 |
| `is_hs` | 可空；非空限 `N/H/S`，NULL 不等于 N。 |
| `act_name`、`act_ent_type` | 可空字符串，实控人名称与性质。 |

错误包括缺关键字段、约束枚举非法、日期非法或条件必填缺失、退市早于上市、重复 `ts_code`、没有 L，以及未完成交付或转换。未来上市／退市日期、`ts_code` 前缀与 `symbol` 不同及可选属性缺失为 WARNING；未来退市日期不因其未来而删除。错误作用于整个单一快照；当前没有与旧快照数量突变的告警或独立完整性证明。

## 退市日期与在市边界（2026-12-07 核实并确认）

本项目股票在市区间统一采用 **`[list_date, delist_date)`**：上市日包含，非空退市日排除；NULL 表示尚无已知退市边界。`delist_date` 不是最后成交日，最后成交可能早于摘牌数日甚至更久。公告决定日、退市整理期开始日、最后交易日和摘牌生效日不得混用；不以当前 `list_status='D'` 排除退市前历史，已公告未来退市日也不提前排除。

[Tushare stock_basic 文档](https://tushare.pro/document/2?doc_id=25)将该字段定义为“退市日期”，没有明确区间包含性。本项目将生产快照字段、已发布日线和下列正式公告交叉核对后，确认股票字段按退市生效日解释；不推广到期权等同名字段。

| 股票 | 快照 delist_date／摘牌日 | 最后有成交日线 | 公告证据 |
|---|---|---|---|
| `688121.SH` | 2026-12-04 | 2026-10-28 | [港交所终止上市通告](https://www.hkex.com.hk/-/media/HKEX-Market/Services/Circulars-and-Notices/Participant-and-Members-Circulars/SEHK/2026/cc_SEHK_CTCSC_187_2026.pdf) |
| `600696.SH` | 2026-06-29 | 2026-06-22 | [港交所通告区分整理期结束与终止上市](https://www.hkex.com.hk/-/media/HKEX-Market/Services/Circulars-and-Notices/Participant-and-Members-Circulars/SEHK/2026/cc_SEHK_CTCSC_092_2026.pdf) |
| `002731.SZ` | 2026-11-13 | 2026-11-12 | [公司第十五个整理期交易日公告](https://static.cninfo.com.cn/finalpage/2026-11-12/1225667009.PDF)、[中信证券摘牌后确权提示](https://www.xn--fiq64bm3ck81h.xn--fiq64b/newsite/tzgg/ywgg/202611/t20261130_1219143.html) |
| `920305.BJ` | 2026-07-30 | 2026-07-29 | [北交所公司摘牌公告](https://www.bse.cn/disclosure/2026/2026-07-29/8a64d7d9ca1641609307b4f2aa5fecaf.pdf) |

同次只读核查：当前快照 346 个非空退市日中，270 个位于已发布日线日期区间内，75 个早于该区间，1 个为未来日期。已发布日线没有落在对应股票退市日或其后的记录；这是本库当前覆盖范围的证据，不证明未覆盖历史或供应商未来永无异常。当前 270 个退市日分钟 Coverage 全为 FAILED，没有对应的已发布分钟 Unit；旧审计不因新规则而删除或改写。在市网格和风险指纹需按新边界重新计算，原始基础快照日期不作减一天等改写。

## 发布、修订与使用边界

全部分片、准备与业务验收合格后，Publisher 按唯一 Unit 整表原子替换并更新成功元数据；相同内容重跑也形成新 Publication。任何失败保护旧成功数据和版本。许可、事务与审计详见[统一机制](../../specs/ingestion.md)和[审计](../../specs/meta-audit.md)。

当前属性不是历史每日快照或 PIT，不能据当前名单、名称或行业倒推出历史状态；15 次请求也不保证处于供应商同一时点。成功只表示满足已知交付与验收契约，不保证覆盖所有曾上市证券。历史真实 walkthrough 已缺失，不能用其他固定夹具冒充；研究消费见[使用指南](../../guides/data-usage.md)。
