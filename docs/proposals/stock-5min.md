# serving.stock_5min：面向 CNN 与多周期研究的五分钟行情表设计 Spec

日期：2026-12-04。**地位：设计已确认（M1–M8），已完成隔离测试及 2026-12-05 全量生产验收。** 正式消费边界见[五分钟输出契约](../contracts/serving/stock_5min.md)，实测证据见[生产记录](../archive/implementation-notes/stock-5min-20261205.md)。本文基于[架构概览](../architecture/overview.md)、[Meta 审计规范](../specs/meta-audit.md)、[分钟 Dataset 契约](../contracts/datasets/stock_1min.md)及[分钟存储规范](../specs/minute-storage.md)定义 `serving.stock_5min` 的职责边界、Parquet 原生编码策略、18 列输出契约与按日增量同步协议。

## 1. 架构定位：Python CLI + `storage` 状态表 + `serving` 只读 View

采用与 `stock_1min_storage` 同构的维护方式，**不写入 `meta.*` 七张采集审计表，也不将构建放入 `dbt build`**：

1. **隔离 `meta.*` 与 `storage.*`：** `meta.*` 七表专管不可再生的外部供应商请求、验收与 Canonical 发布；`stock_5min` 100% 由本地已发布 `stock_1min` 与 `stock_daily` 确定性重算，使用 `storage.stock_5min_config` 与 `storage.stock_5min_day` 记录每日文件的 `source_fingerprint`（上游 `publication_id` 集合哈希＋规则版本）、Unit 数、行数与 `file_sha256`，通过 `verify` 即可核对是否与当前 `stock_1min` 完全同步。
2. **由 `quant-data minute-5min sync/status/verify` 管理 Parquet 与 View：** 支持逐日指纹增量筛选、`staging` 守恒校验与 `os.replace + fsync` 单日原子切换，避免空目录导致 `dbt build` 失败；SQL 侧直接查询 `serving.stock_5min` View，PyTorch 训练侧可多进程无锁直读 `data/stock_5min/files/` 全量最新文件。
3. **粒度纯洁性边界：** `09:25` 开盘竞价量等 `(ts_code, trade_date)` 日频粒度指标不在 5min 表内重复填充零值，后续按需由日频派生表提供。

---

## 2. Parquet 原生列编码、设计预算与生产实测容量

采用 Apache Parquet 官方规范内置标准编码（已实测当前环境 `DuckDB`、`Polars`、`PyArrow` 原生透明无损读写，读取端无需任何特殊参数）：

- **`RLE_DICTIONARY`：** 用于证券代码、时间槽、状态、两位小数价格、`twap_1m`（`round(..., 4)`）、`signed_volume` 及小整数列；
- **`BYTE_STREAM_SPLIT`（Parquet v2.8 标准无损浮点字节转置）：** 用于高熵浮点列 `amount`（`DOUBLE`）、`rv_1m`（`FLOAT32`）、`rv_up_1m`（`FLOAT32`），将符号／指数高位字节聚合后交由 `ZSTD(9)` 压缩；
- **`DELTA_BINARY_PACKED`：** 用于非零连续大整数 `volume`（`INT64`）；
- **View 动态列压缩：** `vwap` 不落盘 Parquet（由 View 按 `amount / volume` 实时导出，立省 `5.04 GiB`）；`reference_price` 物理仅在 `status <> 'TRADED'` 时写入 `non_traded_ref`（`0.01 GiB`，由 View 按 `coalesce(close, non_traded_ref)` 无损导出，立省 `1.06 GiB`）。

设计阶段记录以跨 2014–2026 五个年份的真实样本估计：截至 `2026-12-03` 的 `13,403,813` 个已发布证券日（`643,383,024` 行 5min 数据）全量约为 **`14.52 GiB`**。下文逐列体积保留这份设计样本预算，不作为当前全量实测。

2026-12-05 [正式全量验收](../archive/implementation-notes/stock-5min-20261205.md)统计了全部 3,379 个最终 Parquet：**`15,679,242,328` 字节，即 `14.602432 GiB < 15 GiB`**，全文件 SHA-256、源指纹及输出不变量核查均通过。旧样本测量未在本轮重现，实际总量以上述全量记录为准；未为容量删列或降低精度。后续新增日期不属于这个固定历史规模的容量结论；超限应报告，不得自行改变输出契约。

---

## 3. 冻结 Schema 与三阶段计算规则（物理 16 列 → View 18 列）

### 3.1 三阶段网格与特征分层计算口径（区分合并前差分与合并后槽位状态）

`09:25` 开盘集合竞价与北交所 `11:30／15:00` 性质不同：北交所边界槽位在沪深原本就并入 `11:29／14:59`，必须**最先无条件合并**；而 `09:25` 跨越 18.5 小时隔夜信息，对不同特征必须按物理语义区分**合入 `09:30` 前**与**合入 `09:30` 后**：

1. **阶段零（北交所边界前置对齐，形成全市场同构 `可选 09:25 + 240 连续槽`）：**
   - 对 `.BJ` 证券执行 `11:30:00 -> 11:29:00`、`15:00:00 -> 14:59:00` 合并（仅 `TRADED` 参与四价聚合，量额求和并传播 `TRADED + amount IS NULL`）。状态优先级为 `TRADED > NO_TRADE > SUSPENDED`，与首槽合并和最终五槽归桶完全一致。此对齐仅属于五分钟 Serving 转换，不改变现行 Canonical 分钟模板，也不实施另案待决的分钟历史迁移。
2. **阶段一（在 `09:25` 合入 `09:30` 之前，计算跨期差分与方向类中间量）：**
   - 左连当日已发布 `canonical.stock_daily`（仅当当日 `stock_daily` 在 `meta.coverage` 为 `PUBLISHED` 时读取 `pre_close`，否则按 `NULL` 处理），在包含 `09:25` 的时间序列上计算 `traded_ref`、连续参考价 `ref_price := coalesce(traded_ref, pre_close)` 及前一槽位参考价 `prev_ref := lag(ref_price, 1, pre_close)`；
   - **1min 带符号成交量（合并前逐槽独立定向，采纳全量归属口径 A）：** 对每个 `TRADED` 槽位（含 `09:25`）对比 `prev_ref`：`close > prev_ref` 记 `+volume`，`close < prev_ref` 记 `-volume`，`close = prev_ref` 记 `0`；若 `prev_ref IS NULL`（仅发生在当日 `stock_daily.pre_close IS NULL` 且尚无前序成交的首笔槽位），单槽带符号量记 `NULL` 并在归桶求和时传播 `NULL`（不使用 `close - open` 静默回退，严守未知传播不变量）。这样 `09:25` 相对 `pre_close` 定向、`09:30` 相对 `09:25` 竞价价定向，既避免高开后 `09:30` 回落抛压被昨收基准误判为买盘，也使仅 `09:25` 成交的一字涨跌停板首桶准确反映封板方向；
   - **剥离 `09:25` 开盘集合竞价跳空的日内 1min 对数收益（仅对 `>= 09:30` 非停牌槽位计算）：** 当 `ref_price > 0 AND prev_ref > 0` 时 $r_{1\text{m}} = \ln(\text{ref\_price} / \text{prev\_ref})$。`09:25` 本身不产生 $r_{1\text{m}}$，仅作为后续连续槽的前值锚点；无 `09:25` 成交时，以 `pre_close` 作为连续时段初始参考锚点，首笔连续成交相对该锚点的变动计入收益，不宣称所有情况下均剥离隔夜价格变动。
   - **TWAP/RV 资格在本阶段固定：** 仅阶段零对齐后、首槽合并前 `bar_time >= 09:30 AND status <> 'SUSPENDED'` 的连续槽参与 `twap_1m`、`rv_1m` 和 `rv_up_1m`。TWAP 排除 `09:25`，先求均值、再四舍五入至四位小数并转 FLOAT32；有资格槽含未知参考价时为 NULL，无资格槽时也为 NULL。RV 同样传播有资格槽中的未知收益；不能用 SQL 忽略 NULL 的部分和代替完整结果。
3. **阶段二（将 `09:25` 合入 `09:30` 第 `0` 号槽位，再按 48 个 5min 桶聚合槽位状态与包络）：**
   - 先将 `(09:25:00, 09:30:00)` 合并为标准第 `0` 号 1min 槽位 `09:30:00`（`volume` 与阶段一算好的单槽 `signed_volume` 求和，`TRADED` 四价合并，状态取优先级 `TRADED > NO_TRADE > SUSPENDED`），此时全市场严格变成 **240 个连续 1min 槽位（48 桶 × 5 槽，`slot_offset = minute % 5` $\in [0..4]$）**；
   - 再按 5 槽一桶聚合全部输出列，桶标签取开始分钟 `09:30,09:35,…,11:25,13:00,…,14:55`，文件内按 `(ts_code, bar_time)` 排序。三处状态合并均含任一 `TRADED` 则为 `TRADED`，否则含任一 `NO_TRADE` 则为 `NO_TRADE`，全部停牌才为 `SUSPENDED`。`09:25 -> 09:30` 仅改变包络、量额、位置与成交槽计数，不能改变已固定的 TWAP/RV 资格；例如仅竞价成交、连续首桶全停牌时，首桶为 `TRADED`，但 TWAP/RV 为 NULL。这样即使遇到“一字涨跌停仅 `09:25` 有竞价成交、`09:30..09:34` 无成交”的真实个股（设计阶段观察），第 `0` 槽仍为 `'TRADED'`，严格保证全表不变量：**`status = 'TRADED' ⇔ traded_bar_cnt ∈ [1..5] ⇔ hl_order IS NOT NULL`**。

### 3.2 物理 Parquet 列与 `serving.stock_5min` View 输出契约

| 物理文件列 | 物理类型与 Parquet 编码 | 设计样本估算体积 | `serving.stock_5min` View 输出列与语义 |
|---|---|---:|---|
| *(Hive 分区目录)* | `trade_date=YYYY-MM-DD` | `0.00 GiB` | `trade_date` (`DATE NOT NULL`) |
| `ts_code` | `STRING` (`RLE_DICTIONARY`) | `0.04 GiB` | `ts_code` (`VARCHAR NOT NULL`，北交所为 `920xxx.BJ`) |
| `bar_time` | `TIME64(us)` (`RLE_DICTIONARY`) | `0.01 GiB` | `bar_time` (`TIME NOT NULL`，固定 48 槽) |
| `status` | `STRING` (`RLE_DICTIONARY`) | `0.01 GiB` | `status` (`'TRADED'`／`'NO_TRADE'`／`'SUSPENDED'`) |
| `open` | `DOUBLE` (`RLE_DICTIONARY`) | `0.97 GiB` | `open`（桶内 `TRADED` 首个 `open`，无成交为 `NULL`） |
| `high` | `DOUBLE` (`RLE_DICTIONARY`) | `0.93 GiB` | `high`（桶内 `TRADED` 最大 `high`） |
| `low` | `DOUBLE` (`RLE_DICTIONARY`) | `0.93 GiB` | `low`（桶内 `TRADED` 最小 `low`） |
| `close` | `DOUBLE` (`RLE_DICTIONARY`) | `0.96 GiB` | `close`（桶内 `TRADED` 末个 `close`） |
| `non_traded_ref` | `DOUBLE` (`RLE_DICTIONARY`) | `0.01 GiB` | 物理仅在 `status <> 'TRADED'`（含 `'NO_TRADE'` 与 `'SUSPENDED'`）写入桶末 `ref_price`，View 导出 **`reference_price := coalesce(close, non_traded_ref)`** |
| `twap_1m` | `FLOAT32` (`RLE_DICTIONARY`) | `1.39 GiB` | `twap_1m`（桶内 `>=09:30` 非停牌 `ref_price` 均值，`round(..., 4)`；全停牌或含未知参考价为 `NULL`） |
| `volume` | `INT64` (`DELTA_BINARY_PACKED`) | `1.62 GiB` | `volume`（股，48 根总和严格等于 1min 全天总量；非成交／停牌桶为 `0`） |
| `signed_volume` | `INT64` (`RLE_DICTIONARY`) | `1.55 GiB` | `signed_volume`（`up_volume - down_volume`；非成交／停牌桶为 `0`，首笔缺 `pre_close` 基准时传播 `NULL`） |
| `amount` | `DOUBLE` (`BYTE_STREAM_SPLIT`) | `2.09 GiB` | `amount`（元，非成交／停牌桶为 `0`，含 `TRADED + amount IS NULL` 时传播 `NULL`）＋ View 导出 **`vwap := CASE WHEN volume > 0 THEN amount / volume END`** |
| `rv_1m` | `FLOAT32` (`BYTE_STREAM_SPLIT`) | `1.91 GiB` | `rv_1m`（阶段一连续槽的 $\sum r_{1\text{m}}^2$，剥离已存在的 `09:25` 竞价跳空；无资格槽或有资格槽含未知收益时为 `NULL`） |
| `rv_up_1m` | `FLOAT32` (`BYTE_STREAM_SPLIT`) | `1.80 GiB` | `rv_up_1m`（阶段一连续槽的上行半方差 $\sum_{r_{1\text{m}}>0} r_{1\text{m}}^2$；锚点与缺失条件同 `rv_1m`） |
| `hl_order` | `INT8` (`RLE_DICTIONARY`) | `0.23 GiB` | `hl_order`（`high_offset - low_offset` $\in [-4, 4]$，并列极值均取最早出现的槽位 `slot_offset ASC`，一字平盘恒为 `0`；非 `'TRADED'` 为 `NULL`） |
| `traded_bar_cnt` | `UINT8` (`RLE_DICTIONARY`) | `0.07 GiB` | `traded_bar_cnt`（`0..5`，桶内 5 个标准 1min 槽位中 `'TRADED'` 的个数，首桶第 `0` 槽含合并后的 `09:25`；严格满足 `status='TRADED' ⇔ traded_bar_cnt ∈ [1..5]`） |
| **定稿总计** | **16 物理列 → View 18 列** | **`14.52 GiB`（设计估算）** | **实际全量 `14.602432 GiB`，满足 `< 15 GiB` 硬约束** |

`serving.stock_5min` View 固定输出列顺序（共 18 列）：
`ts_code, trade_date, bar_time, status, open, high, low, close, reference_price, vwap, twap_1m, volume, signed_volume, amount, rv_1m, rv_up_1m, hl_order, traded_bar_cnt`。

> **微观边界说明：** 科创板／创业板因供应商 1min OHLC 来自 3 秒快照 `last` 而量额来自累计成交差分，真实 `vwap` 可能略超出 `[low, high]`，不做人工截断。

---

## 4. 存储布局与按日增量同步协议

1. **目录与编码：** `<root>/files/trade_date=YYYY-MM-DD/data.parquet`（默认 `data/stock_5min`），Staging 为 `<root>/staging/`；文件按 `(ts_code, bar_time)` 排序，`compression='zstd'`、`compression_level=9`、`row_group_size=1_048_576`，布局版本常量为 `SERVING_5MIN_DAILY_V1`。
2. **状态表（`storage` schema）：**
   - `storage.stock_5min_config(singleton INTEGER PRIMARY KEY CHECK (singleton = 1), root_path VARCHAR NOT NULL, layout_version VARCHAR NOT NULL, updated_at TIMESTAMPTZ NOT NULL)`
   - `storage.stock_5min_day(trade_date DATE PRIMARY KEY, source_fingerprint VARCHAR NOT NULL, unit_count BIGINT NOT NULL, row_count BIGINT NOT NULL, file_sha256 VARCHAR NOT NULL, updated_at TIMESTAMPTZ NOT NULL)`
   - 单日 `source_fingerprint` 对 `layout_version`、当日 `meta.coverage` 中 `stock_1min` 全部 `PUBLISHED` `(unit_key, publication_id)` 排序列表及当日 `stock_daily` `PUBLISHED` `publication_id`（无则为空标记）计算 SHA-256。实现先对按 `unit_key` 排序、换行分隔的 `unit_key:publication_id` 集合取 SHA-256，再对 `layout_version + 换行 + 集合哈希 + 换行 + 日线 publication_id（无则 NONE）` 取 SHA-256，避免将全部历史 Unit 拉入 Python。规则变更须升级此版本以触发重建。
3. **CLI 协议（`quant-data minute-5min`）：**
   - `sync --db <path> [--root <dir>] [--start-date YYYYMMDD --end-date YYYYMMDD]`：
     - 先确认无活动分钟写入／未闭合冷修复；已有 `stock_5min_config` 时核对 `--root` 一致性（未传则沿用已登记 `root_path`，首次默认 `data/stock_5min`）；
     - 启动时清空 `<root>/staging/` 的上次中断残留；全量扫描 `<root>/files/`，非 `trade_date=YYYY-MM-DD/data.parquet` 格式的文件或目录、非法日期及符号链接立即阻断，不删除不明路径。派生 root 不得与 Canonical 冷目录或权威备份目录重叠；
     - 对比目标日期区间（未指定起止日期时覆盖全部分钟已发布日、已登记 5min 日及合法磁盘孤儿日）的当前 `source_fingerprint` 与 `storage.stock_5min_day`／磁盘文件：指纹缺失/落后、文件缺失、Parquet 元数据不可读/Schema 不符、元数据行数不符均从已发布上游重算覆盖，绝不直接补登遗留文件。合法孤儿若有已发布分钟 Unit 则重算登记，无已发布 Unit 则删除文件并清理空日期目录。指定区间时只处理区间内日期，`status/verify` 仍报告全库差异；
     - 单日读取自动按 `storage.stock_1min_state.cold_cutoff` 路由（冷区直读单日冷 Parquet，热区或热-only 模式读 `canonical.stock_1min_hot`，并按当日 `PUBLISHED` `stock_1min` Unit 精确过滤，防止混入未发布残留）；
     - 上游每个 Unit 的实际行数须与当前 Publication 相符，且仍为完整唯一的 240/242 加可选竞价网格，缺槽不得自行补造。写入 `staging` 临时文件后重读并与计算结果逐行对账：Schema 匹配、`row_count == unit_count * 48`、主键升序唯一、每股恰为 48 个固定桶、逐证券日 `sum(volume)` 与已发布 1min 严格相等、未知 `amount` 按桶传播正确、`0 <= rv_up_1m <= rv_1m`、`abs(signed_volume) <= volume`、`hl_order` 及 `traded_bar_cnt` 值域合法；
     - 根配置先独立提交，确保首次安装中断后仍可定位 root。校验通过后先 fsync 文件，再 `os.replace + fsync` 原子替换单日文件，在事务内更新 `storage.stock_5min_day` 并确保 `serving.stock_5min` View 就绪。View 将文件日期与已登记日期相连，避免未登记孤儿自动进入 SQL 输出；若文件全部清空则安全移除 View，避免空 glob 悬空。文件替换与数据库提交不是同一事务，提交失败由下次 `sync` 按当前上游重算闭合，无独立 recover 框架。
   - `status --db <path>`：只读返回配置、已落盘天数／行数、View 状态、待更新（`stale_or_missing_days`）与孤儿文件摘要。
   - `verify --db <path> [--with-hashes]`：只读全面校验 View 定义与 18 列 Schema、磁盘文件集合与 `storage.stock_5min_day` 一致性、全部已发布 1min 日期的 `source_fingerprint` 是否 `UP_TO_DATE`、逐日行数（`unit_count * 48`）及可选全文件 SHA-256。
   - `sync/status` 对未变日期只读 Parquet 元数据，不扫描完整文件哈希；`verify --with-hashes` 检测元数据和行数未变的内容差异。确认损坏文件后可移走该派生文件，再由 `sync` 重建；不得仅改状态表哈希冒充修复。只读命令不初始化控制表或清理暂存。
4. **并发与备份边界：**
   - `minute-5min sync` 写 `storage.stock_5min_*` 及更新 View 时遵循单库串行维护窗口约定，不与 `ingest`、`dbt build`、`minute-storage` 并发写 `warehouse.duckdb`；外部训练进程只读扫描 `<root>/files/` 时无需连接 DuckDB，单日 `staging -> os.replace` 保证不会暴露半截文件。
   - `<root>` 下的 5min Parquet 为纯确定性 Serving 派生文件，不属于生产权威备份范围，**不写入 `/mnt/d/quant_data_backups/`**；权威库与 `stock_1min` 恢复后，执行 `minute-5min sync` 即可完整重建或同步。

---

## 5. 设计决议记录（2026-12-04 全部闭环确认）

- **M1（已确认）：** 全周期统一按日 Parquet（不设 DuckDB 5min 热表）＋ `serving.stock_5min` 只读 View。
- **M2（已确认）：** 三阶段分层聚合——北交所 `11:30 -> 11:29`、`15:00 -> 14:59` 前置对齐；合入 `09:25` 前计算连续时段 `rv_1m / rv_up_1m` 及逐槽独立定向的 `signed_volume`；`09:25` 合入第 `0` 槽后聚合固定 **48 根／股票日** 包络与计数。
- **M3（已确认）：** 采用 `Python CLI (minute-5min) + storage.stock_5min_* + serving.stock_5min View` 架构，不写入 `meta.*` 七表、不绑定 `dbt build`。
- **M4（已确认）：** 四列全上（`signed_volume`、`twap_1m`、`rv_up_1m`、`hl_order`），冻结为物理 16 列／View 18 列及 `<15 GiB` 历史容量要求；设计样本估算 `14.52 GiB`，正式全量实测 `14.602432 GiB`。
- **M5（已确认）：** 首桶 `09:25` 集合竞价成交量采纳全量归属口径 A——按相对 `pre_close` 涨跌计入首桶 `signed_volume`（缺 `pre_close` 时严格传播 `NULL`，不做静默回退）。
- **M6（本轮确认）：** 保留收益公式，剥离 `09:25` 开盘竞价跳空；无竞价成交则以 `pre_close` 为连续时段初始锚点。
- **M7（本轮确认）：** 三处状态聚合统一优先级；TWAP/RV 资格均在首槽合并前固定，竞价不能使停牌分钟进入统计。
- **M8（本轮确认）：** 清空残留 staging，未知查询路径硬阻断；缺失、过期、元数据异常和合法孤儿全部按当前已发布上游重算或无源删除，不直接补登文件，不新增 recover 框架。
