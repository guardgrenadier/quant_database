# stock_1min：完整分钟研究网格

本文依据[分钟接入提案](../../archive/originals/docs/design/stock_1min_ingestion_proposal.md)及其 2026-11-08／11-18 修订、[分钟质量处置 Spec](../../archive/originals/docs/design/stock_1min_quality_disposition_spec.md)、[本地源契约](../../archive/originals/docs/design/stock_1min_local_parquet_contract.md)和[实现说明](../../archive/originals/docs/design/ingestion_v3.2_implementation.md)，代码基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。这是经确认的 Canonical 派生网格例外，不自动扩展至其他 Dataset。源转换分别由[银河](../sources/galaxy-minute.md)和[本地 Parquet](../sources/local-minute-parquet.md)契约维护，物理布局见[分钟存储](../../specs/minute-storage.md)。

## 输入、依赖和 Scope

输入为显式有效 ASCII `YYYYMMDD` 起止闭区间，拒绝上海未来日期；银河可选择 Scope 内的证券子集，本地 Parquet 是单日文件且不接受证券子集。允许当日不代表数据终态。Publication Unit 为一只股票一个交易日，标识 `ts_code:YYYY-MM-DD`；逻辑记录键 `(ts_code, trade_date, bar_time)`，重复阻断所属 Unit。

固定同库已发布的 `trade_calendar`、`stock_basic`、`bse_mapping`、所需开市日的 `suspend_daily` 和 `stock_daily` 版本；缺所需 Coverage 在 Scope 前阻断，读取与固定在同一快照，准备读取上游和提交前复核。日历明确休市及股票不在 `[list_date, delist_date)` 的范围排除：上市日包含，退市生效日排除，NULL 无已知上界，语义见[股票基础信息](stock_basic.md#退市日期与在市边界2026-12-07-核实并确认)。当前股票快照不构成完整历史 PIT。北交所 Scope 和 Canonical 全历史使用映射后的 `n_code`，银河历史请求可内部路由旧 `o_code`，不创造永久 ID。

退市生效日属于已发布开市日且落在请求区间时，明确登记 `OUT_OF_SCOPE` 和退市原因，不请求银河、不构造停牌或零成交网格，也不产生 Publication。可通过代码子集单独重审该边界日；其他未解析到 membership 的代码仍按原参数规则报错。Scope 仍先检查完整日期依赖，不因本次排除绕过上游门禁；原 FAILED Coverage 与历史 Run 保留，实际完整性应按新 Scope 对照成功 Coverage，不能把旧范围内失败永远计为当前缺口。

开市、在市且状态可确定的股票日进入 `Scope.units`。`S + timing=NULL` 默认全天停牌是本 Dataset 的规则；R 单独不解除，只有同日 R 且日线 `vol>0` 才解除并进入正常请求。没有 R 的正成交冲突为 UNKNOWN／ERROR；无日线的 S＋R 保持全天停牌。全天停牌仍在发布 Scope，由固定事实本地交付完整网格，仅从银河 `request_units` 排除；不能先排除再旁路补行。UNKNOWN 不发布，也不能改成 NO_TRADE 消除缺口。

非全天停牌时，日线正成交而银河空交付、或银河有成交而日线无行／零量均阻断；日线无行或零量、无全天停牌记录且银河也空时不能推断正常无成交，保持未知。稀疏停复牌无个股行不单独证明可交易。银河请求分片和单股单日补取、本地文件来源归属见各源契约；请求失败、未完成、坏值或未知状态不能靠构造网格取得许可。

## 网格和字段

`canonical.stock_1min` 是十列只读逻辑 View：`ts_code`、市场本地 `trade_date`、开始分钟 `bar_time`（TIME）、`status`、`open/high/low/close`、`volume`、`amount`。价格未复权、单位元，volume 为股、amount 为元；逻辑键由 Dataset 验收。沪深连续模板为 09:30–11:29 和 13:00–14:59 共 240 槽位；北交所为 09:30–11:30 和 13:00–15:00 共 242 槽位。09:25 是开盘竞价，只有有竞价成交时附加；不支持半日模板。

| 状态 | 含义与值 |
|---|---|
| `TRADED` | 源交付的成交 bar；OHLC 四项完整、有限、正且 high／low 包住 open／close；volume 为正，amount 为正或按精确政策处置后的 NULL。 |
| `NO_TRADE` | 非停牌且完整交付下无项目定义成交 bar；量额均为 0，OHLC 或均 NULL，或均为可用参考价。它不单独保证连续可撮合。 |
| `SUSPENDED` | 可确定整分钟停牌；OHLC 全 NULL，量额为 0。 |

S 的 timing 支持逗号分隔多段 `H:MM[:SS]-H:MM[:SS]`，原区间必须正向；开始秒向上、结束秒向下取完整分钟，按半开区间排序合并。非法格式、跨日或逆序等阻断受影响 Unit；不足完整分钟不生成停牌槽位，真实成交优先。完整槽位、键、状态、量额及 OHLC 均须统一验收，IN_SCOPE 不发布零行。

构造 NO_TRADE 时的日内参考价以固定版本 `stock_daily.pre_close` 为初值；当日无日线行则初值 NULL，不继承前一 Unit；此后由当日已出现的 TRADED close 向前传播，不用未来价格回填。参考价不存 Canonical，按需由[Serving](../serving/stock_1min_with_reference.md)派生，使用当前已发布日线而非历史固定版本。

银河 09:30 的 OHLC 可能含开盘竞价影响，量额扣除 09:25 后表示连续竞价净量额，二者不是同一组成交；本地源转换不重复执行银河扣减。具体守恒与源标签见各源契约。

银河沪深响应中精确匹配已批准签名的 `15:00` 全天汇总行，按[源转换政策](../sources/galaxy-minute.md#沪深-1500-全天汇总行排除2026-12-07-确认)在 Candidate 构造前受审计排除；Canonical 沪深 240 槽位不变，未匹配的越界行仍阻断。该例外不适用于北交所或本地 Parquet。

## 零成交额质量政策及 U2

对银河普通 K 线，只有最终响应和 Unit COMPLETE、代码／日期／槽位可信、`volume_trade>0` 且能按既有比例精确缩放、`value_trade=0`、OHLC 严格解码且非空有限为正并符合价格关系，且不涉及 925／930 竞价量额扣减时，才按已批准政策将该成交额置 NULL；保留 TRADED、价格和成交量，Raw 不变，按 bar 记录 before／after、原始量额和实际消费响应的证据，随 Publication 保存。缺额、负额、非有限或坏类型、错误身份、不可精确缩放、坏 OHLC 和其他政策外 ERROR 均不能借此放行；需要扣减而金额不可用时阻断。

**U2 待决：** [质量 Spec §3](../../archive/originals/docs/design/stock_1min_quality_disposition_spec.md)排除涉及扣减的情形，而[银河实现 `_zero_amount_unknown`](../../../src/quant_data/sources/galaxy/stock_1min.py)一律排除 09:30；现有测试验证 930 阻断，未找到无 925 且无需扣减的 09:30 零额独立批准或专门测试。须决定该情形是否可按其余严格前提处置；本页不扩大或缩小政策，代码观察不构成新的全面业务禁令。

含任何 `TRADED + amount=NULL` 的股票日，成交量可按规则聚合，但完整日成交额和依赖它的 VWAP 必须为 NULL，不能将 SQL 忽略 NULL 的部分和解释成完整结果。通用前提和档案机制见[质量处置](../../specs/quality-disposition.md)。

合格股票日完整替换并生成 Publication，失败保护旧事实和成功 Coverage；冷修复的外部文件提交与恢复见存储协议。成功表示满足当前源交付和网格验收契约，不证明供应商终态、逐笔权威等价、完整历史或 PIT；运行审计见[Meta](../../specs/meta-audit.md)。
