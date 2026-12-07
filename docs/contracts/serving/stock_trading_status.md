# stock_trading_status 输出契约

日期：2026-12-04。**状态：已实现，2026-12-04 完成独立库测试与生产构建验收。** 实现与验证见[实施记录](../../archive/implementation-notes/stock-trading-status-20261204.md)。日历完成证据见[生产实施记录](../../archive/backfills/trade-calendar-2010-2012-20261204.md)。本文根据[已确认方案与决议](../../proposals/stock-trading-status.md)整理，作为 `serving.stock_trading_status` 字段、范围和计算规则的主要维护位置。历史探查和性能观察保留在方案中，不作为永久行数阈值或本轮模型验证结果。

## 定位、物化与刷新

`serving.stock_trading_status` 提供**按当前已发布事实重算的日终研究状态**，一行表示一只在市股票在一个已发布 SSE 开市日的日频交易状态。以在市证券 × 开市日形成完整网格，逻辑主键 `(ts_code, trade_date)` 严格唯一，覆盖网格内没有日线成交的证券日。

本表独立于[日线研究面板](stock_daily_panel.md)，不改变该 View 与 `canonical.stock_daily` 的严格 1:1 稀疏日线粒度或其输出字段，也不修改 Canonical 表结构。Serving 依据已发布事实及 Coverage 派生状态，职责边界遵循[架构概览](../../architecture/overview.md)。

采用 dbt-duckdb 标准 `table` 物化，构建时按 `ORDER BY trade_date, ts_code` 排序。随[日常增量主链](../../operations/daily-incremental.md)末尾的 `dbt build` 全量重建；上游历史重抓或修订后显式重跑构建才会更新本表。不引入 dbt `incremental` 或独立 Serving Publication／Coverage。

原子性限定于标准物化中单个模型的表替换事务，不约定使用某条特定 `CREATE OR REPLACE TABLE` 语句。数据测试在模型提交后执行，ERROR 使构建验收失败，但不自动恢复旧表；整个 `dbt build` 不提供跨模型及测试的原子发布保证。执行环境与已有命令见[dbt 入口](../../../dbt/README.md)；模型与字段说明见 [SQL](../../../dbt/models/stock_trading_status.sql) 和 [schema.yml](../../../dbt/models/schema.yml)。

## 上游输入与实施前置条件

直接使用同库已发布的 [stock_basic](../datasets/stock_basic.md)、[bse_mapping](../datasets/bse_mapping.md)、[trade_calendar](../datasets/trade_calendar.md)、[stock_daily](../datasets/stock_daily.md)、[suspend_daily](../datasets/suspend_daily.md)、[stk_limit](../datasets/stk_limit.md)、[stock_st](../datasets/stock_st.md)。`adj_factor` 与 `index_member_all` 是现有日线面板及共享门禁的依赖，不是本表字段计算输入。

生产 SSE 日历已于 2026-12-04 通过已有 ingestion 链路补齐 `2010-01-01` 至 `2012-12-31` 的全部自然日，包含休市日；逐日事实、成功 Coverage 和原有范围保持已验证，详见上述实施记录。仅向前补日历，不因此回填该区间的五张日频表或展开状态网格。日历接口、按年请求及按自然日发布政策沿用其 Dataset 契约。

## 输入、网格与代码归一化

### 依赖与网格生成

1. **开市日序列拆分（`all_open_cal` 与 `grid_cal`）：** 日历的 `cal_date` 在状态网格中作为 `trade_date` 使用。
   - `all_open_cal`：取已发布 `canonical.trade_calendar` 中 `exchange = 'SSE' AND is_open = TRUE` 且 `cal_date <= (SELECT max(trade_date) FROM canonical.stock_daily)` 的全部历史开市日，按升序赋连续开市日序号 `cal_idx = 1, 2, ...`（专门用于计算精确 `listed_trade_days`；前置 2010–2012 日历不会展开为状态网格）。
   - `grid_cal`：从 `all_open_cal` 中截取 `cal_date >= (SELECT min(trade_date) FROM canonical.stock_daily)`（方案探查时为 `2013-01-04` 起；实现不得硬编码该日期）的开市日，作为状态表的实际日期轴（防止将未来尚未发生的开市日或早于日线起点的日历展开为空白状态行）。
2. **证券在市网格（`grid`）：** 取 `canonical.stock_basic` 中 `exchange IN ('SSE', 'SZSE', 'BSE') AND list_date IS NOT NULL` 的证券，与 `grid_cal` 连接（与 [stock_1min 契约](../datasets/stock_1min.md) 的证券日范围保持一致）：
   - 沪深证券（`SSE`、`SZSE`）：`trade_date >= list_date AND trade_date < coalesce(delist_date, DATE 'infinity')`；
   - 北交所证券（`BSE`）：`trade_date >= greatest(list_date, DATE '2021-11-15') AND trade_date < coalesce(delist_date, DATE 'infinity')`。

   2026-12-07 确认退市上界为开区间，依据见[股票基础信息的核实记录](../datasets/stock_basic.md#退市日期与在市边界2026-12-07-核实并确认)。退市生效日不生成状态行，NULL 表示无已知上界；已公告未来退市不提前移除。修改代码不会自动改变旧的物化表，需通过标准 `dbt build` 重建并验收。

### 北交所代码归一化

在关联网格前，分别对 `suspend_daily`、`stk_limit`、`stock_st` 左连接 `canonical.bse_mapping`（`raw.ts_code = bm.o_code`），以 `coalesce(bm.n_code, raw.ts_code)` 作为归一化 `ts_code`。不硬编码深圳三只历史改码证券。三张输入表分别保留各自业务键：`suspend_daily` 为 `(ts_code, trade_date, suspend_type)`，`stk_limit` 与 `stock_st` 为 `(ts_code, trade_date)`；归一化后的键冲突不得静默去重或用聚合掩盖。停牌事件仅在此基础上按证券日聚合。

---

## 输出 Schema 与逐字段计算规则（共 25 列）

逻辑主键为 `(ts_code, trade_date)`，物理表构建时按 `ORDER BY trade_date, ts_code` 排序；消费查询若要求确定顺序，仍须显式指定 `ORDER BY`。下表顺序即约定的 25 列输出顺序；“非空”描述输出保证。价格保持源报价单位与精度，不复权、不换汇。

### 证券标识与板块属性（4 列）

| 字段 | 类型 | 非空 | 计算规则与语义 |
|---|---|---|---|
| `ts_code` | `VARCHAR` | 是 | `stock_basic.ts_code`（北交所统一为 `920xxx.BJ` 新代码）。 |
| `trade_date` | `DATE` | 是 | SSE 开市交易日。 |
| `exchange` | `VARCHAR` | 是 | 原样取 `stock_basic.exchange`（`'SSE'`／`'SZSE'`／`'BSE'`）。 |
| `market` | `VARCHAR` | 否 | 原样取 `stock_basic.market`（常见值为 `'主板'`／`'创业板'`／`'科创板'`／`'北交所'`，沿用上游开放字符串，不新增封闭枚举；当前快照属性，缺失保留 `NULL`，不补值）。 |

### 当日及近 20 交易日交易与停牌状态（6 列）

记当日有日线成交为 `has_trade := (d.ts_code IS NOT NULL AND d.vol > 0)`；归一化 `suspend_daily` 聚合得到 `s_full := bool_or(suspend_type = 'S' AND suspend_timing IS NULL)`、`s_intraday := bool_or(suspend_type = 'S' AND suspend_timing IS NOT NULL)`、`has_r := bool_or(suspend_type = 'R')`。记网格左截断标志 `left_truncated := (list_date < min_trade_date) OR (exchange = 'BSE' AND list_date < DATE '2021-11-15')`，窗口 `w` 为 `PARTITION BY ts_code ORDER BY trade_date ROWS BETWEEN 19 PRECEDING AND CURRENT ROW`（含当日共最多 20 个在市开市日）。其中 `min_trade_date` 为 `canonical.stock_daily` 的最早业务日期；当日未匹配停复牌记录时，`s_full`、`s_intraday`、`has_r` 均按 `FALSE` 参与以下分类，不能让空聚合产生的 SQL NULL 改写状态优先级。

| 字段 | 类型 | 非空 | 计算规则与缺失／冲突语义 |
|---|---|---|---|
| `has_trade` | `BOOLEAN` | 是 | `d.ts_code IS NOT NULL AND d.vol > 0`。直接回答当日是否有日线成交。 |
| `trade_status` | `VARCHAR` | 是 | 五态互斥枚举：<br>1. `'CONFLICT'`：`has_trade AND s_full AND NOT has_r`（全天停牌与正成交源冲突）；<br>2. `'INTRADAY_SUSPENDED'`：`has_trade AND NOT (s_full AND NOT has_r) AND s_intraday`（盘中临停）；<br>3. `'TRADED'`：其余 `has_trade = TRUE`（含正常交易、正常 `R` 复牌及同日 `S+R` 正成交解除）；<br>4. `'SUSPENDED'`：`NOT has_trade AND s_full`（明确全天停牌）；<br>5. `'UNTRADED_NO_SUSPEND'`：`NOT has_trade AND NOT s_full`（在市无成交但源未报全天停牌）。 |
| `is_suspended` | `BOOLEAN` | 否 | 当日明确停牌标志（含全天或盘中）：`trade_status IN ('SUSPENDED', 'INTRADAY_SUSPENDED')` 为 `TRUE`；`trade_status = 'TRADED'` 为 `FALSE`；`'UNTRADED_NO_SUSPEND'` 与 `'CONFLICT'` 为 `NULL`（不把未报停牌的无成交或源冲突断言为确定布尔值）。 |
| `is_suspended_20d` | `BOOLEAN` | 否 | 近 20 个在市开市日（含当日）三值逻辑停牌汇总：<br>- 窗口内任一日 `trade_status IN ('SUSPENDED', 'INTRADAY_SUSPENDED')` → `TRUE`；<br>- 否则若 `left_truncated AND count(*) OVER w < 20`（跨越网格起点左边界） → `NULL`；<br>- 否则若窗口内含 `'UNTRADED_NO_SUSPEND'` 或 `'CONFLICT'` → `NULL`；<br>- 其余（窗口内全部在市日均为 `'TRADED'`，含上市未满 20 日但上市以来每日正常交易的新股） → `FALSE`。 |
| `suspended_days_20d` | `UTINYINT` | 否 | 窗口 `w` 内 `trade_status IN ('SUSPENDED', 'INTRADAY_SUSPENDED')` 的天数（`0..20`）；当 `left_truncated AND count(*) OVER w < 20` 时置 `NULL`。 |
| `untraded_days_20d` | `UTINYINT` | 否 | 窗口 `w` 内 `NOT has_trade`（即 `'SUSPENDED'`＋`'UNTRADED_NO_SUSPEND'`）的无成交总天数（`0..20`）；当 `left_truncated AND count(*) OVER w < 20` 时置 `NULL`。因子计算需确保近 20 日均有日线行情时可直接筛选 `untraded_days_20d = 0`。 |

### 涨跌停价格与布尔状态（10 列）

定义有效限价前提 `valid_limit`：`l.up_limit IS NOT NULL AND l.down_limit IS NOT NULL`，且若 `has_trade = TRUE` 还须满足 `d.high <= l.up_limit + 1e-6 AND d.low >= l.down_limit - 1e-6`（排除源限价与实际成交区间冲突的记录）。价格触达判定统一使用 `abs(price - limit_price) <= 1e-6`（不使用 `>=`／`<=`）。

| 字段 | 类型 | 非空 | 计算规则与缺失语义 |
|---|---|---|---|
| `up_limit` | `DOUBLE` | 否 | `valid_limit` 为真时取 `l.up_limit`，否则为 `NULL`（供研究按日关联使用，无需消费端重复处理 `bse_mapping` 与冲突行；日终可用时间边界见“日终语义与使用边界”一节）。 |
| `down_limit` | `DOUBLE` | 否 | `valid_limit` 为真时取 `l.down_limit`，否则为 `NULL`。 |
| `is_up_limit` | `BOOLEAN` | 否 | **收盘涨停：** `has_trade AND valid_limit` 时为 `abs(d.close - l.up_limit) <= 1e-6`，否则为 `NULL`。 |
| `is_down_limit` | `BOOLEAN` | 否 | **收盘跌停：** `has_trade AND valid_limit` 时为 `abs(d.close - l.down_limit) <= 1e-6`，否则为 `NULL`。 |
| `is_one_word_up` | `BOOLEAN` | 否 | **一字涨停：** `has_trade AND valid_limit` 时为 `abs(d.low - l.up_limit) <= 1e-6`（在日线 `low <= open, close, high <= up_limit` 约束下等价于四价均等于涨停价），否则为 `NULL`。 |
| `is_one_word_down` | `BOOLEAN` | 否 | **一字跌停：** `has_trade AND valid_limit` 时为 `abs(d.high - l.down_limit) <= 1e-6`，否则为 `NULL`。 |
| `is_open_up_limit` | `BOOLEAN` | 否 | **开盘涨停：** `has_trade AND valid_limit` 时为 `abs(d.open - l.up_limit) <= 1e-6`（用于日终回看当日开盘买入受限），否则为 `NULL`。 |
| `is_open_down_limit` | `BOOLEAN` | 否 | **开盘跌停：** `has_trade AND valid_limit` 时为 `abs(d.open - l.down_limit) <= 1e-6`（用于日终回看当日开盘卖出受限），否则为 `NULL`。 |
| `is_touch_up_limit` | `BOOLEAN` | 否 | **曾触及涨停：** `has_trade AND valid_limit` 时为 `abs(d.high - l.up_limit) <= 1e-6`（结合 `NOT is_up_limit` 可直接得到炸板），否则为 `NULL`。 |
| `is_touch_down_limit` | `BOOLEAN` | 否 | **曾触及跌停：** `has_trade AND valid_limit` 时为 `abs(d.low - l.down_limit) <= 1e-6`，否则为 `NULL`。 |

### 新股／次新股与风险警示状态（5 列）

记 `min_cal_date` 为 `all_open_cal` 的最早日期（2026-12-04 日历补齐后的实际值为 `2010-01-04`，计算仍取实际已发布事实，不硬编码该日期）。对 `list_date >= min_cal_date` 的证券，记 `list_cal_idx` 为 `all_open_cal` 中满足 `trade_date >= list_date` 的首个开市日序号（北交所精选层平移股按其原始 `list_date` 在 2020–2021 年间的开市日序号起算，不会在 `2021-11-15` 被误标为上市第 1 天）。

| 字段 | 类型 | 非空 | 计算规则与缺失语义 |
|---|---|---|---|
| `list_date` | `DATE` | 是 | 原样取 `stock_basic.list_date`。 |
| `days_since_list` | `INTEGER` | 是 | `(trade_date - list_date)::INTEGER`，上市自然日天数（上市首日为 `0`），全历史精确非空。 |
| `listed_trade_days` | `INTEGER` | 否 | `list_date >= min_cal_date` 时为 `(cal_idx - list_cal_idx + 1)::INTEGER`（上市首日为 `1`，含在市停牌开市日）；`list_date < min_cal_date` 时因早于同库日历起点置 `NULL`。消费方可按 `listed_trade_days <= N` 任取 5／20／60／120／250 交易日窗口。 |
| `is_new_stock_60d` | `BOOLEAN` | 否 | 上市后的前 60 个交易日（第 1 至第 60 个交易日，含第 60 日），采用不硬编码年份的数据驱动公式：<br>- `listed_trade_days IS NOT NULL` → `listed_trade_days <= 60`；<br>- `listed_trade_days IS NULL` 且 `days_since_list >= 120` → `FALSE`（沿用已确认的 120 自然日判定分支）；<br>- 其余跨日历左界且未满 120 自然日的情形 → `NULL`。<br>2026-12-04 生产验收全库该列 **100% 非空**，见实施记录；契约仍保留跨日历左界的 NULL 分支，隔离测试覆盖全部三支。 |
| `is_st` | `BOOLEAN` | 是 | 当日证券是否出现在归一化后的 `canonical.stock_st` 中（门禁保证当日 `stock_st` 已 `PUBLISHED`，匹配为 `TRUE`，未匹配为 `FALSE`）。 |

---

## 构建门禁与 dbt 数据测试

### 构建前 Coverage 门禁扩展（`require_published_serving_sources`）

在现有共享门禁基础上，构建 Serving 前一并校验（任一缺失在 `on-run-start` 直接阻断，防止将未抓取或失败的停牌／ST／涨跌停日期静默渲染为正常状态）：

1. 快照依赖：`stock_basic / SNAPSHOT`、`bse_mapping / SNAPSHOT`、`index_member_all / SNAPSHOT` 均已 `PUBLISHED`；
2. 日历依赖：`[least(min(trade_calendar.cal_date), min(stock_daily.trade_date)), max(stock_daily.trade_date)]` 闭区间内每个自然日的 `trade_calendar / SSE:YYYY-MM-DD` 均已 `PUBLISHED`（确保用于计算 `listed_trade_days` 的前置日历与网格区间日历均完整连续、无内部空洞）；
3. 日频对齐：仅在状态网格日期区间 `[min(stock_daily.trade_date), max(stock_daily.trade_date)]` 内，要求所有 SSE 开市日在 `stock_daily`、`adj_factor`、`suspend_daily`、`stk_limit`、`stock_st` 五个 Dataset 下均已 `PUBLISHED`；前置 `2010–2012` 日历不要求配套日频数据。上游业务表自身仍不得混入未登记 `PUBLISHED` 的业务日期。

门禁中的成功 Coverage 指 `status = 'PUBLISHED' AND publication_id IS NOT NULL`，保留现有 `stock_daily` 与 `adj_factor` 至少各有一个成功日的要求。门禁只检查已发布事实，不自动抓取上游、不写 Canonical／Meta，也不构成每次查询的持续校验。此扩展作用于项目共享 `on-run-start`，并非只在选择新模型时生效。

### dbt 数据测试

| 测试 | 级别 | 检查内容 |
|---|---|---|
| `stock_trading_status_grain` | `error` | 校验 `(ts_code, trade_date)` 无重复、无 NULL，且总行数与独立计算的 `stock_basic × open_cal` 期望网格行数严格相等。 |
| `stock_trading_status_bse_mapping_collision` | `error` | 校验 `suspend_daily`、`stk_limit`、`stock_st` 经 `bse_mapping` 归一化后在各自业务键上无新旧代码同日并存冲突（防止未来源修订引入双码重叠被聚合掩盖）。 |
| `stock_trading_status_suspend_conflict` | `warn` | 输出 `trade_status = 'CONFLICT'` 的证券日明细，可按近期回看范围输出，避免反复报告历史已知冲突。 |
| `stock_trading_status_limit_breach_conflict` | `warn` | 输出 `has_trade` 且源 `stk_limit` 被当日 `high/low` 突破而置 `NULL` 的证券日明细（监控新增日期是否出现异常源限价）。 |

两项 WARN 共用 dbt 变量 `trading_status_lookback_days`，默认 `5`，只输出最新 5 个交易日的冲突；`<= 0` 检查全历史。回看范围不改变字段计算或 ERROR／WARN 级别，首次生产验收使用 `0` 检查全历史。用法见[dbt 入口](../../../dbt/README.md)。

---

## 消费、可用时间与非目标

### 典型查询示例

按研究范围选择连接方式：需要保留日线面板全部记录时使用 `LEFT JOIN`，仅纳入状态网格内证券日时使用 `INNER JOIN`。状态表在 `(ts_code, trade_date)` 上唯一，但不覆盖日线面板中的全部历史记录，例如北交所开市前的挂牌日线；以下示例采用内连接主动筛选状态网格范围，不改变建表范围或粒度。

```sql
-- 1. 日线因子截面过滤：内连接状态网格内的证券日，每条日线至多匹配一条状态
SELECT p.*, s.is_st, s.is_new_stock_60d, s.is_up_limit, s.is_one_word_up
FROM serving.stock_daily_panel AS p
INNER JOIN serving.stock_trading_status AS s
    ON p.ts_code = s.ts_code
   AND p.trade_date = s.trade_date
WHERE p.trade_date = DATE '2026-12-03'
  AND s.exchange IN ('SSE', 'SZSE')        -- 按需排除北交所
  AND s.trade_status = 'TRADED'            -- 当日正常交易且无盘中临停
  AND s.is_suspended_20d = FALSE           -- 近 20 交易日无停牌、无不明断档
  AND s.untraded_days_20d = 0              -- 近 20 交易日每日均有成交
  AND s.is_new_stock_60d = FALSE           -- 剔除上市未满 60 交易日次新股
  AND s.is_st = FALSE                      -- 剔除 ST/*ST
  AND s.is_one_word_up = FALSE;            -- 剔除全天一字涨停不可买入

-- 2. 回测持仓状态核查：即使持仓股当日全天停牌（stock_daily 无行），仍可查到明确状态
SELECT ts_code, trade_date, has_trade, trade_status, is_suspended, is_down_limit, is_one_word_down
FROM serving.stock_trading_status
WHERE trade_date = DATE '2026-12-03'
  AND ts_code IN ('600519.SH', '000001.SZ');
```

### 日终语义与使用边界

- **日终研究状态：** 本表按当前已发布事实全量重算；当日成交、停牌汇总、收盘／触板及含当日的滚动状态依赖当日完整事实，`valid_limit` 还使用全天 `high/low` 校验。因此开盘涨跌停列也是日终回看结果，不代表开盘时已知状态；按日关联分钟研究时，同样不能将这些日终结果当作当时可得输入。上游修订后需重新构建表才生效，不固定历史可得版本，也不承诺供应商数据终态。
- **不提供历史 PIT 证券属性：** `stock_basic` 的 `list_date`、`delist_date`、`market` 是当前已发布快照，不代表历史某日当时可得的板块或上市状态快照。
- **不引入退市前视特征：** 不提供基于 `delist_date - trade_date` 的“退市前 N 日”标记，避免回测在退市决定公告前提前逃顶；`is_st` 亦不包含退市整理期。
- **不推导“无涨跌幅限制”布尔列：** 遵守 `stk_limit` 契约，不把 `99999.99` 或 `0` 解释为制度性无涨跌幅标志；需要过滤注册制前 5 日（或北交所首日）的策略可直接组合 `market`、`list_date` 与 `listed_trade_days <= 5`（或 `<= 1`）。
- **沿用上游字段政策：** 本表只消费已发布的限价事实，按 `valid_limit` 解释缺失与冲突；不裁决或改变 [stk_limit 的 U1 待决政策](../datasets/stk_limit.md#u1普通源-null-与部分零值)。

## 实施验证与文档维护

回归验证使用[dbt 集成测试](../../../tests/test_dbt_serving.py)，使用独立小型测试库验证以下边界，并区分合成夹具、真实来源重放和生产观察：

- 成交与 S／R、全天与盘中 timing 的组合、状态优先级，以及合法零事件日的解释。
- 20 日窗口的第 19／20 日、历史网格左截断、新股短窗口、停牌 TRUE 优先与未知传播；两项计数的 NULL 边界及 `0..20` 范围。
- 北交所开市边界、精选层上市日计数、映射后的业务键冲突，以及网格内无成交日仍保留一行。
- 缺限价、上下限合法 NULL、限价突破、`1e-6` 容差、八项布尔判定，以及上市第 60／61 日和跨日历起点的三分支。
- 前置日历缺日、网格内部日频 Coverage 缺日、快照依赖缺失在构建前阻断；前置日历不误要求前置日频数据。重建前置门禁失败保护已有表，后续数据测试失败遵循已确认的不自动回滚边界。
- 上游修订后本表在重建前保持旧结果、重建后全量同步；已有日线面板与分钟参考价契约保持成立。

生产验收独立比较期望网格与实际键集合、总行数、字段类型、状态分布、NULL 边界及全历史冲突明细；方案中的历史数量仅供对照，不设为固定通过阈值。实际日历回填、测试、生产构建与性能测量写入带日期的实施记录，保留 Run ID、Coverage 差集、SQL、dbt 结果与证据附件；未执行或缺失的验证不得记为通过。

日常执行和故障处理见[日常增量手册](../../operations/daily-incremental.md)与[dbt 入口](../../../dbt/README.md)，消费说明见[使用指南](../../guides/data-usage.md)，不为本表单独新增运维手册。共享门禁说明、架构／导航及有时点的生产状态已同步；实际验收范围与残余边界以实施记录为准。
