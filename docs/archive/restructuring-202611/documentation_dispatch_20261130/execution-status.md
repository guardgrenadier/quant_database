# 文档编写执行状态

基线：`deacfbf965dc2a222804dc3e640c71013f3e486d`。开始时 Git 状态仅有以下未跟踪项目：`docs/documentation_cleanup_plan_20261127.md`、`docs/documentation_dispatch_20261130/`、`docs/documentation_extraction_20261129/`、`docs/documentation_extraction_agent_prompt_20261129.md`、`docs/documentation_inventory_20261127.csv`、`docs/documentation_restructuring_method_20261129.md`。保留原有内容。

共性来源：AGENTS、重构方法、understanding、task-index、core_design。按索引拓扑层推进；没有运行项目或访问生产数据。

| 任务 | 状态、交付路径及核读／检查 | 剩余整合及待决 |
|---|---|---|
| T01 | 项目入口文稿完成并已检查；`README.md`。核读基线旧入口、核心架构和实现说明，静态核对依赖声明、锁文件与 CLI 参数。 | 历史材料与本轮验证分开；相对链接与锚点检查通过。 |
| T02 | 完成并检查；`AGENTS.md` 沿用无改动。核读全文及方法 §1、§6，逐项核对冻结架构、接口确认权及备份路径和安全顺序。 | 无待决。 |
| T03 | 文档总入口文稿完成并已检查；`docs/README.md`。按方法及任务索引列出当前契约、状态、待决和历史导航。 | U1–U4／E1 分别链接责任页；相对链接与锚点检查通过。 |
| T04 | 文稿完成并已检查；`docs/CONTRIBUTING.md`。核读接入清单、实施记录、夹具、回填调优和 OOM 历史，静态核对证据故障测试与 CLI。 | 本轮未运行测试；整体一致性已核对。 |
| T05 | 文稿完成并已检查；`dbt/README.md`。核读基线旧入口、Serving 专稿及综合实现，静态核对配置、Hook、模型和测试。 | 旧产物清理已注明；未运行 dbt，整体一致性已核对。 |
| T06 | 文稿完成并检查；`tests/fixtures/README.md` 原文已覆盖职责，保持原样。核读清单及九个测试的夹具引用；48 条 SHA256 校验通过。 | 后续导航 T04、T54；无业务待决。 |
| T07 | 文稿完成并已检查；`docs/architecture/overview.md`。依据核心架构并参考综合实现、质量处置、冷热 Spec、旧架构附录和控制模型；已保留原有七项保证。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T08 | 文稿完成并已检查；`docs/specs/ingestion.md`。核读综合实现相关段、核心架构、质量与 Meta Spec、分钟提案和冷热 Spec，静态查看阶段代码及测试引用。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T09 | 文稿完成并已检查；`docs/specs/meta-audit.md`。核读 Meta Spec、实现说明、质量处置与性能记录，静态查看 DDL、维护逻辑及生命周期测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T10 | 文稿完成并已检查；`docs/specs/quality-disposition.md`。核读通用与分钟质量 Spec、核心架构，静态查看处置、发布及四组测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T11 | 文稿完成并已检查；`docs/specs/minute-storage.md`。核读冷热 Spec、原运维手册、迁移 Spec 和综合实现，静态查看存储代码、DDL 与测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T12 | 文稿完成并已检查；`docs/specs/source-runtime.md`。核读指定实现、分钟／权重提案、限频及研究材料，静态查看 Tushare／银河 Client、worker 与相关测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T13 | 文稿完成并已检查；`docs/contracts/datasets/stock_basic.md`。核读综合实现、原 README、固定 Git 历史研究、机器摘要结构及样本，静态查看 Dataset、DDL、Adapter 和测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T14 | 文稿完成并已检查；`docs/contracts/datasets/trade_calendar.md`。核读综合实现、原 README、固定 Git 探查及摘要结构与样本，静态查看 Dataset、DDL、Adapter 与测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T15 | 文稿完成并已检查；`docs/contracts/datasets/suspend_daily.md`。核读综合实现、原 README、固定 Git 探查、两份停复牌研究和历史摘要，静态查看 Dataset、DDL、Adapter 与测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T16 | 文稿完成并已检查；`docs/contracts/datasets/stock_st.md`。核读 ST 专稿、综合实现、官方探查及历史摘要结构和样本，静态查看 Dataset、DDL、Adapter 和测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T17 | 文稿完成并已检查；`docs/contracts/datasets/index_basic.md`。核读修订专稿、综合实现、历史探查及两份摘要的结构与样本，静态查看 Dataset、DDL、Adapter 和测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T18 | 文稿完成并已检查；`docs/contracts/datasets/index_member_all.md`。核读专稿、综合实现及摘要结构与样本，静态查看 Dataset、DDL、Adapter 和测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T19 | 文稿完成并已检查；`docs/contracts/datasets/bse_mapping.md`。核读映射专稿、综合实现和分钟身份决议，静态查看 Dataset、DDL、Adapter 与测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T20 | 文稿完成并已检查；`docs/contracts/datasets/stock_daily.md`。核读专稿、综合实现、质量 Spec 及摘要结构与样本，静态查看 Dataset、共享规则、DDL、Adapter 与测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T21 | 文稿完成并已检查；`docs/contracts/datasets/daily_basic.md`。核读专稿修订、综合实现、质量 Spec 和两份摘要结构与样本，静态查看 Dataset、DDL、Adapter 与测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T22 | 文稿完成并已检查；`docs/contracts/datasets/adj_factor.md`。核读专稿、综合实现、旧研究及两份摘要结构与样本，静态查看 Dataset、DDL、Adapter 和测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T23 | 文稿完成并已检查，保留有据待决；`docs/contracts/datasets/stk_limit.md`。核读专稿、综合实现、质量 Spec 和两份摘要结构与样本，静态查看 Dataset、DDL、Adapter 及测试。 | U1 字段政策未裁决。 目标相对链接及锚点检查通过。 |
| T24 | 文稿完成并已检查；`docs/contracts/datasets/index_daily.md`。核读专稿、综合实现和两份摘要结构与样本，静态查看 Dataset、DDL、Adapter 与测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T25 | 文稿完成并已检查；`docs/contracts/datasets/index_weight.md`。核读专稿、综合实现、银河研究与摘要结构和样本，静态查看 Dataset、DDL、Adapter 和测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T26 | 文稿完成并已检查，保留有据待决；`docs/contracts/datasets/stock_1min.md`。核读分钟专稿、质量与本地源契约、综合实现，静态查看 Dataset、DDL、网格／银河代码及两组测试。 | U2 需澄清无须扣减的 09:30。 目标相对链接及锚点检查通过。 |
| T27 | 文稿完成并已检查，保留有据待决；`docs/contracts/sources/galaxy-minute.md`。核读分钟与 Meta、质量、映射原文，历史身份、北交所、快照、除权与缺口研究，静态查看银河 Adapter 与测试。 | U2 引用分钟契约，未裁决。 目标相对链接及锚点检查通过。 |
| T28 | 文稿完成并已检查；`docs/contracts/sources/local-minute-parquet.md`。核读本地源契约、文件／零量／北交所收盘研究，静态查看本地 Adapter、共用网格及测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T29 | 文稿完成并已检查；`docs/contracts/serving/stock_daily_with_sw_industry.md`。核读行业 Serving、归属闭区间、基线 dbt README 与历史 SQL 调整，静态查看模型、Hook、测试及 T18／T20 文稿。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T30 | 文稿完成并已检查；`docs/contracts/serving/stock_1min_with_reference.md`。核读分钟提案、本地及冷热契约、综合实现和基线 dbt README，静态查看模型、字段及测试。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T31 | 文稿完成并已检查；`docs/reference/ingestion-interfaces.md`。核读综合实现、分钟共享接口决议及冷热规范，静态查看模型、Runner、依赖、验收、发布器和测试相关段。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T32 | 文稿完成并已检查；`docs/reference/cli.md`。静态核对 argparse、各返回分支及对应测试，核读综合实现、Meta、冷热与日常手册；没有运行 CLI。 | 无本任务语义待决。 目标相对链接及锚点检查通过。 |
| T33 | 文稿完成并已检查，保留有据待决；`docs/guides/data-usage.md`。核读质量、分钟、本地、复权和旧入口，核查两份摘要顶层及模型 SQL，静态检查示例。 | U1/U2 未裁决；未执行查询，整体一致性已核对。 |
| T34 | 文稿完成并已检查，保留有据待决；`docs/operations/daily-incremental.md`。核读原日常手册、冷热手册、状态及历史备份记录，静态查看专用脚本、CLI 和存储接缝。 | U3 恢复门禁未闭合；未执行操作，整体一致性已核对。 |
| T35 | 文稿完成并已检查；`docs/operations/minute-storage.md`。核读冷热原手册、设计、日常手册和冷修复记录，静态核对恢复实现、CLI 与测试边界。 | U3 引用待决材料；未执行操作，整体一致性已核对。 |
| T36 | 文稿完成并已检查；`docs/status/production.md`。核读 11-27 分钟状态、日常手册、迁移及冷热手册、冷修复与旧演练。 | U3 仍待决；快照未重新核查；相对链接与锚点检查通过。 |
| T37 | 文稿完成并已检查；`docs/status/daily-gaps.md`。核读 11-27 及 11-12 报告，核查指定 CSV 表头／样本和 JSON 顶层，未重算。 | 数据和附件为原快照，未重算；相对链接与锚点检查通过。 |
| T38 | 文稿完成并已检查；`docs/status/minute-gaps.md`。核读最新正文及附件入口、缺口／2025／冷修复原文、旧分析脚本和日志，核查最新 CSV、JSON 与不可变基线结构／样本，未运行或重算。 | 数据和附件为原快照，未重算；相对链接与锚点检查通过。 |
| T39 | 待评审材料完成并已检查；`docs/proposals/suspend-daily-quality.md`。核读草案、两份状态研究、零量研究与分钟现行契约，核查 19 只摘要、脚本引用和测试；未重做实验或核验公告原件。 | U4 待评审，未批准路线；相对链接与锚点检查通过。 |
| T40 | 待决设计材料完成并已检查；`docs/proposals/backup-recovery.md`。核读冷热 Spec／迁移 Spec、手册、状态报告、旧演练及冷修复记录，静态查看历史复制流程和 recover 测试。 | U3 待决定，未补造恢复能力；相对链接与锚点检查通过。 |
| T41 | 决策整理完成并已检查，保留缺证；`docs/decisions/0001-unified-validation-publication.md`。核读 V3.1.1 原稿／附录、V3.2 核心与实现、接入清单、质量 Spec，静态查看 Runner。 | E1 原始动机及批准链缺证；相对链接与锚点检查通过。 |
| T42 | 决策整理完成并已检查；`docs/decisions/0002-publication-unit-granularity.md`。复核核心架构、股票／指数日线、分钟及申万归属专稿和综合实现。 | 历史材料与本轮验证分开；相对链接与锚点检查通过。 |
| T43 | 决策整理完成并已检查；`docs/decisions/0003-minute-research-grid.md`。核读分钟决议、本地风险、快照储备及三份研究。 | 历史材料与本轮验证分开；相对链接与锚点检查通过。 |
| T44 | 决策整理完成并已检查，保留缺证；`docs/decisions/0004-canonical-storage-and-reference-view.md`。核读分钟／综合实现、历史回填与重建记录、基线 dbt README，静态查看 DDL 与 SQL。 | E1 原始动机及批准链缺证；相对链接与锚点检查通过。 |
| T45 | 决策整理完成并已检查；`docs/decisions/0005-audited-quality-disposition.md`。核读质量 Spec、年度回填和 2014／2015 停止授权、日频状态及分钟冷修复材料。 | U1／U2 由契约承接，未裁决；相对链接与锚点检查通过。 |
| T46 | 决策整理完成并已检查；`docs/decisions/0006-minute-cold-hot-storage.md`。核读冷热设计、迁移门禁及例外、手册、容量与状态报告和冷修复记录，静态查看迁移测试。 | 完整恢复仍待决，REDUCED 不推广；相对链接与锚点检查通过。 |
| T47 | 历史总导航文稿完成并已检查；`docs/archive/README.md`。核对主题目录、缺失引用与固定 Git 身份；各主题正文此前分任务核读。 | 旧资料仍未物理搬迁；相对链接与锚点检查通过。 |
| T48 | 两篇历史文稿完成并已检查；`docs/archive/backfills/README.md`、`pilot-2013-and-2026.md`。核读三轨计划、两份 Pilot 交接、旧恢复演练及十九只研究；历史来源未重验。 | 原始响应及历史生产未重验；相对链接与锚点检查通过。 |
| T49 | 历史文稿完成并已检查；`docs/archive/backfills/daily-2023-2026.md`。核读九份计划／停止／恢复／年度报告，核查五个行业 CSV 表头及样本。 | 原始附件及历史生产未重验；相对链接与锚点检查通过。 |
| T50 | 文稿完成并已检查；`docs/archive/backfills/daily-rebuild-and-quality-deferrals-2013-2022.md`。核读所列年度、停止、续跑、交接与最终报告，核对年度汇总、授权及 211 Unit 后续状态；相对链接初检通过。 | U1 引用相关契约不裁决；历史证据与本轮检查分开，整体一致性已核对。 |
| T51 | 两篇文稿完成并已检查；`docs/archive/backfills/local-minute-2013-2024.md`、`galaxy-minute-2025-repair.md`。完整补读月度日志、交接、年度参考、2025 修复原文，核对不可变基线结构与 SHA-256；相对链接初检通过。 | 历史验证未重跑；整体跨页一致性已核对。 |
| T52 | 两篇文稿完成并已检查；`docs/archive/backfills/minute-gap-repairs-2013-2025.md`、`cold-amount-repair-20261126.md`。补读完整阶段缺口与冷修复记录、质量政策和分钟修订，对照各时点数据及证据范围；相对链接初检通过。 | U2 引用相关契约不裁决；未访问生产或复跑历史验收，整体一致性已核对。 |
| T53 | 迁移正文及目录完成并已检查；`docs/archive/migrations/README.md`、`first-cold-hot-20261126.md`。核读迁移／冷热 Spec、手册与状态原文，静态核对一次性脚本和测试。 | REDUCED 残余和恢复点限制已记录；相对链接与锚点检查通过。 |
| T54 | 两篇文稿完成并已检查；`docs/archive/research/README.md`、`tushare-official-202610.md`。核读两份固定 Git 正文、两份探查原文及四份摘要结构，区分中断、未取尽和完整空交付；相对链接初检通过。 | 研究前置已逐包检查；原响应未重验，整体一致性已核对。 |
| T55 | 文稿完成并已检查；`docs/archive/research/galaxy-interfaces-and-runtime-202610.md`。完整核读委托、接口、性能、成分及跨源比较，静态核对当前 Client／测试；相对链接初检通过。 | 缺失 authority 正文和原响应未重验；历史结论不升级为现行政策，整体一致性已核对。 |
| T56 | 历史文稿完成并已检查；`docs/archive/research/galaxy-auction-bse-and-preclose-202609-202610.md`。核读本地质量、快照、BJ 两份及除权五篇研究。 | 历史材料与本轮验证分开；相对链接与锚点检查通过。 |
| T57 | 历史文稿完成并已检查；`docs/archive/research/local-minute-surveys-202609-202610.md`。核读文件、零量、北交所收盘三份研究及旧 README 删除记录。 | 历史材料与本轮验证分开；相对链接与锚点检查通过。 |
| T58 | 历史文稿完成并已检查；`docs/archive/research/historical-identity-and-suspension-202611.md`。核读三篇研究、十九只 JSON 结构及固定脚本引用／测试。 | U4 未批准，公告原件未重验；相对链接与锚点检查通过。 |
| T59 | 历史文稿完成并已检查；`docs/archive/research/minute-snapshot-reconstruction-20261023.md`。核读归桶、边界及储备三份原文。 | 历史材料与本轮验证分开；相对链接与锚点检查通过。 |
| T60 | 四篇历史文稿完成并已检查；`docs/archive/implementation-notes/` 下责任文件。复用各切片任务已核原文，补核综合实现验收、质量与 Meta、分钟、性能及 Serving 记录，查 15 份摘要顶层和样本并静态核对 SQL／测试。 | 离线、实时、注入与已删除产物分别说明；E1 缺证引用决策页，整体一致性已核对。 |
| T61 | 两篇文稿完成并已检查；`docs/archive/superseded-designs/README.md`、`v3.1.1-to-v3.2.md`。核读旧架构、差异及附录、现行架构、旧指数与快照方案，核摘要结构；相对链接初检通过。 | 模拟验证、旧供应商说法和缺失原始理由分开；整体一致性已核对。 |
| T62 | 四篇报表历史／导航文稿完成并已检查；`docs/archive/reports/` 下责任文件。核读 11-12、11-13 和固定 Git 11-25 正文，核查附件结构、表头及样本；旧脚本仅静态读。 | 旧脚本只静态读，统计未重算；相对链接与锚点检查通过。 |
| T63 | 资产导航文稿完成并已检查；`data/reports/README.md`。核读五组报表正文和索引，检查 29 个附件表头／顶层并逐项对照索引 SHA-256，全部一致。 | 附件身份核对通过；旧脚本及日志仅静态补看；相对链接与锚点检查通过。 |

63 个任务、75 个目标均已逐项检查和完成导航整合；其中 T02、T06 核对后保持原样，含 U1–U4／E1 的文稿保留有据待决。最终检查：763 个相对链接及 6 个章节锚点未发现问题，148 个已索引现存证据哈希一致，48 个夹具及 2025 不可变基线哈希通过；授权范围检查无额外改动。未运行项目代码、测试、CLI、dbt 或生产操作。
