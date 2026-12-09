# 日常增量运维

本手册整理[2026-11-27 原手册](../archive/originals/docs/operations/daily_incremental_production_runbook.md)的操作顺序；不是调度已启用或无条件生产执行授权。2026-12-01 的当前冷热布局配套恢复点已完成备份完整性、Meta／序列及 D 盘冷副本只读验证，清单为 `VERIFIED`，见[生产状态](../status/production.md)和[单次备份记录](../archive/backups/current-layout-20261201.md)。**首次日常启用的恢复材料门禁已按该单次记录闭合，可以进入下述预检与首次补窗。** 通用备份 CLI、自动轮换、覆盖恢复、异机灾备及恢复后新数据处理仍按[恢复待决材料](../proposals/backup-recovery.md)管理，不写成已完成。每次实际写入仍须具有明确任务授权、维护窗口和固定范围；命令参数见 [CLI 参考](../reference/cli.md)。

## 启用前与补窗

确认目标库、维护窗口、无其他 ingestion／dbt／研究读写及活动 Run，检查 WAL、存储状态、待恢复操作、凭据可用性和宿主容量；不输出凭据。存在未完成冷修复，先按[分钟维护](minute-storage.md) recover，不能先 reconcile。生产任何 ingestion、回填和修复不使用 `--keep-artifacts`。

以已发布 SSE 日历和各 Dataset 的成功 Coverage 逐日／逐 Unit 比较 Scope，计算实际未发布范围；不以 `max(trade_date)` 或字符串 `max(unit_key)` 当作无缺口证明。11-27 基线的日频、分钟尾部和历史失败分别见[日频](../status/daily-gaps.md)、[分钟](../status/minute-gaps.md)；这些是旧快照，执行前须重新计算。

首次补窗按日历、四份快照、停复牌和股票日线、其余日频、逐日分钟、Serving 与验收推进。每个分钟日要求该日历、停复牌、日线以及股票基础和北交所映射均有本批所需成功依赖；普通分钟入口只能写 cutoff 之后。权重单独初始化。历史 FAILED／UNKNOWN 单独管理，不因新尾部完成而消失。

## 开市日主链

原手册使用上海时间开市日 **18:30 后**执行；T 为候选业务日，P1 为已发布日历上的上一开市日，不按自然日减一。18:30 是运维安排，不是供应商终态 SLA。先刷新覆盖目标闭区间的日历；T 若休市，记录 CLOSED_DAY，不把空响应当休市，也不生成日频／分钟 Coverage。

1. 串行刷新完整快照 `stock_basic`、`bse_mapping`、`index_basic`、`index_member_all`。前两项失败阻断分钟；`index_basic` 失败阻断指数日线和权重；行业快照失败阻断本批行业 Serving 验收。独立分支可继续并如实记结局。
2. 依次运行 `suspend_daily`、`stock_daily`、`stock_st`、`daily_basic`、`adj_factor`、`stk_limit`、`index_daily`，稳态请求 P1 至 T 的自然日闭区间。日历须覆盖区间中休市日。停复牌或日线某日失败时，该日分钟不运行；PARTIAL 定位失败 Unit，勿无条件重抓已成功范围。
3. 银河分钟单日单 Run、默认并行 2，先 T 再 P1，两个日期均须在热区。T 失败先处理再决定 P1；P1 失败保留已提交 T，但整批降级。配额、熔断或会话异常停止，不增加并发或无限重启。冷日期走冷修复，跨 cutoff 人工拆分。
4. 主链依赖成功后串行运行 dbt build、`minute-storage status`、`minute-5min sync` 和 `minute-5min verify`；build 同时重建交易状态 Table 并验证两个 View，独立 sync 按当前已发布分钟／日线版本刷新[五分钟 Parquet 与 View](../contracts/serving/stock_5min.md)。日常 sync 省略日期参数以发现历史修订，只重算缺失、过期或文件异常的日期；首次全量构建尚未完成时不能把样本日期就绪当作全库就绪。记录每个 Run ID、目标／成功／失败 Unit、Publication 行数、ERROR／WARNING、行业／复权因子未匹配、复权连续性及市场级同步微调检查结果（口径见[日线研究面板契约](../contracts/serving/stock_daily_panel.md)）、交易状态停牌／限价冲突（见[交易状态契约](../contracts/serving/stock_trading_status.md)）、cutoff、五分钟更新／删除／跳过天数及 `UP_TO_DATE` 状态、dbt 与清理状态；行业或因子 NULL 保留告警，测试失败可能留下新 View／Table。旧成功 Coverage 不能冒充本批刷新成功。历史上游修订后重跑 build 全量刷新交易状态，再 sync 五分钟派生；门禁失败先补齐相应上游，数据测试失败按诊断修复后重建，不假设自动回滚。

上线首周的五个连续开市日，原手册建议另对 P3（按日历向前数第三个开市日）做单日分钟重取，事前保存轻量摘要，事后比较并记录差异与版本。Publication 不保存旧行；未观察到修订也不能宣称 T+3 永远终态。此观察不是永久 P3 策略或已实现调度。T/P1 不能保证更早历史同步。

风险模型已于 2026-12-05 完成[生产全量验收](../archive/implementation-notes/risk-model-production-20261205.md)。上述主链末尾先用 `risk status` 只读检查全库差异，再串行执行 `risk sync` 与 `risk verify`。普通尾部更新及影响范围已明确的修订，日常 sync 省略日期参数以发现历史修订；**若发现大范围历史指纹过期，尤其由完整快照刷新或契约／算法变更触发，先按[风险影响分析与指纹迁移](risk-model.md#历史指纹过期的影响分析与迁移)核实实际影响，不直接启动全历史回填。** 受影响日期限定范围重算，只有证明四表输出不变且文件完整的其他日期，才可按经确认的清单做一次性指纹迁移；无法证明不变的日期保留过期状态或重算。每周加 `verify --with-hashes`。dbt 仅巡检源指纹，不执行矩阵计算；历史缺口和修订立即 WARN，尾部默认宽限两开市日。风险修复及首次逐年构建见[运维手册](risk-model.md)，未新增自动调度。

## 权重延迟轨与周期维护

**2026-12-04 源状态门禁：** 五指数最近已收盘日全部为 `-76 / 0 行`，最新确认可用日期停留在 `2026-09-10`／`09-11`；`2026-10-30` 经过 35 个自然日后仍为空，不能再按约一个月滚动延迟安排补数。当前不得把权重描述为最新日度数据已就绪，应先向银河确认固定覆盖断点和 `-76` 原因，详见[指数权重源可用性状态](../status/index-weight-availability.md)。[2013 年起历史初始化已于 2026-12-06 完成](../archive/implementation-notes/index-weight-production-20261206.md)，但历史上线不代表源已恢复，也不消除中证1000早期 430 个范围内 `-76` 失败 Unit。

`index_weight` 不阻断十三项主链。上述源问题未恢复前，不机械重复近期空日期扫描；恢复后，每周第一个开市日主链结束后，以已发布日历和指数快照选最早可能已到货但无成功 Coverage 的开市日，先试五指数单日，成功后按时间最多五个开市日一批补取。每周另重取最近成功日观察修订，和新缺口分批。空响应或权重异常按契约失败，不借用别日、不发布空版本；连续无进展、权限或熔断异常停止报告，不用固定 T−30 盲扫。

每周 verify 存储、执行 `minute-5min verify --with-hashes`、查看失败证据与容量；每月维护窗口计划冷晋级，原手册建议保留当月和上月热区，目标日有未解决失败先暂停。月度刷新日历至次年末并预览 Meta 留存后按需应用；具体顺序及恢复判别见[分钟维护](minute-storage.md)。这些是人工运维安排，不表示已有自动执行器。

## 完成、故障与恢复边界

原手册 `DAILY_CORE_READY` 要求本批日历、四快照、七项日频 T/P1、分钟 T/P1、dbt 和存储检查成功，异常与 WARNING 已解释，并满足恢复点门禁；首周 P3 和历史分钟缺口另行记录。权重独立记录延迟或就绪。PARTIAL／FAILED 返回非零，查 Run、Unit、Check 和保留证据；不要放宽门禁、清库、用旧版本冒充新成功。确认普通中断进程退出后可按正式审计收尾；冷修复未完成先 recover，身份或提交点不明则保留现场报告。

生产 DuckDB 全文件备份及临时文件只允许 `/mnt/d/quant_data_backups/`，单恢复点轮换时先验证新副本再删除旧副本；发现多份或来源不明停止、不自动删除。历史 2025 年[滚动备份记录](../archive/originals/docs/operations/daily_backfill_2025_validation_20261106.md)中的 WSL 路径仅属当时事实。[年度本地回填脚本](../../scripts/run_local_minute_overnight.py)的复制和核验顺序是特定流程，不能当通用日常备份命令。

2026-12-01 单次恢复点已配套保存数据库、3,338 个活动冷文件及 SHA-256 清单，并完成 D 盘冷副本临时 View 的逐日行数与样本只读验证。数据库内部仍保留原 WSL `cold_root`／View；实际恢复必须按 D 盘 `RESTORE-20261201T212654.md` 配套处理路径和文件集合，不能只打开副本原 View，也不能混入其他时点的冷文件。本次未做覆盖恢复生产、异机演练或恢复后新热数据处理，通用恢复与轮换能力仍待决；这些遗留不撤销本次已验证恢复材料对首次手动补窗的门禁闭合。
