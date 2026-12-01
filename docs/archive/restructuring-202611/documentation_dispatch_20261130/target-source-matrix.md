# 目标文档来源矩阵

日期：2026-11-30（Asia/Shanghai）。依据方法 §3 的全部 **54 个目标文件／目录位置**；完整阅读八批 95 份画像后形成，逐批累积记录已吸收。本表用于准备任务，不是最终任务包或目标正文。判断依据与 U1–U4／E1–E3 详见[整体理解](understanding.md)。

## 使用约定与公共来源

- **可**：已有足够材料界定并准备编写任务；不代表本文已独立验证全部规则／批准或可执行生产操作。**部分**：仅列明章节待决／缺证，其余可准备。**可（待决材料）**：能如实编写问题、现状和选择，方案仍未批准。
- 所有 Dataset 编写均须覆盖业务含义、Scope、依赖、请求组织、Publication Unit、记录键、字段／单位／NULL、零行、验收、替换和失败保护。共同行为引用 ingestion／quality-disposition／meta-audit，不复制通用机制。下表各专稿章节与相应 Schema／DDL 共同供给这些维度。
- 原文、画像及机器摘要分别使用；画像只导航。除整体理解明确列为本轮定向核查外，表内代码／测试及附件是**后续编写必须按相关章节核读的材料**，不是本轮已完成复核的声明。测试均未运行，探针原始证据均未访问。
- `D/`＝`docs/design/`，`O/`＝`docs/operations/`，`R/`＝`docs/research/`，`S/`＝`src/quant_data/`，`T/`＝`tests/`；这是路径简写，不是新文档分类。

| 简称 | 固定原文与主要定位 |
|---|---|
| C | [核心架构](../../originals/docs/design/core_design.md) 一至六，尤其职责、概念、数据流、七项保证及末尾留存约定 |
| I | [综合实现](../../originals/docs/design/ingestion_v3.2_implementation.md)：一代码地图，二控制模型，三接口，四流程／事务，五 Dataset，六 Meta，七产物，八运行，九边界，十 Serving |
| M | [Meta Spec](../../originals/docs/design/meta_audit_lifecycle_spec.md)：§2 收尾，§3 检查前提，§4–5 留存，§6–7 实施／维护 |
| Q | [通用质量 Spec](../../originals/docs/design/ingestion_quality_disposition_spec.md)：§1–6 机制／模型，§7 日频政策，§8–11 消费／留档／验收，§12／14 历史证据 |
| Min | [分钟提案](../../originals/docs/design/stock_1min_ingestion_proposal.md)：开头 11-08／11-18 修订，§3–5／7.4／9 Dataset，§2／6／7.1–7.3／8 源与运行，§10 决议，§11／13／11-17 追加验收 |
| L | [本地分钟契约](../../originals/docs/design/stock_1min_local_parquet_contract.md)：§1–5 源转换，§6 网格／参考价，§7 守恒，§8 审计，§9 风险，§10 历史 |
| MQ | [分钟质量 Spec](../../originals/docs/design/stock_1min_quality_disposition_spec.md)：§3 精确前提，§4 最终语义，§5 留档，§6 聚合，§7–9 验收 |
| S | [冷热存储 Spec](../../originals/docs/design/stock_1min_cold_hot_storage_spec.md)：§1–4 布局／文件，§5 接口，§6 晋级／修复／recover，§7 验证，§8 代码，§9 迁移 |
| X | [首次迁移 Spec](../../originals/docs/design/stock_1min_cold_hot_migration_spec.md)：§2–6 标准流程，§7 一次性 REDUCED、安装和后续更新 |
| H | [冷热手册](../../originals/docs/operations/stock_1min_cold_hot_runbook.md)：§1–5 常规操作，§6–8 迁移／切换／清理 |
| B | [每日增量手册](../../originals/docs/operations/daily_incremental_production_runbook.md)：§1–4 启用／次序，§5 首周观察，§7 权重延迟，§8 维护，§9 恢复点，§10–11 故障／完成 |
| DG | [非分钟状态](../../../../data/reports/daily_gap_status_20261127/README.md)，快照 2026-11-27 11:35:05+08:00；附件同目录 |
| MG | [分钟状态正文](../../originals/data/reports/minute_gap_status_20261125/README.md)，已更新至 2026-11-27 11:08:23+08:00；[最新附件入口](../../../../data/reports/minute_gap_status_20261127/README.md)与旧附件分开 |
| G | Git 固定历史版本 `6c100266ad7ec932b5363465bd43ad9666a332a4`（删除提交 32e2278 的父版本）：`R/tushare-official-stock-suspend-2026-10-13.md` §1–6、`R/tushare-official-trade-calendar-2026-10-16.md` §1–4 及该日日历 summary JSON；用 `git show <版本>:<完整路径>` 读取，当前工作树没有这些文件 |

## 入口与协作（6 项）

| 目标路径／职责 | 主要原文与定位 | 补充／必要证据 | 维护与引用边界 | 问题与准备状态 |
|---|---|---|---|---|
| `README.md`：项目入口 | 根 README 开头、环境与接口探查；C 一、五 | pyproject.toml、uv.lock、I 八；各正式入口与 CLI 声明 | 定位、能力、环境、最小使用和导航；契约／命令全集／状态数字转引用 | **可**。旧生产准备／回填段按时点拆出；不沿用旧库或演示文件存在性陈述。 |
| `AGENTS.md`：AI 协作约束 | AGENTS 全文，决策权限／实现原则／每轮工作方式／生产备份边界 | 方法 §1、§6 仅作本轮执行背景 | 保留原协作权限和 D 盘全库备份硬边界；操作细节引用手册 | **可**，沿用约束；本轮未提出更改。历史专项例外不得扩权。 |
| `docs/README.md`：文档总入口 | 方法 §3 的地位／职责；根 README 原导航；全矩阵 | 历史 campaign 分组及四条缺失引用处理 | 定义阅读路径、地位和完整导航；不另维护规则正文 | **可**。旧断链与待生成目标区分，正式切换时再验链接；重构工作材料退出日常入口。 |
| `docs/CONTRIBUTING.md`：开发维护指南 | D/dataset_onboarding_checklist.md 清单及表后；AGENTS；I 七–九 | T/fixtures/README.md；O/daily_backfill_validation_tuning_20261110.md「实测与可复用经验」；2025_failure_repair §6 OOM 案例 | 接入确认项、真实证据、必要验证和文档维护；契约／签名引用各专页 | **可**。生产禁 keep-artifacts，受控独立库 walkthrough 可用；开发专用门禁仍 TODO，不宣称已拦截。 |
| `dbt/README.md`：就地使用入口 | dbt/README「环境与运行」「View 与测试边界」；日线行业专稿 §3–4 | dbt/dbt_project.yml、profiles.yml、models/schema.yml、macros/require_published_industry_sources.sql；T/test_dbt_serving.py | 环境、命令、产物和构建顺序；两模型语义引用 Serving 契约 | **可**。View 先创建后测试，失败不保证回滚；历史演示库／产物删除情况转历史，不当可用环境。 |
| `tests/fixtures/README.md`：测试资产说明 | 同路径全文，分组目录表及文末边界 | T/fixtures/SHA256SUMS；引用夹具的八个测试模块及 T/test_ingestion.py 旧 walkthrough | 固定真实样本来源、范围、哈希和缺失处理；研究历史只作来源引用 | **可**。48 文件是原文记录，未重验字节；旧 stock_basic walkthrough 不属于该组，既有跳过不写成恢复。 |

## 架构与机制（6 项）

| 目标路径／职责 | 主要原文与定位 | 补充／必要证据 | 维护与引用边界 | 问题与准备状态 |
|---|---|---|---|---|
| `docs/architecture/overview.md`：职责与 invariant | C 全文，一至六及末尾追溯期限 | I 一至四；Q §2–5；S §1–2；旧 V3.1.1 第十／十三及归档附录 | 术语、职责、总体流与保证；机制、签名、字段、部署数字均引用专页 | **可**。分钟网格及冷热是限定例外；不把供应商完整性、PIT、永久原响应重放写成保证。不裁决 U1／U2。 |
| `docs/specs/ingestion.md`：获取至发布机制 | I 二至四；C 三、四、六；Q §4–5／9–11 | M §3 的通用前提原则；Min §10 #24／27；S §5–6；S/core/{deps,runner,validation,publisher}.py 与 T/test_ingestion.py | pin／Scope／prepare／统一许可／复核／替换／失败；源检查条件、Dataset 政策、文件协议分别引用 | **可**。合格集合一次事务；UNKNOWN 局部归因与全局影响、无 Candidate／合法空集分开；冷文件事务例外引用存储。 |
| `docs/specs/meta-audit.md`：对象、状态与证据生命周期 | M §2／4–5／7；I 六–七；Q §9–10 | S/core/{audit,maintenance}.py、meta.sql；T/test_meta_lifecycle.py；O/ingestion_performance_optimization_20261106.md「审计关联」 | Meta 关系、Run／Unit 结局、收尾、留存顺序；检查原则引用 ingestion、银河条件引用源契约 | **可**。归档从 Run 结束计时；Publication dispositions 长期不等于原响应永久；不把首轮银河修改当通用审计功能。 |
| `docs/specs/quality-disposition.md`：受控处置机制 | Q §2–6／8–11；C 四、六 | MQ §2／5；S/sources/disposition.py、core/publisher.py、core/meta.sql；相关处置测试 | 精确政策前提、原值留痕、最终许可、原子留档／失败；字段政策引用对应 Dataset | **可**（机制）。Q §7 专属政策迁往契约，U1 不在此重写为统一禁令；历史生产启用状态转状态／历史。 |
| `docs/specs/minute-storage.md`：物理协议 | S §1–7；I 四的冷发布说明 | H §1／3–5；X §3 标准门禁及 §7 限定例外；S/datasets/stock_1min_storage.py／.sql；T/test_stock_1min_storage.py | 逻辑 View、冷热分界、九列日文件、晋级、冷修复、日志／recover；Dataset／源／Serving／操作及灾备分别引用 | **可**。cutoff 不保证 Unit 全覆盖；晋级无新版本，修复有新版本；常规 verify 不替代全字段迁移门禁。完整灾备仍外置待决。 |
| `docs/specs/source-runtime.md`：当前源运行机制 | I §5.2／六–七；Min §7.1–7.2、§10 #7／8／28、§13；权重专稿 §2／4 | S/sources/tushare/client.py、galaxy/{client,worker}.py；T/test_galaxy_client.py；O/ingestion_performance_optimization_20261106.md 配额段及 2024_validation「全年指数、限流与定向恢复」；银河接口／性能研究 | 通信、有限重试、硬超时、worker／会话替换、熔断、请求证据；Dataset 分页／请求业务组织由契约维护 | **可**。明确已记录确认约束、代码默认、账户时点及实验建议；0.13／sw_daily 0.35 秒与 stock_basic 等 1.3 秒不得混用，不声称最新供应商配额。 |

## Dataset 契约（14 项）

本节 `S/datasets/<name>.py／.sql` 及相应 `S/sources/` 文件为字段和转换的必要核读点；它们不能单凭实现覆盖规范。每行补充材料中机器摘要均为历史派生证据，不是原响应或全历史保证。

| 目标路径／职责 | 主要原文与定位 | 补充／必要证据 | 维护与引用边界 | 问题与准备状态 |
|---|---|---|---|---|
| `docs/contracts/datasets/stock_basic.md`：完整证券快照 | I §5.1–5.3；根 README「股票基本信息」对应 Ingestion | G 股票／停牌探查 §3／5–6；R/tushare-official-probe-summary-2026-10-13.json；S/datasets/stock_basic.py／.sql、sources/tushare/stock_basic.py；T/test_ingestion.py | 五状态三市场、身份／属性、完整快照及非 PIT；通用阶段／Client 引用 Spec | **可**。缺独立现存专稿已由 I＋Git 研究补足；旧研究数量突变告警／分页建议不是已实现能力，旧真实 walkthrough 仍缺。 |
| `docs/contracts/datasets/trade_calendar.md`：SSE 自然日日历 | I §5.4；根 README 对应 Ingestion | G 日历报告 §1–4＋10 请求摘要；S/datasets/trade_calendar.py／.sql、sources/tushare/trade_calendar.py；T/test_trade_calendar.py | 每自然日一行、开闭市、缺日／空交付；共同日历是项目选择，不造 SZSE／BSE 行 | **可**。历史正文和摘要可从固定 Git 版本读，未恢复工作树；样本 SSE/SZSE 一致不能证明全历史三市场一致。 |
| `docs/contracts/datasets/suspend_daily.md`：稀疏停复牌记录 | I §5.5；根 README 对应 Ingestion | G 股票／停牌探查 §4–6；S/datasets/suspend_daily.py／.sql、sources/tushare/suspend_daily.py；T/test_suspend_daily.py；十九只／第一轮研究结论 | S/R、timing 原文、整日集合、合法空日及持续状态边界；分钟状态解释引用分钟契约，改进引用提案 | **可**。独立 ingestion-validation 引用仍缺；当前契约有 I／代码／测试支撑，历史真实运行详情不能补造。U4 不阻当前章节。 |
| `docs/contracts/datasets/stock_st.md`：全市场日名单 | D/stock_st_ingestion_proposal.md §1–3 | I §5.6；R/tushare-official-st-index-2026-10-20.md §3、stock-st-ingestion-summary-2026-10-21.json；S/datasets/stock_st.py／.sql、sources/tushare/stock_st.py；T/test_stock_st.py | 日名单、历史名称、2000 日期边界、非空验收；通用流程引用 | **可**。开市日空集阻断是项目政策，不宣称每天必有 ST；COMPLETE 与非空失败可并存。 |
| `docs/contracts/datasets/index_basic.md`：目标指数快照 | D/index_basic_ingestion_proposal.md §1–4 | I §5.7；R/index-basic-simple-summary-2026-10-22.json，早版 index-basic-ingestion-summary-2026-10-21.json 只作版本对照；S 对应 Dataset／DDL／Tushare Adapter；T/test_index_basic.py | 24 宽基＋类别／发布方申万集合、开放属性、触顶处理；消费时 universe 引用此页 | **可**。793 是当时快照数；旧 12,599 行方案已替代，不恢复分类关联／全量分页或假称申万各层完整。 |
| `docs/contracts/datasets/index_member_all.md`：完整行业归属快照 | D/index_member_all_ingestion_proposal.md §1–5.1 | I §5.12；R/index-member-all-ingestion-summary-2026-11-02.json；S 对应 Dataset／DDL／Adapter；T/test_index_member_all.py | Y＋N、键、闭区间、断档允许／重叠阻断；Serving join 引用此语义 | **可**。2,006 对样本支持项目端点选择，非官方全文保证；分页／Y N 无远端同一时点令牌，非 PIT。 |
| `docs/contracts/datasets/bse_mapping.md`：北交所代码映射 | D/bse_mapping_ingestion_proposal.md §1–3 | Min §5／6、§10 #4／6／25；S 对应 Dataset／DDL／Tushare Adapter；T/test_bse_mapping.py；§4–5 验收仅作证据范围 | 双键唯一、非空完整快照、交付上限；历史请求路由归银河源，最终分钟身份归分钟契约 | **可**。旧探查 JSON 缺失不等于后来 CLI 没验收；上限触顶须重新确认，不能自动分页或新增永久证券 ID。 |
| `docs/contracts/datasets/stock_daily.md`：未复权日集合 | D/stock_daily_ingestion_proposal.md 开头、§1–3／5；Q §7 对应行 | I §5.8；R/daily-ingestion-summary-2026-10-22.json（与指数早期验收共享）；S/datasets/{stock_daily,daily}.py、stock_daily.sql、sources/tushare/stock_daily.py；T/test_daily.py | 全市场日 Unit、行情六必填、三个参考字段的精确源 NULL 政策、单位及个股缺行；共用机制引用 | **可**。不按当前股票表补历史行或由个股无行判断停牌；政策不按 .BJ 硬编码，日行情价格量额与分钟单位分开。 |
| `docs/contracts/datasets/daily_basic.md`：每日指标 | D/daily_basic_ingestion_proposal.md 开头及 §2–5；Q §7 对应行 | I §5.10；R/daily-basic-{onboarding,ingestion}-summary-2026-10-30.json；S 对应 Dataset／DDL／Adapter；T/test_daily_basic.py | 指标单位、可空／有符号值、关系告警、close 源 NULL 政策；quality Spec 只引用机制 | **可**。§3 旧 close 必填与明确修订分时说明；不接入旧 limit_status 建议，不把缺列／非法值当合法 NULL。 |
| `docs/contracts/datasets/adj_factor.md`：原始复权因子 | D/adj_factor_ingestion_proposal.md §1／3–5 | I §5.11；R/adj-factor-{onboarding,ingestion}-summary-2026-10-30.json；S 对应 Dataset／DDL／Adapter；T/test_adj_factor.py；官方 10-14 研究 §3.2 只作旧认识对照 | 正有限原始因子、日集合、允许回落、显式修订与消费边界；复权计算引用指南 | **可**。前复权基准变化不证明原始因子已改写；不设单调门禁、不填 1，不声明供应商永不修订。 |
| `docs/contracts/datasets/stk_limit.md`：涨跌停源价格 | D/stk_limit_ingestion_proposal.md 开头、§2–3／5；Q §7 | I §5.9；R/stk-limit-{onboarding,ingestion}-summary-2026-10-29.json；S/datasets/stk_limit.py／.sql、sources/tushare/stk_limit.py；T/test_stk_limit.py 的普通 NULL／0 和三零处置测试（本轮静态查） | 全市场日集合、源昨收、价格原币口径、NULL／零及精确三零组；不输出无限制或可交易性结论 | **部分，U1**。字段可空与 ERROR／WARNING 的宽泛表述有直接冲突；Scope／分页／替换等章节材料充分。不可用代码替代用户裁决。 |
| `docs/contracts/datasets/index_daily.md`：固定 universe 代码日 | D/index_daily_ingestion_proposal.md §2–4／6／8 | I §5.8；R/index-daily-batch-summary-2026-10-22.json＋共享 daily-ingestion 摘要；S/datasets/index_daily.py／.sql、sources/tushare/index_daily.py；T/test_daily.py | 代码日 Unit、两源单位／结构 NULL、批次与替换粒度、合法空发布；Client 运行引用 runtime | **可**。申万请求超集合法行审计排除，非法行不可借筛选隐藏；零行仅供应商本次未报告，不证明实有行情。 |
| `docs/contracts/datasets/index_weight.md`：支持指数代码日权重 | D/index_weight_ingestion_proposal.md §1–3 | I §5.13；R/index-weight-ingestion-summary-2026-11-02.json；银河接口总探查多日范围反例；S 对应 Dataset／DDL、sources/galaxy/index_weight.py；T/test_index_weight.py | 五指数、单指数单日、非空完整交付、权重单位及检查；延迟更新算法引用 daily-incremental | **可**。单日验收非全历史；旧空响应与 5 失败不证明当前不可取，不引用 Tushare 月权重充当当前银河契约。 |
| `docs/contracts/datasets/stock_1min.md`：最终分钟研究网格 | Min 开头、§3–5／7.4／9／§10 #2–6／11–22／26／29；MQ §3–6；L §6／9 | I 六的分钟补充；S/datasets/stock_1min.py／.sql、sources/stock_1min_common.py；T/test_stock_1min.py、test_local_stock_1min.py；银河 NULL helper 与边界用例本轮静态查 | Scope／请求子集、五类依赖、240／242 网格、状态、键、量额与专属政策；两源转换／存储／Serving 只引用 | **部分，U2**。普通非 09:30 K 线政策、需扣减 09:30 阻断明确；无须扣减 09:30 范围待澄清。半日模板、PIT／历史状态扩模不补设计。 |

## 分钟源与 Serving（4 项）

| 目标路径／职责 | 主要原文与定位 | 补充／必要证据 | 维护与引用边界 | 问题与准备状态 |
|---|---|---|---|---|
| `docs/contracts/sources/galaxy-minute.md`：银河交付到 Candidate | Min §2／6／7.1／7.3／8、11-17 追加；M §3 银河前提表；MQ §3–5 | D/bse_mapping_ingestion_proposal.md §1；O/stock_1min_2013_2025_gap_report_20261116.md §5.3／12；银河北交所、竞价、历史身份、preclose 研究；S/sources/galaxy/stock_1min.py；T/test_stock_1min.py、test_historical_security_identity.py | 缩放／开始标签、925 锚点、930 精确守恒及混合组成、历史请求代码、原始行去向、源检查前提；最终状态／质量政策引用 Dataset，通信引用 runtime | **部分，U2**，仅无须扣减 09:30 的政策适用边界。历史不可得只按底层确认状态降级，当前意外缺席仍阻断；不借旧研究把空交付变全 NO_TRADE。 |
| `docs/contracts/sources/local-minute-parquet.md`：本地文件到 Candidate | L §1–5／7–9，尤其 §2.1、§3.2–3.3、§5.2–5.3、§7.1–7.2 | historical-parquet-survey、historical-minute-zero-volume、historical-minute-bj-close-labels 研究；S/sources/local/stock_1min.py；T/test_local_stock_1min.py | 一 Run 一日一文件身份、源列、结束标签、沪深北竞价／盘后、代码映射及两组守恒；网格／参考价／物理文件格式引用其他三层 | **可**。源 Parquet 与 Canonical 冷文件是不同契约；守恒不证明源无漏行，文件被覆盖后仅哈希不能重建。UNKNOWN 特定量额隔离不等于准许发布 UNKNOWN。 |
| `docs/contracts/serving/stock_daily_with_sw_industry.md`：日线行业输出 | D/stock_daily_sw_industry_serving.md §1–3；D/index_member_all_ingestion_proposal.md §5–5.1；dbt/README「模型契约」 | I 十；dbt/models/stock_daily_with_sw_industry.sql、schema.yml、宏和 dbt/tests 两 SQL；T/test_dbt_serving.py；O/daily_backfill_rebuilt_resume_20261110.md「等价Serving实现调整」 | 输入／输出粒度、闭区间匹配、未匹配 NULL/WARN、重复阻断、构建门禁、非 PIT；基础行业区间规则引用 Dataset | **可**。构建非原子、无 Serving Publication；各年度未匹配 CSV 仅作有范围消费证据，不证明原因或当前全量缺口。 |
| `docs/contracts/serving/stock_1min_with_reference.md`：分钟参考价输出 | Min §4／7.4／§10 #18／26 及 11-08 修订；L §6.3；dbt/README 模型契约；I 十 | dbt/models/stock_1min_with_reference.sql（本轮已看）、dbt/models/schema.yml；T/test_dbt_serving.py；S §4.4 查询裁剪 | 日线 pre_close 初值、TRADED close 日内前填、NULL、当前发布版本与查询成本；最终网格和量额引用 Dataset | **可**。不跨日继承、不把快照 pre_close 误当昨日原 close；当前日线修订会影响参考价，不追溯固定历史日线版本，Canonical 不重新物化该列。 |

## 接口参考与研究使用（3 项）

| 目标路径／职责 | 主要原文与定位 | 补充／必要证据 | 维护与引用边界 | 问题与准备状态 |
|---|---|---|---|---|
| `docs/reference/ingestion-interfaces.md`：签名与代码地图 | I 一至三；Min §10 #24／27、§12–13；S §5／8 | S/core/models.py（本轮已核 request_units、dependencies、prepare）；core/{deps,runner,validation,publisher}.py、S/datasets/stock_1min_storage.py；T/test_ingestion.py、test_stock_1min_storage.py | 控制模型、Protocol、阶段 I/O、write_table 可选回退、publish_fn 注入及调用边界；责任／保证／文件提交协议引用架构和 Spec | **可**。补回分钟提案贡献；本轮不新增接口。write_table 当前为可选属性约定，不凭文档新增 Protocol 必填字段；frozen 不等于深不可变。 |
| `docs/reference/cli.md`：正式命令参数 | I 八、七；根 README 各 CLI 段；M §7；H §1–5；B §4／8／10 | S/__main__.py 解析器／分支（本轮静态查参数声明）、客户端读取环境变量位置；T/test_ingestion.py、test_meta_lifecycle.py、test_stock_1min_storage.py 及各 Dataset CLI 用例 | ingest／meta／minute-storage 的参数、环境、默认、输出／退出与限制；步骤引用运维，临时脚本随 campaign | **可**。不发明通用备份 CLI 或调度器；keep-artifacts 实现可接受参数与生产政策禁用分开。完整环境变量／退出细节由编写者核分支，不只抄示例。 |
| `docs/guides/data-usage.md`：研究消费方法 | C 三、六；根 README 查询／dbt 段；dbt/README 模型契约；DG「合法空发布」「质量记录」；MG 开头／量额说明 | 两 Serving SQL、MQ §6、Q §8、Min §4／7.4、L §9、adj_factor 专稿 §1／5；状态附件仅作注明时点的例子 | Canonical／Serving 查询、Coverage 解释、分钟状态、未知聚合、修订与非 PIT；规则只引用契约，示例不新增推断 | **部分，U1／U2**：仅涨跌停特例及无须扣减 09:30 的边界例子待决；其余指南可准备，不能用 SQL SUM 默认忽略 NULL 冒充全日成交额。 |

## 运维与当前状态（5 项）

| 目标路径／职责 | 主要原文与定位 | 补充／必要证据 | 维护与引用边界 | 问题与准备状态 |
|---|---|---|---|---|
| `docs/operations/daily-incremental.md`：日常执行编排 | B §1–8／10–11；AGENTS 生产备份边界；§2.3／9 仅作恢复前提／缺口 | DG／MG；H；O/daily_backfill_2025_validation_20261106.md「唯一滚动备份／最终状态」；scripts/run_local_minute_overnight.py 仅供后续核复制顺序 | Coverage 补窗、依赖次序、T/P1／首周 P3、权重延迟、验收／故障；参数和业务语义引用专页，状态移 status | **部分，U3／E2**。非恢复章节材料足；完整恢复点建立／验证和正式启用步骤无完整方案，不宣称可上线。18:30 等既有运维口径按来源表述，不作为供应商终态 SLA。 |
| `docs/operations/minute-storage.md`：常规冷维护 | H §1–5；S §6–8 | B §4／8／10；O/stock_1min_cold_amount_repair_20261126.md「故障恢复测试」；S/datasets/stock_1min_storage.py、S/__main__.py；T/test_stock_1min_storage.py | 维护窗口、status／verify、plan／promote、repair／recover 顺序及拒绝条件；机制引用 Spec，首次迁移引用历史，灾备引用提案 | **可**。先 recover 后 reconcile；操作 staging 的用途和长期备份区分。REDUCED 不变成常规命令捷径；无完整灾备不妨碍描述现有维护能力。 |
| `docs/status/production.md`：部署／启用／系统风险 | MG「冷热切换和 amount 修复」「恢复点与清理后状态」；B §2.1–2.3／9；H §7–8；X §7 | 冷 amount 修复报告；根 README 旧生产准备仅作历史；O/warehouse_backup_restore_20261103.md「当前边界」 | 有时间戳的部署、启用阻碍、恢复材料和风险；操作／灾备设计／数据缺口细项引用专页 | **可**，只整理现有时点。REDUCED 未抽样风险、旧备份落后和已删 D 冷副本明确；不拼成 11-30 实物现状或已启用自动调度。 |
| `docs/status/daily-gaps.md`：非分钟状态 | DG 全文，特别覆盖／尾部／211 恢复／处置／权重／快照；同目录 7 附件 | 11-12 失败总表及 3 附件、Q 历史章节、年度 campaign 作旧基线 | 13 Dataset 按各自粒度、业务截止、当前失败、未执行、未知字段及新鲜度；方法／政策引用专页 | **可**。快照截至已收盘 11-26，11-27 另列；211 已发布不等于未知字段恢复，5 权重失败的 10 原响应路径缺失保留说明。不重算新时点。 |
| `docs/status/minute-gaps.md`：分钟状态 | MG 全文＋11-27 目录的 summary／current_unresolved_units／gaps_by_day／gaps_by_security 四附件 | 11-25 旧 13 附件及补看的脚本／日志只作历史；O/stock_1min_2013_2025_gap_report_20261116.md §15、stock_1min_2025_failure_repair.md＋基线、stock_1min_cold_amount_repair_20261126.md | 股票日互斥分类、尾部、质量残余、当前与历史修复；源与政策、系统恢复风险引用其他目标 | **可**。13,214＝13,174 FAILED＋40 UNKNOWN 是原报告快照；130 个旧 NOT NULL 文本有独立源错误，不当纯物理阻断；37 NULL bar 非完整真值。 |

## 待决方案与历史决策（8 项）

六 ADR 的发生时期与补写日期分开；“原文记载已确认”与找到原会话批准分开。以下文件名是方法已定主题，不意味着理由已全部有证。

| 目标路径／职责 | 主要原文与定位 | 补充／必要证据 | 维护与引用边界 | 问题与准备状态 |
|---|---|---|---|---|
| `docs/proposals/suspend-daily-quality.md`：待评审改进 | D/suspend_daily_quality_improvement_todo.md §1–7；R/suspension-daily-quality-round1-2026-11-17.md「结论／如何使用」 | R/p1-listing-status-gap-investigation-2026-11-04.md＋JSON；historical-minute-zero-volume 停牌对照；Min §5；scripts/compare_suspension_round1.py（本轮已核固定 JSON 依赖）及 T/test_suspension_round1.py | 问题、诊断／门禁／历史状态选项、依赖及粒度影响；当前已确认冲突边界引用契约，详细实验归研究 | **可（待决材料），U4**。13 个明确 0 与 27 空结果不混合，缺银河不是 0；公告撤销正量竞价是反例。不得提前接入新依赖或硬编码十九只。 |
| `docs/proposals/backup-recovery.md`：待决恢复设计材料 | S §1／6／9；X §4／7；H §7–8；B §2.3／9；MG 恢复点段 | AGENTS；O/warehouse_backup_restore_20261103.md「临时恢复／当前边界」；冷 amount 修复「恢复产物」 | 已有材料、失效材料、缺少的一致恢复要素和待确认选择；现行备份硬约束引用 AGENTS／运维，不宣布完整能力 | **可（待决材料），U3／E2**。足以写问题清单；完整执行方案、恢复热写入后的回滚与当前布局演练无充分来源，保留待设计。 |
| `docs/decisions/0001-unified-validation-publication.md`：统一验收选择 | C 二至四、六；I 二至四；旧 V3.1.1 第七至十／十三、归档对应附录 | Dataset 接入清单的获取／验收区分；Q §5 对最终许可的延续；代码仅证当前行为 | 前后职责差异、有出处的统一许可原则及权衡；现行规则引用 ingestion／architecture | **部分，E1**。行为及对照可写，最初讨论／完整历史动机未找到；不把当前职责解释伪作当时批准理由。 |
| `docs/decisions/0002-publication-unit-granularity.md`：Unit 选择 | C 三；stock_daily 专稿 §2／5；index_daily 专稿 §2–4／6／8 | I §5；日历、快照、行业、权重、分钟专稿各 Scope／Unit 条款 | 按 Dataset 对照 Unit 及请求批次变化的明确记录；字段和当前请求细节引用契约 | **可**。说明自然日／交易日／代码日／股票日／快照粒度；各选择理由以有出处为限，无记载的不补故事。 |
| `docs/decisions/0003-minute-research-grid.md`：网格选择与例外 | Min §1／4／§10 #2／15–21／26；L §9 | D/stock_1min_snapshot_reserve.md 开头／§6；R/snapshot-minute-{reconstruction,boundaries}-2026-10-23.md 开头与方案边界；竞价研究 | 单份完整网格选择、明确空间／消费理由、已接受漏源风险与撤销路线；当前构造引用 Dataset | **可**。放弃／撤销不等于未发生研究；候选快照 Schema／零成交认证未冻结，不带入当前契约。 |
| `docs/decisions/0004-canonical-storage-and-reference-view.md`：物理键／时间／参考价调整 | Min 开头 11-08、§4；I 开头 11-08、十 | O/daily_backfill_rebuilt_resume_20261110.md 基线／等价 SQL；historical_backfill_plan 对旧 ART 容量估算失效说明；dbt/README；DDL／Serving SQL | 已记录调整及重建约束、事实与查询派生的分工；当前类型／存储引用契约／Spec | **部分，E1**。前后状态有来源，但 TIME 等各项原始取舍理由不齐；不得凭容量相关性推定全部动机，不把物理键取消写成逻辑唯一性取消。 |
| `docs/decisions/0005-audited-quality-disposition.md`：精确处置取舍 | Q §1–6／12／14；MQ §1–6；daily_yearly_backfill_plan 文首授权更新 | 2022_validation「异常与恢复前问题」、2014／2015 stk_limit_stop 的逐次授权、rebuilt_resume「新硬错误」；DG 211 恢复；冷 amount 修复 | 延期仍失败到受控留档发布的演变、不估值／不删行／唯一许可取舍；当前字段政策引用 Dataset | **可**写有据的共性决策；U1／U2 的未决细界只能记录争点，不能在 ADR 裁决。生产启用范围与独立库验收分开。 |
| `docs/decisions/0006-minute-cold-hot-storage.md`：冷热选择与代价 | S §1–2／6／9；X §3／7；H §6–8 | storage_usage_20261113 报告方法／容量；MG 恢复风险；cold_amount_repair 机制验证；迁移代码／测试只作实现证据 | 空间选择、外部文件一致性代价、限定 REDUCED 及恢复边界；现行协议引用 Spec，生产材料引用 status | **可**写已记载选择和风险。未抽样同数异值不能称已排除；完整灾备保持 U3，REDUCED 不改常规门禁。 |

## 历史与证据位置（8 项）

归档文件名未定的，以下按主题／campaign 分组；不是搬迁顺序或已批准的最终文件命名。后续任务须保留原路径／版本、相对链接和附件内容身份，不拆散运行时引用。本轮未搬迁。

| 目标路径／职责 | 主要原文与定位 | 补充／必要证据 | 维护与引用边界 | 问题与准备状态 |
|---|---|---|---|---|
| `docs/archive/README.md`：历史导航 | 下列 campaign／主题分组；现有 README「旧项目归档」「日频回填状态」 | 索引作覆盖导航；Git G 的删除／原始版本与旧新映射 | 主题、时期、原路径／版本和证据局限；当前规则／状态链接目标页 | **可**。历史清单与初始输入核对；四缺失引用分别标 Git 可读／尚未找到，不当全部已恢复。 |
| `docs/archive/backfills/`：计划至验收 | 下表 BF1–BF5 的完整计划、停止、交接及验收正文；各文件开头范围、延期／逐月表和文末验收 | 成组行业 CSV、不可变 2025 基线、被引用本地控制／probe 路径（仅登记） | 保存授权演变、执行结局与验证范围；当前状态／政策由 status／契约维护 | **可**，具体归档文件名待映射。SCANNED_WITH_GAPS、日 Run PARTIAL、协调暂停、缺证据不得改成完整成功。 |
| `docs/archive/migrations/`：首次迁移／安装／清理 | X §2–7；H §6–8；cold_amount_repair 的恢复产物段；README 旧分钟清理 | scripts/migrate_stock_1min_cold_hot.py、T/test_stock_1min_migration.py；原文所列迁移报告／清理 JSON 仅登记，未查实物 | 全字段标准、一次性 REDUCED、实际安装／搬迁／删除和当时恢复点；常规操作引用 minute-storage | **可**。归档主题名待定；清理授权只按原文指定对象，D 冷副本已删不再作恢复指引，测试故障注入不说成生产注入。 |
| `docs/archive/research/`：研究及成组证据 | 下表 R1–R6 正文和各画像对应摘要；本轮补看历史银河 prompt；Git G 两正文 | 研究 JSON 清单见附件表；具体 probe／公告／第三方资料路径保留为未核证据，供应商随包文档保持第三方身份 | 保留问题、方法、观察／声明／推断／未验证与撤销建议；当前规则引用契约或 Spec | **可**，分主题文件名待定。不能将有限样本写成全历史结论，两个仍缺正文不伪造；历史任务委托不是新授权。 |
| `docs/archive/implementation-notes/`：实现／性能／修改验收 | I 八及各 Dataset 专稿实现／验收段；下表 IN1–IN3 | 对应研究 ingestion-summary、dbt 两验证摘要；相关测试和固定夹具 | 原实现、验证方法／范围、计时及证据身份；当前机制／接口移出后引用 | **可**，不机械为每次修复建 ADR。隔离内存基准／非同范围耗时不包装严格生产 A/B，跳过和未执行保留。 |
| `docs/archive/superseded-designs/`：旧／未采用方案 | D/个人量化数据库架构冻结稿_V3.1.1_增量修订版.md 全文；D/archive/core_design_v3.1.1.md 正文＋附录；snapshot_reserve §1–6 及两快照研究 | index_basic 早版 10-21 摘要；其他专稿早期段按版本关系保存 | 原冻结稿、历史对应和明确撤销／替代路线；研究主文可只保一处并相互导航，不复制长期规范 | **可**。两旧架构正文重复但附录不同，后续明确身份映射；保留原 20 invariant 对照，不自动把旧规范判无效于所有范围。 |
| `docs/archive/reports/`：历史失败／统计附件 | 11-12 daily_failure_units 正文＋3 附件；11-13 storage_usage 正文＋2 附件；11-25 分钟旧机器附件＋analyze.py／analysis.log；年度行业报表 | BF 各 campaign 的逐行 CSV、2025 不可变基线（与修复主文同组、可从此链接） | 保存旧统计口径、时点、生成逻辑与缺证据；现状引用 11-27 状态与附件 | **可**。11-25 README 当前正文另有状态贡献，不能因目录名整体当旧正文；旧脚本／日志不可证明 11-27 结果，也不重跑。 |
| `data/reports/`：当前状态机器附件 | DG 同目录 7 附件；minute_gap_status_20261127 的 4 附件及入口；MG 的快照与方法说明 | 旧 11-25／11-12 基线保留可追溯关系；各画像登记读取深度与 source hash | 有日期／来源／粒度的机器事实，不在整理时更新数字或重生成；人读现状归 status，历史诊断归 archive/reports | **可**。当前输入版本保留身份；若 MG 正文未来迁往 status，必须仍能追到 11-25／27 不同附件，不能只按目录日期搬。 |

### 回填 campaign 来源清单

以下均为 `O/` 下文件；文件名是现存来源，不是拟定归档文件名。同一正文可给契约贡献规则、给 campaign 贡献历史，后续引用应保留该分流。

| 组 | 完整来源与关键定位 | 附件、边界和去向 |
|---|---|---|
| BF1：早期三轨与单日 Pilot | historical_backfill_plan_20261103.md §1／3–7／9；galaxy_pilot_20130104.md「A 结果／B 材料／依赖阻断」；galaxy_validation_20261030.md「固定范围／B C 验收／旧分钟清理」；warehouse_backup_restore_20261103.md 全文 | 十九只研究为证据链接，旧原生库恢复演练非当前冷热灾备；计划、当时未执行和后来已执行分时保存。 |
| BF2：2026 月度及 2025→2023 首轮年度 | daily_backfill_plan_20261105.md 开头、范围／执行前／验收；daily_backfill_202610_validation_20261105.md；daily_backfill_2026_validation_20261105.md → resume → completion；daily_yearly_backfill_plan_20261106.md 文首授权和 §1–5；daily_backfill_2025_validation_20261106.md、2024_validation_20261107.md、2023_validation_20261107.md | 五份 stock_daily_industry_unmatched CSV 与各自画像／正文同版本成组：20130104、002310_202606、2026_progress、2026_final、2025。不把阶段 96 行替代最终 116 行；行业缺口只改协调停止条件，重复匹配仍阻断。 |
| BF3：停止、重建、延期扫描与 211 基线 | daily_backfill_2022_validation_20261107.md、2022_scan_20261107.md、2021_scan_20261107.md、2020_validation_20261107.md；daily_backfill_2013／2014／2015／2016／2017／2018／2019／2020_rebuilt_scan_20261109.md（八文件）；daily_backfill_2015_stk_limit_stop_20261110.md、2014_stk_limit_stop_20261111.md；daily_backfill_rebuilt_resume_20261110.md、fresh_agent_handoff_20261110.md、campaign_2013_complete_20261111.md | 逐份读各开头 Scope、延期源质量清单、行业表、WARNING、月度统计及文末保护／备份。2015 两次单日授权、2014 同类延期、后续正式处置发布分阶段；11-12 总表与 DG 衔接，不将旧 211 留作当前待办。 |
| BF4：本地分钟年度与 2025 失败修复 | local_parquet_2024_2013_backfill_log.md 开头至 12 月汇总及文末恢复点；local_parquet_2024_2013_session_handoff.md §1–7；local_parquet_yearly_backfill_agent_runbook.md §1–7；stock_1min_2025_failure_repair.md §1–6 | stock_1min_2025_failure_baseline.json 不可变；允许登记已知 Unit 失败后继续不降低 Validator。年度 Run 均 PARTIAL 不代表所有股票日失败；专项第三次哈希／独立对账／熔断条件不抄成无条件通用要求。 |
| BF5：分钟缺口定向修复与冷 amount | stock_1min_2013_2025_gap_report_20261116.md §1–14（旧基线、九个未执行日、北交所／改码／四全局日），§15 分流现状；stock_1min_cold_amount_repair_20261126.md 范围／机制验证／保护／逐日结果／恢复产物 | 旧基线 66,078、旧 status_values 数字按时点保存；冷修复 35 Unit／32 Run 与 34 Unit／37 NULL bar 分开。相关 probe summary／日志仅引用，原文报告不冒充本轮复核。 |

### 研究与实现主题来源清单

以下研究文件均以完整 `R/` 路径解释；路径中花括号表示分别存在的文件，不是新文件名。

| 组 | 主要原文与定位 | 补充／去向边界 |
|---|---|---|
| R1：Tushare 官方探查 | G 股票／停牌 §1–6、日历 §1–4；tushare-official-daily-index-2026-10-14.md §1–3／4旧建议；tushare-official-st-index-2026-10-20.md §1–7／8旧建议／9中断 | 56／105 请求摘要及 176 尝试摘要保留各自口径；Git 日历 10 请求摘要额外历史来源。旧因子认识、Scope／Unit 建议和权重未取尽均不升级为规范。 |
| R2：银河接口／性能／源比较 | galaxy-interface-probe-agent-prompt.md 全文（历史委托）；galaxy-amazingdata-interface-probe-2026-10-19.md §2–8／10–13；galaxy-perf-probe-2026-10-19.md §1–5；galaxy-index-constituent-coverage-2026-11-01.md 结论／方法／边界；galaxy-vs-tushare-daily-quality-2026-10-22.md §2–9 | 声明、静态 SDK、实测、猜测分开；成分支持不等于每日权重支持；空返回非永久不支持。authority 引用仍缺。 |
| R3：竞价／北交所／除权 | galaxy-local-quality-20260903.md 竞价／31 根隐含均价／连续竞价修订；galaxy-snapshot-probe-2026-10-21.md 快照结构／精确对账／局限；galaxy-bj-minute-probe-2026-10-25.md 逐项回答 1–7；galaxy-bj-pilot-probe-2026-10-25.md §1–6；galaxy-preclose-exdate-probe-2026-10-26.md 结论／实测与推断 | local-quality 不是缺失 authority 正文的有证替代；北交所历史深度及 T+N 为有限样本；源稀疏槽位上界不等于当前 Canonical 存稀疏行。 |
| R4：本地分钟调查 | historical-parquet-survey-2026-09-29.md 文件／Schema／未验证；historical-minute-zero-volume-2026-10-22.md 范围／直接样本／停牌／特殊标签；historical-minute-bj-close-labels-2026-10-22.md §1–5 | 元数据／标签全扫描、23 日数值抽样、一股一日官方对照分别记范围；旧 raw 集合删除与正式本地输入目录区分。 |
| R5：历史身份与状态 | historical-security-identity-and-minute-coverage-2026-11-17.md §1–7；p1-listing-status-gap-investigation-2026-11-04.md 逐只证据／模型边界／选项；suspension-daily-quality-round1-2026-11-17.md 样本／40冲突／历史非交易／如何使用 | p1 summary JSON 有脚本运行时消费者；四改码路由已有后续明确记录，但十九只／40 UNKNOWN 不能硬编码移出 Scope；正量竞价可有公告撤销反例。 |
| R6：撤销的快照重建路线 | snapshot-minute-reconstruction-2026-10-23.md §1–4；snapshot-minute-boundaries-2026-10-23.md §1–6；D/stock_1min_snapshot_reserve.md 开头、§1–6 | 研究正文一处保存，superseded-designs 导航说明未采用／撤销；归桶较优不是逐笔真时间保证，价格／阶段／零成交认证未冻结。 |
| IN1：通用与各切片验收 | I 八；D/adj_factor §2／6–8、bse_mapping §4–5、daily_basic §1／6–8、index_basic §5、index_daily §7–8、index_member_all §6–7、index_weight §5、stk_limit §6、stock_daily §4–6、stock_st §4（均为各自 *_ingestion_proposal.md）；Min §11／13／11-17 追加；L §10；M §6–7；Q §12／14；MQ §7–9 | 实现／独立库／真实 CLI／离线注入分别记录；支持契约的真实证据入口保留，主正文不继续作为综合规则。 |
| IN2：审计与验收性能 | O/daily_backfill_2025_timing_20261106.md 统计口径／SQL 原型／暂停；ingestion_performance_optimization_20261106.md 审计关联／配额／恢复；daily_backfill_validation_tuning_20261110.md 开头交接、实测／暂停经验；rebuilt_resume 的等价 SQL | 资源、范围、时钟和计时缺项保留；869 秒与 77 秒非严格 A/B；未实现暂停工具不当现成功能。 |
| IN3：Serving 实施 | D/stock_daily_sw_industry_serving.md §4–6；dbt/README 各日期历史验收段；I 十历史验收 | dbt-serving-validation 与 dbt-warehouse-live-validation 两 JSON：先离线后实时，非同一试验；演示库／旧备份已删不承诺可重放。 |

### 附件、运行时引用与留存检查

| 来源组 | 附件定位与实际证据边界 | 主要服务目标及后续处理 |
|---|---|---|
| 当前非分钟状态（7） | DG 同目录 current_failed_units.csv、historical_failed_units.csv、original_211_resolution.csv、published_quality_records.csv、unregistered_days.csv、unregistered_scope_units.csv、summary.json | daily-gaps＋data/reports；按 Unit／行／日汇总分粒度，画像只检查结构／样本，本轮只核文件身份。 |
| 当前分钟状态（4） | 20261127 目录 current_unresolved_units.csv、gaps_by_day.csv、gaps_by_security.csv、summary.json | minute-gaps＋data/reports；正文另在 20261125 README，时点不能混合。 |
| 历史分钟统计（13＋脚本／日志） | 20261125 目录 current_gaps、error_details、gaps_by_day、gaps_by_security 的 CSV／JSON；summary.json、auction_conservation_diagnosis.json、publish_schema_failures.csv、current_dispositions.json、unregistered_units.json；analyze.py、analysis.log | archive/reports；旧输出仍是历史附件，脚本静态补看不代表执行。当前 README 正文先拆出，不能整目录机械归旧。 |
| 历史失败／空间（3＋2） | daily_failure_units_20261112T111028+0800 的 all_failed_or_deferred_units.csv、current_unresolved_units.csv、summary.json；storage_usage_20261113T185944+0800 的 table_sizes.csv、storage_usage.json | archive/reports；211 恢复需链到 DG；空间快照是迁移前数据块方法，未归属块不等于可释放空间。 |
| 行业历史清单（5） | O/stock_daily_industry_unmatched_20130104_20261105.csv、_002310_202606_20261105.csv、_2026_progress_20261105.csv、_2026_20261105.csv、_2025_20261106.csv（后四沿用同名前缀） | 各 BF2 验收成组，archive/reports 可导航；当前名称不是历史名称，首末日期不表示每自然日有行情。 |
| 不可变失败基线（1） | O/stock_1min_2025_failure_baseline.json，与 stock_1min_2025_failure_repair.md 同组；画像核过 SHA-256，本轮与索引再核一致，未逐条核 payload | BF4／BF5、minute-gaps 对照；迁移保持内容身份，检查修复脚本读取路径，不能重生成代替原基线。 |
| 接入／dbt／p1 摘要（16） | R/ 的 adj-factor 两份、daily-basic 两份、daily-ingestion 一份、dbt 两份、index-basic 两份、index-daily-batch 一份、index-member-all 一份、index-weight 一份、stk-limit 两份、stock-st 一份、p1-listing-status-gap 一份 | 分入各 Dataset／Serving 的研究或实现历史及 R5；早／新版、研究／实现摘要不混同。精确全名见对应目标行与索引；p1 摘要还须保留脚本读取关系。 |
| 官方研究摘要（3） | R/tushare-official-probe-summary-2026-10-13.json、tushare-official-daily-index-probe-summary-2026-10-14.json、tushare-official-st-index-summary-2026-10-20.json | R1 成组；原响应路径／哈希不是原响应副本。Git 中日历 summary 为额外来源，不计原索引 54。 |
| 已知运行时路径 | scripts/compare_suspension_round1.py:89 读取 R/p1-listing-status-gap-summary-2026-11-04.json（本轮已查）；各修复脚本对 2025 baseline 的引用需编写／迁移者再核 | 归档前处理路径或保留兼容位置；不能把证据一移了之。固定 fixtures 留在 tests/fixtures，供应商文件不转成项目规范。 |

附件计数以原索引逐文件登记为准；完整 54 个 GROUPED 文件均已有主题归属，不以本表压缩写法代替索引。当前状态机器附件与历史附件的最终物理位置待正式迁移任务核对内容身份后确定。

## 后续准备的局部依赖

可先准备入口／架构／机制／接口、无争议契约、Serving、状态及历史主题的任务边界；编写时以单一维护位置和双向引用防止综合稿重新长出。U1 只卡涨跌停冲突字段；U2 只卡无须扣减 09:30 的政策边界；U3 卡完整恢复与日常启用执行章节；U4 的方案审批不阻现行契约。ADR 0001／0004 若无补证，就保留理由缺失，不编造已批准叙事。

本表尚未提供最终任务包的逐项验收条件、实际分派或迁移映射；这些留给用户下一步授权的任务发布／实施阶段。
