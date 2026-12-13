# 五分钟行情与微观特征

`serving.stock_5min` 是由 `minute-5min sync` 管理的只读 View，消费当前已发布的 [stock_1min](../datasets/stock_1min.md) 和当日已发布的 [stock_daily](../datasets/stock_daily.md)。业务计算、物理编码、状态表和同步协议见[五分钟设计 Spec](../../proposals/stock-5min.md)。2026-12-05 已完成[生产全量构建及验收](../../archive/implementation-notes/stock-5min-20261205.md)：覆盖至 2026-12-03，共 643,383,024 行、3,379 个日文件，实测 14.6024 GiB，全文件哈希与当前上游指纹验证通过。该时点结论不代替后续 sync／verify。

## 输出与粒度

记录键为 `(ts_code, trade_date, bar_time)`，每个已发布分钟证券日恰为 48 根，标签为开始分钟 `09:30,09:35,…,11:25,13:00,…,14:55`。仅已发布 Unit 进入输出，不用股票快照补造缺失证券日。北交所边界对齐和开盘竞价并入首桶仅属于此派生，不改写 Canonical。

View 固定输出下列 18 列及顺序，价格未复权、单位元，成交量单位股、成交额单位元：

| 列 | DuckDB 类型 | 语义 |
|---|---|---|
| `ts_code` | VARCHAR | 非空证券代码，BJ 使用当前映射代码。 |
| `trade_date` | DATE | 非空市场本地交易日，来自 Hive 分区。 |
| `bar_time` | TIME | 非空五分钟开始标签。 |
| `status` | VARCHAR | `TRADED > NO_TRADE > SUSPENDED`，只要桶内任一槽成交即为 TRADED。 |
| `open, high, low, close` | DOUBLE | 桶内仅成交槽的首开、最高、最低、末收；无成交全 NULL。 |
| `reference_price` | DOUBLE | 桶末连续参考价；无当前日线锚点且尚未成交时为 NULL。 |
| `vwap` | DOUBLE | `volume > 0` 时 `amount / volume`，其余为 NULL；不截断至 OHLC 包络。 |
| `twap_1m` | FLOAT | 有资格连续槽参考价均值，先 round 至四位小数再转 FLOAT32。 |
| `volume` | BIGINT | 桶内总成交量，每股 48 根之和严格等于当日已发布分钟量。 |
| `signed_volume` | BIGINT | 首槽合并前逐槽相对前值参考价定向，再求和；未知首笔基准按桶传播 NULL。 |
| `amount` | DOUBLE | 成交额之和；含任一未知成交额的成交槽时整桶 NULL。 |
| `rv_1m` | FLOAT | 有资格连续槽的对数收益平方和。 |
| `rv_up_1m` | FLOAT | 同一组槽中正收益的平方和。 |
| `hl_order` | TINYINT | 最高价与最低价首次出现的标准分钟槽位差，范围 -4..4；无成交为 NULL。 |
| `traded_bar_cnt` | UTINYINT | 合并后的五个标准槽中成交槽数量，范围 0..5。 |

全表满足 `status='TRADED' ⇔ traded_bar_cnt∈[1..5] ⇔ hl_order IS NOT NULL`。无成交桶量额和带符号量均为零，真实未知量不解释为零。

## 参考锚点与统计资格

先对齐北交所边界，再在保留可选 `09:25` 的时间序列上前向传播成交 close；尚无成交时使用当日已发布日线的 `pre_close`。日线没有成功 Coverage、个股无行或该值为 NULL 时，不读残留值、不用未来成交回填、不继承前一交易日 Unit。

`09:25` 不产生收益，只给连续时段提供参考锚点，因此剥离已存在的开盘集合竞价跳空；无 `09:25` 成交时仍以 `pre_close` 初始化，连续时段首笔价格发现计入收益。带符号量包含竞价自身相对 `pre_close` 的定向，未知基准严格传播 NULL。

TWAP/RV 只使用首槽合并前 `>=09:30` 且非停牌的连续槽。无资格槽时为 NULL；TWAP 含未知参考价时为 NULL，RV 含未知收益时为 NULL。竞价成交、连续首桶全部停牌时，该桶可为 TRADED，但 TWAP/RV 仍为 NULL。先合并竞价再按合并状态选择这些统计样本不符合契约。

## 存储、同步与消费

文件位于 `<root>/files/trade_date=YYYY-MM-DD/data.parquet`，默认 root 为 `data/stock_5min`，每个文件按 `(ts_code,bar_time)` 排序。物理 16 列，`trade_date` 来自目录；`reference_price` 由 `coalesce(close,non_traded_ref)` 派生，`vwap` 由量额派生，训练直接读文件时须作相同转换。FLOAT32 是冻结输出精度，Parquet 编码对已经转换的值无损，不承诺与 DOUBLE 计算值逐位一致。

每次上游分钟或日线重新发布后须运行 `sync`。行业快照刷新和 dbt 构建均不作为五分钟同步与验收的前提，独立分支顺序见[日常增量手册](../../operations/daily-incremental.md#开市日主链)。View 查询不会即时重算。`status/verify` 比较当前上游版本与已落盘版本，部分日期同步不代表全库最新。文件日期与已登记日期连接后进入 View；无文件时 View 被移除。命令不写采集 Meta，不随 `dbt build` 自动构建，具体参数见 [CLI](../../reference/cli.md#minute-5min)。

同库写入遵循串行维护窗口；训练可不连接 DuckDB 而只读文件。单日替换保证不暴露半截文件，但不提供全库多日快照或目录扫描期间的文件保留承诺；需要固定训练样本时应在同步完成后读取。文件与状态提交间的中断由下次 `sync` 从上游重算，不直接登记遗留文件。只读 `verify --with-hashes` 可额外发现同 Schema/同行数的内容差异。

派生文件不属于权威备份，禁止放入生产备份目录；恢复权威库与分钟冷文件后可重建。来源及当前版本组合不构成 PIT，也不产生额外的供应商完整性保证。
