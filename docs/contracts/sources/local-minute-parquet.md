# 本地分钟 Parquet 源转换

依据[本地源转换契约](../../archive/originals/docs/design/stock_1min_local_parquet_contract.md)和历史[文件调查](../../archive/originals/docs/research/historical-parquet-survey-2026-09-29.md)、[零量调查](../../archive/originals/docs/research/historical-minute-zero-volume-2026-10-22.md)、[北交所收盘标签调查](../../archive/originals/docs/research/historical-minute-bj-close-labels-2026-10-22.md)，代码基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。本文描述输入源，不能与[Canonical 冷文件](../../specs/minute-storage.md)格式混同；最终网格由[分钟 Dataset](../datasets/stock_1min.md)维护。

## 输入身份和源列

一个 Run 处理一个交易日、一个只读 `YYYYMMDD.parquet`，起止日期必须相同；映射版本为 `NETDISK_END_MINUTE_V1`。登记路径、大小、SHA-256、行数和版本于 Run params，实际读取时重新核对大小、完整哈希和行数；不产生 HTTP request_attempt。Coverage→Publication→Run 可定位输入身份，但哈希无法恢复后来被覆盖的源文件，也不构成历史文件备份。

必需列为 `code, trade_time, date, open, high, low, close, vol, amount, pre_close, change, pct_chg`；允许并忽略技术列 `__index_level_0__`。缺列、未登记业务列或类型不符阻断文件。`date` 须为目标日的八位日期；`trade_time` 接受 `HH:MM`、`HH:MM:SS` 或完整日期时间，秒必须为 00，完整时间戳日期也须匹配目标。代码严格字符串。量须有限非负整数、单位股，额有限非负、单位元；正量与正额、零量与零额须分别成对，单侧为零是 ERROR。正量 OHLC 必须完整有限为正且满足高低关系；零量价格不进入 Candidate。源 `pre_close/change/pct_chg` 不进入 Canonical，也不能替代固定日线参考价。

## 时间与代码转换

沪深源 09:31–11:30、13:01–15:00 结束标签分别减一分钟；09:30 是开盘竞价 A，正量生成 09:25，显式零量不生成并告警，非全天停牌时完全未报告 A 为 ERROR。源 09:31 是首连续分钟 C：A、C 均正量时，Canonical 09:30 的 open 为 A.open、high／low 为两行极值、close 为 C.close，而量额只取 C；只有 C 正量则取 C；C 零量或缺失时由网格构造状态。本地源已分开竞价，不再次执行银河扣减。

北交所使用固定 [bse_mapping](../datasets/bse_mapping.md)：新代码直接保留，旧代码映射到新代码，同一证券日新旧代码同时出现则阻断，不拼接。09:31–11:30 减一分钟至 09:30–11:29，13:01–14:59 减一分钟至 13:00–14:58；Canonical 11:30 和 14:59 由网格生成。源 15:00／15:01／15:02 恰好一根正量时将其映射为 15:00，其他零量作为占位；多根正量阻断，只有显式零量则不生成成交并告警，非全天停牌时三标签均未报告则阻断。收盘 OHLC 保留源值，不声称纯竞价价格。

北交所 15:03–15:29 零量显式排除、正量阻断；15:30 明确作为网格外盘后记录排除，不并入收盘，按日记录行数、正量行数及量额并告警。全天停牌 Unit 不要求上述开盘和收盘边界行；其源零量占位审计，正量冲突阻断。其他非法时间或无法解释的代码不得静默排除。

## 源行去向与守恒

每条 Raw 行必须恰有一个明确去向：开盘竞价、普通成交、北交所收盘成交、零量占位、全天停牌占位、按已批准原因排除或 REJECTED。`local.row_accounting` 核对总数、未分类和重复分类；REJECTED 的 Unit 不得发布，无法归属的错误阻断整日。可证明非目标品种、规定盘后行及固定基础表能解释的范围外零量占位可明确排除；范围外正量或无法解释身份不能伪装成普通排除。

`local.traded_equivalence` 将已完成代码与时间映射、竞价构造和明确排除后的预期正量九字段，与 Candidate 中 TRADED 的同字段双向 `EXCEPT ALL`，核对值、数量及重复。原始解析或边界选择前提不足时保留根因，不制造连带差异；其他可独立检查的 Unit 仍须检查。Adapter 返回诊断，统一 Validator 决定许可，不直接发布。

已登记 UNKNOWN 且代码、日期可信的 `local.volume_amount` 坏行保留局部 ERROR 和行数，仍为 REJECTED，UNKNOWN 不生成 Candidate／新 Publication；不影响其他合格 Unit 的独立检查。此例外不扩展到未登记代码、错日期或其他源错误。

两组守恒只能证明已有源行的转换去向与正量等价，不能证明源文件本身没有缺行；已接受风险是缺失成交行可能被完整网格构造为 NO_TRADE。边界行未报告、身份不明或状态冲突仍阻断，不为提高覆盖而静默补行。参考价和网格解释分别见[Dataset](../datasets/stock_1min.md)及[Serving](../serving/stock_1min_with_reference.md)。
