# serving.risk_*：面向因子研究的 A 股日频结构化风险模型设计 Spec

日期：2026-12-05。**地位：已确认并实现 V1，2026-12-05 已完成逐年全历史生产验收。** 本文基于[架构概览](../architecture/overview.md)、[Meta 审计规范](../specs/meta-audit.md)、[日线研究面板契约](../contracts/serving/stock_daily_panel.md)、[股票日频交易状态契约](../contracts/serving/stock_trading_status.md)、[每日指标契约](../contracts/datasets/daily_basic.md)、[申万归属契约](../contracts/datasets/index_member_all.md)及[五分钟行情设计 Spec](stock-5min.md)，定义日频多因子风险模型（V1 · 因子研究版）的架构定位、生产数据边界、数学计算规格、按日 Parquet 存储、275 日滑窗指纹同步协议与通用截面中性化接口。

输出字段和运行协议维护于[风险模型契约](../contracts/serving/risk_model.md)，本轮验证范围和性能事实见[实施记录](../archive/implementation-notes/risk-model-20261205.md)。本文保留已确认数学规格及设计依据，初始样本验证与后续[正式生产验收](../archive/implementation-notes/risk-model-production-20261205.md)分别留证。

---

## 1. 架构定位与范围边界

### 1.1 定位：Python CLI + `storage` 状态表 + 按日 Parquet + `serving` 只读 View

风险模型 100% 由同库已发布标准业务事实确定性重算派生，采用与 `stock_5min` 完全同构的维护范式，**不写入 `meta.*` 七张外部采集审计表，也不将矩阵回归放入 `dbt build`**：

1. **隔离 `meta.*` 与 `storage.*`：** 使用 `storage.risk_model_config` 与 `storage.risk_model_day` 记录根目录、布局版本（`RISK_CNE5_SW1_V1`）、每日 275 开市日滑窗复合指纹 `source_fingerprint`、四表精确行数锚点（含 `cov_count`、`est_count`、`reg_sample_count`、`specific_count`）及四份日文件 SHA-256。
2. **由 `quant-data risk sync/status/verify` 管理按日 Parquet 与只读 View：** 默认根目录为 `data/risk_model`，同日四份文件作为单一逻辑单元管理；在 `serving` Schema 下维护四张只读 View（`serving.risk_exposures`、`serving.risk_factor_returns`、`serving.risk_specific_returns`、`serving.risk_daily_diagnostics`），同时支持 DuckDB SQL 查询与外部 Python/Polars 在维护窗口外无锁直读 Parquet。
3. **接入 `dbt build` 回填告警巡检：** 新增轻量 `dbt` 数据测试 `risk_model_sync_staleness.sql`（`severity='warn'`），复用毫秒级滑窗指纹 SQL 检测上游历史重抓、估值修订、申万归属追溯调整或上游覆盖缺失导致的已落盘风险模型过期与缺口，提醒执行 `risk sync` 回填。
4. **提供无数据库副作用的通用截面中性化接口：** 在 `src/quant_data/risk/neutralize.py` 提供 `neutralize_factor`，既支持一键剥离风险模型的 31 申万一级行业与 9 大风格（或其任意子集），也支持传入任意自定义分类列（如申万二级）与任意自定义连续控制变量（如老 Alpha 因子）做通用截面正交剥离，并输出完整的暴露 `t-stat` 与截面 `R²` 诊断表。

### 1.2 V1 纳入范围与明确非目标

| 维度 | V1 纳入实现 | V1 明确不实现（后续阶段按需扩展） |
| :--- | :--- | :--- |
| **因子维度** | `1` 市场因子 + `31` 原版申万一级行业 + `9` 个风格因子（共 `41` 维，受约束独立自由参数 `40` 个） | 财务三表因子（`Leverage`、`Growth`，待 PIT 财报接入后升级版本）、申万非银二级拆分、短期反转因子 |
| **核心计算** | 覆盖池标准化暴露矩阵 `X_t`、每日纯因子收益率 `f_t`、昨日覆盖池特质残差收益 `u_{i,t}`、回归诊断（`R²`、`adj_R²`、`RMSE`、`t-stat`、`VIF`） | 组合优化器专用因子协方差矩阵 `F_t` 与特质方差矩阵 `Δ_t`（EWMA + Newey-West + 贝叶斯收缩，后续直接消费 `f_t` 与 `u_{i,t}`） |
| **研究接口** | 通用截面中性化与风险暴露剖析函数 `neutralize_factor` | 回测撮合引擎、二次规划组合优化器（MVO） |
| **证券范围** | 沪深 A 股（`stock_basic.exchange IN ('SSE', 'SZSE')`） | 北交所证券（`BSE` / `.BJ`，涨跌停幅度及早期挂牌机制异质） |
| **上游解耦** | 仅消费 `trade_calendar`、`stock_basic`、`index_member_all`、`stock_daily`、`daily_basic`、`stock_st`、`suspend_daily` | **不依赖 `adj_factor` 或 `stk_limit`**：个股日收益直接由当日 `close / pre_close - 1` 计算，天然免疫供应商跨批次重标定 `adj_factor` 引发的接缝漂移 |

---

## 2. 生产只读探查证据与数据边界（2026-12-05）

2026-12-05 以只读模式核查 `data/warehouse.duckdb`，确认以下决定模型规则与工程边界的真实数据事实：

1. **上游 Coverage 完整性、无嵌套依赖跨度与有效输出区间：**
   - `trade_calendar` 已发布 `SSE:2010-01-01` 至 `SSE:2026-12-31` 共 `6,209` 个自然日 Unit；2010 年后上市新股均可精确计算 `listed_trade_days`，2010 年前老股在日线起点 `days_since_list >= 1,099` 自然日，次新判定全历史零盲区。
   - `stock_daily`、`daily_basic`、`adj_factor`、`stock_st`、`suspend_daily`、`stk_limit` 在 `2013-01-04` 至 `2026-12-03` 共 **3,379 个 SSE 开市日** `PUBLISHED` 日期集合 100% 对齐（互相差集均为 `0`）。
   - 记日线起点 `min(stock_daily.trade_date)`（当前为 `2013-01-04`）起的全局连续合格开市日序号为 `rn = 1, 2, ...`（**锚定全历史起点，严禁随局部增量加载区间重新编号**）：
     - 市场基准收益 $r_{m,\tau}$ 采用不引入 252 日交易密度嵌套的前日单日合格权重池 $M_\tau$（见 §3.2），实测自 `rn = 2`（`2013-01-07`）至 `rn = 3379`（`2026-12-03`）共 **3,378 个开市日 100% 非空**，全历史单日最小成分数为 **`1,144` 只**（发生于 `2015-07-09`），最大 `4,996` 只，无需任何早期回退分支；
     - 对任意输出日 `t`（`rn >= 275`），其四张输出表的最远数据依赖为 `X_{t-1}` 中的动量描述符（读取 `[t - 273, t - 22]` 日收益），而 `beta_{t-1} / DASTD_{t-1} / CMRA_{t-1} / HSIGMA_{t-1}` 读取 $\tau \in [t - 252, t - 1]$ 的 $r_{m,\tau}$（最早读取 $\tau - 1 = t - 253$），`traded_252d(t - 1)` 最早读取 `t - 252`。**全部计算链路严格落于 `[t - 273, t]`（274 个开市日）内**，被 **`275` 个开市日滑窗 `[t - 274, t]`** 100% 完整覆盖，局部截取 `[d_min - 274, d_max]` 重算与全历史重算逐位完全等价；
     - **第 `275` 个开市日 `2014-02-28` 至 `2026-12-03` 共 3,105 个开市日**同时具备完整的暴露、因子收益、特质残差与回归诊断输出。
2. **沪深 12,785,467 条日线与 `daily_basic` 字段核查及估值 `NULL` 建模边界：**
   - 关联 `stock_basic` 沪深证券的日线共 **12,785,467 行**（另有深圳吸并历史旧码 `300114.SZ` 2,859 行、`000043.SZ` 1,610 行、`000022.SZ` 1,171 行不在当前 `stock_basic` 及 `index_member_all` 中，按在市证券范围自然排除）：
     - `pre_close IS NULL OR pre_close <= 0`：**0 行**；未匹配 `daily_basic` 记录：**0 行**；
     - `total_mv <= 0 OR IS NULL`、`circ_mv <= 0 OR IS NULL`、`turnover_rate IS NULL`：**均为 0 行**（`turnover_rate = 0` 共 16 行）；
     - 估值与分红字段实测：`pe_ttm <= 0` 为 **0 行**（`NULL` 占 `18.41%`），`pb <= 0` 为 **0 行**（`NULL` 占 `0.64%`），`dv_ttm <= 0` 为 **0 行**（`NULL` 占 `31.63%`）。
   - **建模假设与 Canonical 契约边界分离：** [daily_basic 契约](../contracts/datasets/daily_basic.md) 允许有符号估值且明确源分红 `NULL` 不等同于客观零分红；[Tushare 官方文档](https://tushare.pro/document/2?doc_id=32) 仅明确说明亏损时 `PE` 为空，并未对 `PB` 与 `dv_ttm` 的 `NULL` 提供同等官方保证，且当前无负值不证明未来不出现负值。因此，在风险模型层将 `daily_basic` 已存在行中的 `pe_ttm / pb` 非正或 `NULL`、以及 `dv_ttm` 的 `NULL` 统一映射为非负截断下界 `0.0`，**仅作为本风险模型在未接入 PIT 财务报表前的显式描述符建模政策**，不重定义 Canonical 事实语义；整行缺失、负股息或负换手等异常分支均在 §3.2 显式定义防御行为。
3. **申万一级行业枚举、归属断档与极端停牌潮样本下界：**
   - 沪深证券在 `index_member_all` 中精确出现 **31 个申万 2021 一级行业代码**（`801010.SI` 至 `801980.SI`，无旧版残留代码）。
   - 沪深日线中 `sw_l1_code IS NULL` 共 **152,662 行（1.19%）**，集中于 2021 年分类修订前部分个股的历史归属断档（如 `600426.SH` 在 `2021-07-30` 前归属为空但日线连续）。**时序计算边界**：滚动时序描述符必须在过滤 `sw_l1_code IS NOT NULL` **之前**在完整沪深在市行情序列上计算，确保归属断档恢复首日立即具备完整的 252 日历史特征。
   - 在 `2014-02-27` 至 `2026-12-03` 全部交易日上，覆盖池 `U_cov` 规模为 `1,303 ~ 5,221` 只（中位数 `3,796`），估计池 `U_est` 规模为 `1,137 ~ 4,997` 只（中位数 `3,481`）；全部 `3,105 × 31 = 96,255` 个回归行业日中，`reg_sample_count = 0` 或 `= 1` 的天数均为 **`0`**（最低为 `2015-07-08` 的 `801980.SI` 美容护理 `2` 只，其余 30 个行业全历史每日均 `>= 12` 只）。但“每行业至少两只股票”本身不自动保证完整 40 列矩阵在任意数据下满秩，风格列共线等秩亏退化仍在 §3.3 设显式满秩阻断检查。
4. **256-bit 滑窗指纹生产实测性能：**
   - 在 5.0 GiB 生产库上冷读执行“区间端点差分前缀异或 + 275 开市日滑窗异或”SQL，计算全部 `3,105` 个交易日指纹耗时 **`154.31 ms`**。

---

## 3. 双池定义、因子数学规格与回归统计量

### 3.1 覆盖池 `U_cov(t)` 与估计池 `U_est(t)`

证券基础范围对齐 [stock_trading_status 契约](../contracts/serving/stock_trading_status.md) 的沪深在市集合（`exchange IN ('SSE', 'SZSE') AND list_date IS NOT NULL AND trade_date >= list_date AND trade_date < coalesce(delist_date, DATE 'infinity')`；退市上界于 2026-12-07 核实调整为生效日排除），按完全相同的状态表达式直读已发布 `canonical.*`（不直读物化表 `serving.stock_trading_status`，杜绝手工 `ingest` 后漏跑 `dbt build` 引发的状态错绑）：

1. **覆盖池 `U_cov(t)`**：当日在沪深在市范围内有实际日线成交（`stock_daily` 有行且 `vol > 0`）、`pre_close > 0`、`sw_l1_code IS NOT NULL`，且匹配 `daily_basic` 记录满足 `total_mv > 0 AND circ_mv > 0`。未入选的沪深在市成交行按互斥优先级计入诊断列：先统计 `sw_l1_code IS NULL` 为 `excluded_no_industry`，其余因缺 `daily_basic` 行或 `pre_close / total_mv / circ_mv` 缺失／非正排除的行计入 `excluded_invalid_mv_or_price`。
2. **估计池 `U_est(t)`（`in_est_universe = TRUE`，`U_est(t) ⊂ U_cov(t)`）**：在 `U_cov(t)` 基础上同时满足四项收盘已知条件：
   - **正常连续交易状态**：`trade_status = 'TRADED'`（排除盘中临停 `INTRADAY_SUSPENDED` 与全天停牌正成交冲突 `CONFLICT`）；
   - **非风险警示**：当日不在 `canonical.stock_st` 中（`is_st = FALSE`）；
   - **非次新股**：`coalesce(listed_trade_days > 120, days_since_list >= 200)`（其中 `listed_trade_days` 基于自 `min(trade_calendar)` 起算的全历史开市日序号，不随加载窗口变化）；
   - **历史交易密度**：在含 `t` 日的过去 `252` 个市场开市日窗口内，实际有成交天数 `traded_252d >= 63`。

### 3.2 收益率、有效成交观测、无嵌套市场基准与 9 个风格因子公式

- **有效收益观测与有效换手观测（全链路统一成交资格）：**
  - **有效收益观测：** 当日在沪深在市范围内 `stock_daily` 有行且同时满足 **`vol > 0 AND close > 0 AND pre_close > 0`** 时，定义单日总收益率 $r_{i,t} = \text{close}_{i,t} / \text{pre\_close}_{i,t} - 1$ 与对数收益 $\ln(\text{close}_{i,t} / \text{pre\_close}_{i,t})$；不满足上述任一条件（含 `vol = 0`）时当日不构成有效收益观测，$r_{i,t}$ 记 `NULL`。市场组合权重池 $M_\tau$、全部滚动收益类描述符、当日横截面回归样本集 $S_t$ 与特质收益集合 $P_t$ 均严格要求当日为有效收益观测。
  - **有效换手观测：** 当日在沪深在市范围内 `stock_daily` 有行且同时满足 **`vol > 0 AND turnover_rate IS NOT NULL`**（若 `turnover_rate < 0` 显式报错阻断）；不满足（如停牌无行、`vol = 0` 或 `turnover_rate IS NULL`）则当日不构成有效换手观测。
- **无嵌套内生市场组合日收益率 $r_{m,\tau}$（对全局开市日序号 $\tau \ge 2$ 定义）：**
  定义前日合格市场权重池 $M_\tau$ 为：在 $\tau - 1$ 日属于沪深在市范围、满足 `trade_status = 'TRADED'`、`is_st = FALSE`、`coalesce(listed_trade_days > 120, days_since_list >= 200)` 且 `daily_basic.circ_mv > 0`，同时在 $\tau$ 日构成**有效收益观测**（含 `vol > 0`）的证券集合（若某日 $M_\tau$ 为空，显式报错阻断）：

$$r_{m,\tau} = \frac{\sum_{i \in M_\tau} \text{circ\_mv}_{i,\tau-1} \cdot r_{i,\tau}}{\sum_{i \in M_\tau} \text{circ\_mv}_{i,\tau-1}}$$

- **开市日窗口 EWMA 统计量记号：** 设回看窗口为 $W$ 个市场开市日，滞后 $\delta \in \{0, \dots, W-1\}$ 个市场开市日的原始衰减权重为 $\omega(\delta; H) = 0.5^{\delta / H}$。对个股窗口内有效观测集合 $\mathcal{V}_i$，归一化权重为 $\tilde{\omega}_\tau = \omega(\delta_\tau; H) / \sum_{s \in \mathcal{V}_i} \omega(\delta_s; H)$，加权均值与加权标准差定义为：

$$\bar{x}_{\omega, i} = \sum_{\tau \in \mathcal{V}_i} \tilde{\omega}_\tau x_{i,\tau}, \quad \sigma_{\omega, i} = \sqrt{\sum_{\tau \in \mathcal{V}_i} \tilde{\omega}_\tau (x_{i,\tau} - \bar{x}_{\omega, i})^2}$$

| 序号 | 列名 | 中文名 | 精确计算公式、防御分支与有效样本门槛 |
| :--- | :--- | :--- | :--- |
| 1 | `size` | 市值 | $\ln(\text{total\_mv}_{i,t})$，经 §3.3 标准三步（MAD 截断 → 填充 → 中心化缩放）输出 $z_{\text{size}}$。 |
| 2 | `nl_size` | 非线性市值 | 取已标准化 `size` 计算立方 $c_{i,t} = z_{\text{size}, i, t}^3$，**先**对 $c_{i,t}$ 执行 MAD 截断，**再**在 `U_est(t)` 上以 $\sqrt{\text{circ\_mv}}$ 为权重对 `[1, size]` 做 WLS 正交取全池残差，最后**仅做中心化与标准差缩放（禁止在正交后再做 MAD 截断）**，保证在 `U_est(t)` 上与 `size` 的 $\sqrt{\text{circ\_mv}}$ 加权相关系数严格为 `0`。 |
| 3 | `beta` | 贝塔 | 过去 `252` 个开市日窗口（要求个股有效收益观测与市场收益同时存在的天数 `>= 63`，否则记 `NULL`），以归一化 $\tilde{\omega}(\delta; 63)$ 拟合 $r_{i,\tau} = \alpha_i + \beta_i r_{m,\tau} + e_{i,\tau}$（若窗口内 $r_m$ 的加权方差 $\sigma_{\omega}^2(r_m) \le 10^{-18}$，显式报错阻断），取 $\hat{\beta}_i = \text{Cov}_\omega(r_i, r_m) / \text{Var}_\omega(r_m)$。 |
| 4 | `momentum` | 动量 | 滞后 $\delta \in \{21, \dots, 272\}$ 共 `252` 个开市日窗口（要求窗口内有效收益观测天数 `>= 63`，否则记 `NULL`），对有效收益观测的 $\ln(1 + r_{i,\tau})$ 按归一化 $\tilde{\omega}(\delta - 21; 126)$ 加权平均后乘以 `252`。 |
| 5 | `res_vol` | 残差波动率 | 三项子指标各自经标准三步（MAD 截断 → 填充 → 中心化缩放）后按 `0.74 * Z(DASTD) + 0.16 * Z(CMRA) + 0.10 * Z(HSIGMA)` 合成，**先**对合成值执行一次 MAD 截断，**再**在 `U_est(t)` 上以 $\sqrt{\text{circ\_mv}}$ 为权重对 `[1, beta, size]` 做 WLS 正交取全池残差，最后**仅做中心化与标准差缩放（不二次截断）**：<br>• **DASTD**：`252` 开市日窗口（有效收益观测天数 `>= 63`）内 $(r_{i,\tau} - r_{m,\tau})$ 的 $\tilde{\omega}(\delta; 42)$ 加权标准差；<br>• **CMRA**：`252` 开市日窗口（有效收益观测天数 `>= 63`）内保留固定市场开市日位置 $[t - 21k + 1, t]$（$k = 1\dots 12$），仅累加区间内的有效收益观测（非有效收益观测日不贡献收益，等价于对数超额项记 `0`）：$Z(k) = \sum_{\tau \in [t - 21k + 1, t] \cap \mathcal{V}_i} \ln\frac{1 + r_{i,\tau}}{1 + r_{m,\tau}}$（含 $Z(0) = 0$），取 $\max_{0 \le k \le 12} Z(k) - \min_{0 \le k \le 12} Z(k)$；<br>• **HSIGMA**：`beta` 回归有效收益观测残差 $e_{i,\tau}$ 的 $\tilde{\omega}(\delta; 63)$ 加权标准差。 |
| 6 | `liquidity` | 流动性 | 仅统计有效换手观测（`vol > 0 AND turnover_rate IS NOT NULL`；若 `turnover_rate < 0` 显式报错阻断），取 $\text{to}_{i,\tau} = \text{turnover\_rate}_{i,\tau} / 100$，按窗口内有效换手观测均值 $\overline{\text{to}}$ 乘 `21` 折算月换手：<br>• $\text{STOM} = \ln(\max(21 \cdot \overline{\text{to}}_{21}, 10^{-8}))$（有效换手观测天数 `>= 10`）；<br>• $\text{STOQ} = \ln(\max(21 \cdot \overline{\text{to}}_{63}, 10^{-8}))$（有效换手观测天数 `>= 30`）；<br>• $\text{STOA} = \ln(\max(21 \cdot \overline{\text{to}}_{252}, 10^{-8}))$（有效换手观测天数 `>= 63`）；<br>三项各自经标准三步（MAD 截断 → 填充 → 中心化缩放）后按 `0.35 * Z(STOM) + 0.35 * Z(STOQ) + 0.30 * Z(STOA)` 合成，再做标准三步输出。 |
| 7 | `btop` | 账面市值比 | 风险模型层截断规则：`pb > 0` 时取 `1.0 / pb`；`pb IS NULL OR pb <= 0` 时置 `0.0`。 |
| 8 | `ep_ttm` | 盈利收益率 | 风险模型层截断规则：`pe_ttm > 0` 时取 `1.0 / pe_ttm`；`pe_ttm IS NULL OR pe_ttm <= 0` 时置 `0.0`。 |
| 9 | `div_yield` | 股息率 | 风险模型层截断规则：`dv_ttm >= 0` 时取 `dv_ttm / 100.0`；`dv_ttm IS NULL` 时置 `0.0`；若出现 `dv_ttm < 0` 显式报错阻断。 |

### 3.3 截面标准化、退化阻断与带约束 WLS 统计量精确公式

1. **标准截面三步预处理（对非正交指标执行；正交残差仅执行第 3 步中心化缩放）：**
   - 若当日 `U_est(t)` 为空，或任一连续描述符在 `U_est(t)` 内全为 `NULL`，显式报错阻断（报告 `trade_date` 与指标名）。
   - **第 1 步（MAD 截断）：** 在 `U_est(t)` 非空样本上计算中位数 $M$ 与 $\sigma_{\text{MAD}} = 1.4826 \cdot \text{median}(|x - M|)$；若 $\sigma_{\text{MAD}} > 0$，截断区间取 $[M - 3\sigma_{\text{MAD}}, M + 3\sigma_{\text{MAD}}]$；若 $\sigma_{\text{MAD}} = 0$，改用 `U_est(t)` 等权样本标准差 $\sigma_0$ 取 $[M - 3\sigma_0, M + 3\sigma_0]$（若 $\sigma_0$ 亦为 `0`，在后续定标步统一报错阻断）。将截断边界作用于 `U_cov(t)` 非空值。
   - **第 2 步（缺失填充）：** 对 `U_cov(t)` 内的 `NULL`，若当日同 `sw_l1_code` 在 `U_est(t)` 内的非空样本数 `>= 5`，填充该行业流通市值加权均值；否则填充全市场 `U_est(t)` 流通市值加权均值。
   - **第 3 步（中心化与缩放）：** 计算 `U_est(t)` 流通市值加权均值 $\mu_{\text{cap}, t} = \frac{\sum_{j \in U_{\text{est}}(t)} \text{circ\_mv}_{j,t} x_{j,t}}{\sum_{j \in U_{\text{est}}(t)} \text{circ\_mv}_{j,t}}$ 与等权无偏样本标准差 $\sigma_{\text{eq}, t} = \sqrt{\frac{1}{|U_{\text{est}}(t)| - 1}\sum_{j \in U_{\text{est}}(t)} (x_{j,t} - \bar{x}_{\text{eq}, t})^2}$。若 $\sigma_{\text{eq}, t} \le 10^{-15}$（或 $|U_{\text{est}}(t)| < 2$），显式报错阻断；否则输出 $z_{i,t} = (x_{i,t} - \mu_{\text{cap}, t}) / \sigma_{\text{eq}, t}$。
2. **带约束横截面 WLS 求解、满秩检查与诊断统计量：**
   - 回归样本集 $S_t = \{i \mid \text{in\_est\_universe}(i, t-1) \land (i, t) \text{ 为有效收益观测（含 vol > 0）}\}$，样本数 $n_t = |S_t|$，归一化权重 $w_i = \sqrt{\text{circ\_mv}_{i,t-1}} / \sum_{j \in S_t} \sqrt{\text{circ\_mv}_{j,t-1}}$（满足 $\sum_{i \in S_t} w_i = 1$）。
   - 行业约束：$\sum_{m=1}^{31} c_m f_{\text{ind}, m, t} = 0$，其中 $c_m = \sum_{i \in S_t, i \in m} \text{circ\_mv}_{i,t-1} / \sum_{i \in S_t} \text{circ\_mv}_{i,t-1}$。
   - **退化与秩亏硬阻断：** 若 $n_t \le 40$、任一行业 $c_m \le 0$、加权总离差平方和 $\text{SST}_w \le 10^{-18}$，或取 $m^* = \arg\max_m c_m$ 消元后的 `40` 列修正设计矩阵 $\tilde{X}_t$ 经行缩放 $A_t = \text{diag}(\sqrt{w_i})\tilde{X}_t$ 后的数值秩 `< 40`（最小奇异值 $\sigma_{\min}(A_t) \le 10^{-10} \cdot \sigma_{\max}(A_t)$），显式抛出包含 `trade_date` 与退化原因的异常，禁止静默删列或填零。
   - **精确求解与统计量公式（独立自由参数数 $p = 40$）：**
     对 $A_t = Q_t R_{\text{qr}, t}$ 做经济型 QR 分解，解 $R_{\text{qr}, t} \tilde{f}_t = Q_t^\top (\sqrt{w} \odot r_t)$，由 $41 \times 40$ 线性还原阵 $T$ 得 $f_t = T \tilde{f}_t$，残差 $u_{i,t} = r_{i,t} - X_{i,t-1} f_t$。记 $\bar{r}_{w,t} = \sum_{i \in S_t} w_i r_{i,t}$：

$$\text{SSE}_w = \sum_{i \in S_t} w_i u_{i,t}^2, \quad \text{SST}_w = \sum_{i \in S_t} w_i (r_{i,t} - \bar{r}_{w,t})^2, \quad \text{RMSE}_{\text{wls}} = \sqrt{\text{SSE}_w}$$

$$R^2_{\text{wls}} = 1 - \frac{\text{SSE}_w}{\text{SST}_w}, \quad \text{adj\_}R^2_{\text{wls}} = 1 - (1 - R^2_{\text{wls}})\frac{n_t - 1}{n_t - 40}$$

$$\text{Cov}(f_t) = \frac{\text{SSE}_w}{n_t - 40} \, T (R_{\text{qr}, t}^\top R_{\text{qr}, t})^{-1} T^\top, \quad t_{\text{stat}, k, t} = \frac{f_{k,t}}{\sqrt{\text{Cov}(f_t)_{k,k}}}$$

     *(若某日拟合误差极小使 $\text{SSE}_w = 0$，显式报错阻断异常退化截面。)* 风格因子 `vif` 定义为 9 列风格暴露在 $S_t$ 上以 $w_i$ 计算的 $9 \times 9$ 加权皮尔逊相关系数矩阵之逆矩阵对角线元素。
   - **特质残差计算集合 $P_t$：** 对所有满足 $i \in U_{\text{cov}}(t - 1)$ 且在 `t` 日构成**有效收益观测**（含 `vol > 0`）的证券集合 $P_t$（记 `specific_count` $= |P_t|$），输出 $\hat{r}_{i,t} = X_{i,t-1} f_t$ 与 $u_{i,t} = r_{i,t} - \hat{r}_{i,t}$。

---

## 4. 物理布局、256-bit 滑窗指纹、同步协议与通用中性化接口

### 4.1 物理 Parquet 表与四个 `serving` 只读 View

默认根目录 `data/risk_model`，布局版本常量 `RISK_CNE5_SW1_V1`，共四个子表目录 `<root>/<table>/trade_date=YYYY-MM-DD/data.parquet`（`compression='zstd'`、`compression_level=9`，浮点列启用 `BYTE_STREAM_SPLIT`，代码与分类列启用 `RLE_DICTIONARY`）：

1. **`serving.risk_exposures`**（按 `ts_code ASC` 排序，预期行数 `== cov_count`，物理 14 列 + 分区列 `trade_date` = View 15 列）：
   - `ts_code` (`VARCHAR NOT NULL`)、`trade_date` (`DATE NOT NULL`)、`in_est_universe` (`BOOLEAN NOT NULL`)、`sw_l1_code` (`VARCHAR NOT NULL`)、`circ_mv` (`DOUBLE NOT NULL`)、`wls_weight` (`DOUBLE NOT NULL`，定义为 `sqrt(circ_mv)`，保存**未归一化**的原始个体回归权重；回归与中性化时在各自当日有效样本集内再归一化）；
   - 9 列非空有限 `DOUBLE` 风格暴露：`size, nl_size, beta, momentum, res_vol, liquidity, btop, ep_ttm, div_yield`。
2. **`serving.risk_factor_returns`**（每交易日固定 `41` 行：`'market'` + 31 申万一级行业代码升序 + 9 风格固定顺序，物理 6 列 + `trade_date` = View 7 列）：
   - `trade_date` (`DATE NOT NULL`)、`factor_name` (`VARCHAR NOT NULL`)、`factor_group` (`VARCHAR NOT NULL`: `'market' | 'industry' | 'style'`)、`factor_return` (`DOUBLE NOT NULL`)、`t_stat` (`DOUBLE NOT NULL`)、`vif` (`DOUBLE`，仅 `'style'` 非空)、`industry_cap_share` (`DOUBLE`，仅 `'industry'` 非空且同日和为 `1.0`）。
3. **`serving.risk_specific_returns`**（按 `ts_code ASC` 排序，预期行数 `== specific_count`，物理 5 列 + `trade_date` = View 6 列）：
   - `ts_code` (`VARCHAR NOT NULL`)、`trade_date` (`DATE NOT NULL`)、`in_est_universe_prev` (`BOOLEAN NOT NULL`)、`raw_return` (`DOUBLE NOT NULL`)、`factor_predicted_return` (`DOUBLE NOT NULL`)、`specific_return` (`DOUBLE NOT NULL`）。
4. **`serving.risk_daily_diagnostics`**（每交易日固定 `1` 行，物理 11 列 + `trade_date` = View 12 列）：
   - `trade_date` (`DATE NOT NULL`)、`sse_szse_traded_rows` (`BIGINT NOT NULL`)、`cov_count` (`BIGINT NOT NULL`)、`est_count` (`BIGINT NOT NULL`)、`reg_sample_count` (`BIGINT NOT NULL`)、`specific_count` (`BIGINT NOT NULL`)、`excluded_no_industry` (`BIGINT NOT NULL`)、`excluded_invalid_mv_or_price` (`BIGINT NOT NULL`)、`r2_wls` (`DOUBLE NOT NULL`)、`adj_r2_wls` (`DOUBLE NOT NULL`)、`rmse_wls` (`DOUBLE NOT NULL`)、`max_style_vif` (`DOUBLE NOT NULL`）。

### 4.2 `storage` 状态表与 256-bit 滑窗复合指纹算法

1. **状态表定义：**
   - `storage.risk_model_config(singleton INTEGER PRIMARY KEY CHECK (singleton = 1), root_path VARCHAR NOT NULL, layout_version VARCHAR NOT NULL, updated_at TIMESTAMPTZ NOT NULL)`
   - `storage.risk_model_day(trade_date DATE PRIMARY KEY, source_fingerprint VARCHAR NOT NULL, cov_count BIGINT NOT NULL, est_count BIGINT NOT NULL, reg_sample_count BIGINT NOT NULL, specific_count BIGINT NOT NULL, exposures_sha256 VARCHAR NOT NULL, factor_returns_sha256 VARCHAR NOT NULL, specific_returns_sha256 VARCHAR NOT NULL, diagnostics_sha256 VARCHAR NOT NULL, updated_at TIMESTAMPTZ NOT NULL)`
   - 其中 `cov_count`、`41`、`specific_count`、`1` 分别提供当日四份 Parquet 文件的精确预期行数锚点，使 `status / verify` 仅读取 Parquet Footer 元数据即可毫秒级核对四表行数完整性。
2. **256-bit 滑窗复合指纹算法（覆盖完整 275 开市日依赖）：**
   - **快照端点事件前缀异或：**
     - `canonical.index_member_all`（关联沪深证券）：计算 `sha256(ts_code || ':' || l1_code)` 拆为 4 个 `UBIGINT`，于 `in_date` 进入、于 `out_date + 1`（非空时）退出；
     - `canonical.stock_basic`（`exchange IN ('SSE', 'SZSE') AND list_date IS NOT NULL`）：计算 `sha256(ts_code || ':' || exchange || ':' || list_date)` 拆为 4 个 `UBIGINT`，于 `list_date` 进入、于 `delist_date`（非空时）退出；退市边界按 2026-12-07 确认的半开区间修订，行业 `out_date+1` 退出规则不变；
     - 按日期聚合 `BIT_XOR` 后做全历史前缀 `BIT_XOR`。
   - **单日输入哈希与 275 开市日滑窗异或：**
     - 对自 `min(stock_daily.trade_date)` 起的全局开市日 `d`（要求前置及当日日历连续 `PUBLISHED`，且当日 `stock_daily`、`daily_basic`、`stock_st`、`suspend_daily` 四表均 `PUBLISHED`），拼接 `layout_version`、`d`、自前置日历起点累计开市日序号 `cal_idx`、全局日线开市日序号 `rn`、当日日历及四张日频表的 `publication_id`、以及当日快照前缀异或值，计算 `SHA-256` 拆为 4 个 `UBIGINT`；
     - 在无内部缺口的连续合格开市日序列上，对 `ROWS BETWEEN 274 PRECEDING AND CURRENT ROW` 计算四路滑窗 `BIT_XOR`（当且仅当窗口内连续包含恰好 275 个紧邻开市日，即 `rn - lag(rn, 274) == 274` 时有效），自 `rn = 275` 起生成 `source_fingerprint(t)`。

### 4.3 同步、并发与恢复契约（门禁优先于清理）

1. **CLI 完整签名与前置门禁优先保护旧成果（防误删原则）：**
   - 同步命令完整签名：`quant-data risk sync --db <path> [--root <dir>] [--start-date YYYYMMDD --end-date YYYYMMDD] [--with-hashes]`（`--start-date` 与 `--end-date` 须成对传入有效 ASCII `YYYYMMDD` 闭区间；省略时覆盖全部 `rn >= 275` 可算开市日、已登记日及合法格式未登记日；传入区间时仅重算该区间内脏日期，`status / verify` 仍始终检查全库状态）。
   - 启动时首先校验数据库状态与上游 Coverage 门禁：确认无未闭合分钟冷修复、目标 `--root` 合法且不与权威备份／分钟冷目录／5min 目录重叠；检查 `stock_basic`、`index_member_all` 快照已 `PUBLISHED`，前置日历至目标终点自然日日历无缺口，且有效预热起点至目标终点内所有 SSE 开市日在 `stock_daily`、`daily_basic`、`stock_st`、`suspend_daily` 下均已 `PUBLISHED`。
   - **若任一依赖缺失或某已登记日期失去完整 275 日合格上游窗口，`sync` 立即报错终止，严禁删除任何已有 Parquet 文件或修改 `storage.risk_model_day`。**
   - 仅当上游依赖门禁通过后，对目标范围内未登记在 `storage.risk_model_day` 中且不属于有效可计算开市日集合的合法格式残留日执行清理（未知格式文件、非法目录或符号链接一律硬阻断，不自动删除）。
2. **四文件整日单元、`--with-hashes` 修复闭环与非原子可见性边界：**
   - 普通 `sync` 默认仅核对 `source_fingerprint`、四份文件存在性及 Parquet Footer 元数据（Schema 与预期行数 `cov_count / 41 / specific_count / 1`），保持日常毫秒级扫描效率；传入 **`--with-hashes`** 时额外读取四份文件计算 SHA-256 并与 `storage.risk_model_day` 中记录的四列哈希逐一比对，用于修复同 Schema、同行数的内容损坏或篡改。
   - 对任一待重算脏日期 `t`（缺失、指纹过期、任一文件缺失、Schema 或行数不符、以及 `--with-hashes` 模式下的哈希失配），整日四份文件统一在 `<root>/staging/` 生成并重读校验全部数学守恒不变量，随后依次 `fsync + os.replace` 落位并在单个 DuckDB 事务内更新 `storage.risk_model_day` 及四张 `serving.risk_*` View（View 定义通过连接 `storage.risk_model_day` 仅暴露已登记日期；若登记为空则移除 View）。
   - **明确并发与恢复边界：** 四次文件系统 `os.replace` 与随后的 DuckDB 事务提交**不构成跨四文件及数据库的单点原子可见性**。遵循项目单库串行维护窗口约定，`risk sync` 运行期间外部进程应暂停并发写库与扫描 `<root>`；若进程在文件替换与数据库提交之间中断，可能暂留同日新旧混杂文件，由下次 `risk sync`（若元数据与行数未变但内容不一致则使用 `risk sync --with-hashes`）将同日四份文件整体重算覆盖闭合，不设独立 `recover` 命令。
   - 派生文件不属于生产权威备份，**禁止写入 `/mnt/d/quant_data_backups/`**。
3. **`status`、`verify` 与 `dbt` 回填巡检：**
   - `quant-data risk status --db <path>`：只读报告配置、已登记日数与区间、四张 View 状态、`stale_historical_days`、`upstream_unavailable_days`、`pending_tail_days` 与孤儿文件计数。
   - `quant-data risk verify --db <path> [--with-hashes]`：只读校验四张 View 定义与列类型、四表磁盘文件集合与 `storage.risk_model_day` 严格一致、全部已发布可算日指纹 `UP_TO_DATE`、无失去上游窗口的已登记日、四表逐日行数精确匹配 `cov_count / 41 / specific_count / 1` 及可选全文件 SHA-256（若 `--with-hashes` 发现内容差异，运维修复入口为 `quant-data risk sync --db <path> --with-hashes`）。
   - `dbt/tests/risk_model_sync_staleness.sql`（`severity='warn'`）：若 `storage.risk_model_day` 尚未建立则静默返回空集（兼容独立夹具测试）；已建立时输出四类需处理日期：`UPSTREAM_UNAVAILABLE`（已登记日失去合格 275 日上游窗口）、`MISSING_HISTORICAL`（`<= max_synced_date` 内部缺日）、`STALE_FINGERPRINT`（`<= max_synced_date` 指纹失配）、以及超出 `var('risk_sync_tail_grace_days', 2)` 的 `TAIL_BEHIND`。

### 4.4 通用截面中性化公共接口契约（`neutralize_factor`）

项目当前 `Polars + NumPy` 技术栈已完全具备实现通用截面正交中性化的全部能力，在 `src/quant_data/risk/neutralize.py` 正式实现如下接口：

```python
@dataclass(frozen=True)
class NeutralizeResult:
    data: pl.DataFrame         # 保留 factor_df 全部原始行与顺序，追加 Float64 列 output_col（未参与回归行置 null）
    diagnostics: pl.DataFrame  # 逐截面回归诊断长表（Schema 见下）

def neutralize_factor(
    factor_df: pl.DataFrame,
    exposures_df: pl.DataFrame,
    *,
    factor_col: str,
    output_col: str | None = None,                      # 默认 f"{factor_col}_neutral"；重名报错阻断
    continuous_cols: Sequence[str] | None = None,       # None 时默认取风险模型全部 9 列风格；可传任意连续控制列名列表（含空列表 []）
    category_col: str | None = "sw_l1_code",            # 分类哑变量列名（如 "sw_l1_code"、"sw_l2_code"），传 None 表示不控制分类哑变量
    weighting: Literal["sqrt_cap", "cap", "equal"] | str = "sqrt_cap",
    est_only: bool = False,                             # True 时仅在 exposures_df.in_est_universe == True 样本上回归与输出
    standardize_output: bool = True,                    # 残差按同一回归权重做缩放标准化，严格保持内积正交性
) -> NeutralizeResult:
```

1. **输入校验与样本对齐规则：**
   - `factor_df` 与 `exposures_df` 均须包含 `("ts_code", "trade_date")` 且在各自表内主键严格唯一，存在重复键或 `ts_code / trade_date` 含 `null` 时显式报错阻断（禁止静默去重）。
   - `factor_col`、选中的 `continuous_cols` 及权重列若出现 `NaN` 或 `±Inf`，显式报错阻断；`factor_col` 允许合法 `null`（不参与当日回归，输出列对应位置保留 `null`）；`exposures_df` 中参与回归行的受控连续列、`category_col` 或权重列若含 `null` 或权重 `<= 0`，显式报错阻断。
   - 按 `(ts_code, trade_date)` 内连接对齐（`est_only=True` 时先要求 `in_est_universe == True`）且 `factor_col IS NOT NULL` 的记录构成当日有效回归样本集 $G_t$。
2. **动态分类消元、还原与加权正交求解：**
   - 回归设计矩阵**始终包含截距列 `1`**。
   - 当 `category_col` 非 `None` 时，仅取当日 $G_t$ 中**实际出现的分类值集合**（按字符串升序记 $K_t$ 个类别）：
     - 若 $K_t \ge 2$：施加当日回归权重占比加权和为零约束 $\sum_{c=1}^{K_t} w_{\text{cat}, c} \beta_c = 0$（以权重占比最大类别 $k^*$ 消元构造 $K_t - 1$ 列修正哑变量），求解后通过与 §3.3 同构的线性还原变换阵 $T_t$ **还原全部 $K_t$ 个实际出现类别的回归系数 `coef` 与协方差阵** $\text{Cov}(\hat{\beta}_t) = \frac{\text{SSE}_w}{|G_t| - p_t} T_t (R_{\text{qr}}^\top R_{\text{qr}})^{-1} T_t^\top$，在 `diagnostics` 中完整输出全部 $K_t$ 个类别行；
     - 若 $K_t = 1$（或 `category_col = None`）：单分类与截距完全共线不可独立识别，仅保留截距列 `1`，**`diagnostics` 只输出 `'intercept'` 与 `'continuous'` 项，不输出不可识别的 `'category'` 行**。
   - 权重解析：`"sqrt_cap"` 取 `wls_weight`（若无该列则取 `sqrt(circ_mv)`），`"cap"` 取 `circ_mv`，`"equal"` 取全 `1.0`，传入其他字符串则作为显式正权重列名读取；在当日 $G_t$ 内归一化为 $\sum_{i \in G_t} w_i = 1$。
   - 设当日独立自由参数数为 $p_t = 1 + \max(K_t - 1, 0) + |\text{continuous\_cols}|$。若 $|G_t| \le p_t$、设计矩阵数值秩 `< p_t` 或待测因子加权总离差平方和 $\text{SST}_w \le 10^{-18}$，显式报错报告对应 `trade_date` 与原因。
3. **保正交输出标准化、完全拟合边界与 `diagnostics` Schema：**
   - 回归含截距项，原始残差 $e_{i,t}$ 天然对所有受控列（含截距、全部实际分类指示列及全部连续控制列）满足**加权内积严格为零**：$\sum_{i \in G_t} w_i e_{i,t} X_{i,k,t} = 0$；对当日样本上**加权方差严格大于零**的受控列（$K_t \ge 2$ 时的各分类指示列及非常数连续列），同时满足**加权皮尔逊相关系数严格为零**（截距列与 $K_t = 1$ 单分类常数列方差为零，皮尔逊相关系数无定义，仅保证加权内积为零即加权残差均值为零）。
   - **完全拟合与标准化分支：** 记加权残差标准差 $\sigma_{w, e} = \sqrt{\text{SSE}_w} = \sqrt{\sum_{i \in G_t} w_i e_{i,t}^2}$：
     - 当 `standardize_output=True` 时：若 $\sigma_{w, e} \le 10^{-15}$（因子被控制变量完全线性解释，残差退化为零），显式报错阻断；否则输出正比例缩放 $\tilde{e}_{i,t} = e_{i,t} / \sigma_{w, e}$（不做跨权重均值平移，完整保留上述加权内积为零与加权相关为零性质）；
     - 当 `standardize_output=False` 时：允许 $\sigma_{w, e} \le 10^{-15}$ 的完全拟合情况正常输出残差 $e_{i,t}$；此时（或任意参数方差估计 $\text{Cov}(\hat{\beta}_t)_{k,k} \le 10^{-30}$ 时）无法定义有限 `t_stat`，将对应 `diagnostics.t_stat` 置 `null`（`coef` 与 `r2_wls` 正常输出）。
   - `diagnostics` 固定输出 7 列（按 `trade_date ASC, factor_group, factor_name` 排序）：
     `trade_date` (`Date`)、`sample_count` (`Int64`)、`r2_wls` (`Float64`)、`factor_name` (`String`)、`factor_group` (`String`: `'intercept' | 'category' | 'continuous'`)、`coef` (`Float64`)、`t_stat` (`Float64`，可为 `null`）。
4. **防未来函数时间边界（消费必读）：**
   - `serving.risk_exposures` 中 `trade_date = t` 的暴露由截至 `t` 日收盘的数据算出：对同样在 `t` 日收盘计算的 Alpha 因子做截面中性化时，按**同一日期 `t`** 连接；若用风险暴露解释或归因 `t` 日已实现的股票收益 $r_t$，**必须连接前一交易日 `t - 1` 的暴露 $X_{t-1}$**。

---

## 5. 实施改动范围与验证计划

1. **代码与配置改动清单：**
   - 新增 `src/quant_data/risk/` 子包（`contracts.py`、`fingerprint.py`、`descriptors.py`、`exposures.py`、`regression.py`、`storage.py`、`neutralize.py`、`__init__.py`）；
   - 修改 `src/quant_data/__main__.py`：装配 `risk sync/status/verify` 子命令；
   - 修改 `pyproject.toml`：显式声明环境已安装的 `numpy` 依赖；
   - 修改 `dbt/dbt_project.yml`（新增变量 `risk_sync_tail_grace_days: 2`）与新增 `dbt/tests/risk_model_sync_staleness.sql`；
   - 按已确认的分阶段交付流程，代码交付时同步正式契约文档 `docs/contracts/serving/risk_model.md`、运维手册与导航，明确标示隔离／样本验证范围；生产验收后再更新生产就绪状态。
2. **隔离单元测试（`tests/test_risk_model.py`）：**
   - 门禁与边界：预热不足 275 开市日阻断、上游缺 `PUBLISHED` 阻断且**不误删任何已存在风险文件与状态行**、已登记日期失去合格窗口在 `sync/verify` 阻断并在 `dbt` 测试报 `UPSTREAM_UNAVAILABLE`；
   - 窗口等价性与有效成交过滤：验证截取 `[d_min - 274, d_max]` 增量重算与从 `rn = 1` 全量重算逐浮点一致；注入 `vol = 0` 但价格／换手非空的异常行，验证全链路（市场收益、滚动描述符、回归与特质收益）严格将其排除；
   - 描述符与正交守恒：验证 `pe_ttm / pb <= 0` 及 `NULL` 置 `0.0`、归属断档恢复首日保留完整 252 日历史、`CMRA` 深跌无对数域崩溃、以及调整 MAD 顺序后 `nl_size ⊥ size` 与 `res_vol ⊥ [beta, size]` 的 $\sqrt{\text{circ\_mv}}$ 加权相关系数 `< 1e-12`；
   - 回归统计量与退化阻断：验证自由参数 `40` 下的解析 `t_stat`、`R² / adj_R² / RMSE` 与独立教科书公式一致，验证风格完全共线或常数描述符时显式报错阻断；
   - 四文件、`specific_count` 与 `--with-hashes` 闭环：验证文件缺失或行数不符由普通 `sync` 重建；验证同 Schema 同行数的内容篡改由 `verify --with-hashes` 检出，并由 `sync --with-hashes` 整日四表重建恢复；
   - 通用中性化接口：验证默认全风险剥离、风格子集剥离、多分类系数与 `t_stat` 完整还原、单分类仅输出截距与连续项（不输出分类行）、`standardize_output=False` 完全拟合输出零残差且 `t_stat` 为 `null`、重复键与 `NaN/Inf` 阻断，以及对全部受控列加权内积为零、对正方差受控列加权皮尔逊相关系数为零。
3. **生产全量构建与统计合理性验收（单元测试通过并获授权后执行）：**
   - 执行 `quant-data risk sync --db data/warehouse.duckdb` 构建 `2014-02-28` 至最新已发布日全量数据；
   - 执行 `quant-data risk verify --db data/warehouse.duckdb --with-hashes` 与 `dbt test --select risk_model_sync_staleness --vars '{risk_sync_tail_grace_days: 0}'`；
   - 核验全量磁盘占用、耗时、截面 `R²` 分布、`max_style_vif` 分布及九大风格累计收益曲线并留存验收记录。
