# stock_daily_panel 输出契约

本文定义 `serving.stock_daily_panel` 的输出契约、构建门禁及数据测试口径。本 View 于 2026-12-02 取代原 `serving.stock_daily_with_sw_industry`，作为股票日频研究面板的统一 Serving 入口（后续可按需扁平追加 `stock_st`、`stk_limit`、`daily_basic` 等上游特征）。

## 输入、粒度与输出字段

`serving.stock_daily_panel` 是同库普通 View，以已发布 [stock_daily](../datasets/stock_daily.md) 的实际行为唯一左表基准，保持 `(ts_code, trade_date)` 严格 1:1 粒度，直接扁平 `LEFT JOIN` [adj_factor](../datasets/adj_factor.md) 与 [index_member_all](../datasets/index_member_all.md)（不展开日历、不补停牌日线、不嵌套多层日线 View）。

输出共 21 列：

| 分组 | 字段 | 规则与缺失语义 |
|---|---|---|
| 未复权日线（11 列） | `ts_code`、`trade_date`、`open`、`high`、`low`、`close`、`pre_close`、`change`、`pct_chg`、`vol`、`amount` | 原样保留 `canonical.stock_daily` 的 11 列；未复权价用于撮合、涨跌停及市值计算，`pct_chg` 与 `amount` 在比例后复权下不变，`vol` 不按总回报复权因子换算。 |
| 原始因子与后复权价格（7 列） | `adj_factor`、`open_hfq`、`high_hfq`、`low_hfq`、`close_hfq`、`pre_close_hfq`、`change_hfq` | 按 `(ts_code, trade_date)` 左连接 `canonical.adj_factor`。6 个 `*_hfq` 列均为当日原列乘**当日** `adj_factor`（`pre_close` 已是当日除权昨收，同样乘当日因子以衔接前一日 `close_hfq`，并保持 `close_hfq - pre_close_hfq = change_hfq`）。缺因子时 7 列均为 `NULL`，不默认填 1、不前向填充；`pre_close` 或 `change` 合法 `NULL` 时对应 `*_hfq` 自然传播 `NULL`。按需计算某指定基准日 $b$ 的前复权价格时，消费方可用 `*_hfq / A(b)` 自行换算。 |
| 申万三级行业（3 列） | `sw_l1_code`、`sw_l2_code`、`sw_l3_code` | 匹配完整 Y＋N `index_member_all` 的闭区间 `in_date <= trade_date <= coalesce(out_date, DATE 'infinity')`（包含纳入日与剔除日，NULL 结束日为无上界），三级代码来自同一条归属；未匹配时保留原日线并输出 `NULL`。 |

## 构建门禁与数据测试

1. **构建前 Coverage 门禁（[require_published_serving_sources.sql](../../../dbt/macros/require_published_serving_sources.sql)）**
   - `on-run-start` 要求 `index_member_all / SNAPSHOT` 已 `PUBLISHED`，`canonical.stock_daily` 涉及的每个业务日期在 `stock_daily` 与 `adj_factor` 下均已 `PUBLISHED`，`canonical.adj_factor` 涉及的每个业务日期亦已 `PUBLISHED`，且 `stock_daily` 与 `adj_factor` 至少各有一个已发布日期。
   - 门禁在创建 View 前阻断，避免把未抓取的 `adj_factor` 交易日误渲染成合法 `NULL`；不自动触发上游抓取，也不构成每次查询的持续校验。

2. **5 项 dbt 数据测试**

| 测试 | 级别 | 检查内容与边界 |
|---|---|---|
| [stock_daily_panel_grain.sql](../../../dbt/tests/stock_daily_panel_grain.sql) | `error` | 校验 View 与 `canonical.stock_daily` 的 `(ts_code, trade_date)` 严格 1:1 匹配；任何上游导致重复匹配、丢行或增行均阻断，不静默去重。 |
| [stock_daily_panel_industry_unmatched.sql](../../../dbt/tests/stock_daily_panel_industry_unmatched.sql) | `warn` | 逐行诊断 `sw_l3_code IS NULL` 的归属断档，不填值、不设硬门槛。 |
| [stock_daily_panel_adj_factor_unmatched.sql](../../../dbt/tests/stock_daily_panel_adj_factor_unmatched.sql) | `warn` | 逐行诊断 `adj_factor IS NULL` 的缺因子日线（例如北交所股票上市前挂牌期），不填 1。 |
| [stock_daily_panel_adj_factor_continuity.sql](../../../dbt/tests/stock_daily_panel_adj_factor_continuity.sql) | `warn` | 个股级连续性守恒：按股票全历史 `LAG` 对比前一日 `close_hfq` 与当日 `pre_close_hfq`，同时满足相对误差 > 0.5% 且折回当日未复权绝对误差 > 0.02 元（排除低价股 0.01 元除权昨收舍入噪声）时告警；覆盖日常 `[P1, T]` 重抓形成的 `P2 -> P1` 接缝及停牌复牌日。 |
| [stock_daily_panel_adj_factor_market_shift.sql](../../../dbt/tests/stock_daily_panel_adj_factor_market_shift.sql) | `error` | 市场级同步微调阻断：按日统计无除权日（`pre_close = prev_close`）却发生 `adj_factor <> prev_adj_factor` 的股票数，当日 `>= 20` 只即报错阻断，用于第一时间发现供应商跨批次精度切换或整板块重标定（单股 0.5% 阈值捕获不到的 1–10 bps 同步漂移）。 |

`continuity` 与 `market_shift` 共用 dbt 变量 `adj_continuity_lookback_days`（[dbt_project.yml](../../../dbt/dbt_project.yml) 默认 `5`，仅输出最新 5 个交易日内的异常以避免被历史固有源偏差淹没）；历史重刷验收或周期体检时可显式传入 `--vars '{adj_continuity_lookback_days: 0}'` 审计全历史。

## 消费与修订边界

- 普通 View 查询当前已发布事实，上游修订立即生效，不固定跨查询版本，也不提供 PIT 或独立 Serving 原子发布／回滚语义。
- 若供应商在跨批次抓取期间重标定历史 `adj_factor`，局部追加新日会在新旧批次接缝处形成跳变；上述两项测试用于在日常 `dbt build` 中及时暴露此类事件，修复仍需按 [adj_factor 契约](../datasets/adj_factor.md) 显式重刷相应完整交易日。
- dbt 执行环境与命令见 [dbt 入口](../../../dbt/README.md)；模型 SQL、字段说明与回归测试见 [stock_daily_panel.sql](../../../dbt/models/stock_daily_panel.sql)、[schema.yml](../../../dbt/models/schema.yml) 与 [test_dbt_serving.py](../../../tests/test_dbt_serving.py)。
