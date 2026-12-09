# 日频风险模型输出契约

日期：2026-12-05。**状态：已实现，2026-12-05 生产全量构建及验收通过。** 数学定义和已确认的决策见[设计方案](../../proposals/risk-model.md)，初始验证见[实施记录](../../archive/implementation-notes/risk-model-20261205.md)，正式范围与全历史统计见[生产验收](../../archive/implementation-notes/risk-model-production-20261205.md)。

## 定位与输入

风险模型由 Python `risk sync/status/verify` 独立维护，消费同库已发布的 `trade_calendar`、`stock_basic`、`index_member_all`、`stock_daily`、`daily_basic`、`stock_st` 和 `suspend_daily`。不消费交易状态物化表、不依赖 `adj_factor/stk_limit`，不获取供应商数据，不修改 Canonical 或采集 Meta；配置、源指纹和文件身份登记在 `storage.risk_model_config/risk_model_day`。

布局版本为 `RISK_CNE5_SW1_V1`。固定 41 个因子：市场、按代码升序的 31 个申万 2021 一级行业、以及 `size, nl_size, beta, momentum, res_vol, liquidity, btop, ep_ttm, div_yield` 九个风格。行业收益的市值加权和为零，独立自由参数数为 40。

仅覆盖沪深在市 A 股。有效收益观测要求有日线、`vol > 0`、正 `close/pre_close`，收益为 `close/pre_close - 1`；有效换手观测要求有正成交量和非空换手率。窗口按市场开市日排列，不压缩停牌位置。行业断档不截断个股行情的时序计算。

在市范围统一按股票基础信息的 `[list_date, delist_date)`，自退市生效日排除；不以当前上市状态回溯删除历史。2026-12-07 的边界核实见[基础信息契约](../datasets/stock_basic.md#退市日期与在市边界2026-12-07-核实并确认)。行业 `out_date` 仍含当日，不与退市上界一起改变。

覆盖池为当日有效收益、行业非空且总市值和流通市值均正的证券。估计池还要求正常交易、非 ST、非次新及过去 252 开市日至少 63 个实际成交日。截面标准化和正交化参数仅由估计池确定，再应用于全部覆盖池。估值非正／NULL 和股息 NULL 置零只是本模型的描述符政策，不修改源 NULL 的事实含义。

## 四个输出

四表物理文件均位于 `<root>/<table>/trade_date=YYYY-MM-DD/data.parquet`，其中 `<table>` 分别为下表第一列。默认根目录 `data/risk_model`；首次登记后根目录固定。日期由分区恢复为 `DATE`，作为 View 的最后一列。浮点值为 `DOUBLE`，文件使用 ZSTD 9，浮点列 BYTE_STREAM_SPLIT，字符串／分类列字典编码。

| 子目录 / Serving View | 逻辑键 | 行数 |
|---|---|---|
| `exposures` / `serving.risk_exposures` | `(ts_code, trade_date)` | 当日 `cov_count` |
| `factor_returns` / `serving.risk_factor_returns` | `(factor_name, trade_date)` | 每日固定 41 |
| `specific_returns` / `serving.risk_specific_returns` | `(ts_code, trade_date)` | 当日 `specific_count` |
| `daily_diagnostics` / `serving.risk_daily_diagnostics` | `trade_date` | 每日固定 1 |

`exposures` 物理列顺序：`ts_code VARCHAR`、`in_est_universe BOOLEAN`、`sw_l1_code VARCHAR`、`circ_mv DOUBLE`、`wls_weight DOUBLE`、九列风格；均非空、浮点有限。`circ_mv` 沿用万元，`wls_weight = sqrt(circ_mv)` 保存未归一化个体权重。回归时在实际样本中归一化。文件按 `ts_code` 升序唯一排列。

`factor_returns` 物理列顺序：`factor_name VARCHAR`、`factor_group VARCHAR`、`factor_return DOUBLE`、`t_stat DOUBLE`、`vif DOUBLE`、`industry_cap_share DOUBLE`。前四列非空。`factor_group` 为 `market/industry/style`，市场因子名为 `market`，行业因子名为行业代码，风格因子名为上述列名。文件按固定因子顺序排列。

`vif` 仅风格行非空，定义为回归样本九列风格加权相关阵之逆的对角元；`industry_cap_share` 仅行业行非空，采用昨日暴露在当日回归样本中的流通市值占比，和为 1。`t_stat` 为经典 WLS 解析标准误对应的统计量，不是稳健协方差估计。

`specific_returns` 物理列顺序：`ts_code VARCHAR`、`in_est_universe_prev BOOLEAN`、`raw_return DOUBLE`、`factor_predicted_return DOUBLE`、`specific_return DOUBLE`；均非空。输出集合是昨日覆盖池与今日有效收益观测的交集，包含昨日估计池外证券。恒有 `raw_return = factor_predicted_return + specific_return`，按 `ts_code` 升序唯一排列。

`daily_diagnostics` 物理列顺序：七列 `BIGINT`：`sse_szse_traded_rows, cov_count, est_count, reg_sample_count, specific_count, excluded_no_industry, excluded_invalid_mv_or_price`，随后四列 `DOUBLE`：`r2_wls, adj_r2_wls, rmse_wls, max_style_vif`；均非空。

排除计数先判断无行业，再判断收益／市值及指标行不合格，两项互斥，满足 `cov_count + excluded_no_industry + excluded_invalid_mv_or_price = sse_szse_traded_rows`。`cov_count/est_count` 属于当日暴露，`reg_sample_count` 属于昨日估计池中今日有有效收益的证券，不能混用日期。

## 指纹、同步与失败保护

自日线起点按全局开市日编号；第 275 日起生成输出。275 日源指纹包含四张日频输入及日历的成功版本、全局日期序号、布局版本和生效中的证券／行业快照集合。快照按业务内容和有效期计算身份，名称变化或内容不变的重新发布不使历史空刷失效。历史日频版本修订 `d` 保守触发 `[d, d+274]` 内的有效输出日重算。

证券身份在 `delist_date` 当日退出，行业身份在 `out_date+1` 退出；Python 与 dbt 使用相同指纹 SQL。退市边界修订会使受影响窗口的旧指纹过期，后续 `risk sync` 按新指纹重算；此次规则调整不自动修补生产派生文件。

`sync` 门禁先于初始化、清理与发布。依赖缺失或已登记日期失去合格窗口时阻断，保护已有文件和状态。未知路径、符号链接、保护目录重叠均阻断；只有未登记且确认不可算的合法残留允许清除。未完成分钟冷修复或活动分钟 Run 也阻断维护。

指纹失配表示源身份过期，不保证所有失配日期的四表输出都有变化。大范围历史过期的人工影响分析和经确认的一次性指纹迁移见[风险运维](../../operations/risk-model.md#历史指纹过期的影响分析与迁移)；只有证明四表输出不变且文件完整，才可保留文件并迁移登记身份。这不改变下述普通 `sync` 行为，也不提供自动判定输出等价或迁移指纹的接口。

普通 `sync` 检查源指纹、文件存在性、Schema 和 Footer 行数。任一异常使整日四表重算；同 Schema、同行数的内容差异须使用 `verify --with-hashes` 检测，再用 `sync --with-hashes` 整日修复。

四份文件在 staging 重读验收后逐份替换，再提交该日状态及四个 View。**四文件与 DuckDB 不是同一个原子提交点**，同步及中断待修复期间须暂停其他同库操作和直接文件扫描。失败后按同样入口重算，不补登遗留文件、不设独立 recover。View 仅连接已登记日期；未登记文件仍可能被直接 Parquet 扫描读到。没有登记日时不创建空 glob View。

`status` 和 `verify` 始终检查全库，不因最近一次限定日期同步就把样本就绪报告为全库就绪。只读命令不初始化或清理目录。准确参数及退出状态见[CLI](../../reference/cli.md)。

## 研究中性化接口

`quant_data.risk.neutralize.neutralize_factor` 返回 `NeutralizeResult(data, diagnostics)`。`data` 保留输入 Alpha 的全部行及顺序，追加默认 `<factor_col>_neutral`；未对齐、Alpha 为 NULL 或被 `est_only=True` 排除的行输出 NULL。

`continuous_cols=None` 默认使用九个风格，可传子集或自定义控制列，空列表表示没有连续控制；`category_col` 默认 `sw_l1_code`，可传自定义分类或 `None`。支持 `sqrt_cap/cap/equal` 或显式权重列。始终包含截距，分类仅使用当日实际出现的类别；多类别完整还原系数，单类别只保留截距及连续控制。

输出标准化仅按回归权重下的残差标准差缩放，保持对全部控制列的加权内积为零。`standardize_output=False` 允许完全拟合，无法定义有限统计量的 `t_stat` 为 NULL；标准化输出遇零残差方差则报错。重复／NULL 键、NaN/Inf、参与行的空控制和非正权重、样本不足或秩亏均显式报错。

诊断表固定七列：`trade_date Date, sample_count Int64, r2_wls Float64, factor_name String, factor_group String, coef Float64, t_stat Float64`。`factor_group` 为 `intercept/category/continuous`，按日期、组、名称排序。全部实际多类别均有一行；系数和诊断对应标准化输出前的原始 Alpha。

## 可用时间与范围

`X_t` 使用截至 t 日收盘的输入，适合同日收盘 Alpha 的截面中性化；解释 t 日已实现收益必须用 `X_{t-1}`。本模块已经在因子收益和特质收益计算中使用昨日暴露。当前快照、估值与行业历史会修订，不提供历史 PIT、模型版本快照或固定训练样本。

V1 不输出因子协方差、特质方差、组合优化或财报因子。生产全量上线、总体积和全历史统计验收独立于代码交付，按[风险模型运维](../../operations/risk-model.md)执行。
