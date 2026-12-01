# 文档重构编写任务索引

日期：2026-11-30（Asia/Shanghai）。本轮只生成 `tasks/` 中的任务包与本索引，未执行任何编写任务、未启动 agent、未改正式目标、未搬迁旧文或附件。

共 **63 个独立任务包**，覆盖既定方法中的 **54 个目标文件／目录位置**；目录主题化后明确为 **75 个具体文件的写入责任**（包含可保持原样的 AGENTS）。每个具体目标只有一个写入任务。任务准备度：**54 可执行、7 局部待决、2 仅整理待决材料**；这不是执行完成统计。

依据：[整体理解](understanding.md)、[来源矩阵](target-source-matrix.md)、`docs/documentation_restructuring_method_20261129.md` §3。每份任务包已内嵌所需来源路径、章节、附件／代码／测试、权限、依赖和验收，不需要 fresh agent 获取父会话或展开矩阵简称。

## 如何交付 fresh agent

直接提供一份完整任务包并指定工作目录 `/home/xindingtian/code/quant_data`；不要只提供任务号或矩阵一行。执行者先读包内协作规则与原文，完整编写允许文件，保持其他目标只读；未决仅限定相关章节，不能自行选政策或新增恢复能力。

任务包中的“前置”是最终文档整合依赖，不是生产运行依赖，也不要求先解决前置页面所有开放问题。可以依据所列旧原文先起草；最终交付要说明尚未落地的引用。只有任务被实际交付执行才开展写作，本轮没有领取或派发。

旧原文基线 HEAD：`deacfbf965dc2a222804dc3e640c71013f3e486d`。README／dbt 入口等本身也是后续写入目标；若路径已被改写，各包明确通过固定 Git 版本读旧正文，避免来源被入口替换后丢失。未跟踪的方法／既有工作材料保持当前版本。

## 任务清单

“前置”为最终整合要求；“引用核对”由各包列出，不因相互链接形成循环。所有允许写入路径均在本表列出，没有目录通配写入权；任务包和本索引不是执行者的共享状态文件。

| 任务 | 地位／职责 | 唯一允许写入的目标文件 | 准备状态 | 最终整合前置 |
|---|---|---|---|---|
| [T01](tasks/01-project-readme.md) 项目入口 | 项目入口 | `README.md` | 可执行 | [T03](tasks/03-docs-index.md) |
| [T02](tasks/02-agents.md) 协作约束核对与沿用 | AI 协作约束 | `AGENTS.md` | 可执行 | 无 |
| [T03](tasks/03-docs-index.md) 文档总入口 | 文档总入口 | `docs/README.md` | 可执行 | [T02](tasks/02-agents.md)、[T04](tasks/04-contributing.md)、[T05](tasks/05-dbt-readme.md)、[T06](tasks/06-fixture-readme.md)、[T07](tasks/07-architecture.md)、[T08](tasks/08-ingestion-spec.md)、[T09](tasks/09-meta-audit.md)、[T10](tasks/10-quality-disposition.md)、[T11](tasks/11-minute-storage-spec.md)、[T12](tasks/12-source-runtime.md)、[T13](tasks/13-dataset-stock-basic.md)、[T14](tasks/14-dataset-trade-calendar.md)、[T15](tasks/15-dataset-suspend-daily.md)、[T16](tasks/16-dataset-stock-st.md)、[T17](tasks/17-dataset-index-basic.md)、[T18](tasks/18-dataset-index-member-all.md)、[T19](tasks/19-dataset-bse-mapping.md)、[T20](tasks/20-dataset-stock-daily.md)、[T21](tasks/21-dataset-daily-basic.md)、[T22](tasks/22-dataset-adj-factor.md)、[T23](tasks/23-dataset-stk-limit.md)、[T24](tasks/24-dataset-index-daily.md)、[T25](tasks/25-dataset-index-weight.md)、[T26](tasks/26-dataset-stock-1min.md)、[T27](tasks/27-galaxy-minute-source.md)、[T28](tasks/28-local-minute-source.md)、[T29](tasks/29-serving-daily-industry.md)、[T30](tasks/30-serving-minute-reference.md)、[T31](tasks/31-ingestion-interfaces.md)、[T32](tasks/32-cli-reference.md)、[T33](tasks/33-data-usage.md)、[T34](tasks/34-daily-operations.md)、[T35](tasks/35-minute-storage-operations.md)、[T36](tasks/36-production-status.md)、[T37](tasks/37-daily-gap-status.md)、[T38](tasks/38-minute-gap-status.md)、[T39](tasks/39-suspension-proposal.md)、[T40](tasks/40-backup-recovery-proposal.md)、[T41](tasks/41-0001-unified-validation-publication.md)、[T42](tasks/42-0002-publication-unit-granularity.md)、[T43](tasks/43-0003-minute-research-grid.md)、[T44](tasks/44-0004-canonical-storage-and-reference-view.md)、[T45](tasks/45-0005-audited-quality-disposition.md)、[T46](tasks/46-0006-minute-cold-hot-storage.md)、[T47](tasks/47-archive-index.md)、[T63](tasks/63-report-assets.md) |
| [T04](tasks/04-contributing.md) 开发维护指南 | 开发维护指南 | `docs/CONTRIBUTING.md` | 可执行 | [T06](tasks/06-fixture-readme.md)、[T31](tasks/31-ingestion-interfaces.md) |
| [T05](tasks/05-dbt-readme.md) dbt 就地入口 | dbt 就地使用入口 | `dbt/README.md` | 可执行 | [T29](tasks/29-serving-daily-industry.md)、[T30](tasks/30-serving-minute-reference.md)、[T32](tasks/32-cli-reference.md) |
| [T06](tasks/06-fixture-readme.md) 固定测试资产说明 | 测试资产说明 | `tests/fixtures/README.md` | 可执行 | 无 |
| [T07](tasks/07-architecture.md) 架构与 invariant | 架构与 invariant | `docs/architecture/overview.md` | 可执行 | 无 |
| [T08](tasks/08-ingestion-spec.md) Ingestion 机制 | 当前机制规范 | `docs/specs/ingestion.md` | 可执行 | 无 |
| [T09](tasks/09-meta-audit.md) Meta 审计 | 当前机制规范 | `docs/specs/meta-audit.md` | 可执行 | 无 |
| [T10](tasks/10-quality-disposition.md) 通用质量处置 | 当前机制规范 | `docs/specs/quality-disposition.md` | 可执行 | 无 |
| [T11](tasks/11-minute-storage-spec.md) 分钟物理存储协议 | 当前机制规范 | `docs/specs/minute-storage.md` | 可执行 | 无 |
| [T12](tasks/12-source-runtime.md) 源运行机制 | 当前源运行机制说明 | `docs/specs/source-runtime.md` | 可执行 | 无 |
| [T13](tasks/13-dataset-stock-basic.md) 证券完整快照 | 当前 Dataset 契约 | `docs/contracts/datasets/stock_basic.md` | 可执行 | 无 |
| [T14](tasks/14-dataset-trade-calendar.md) SSE 自然日日历 | 当前 Dataset 契约 | `docs/contracts/datasets/trade_calendar.md` | 可执行 | 无 |
| [T15](tasks/15-dataset-suspend-daily.md) 稀疏停复牌 | 当前 Dataset 契约 | `docs/contracts/datasets/suspend_daily.md` | 可执行 | 无 |
| [T16](tasks/16-dataset-stock-st.md) 全市场 ST 日名单 | 当前 Dataset 契约 | `docs/contracts/datasets/stock_st.md` | 可执行 | 无 |
| [T17](tasks/17-dataset-index-basic.md) 目标指数完整快照 | 当前 Dataset 契约 | `docs/contracts/datasets/index_basic.md` | 可执行 | 无 |
| [T18](tasks/18-dataset-index-member-all.md) 申万完整归属快照 | 当前 Dataset 契约 | `docs/contracts/datasets/index_member_all.md` | 可执行 | 无 |
| [T19](tasks/19-dataset-bse-mapping.md) 北交所代码映射 | 当前 Dataset 契约 | `docs/contracts/datasets/bse_mapping.md` | 可执行 | 无 |
| [T20](tasks/20-dataset-stock-daily.md) 未复权股票日集合 | 当前 Dataset 契约 | `docs/contracts/datasets/stock_daily.md` | 可执行 | 无 |
| [T21](tasks/21-dataset-daily-basic.md) 每日指标集合 | 当前 Dataset 契约 | `docs/contracts/datasets/daily_basic.md` | 可执行 | 无 |
| [T22](tasks/22-dataset-adj-factor.md) 原始复权因子 | 当前 Dataset 契约 | `docs/contracts/datasets/adj_factor.md` | 可执行 | 无 |
| [T23](tasks/23-dataset-stk-limit.md) 涨跌停源价格 | 当前 Dataset 契约 | `docs/contracts/datasets/stk_limit.md` | 局部待决 | 无 |
| [T24](tasks/24-dataset-index-daily.md) 固定 universe 指数代码日 | 当前 Dataset 契约 | `docs/contracts/datasets/index_daily.md` | 可执行 | 无 |
| [T25](tasks/25-dataset-index-weight.md) 银河指数日权重 | 当前 Dataset 契约 | `docs/contracts/datasets/index_weight.md` | 可执行 | 无 |
| [T26](tasks/26-dataset-stock-1min.md) 完整分钟研究网格 | 当前 Dataset 契约 | `docs/contracts/datasets/stock_1min.md` | 局部待决 | 无 |
| [T27](tasks/27-galaxy-minute-source.md) 银河分钟源转换 | 当前源转换契约 | `docs/contracts/sources/galaxy-minute.md` | 局部待决 | 无 |
| [T28](tasks/28-local-minute-source.md) 本地分钟源转换 | 当前源转换契约 | `docs/contracts/sources/local-minute-parquet.md` | 可执行 | 无 |
| [T29](tasks/29-serving-daily-industry.md) 日线行业输出 | 当前输出契约 | `docs/contracts/serving/stock_daily_with_sw_industry.md` | 可执行 | [T18](tasks/18-dataset-index-member-all.md)、[T20](tasks/20-dataset-stock-daily.md) |
| [T30](tasks/30-serving-minute-reference.md) 分钟参考价输出 | 当前输出契约 | `docs/contracts/serving/stock_1min_with_reference.md` | 可执行 | [T20](tasks/20-dataset-stock-daily.md)、[T26](tasks/26-dataset-stock-1min.md) |
| [T31](tasks/31-ingestion-interfaces.md) Ingestion 接口参考 | 当前实现与接口参考 | `docs/reference/ingestion-interfaces.md` | 可执行 | [T07](tasks/07-architecture.md)、[T08](tasks/08-ingestion-spec.md)、[T11](tasks/11-minute-storage-spec.md) |
| [T32](tasks/32-cli-reference.md) 正式 CLI 参考 | 当前命令参考 | `docs/reference/cli.md` | 可执行 | 无 |
| [T33](tasks/33-data-usage.md) 研究使用指南 | 研究使用指南 | `docs/guides/data-usage.md` | 局部待决 | [T29](tasks/29-serving-daily-industry.md)、[T30](tasks/30-serving-minute-reference.md)、[T37](tasks/37-daily-gap-status.md)、[T38](tasks/38-minute-gap-status.md) |
| [T34](tasks/34-daily-operations.md) 日常增量运维 | 当前操作手册 | `docs/operations/daily-incremental.md` | 局部待决 | [T32](tasks/32-cli-reference.md)、[T35](tasks/35-minute-storage-operations.md)、[T36](tasks/36-production-status.md)、[T40](tasks/40-backup-recovery-proposal.md) |
| [T35](tasks/35-minute-storage-operations.md) 分钟存储维护 | 当前操作手册 | `docs/operations/minute-storage.md` | 可执行 | [T11](tasks/11-minute-storage-spec.md)、[T32](tasks/32-cli-reference.md) |
| [T36](tasks/36-production-status.md) 生产部署与系统风险 | 有时间戳的生产状态 | `docs/status/production.md` | 可执行 | [T37](tasks/37-daily-gap-status.md)、[T38](tasks/38-minute-gap-status.md)、[T40](tasks/40-backup-recovery-proposal.md) |
| [T37](tasks/37-daily-gap-status.md) 非分钟覆盖与缺口 | 有时间戳的数据状态 | `docs/status/daily-gaps.md` | 可执行 | 无 |
| [T38](tasks/38-minute-gap-status.md) 分钟覆盖与缺口 | 有时间戳的数据状态 | `docs/status/minute-gaps.md` | 可执行 | 无 |
| [T39](tasks/39-suspension-proposal.md) 停复牌质量待评审材料 | 待评审方案 | `docs/proposals/suspend-daily-quality.md` | 仅整理待决材料 | 无 |
| [T40](tasks/40-backup-recovery-proposal.md) 冷热完整恢复待决材料 | 待决设计材料 | `docs/proposals/backup-recovery.md` | 仅整理待决材料 | 无 |
| [T41](tasks/41-0001-unified-validation-publication.md) 统一验收与发布许可 | 有出处的历史决策整理 | `docs/decisions/0001-unified-validation-publication.md` | 局部待决 | 无 |
| [T42](tasks/42-0002-publication-unit-granularity.md) Publication Unit 粒度 | 有出处的历史决策整理 | `docs/decisions/0002-publication-unit-granularity.md` | 可执行 | 无 |
| [T43](tasks/43-0003-minute-research-grid.md) 分钟完整研究网格 | 有出处的历史决策整理 | `docs/decisions/0003-minute-research-grid.md` | 可执行 | 无 |
| [T44](tasks/44-0004-canonical-storage-and-reference-view.md) 物理键、TIME 与参考价位置 | 有出处的历史决策整理 | `docs/decisions/0004-canonical-storage-and-reference-view.md` | 局部待决 | 无 |
| [T45](tasks/45-0005-audited-quality-disposition.md) 可追溯质量处置取舍 | 有出处的历史决策整理 | `docs/decisions/0005-audited-quality-disposition.md` | 可执行 | 无 |
| [T46](tasks/46-0006-minute-cold-hot-storage.md) 分钟冷热布局选择 | 有出处的历史决策整理 | `docs/decisions/0006-minute-cold-hot-storage.md` | 可执行 | 无 |
| [T47](tasks/47-archive-index.md) 历史总导航 | 历史与证据整理；不作为现行规则 | `docs/archive/README.md` | 可执行 | [T48](tasks/48-history-pilot.md)、[T49](tasks/49-history-daily-2023-2026.md)、[T50](tasks/50-history-daily-rebuild.md)、[T51](tasks/51-history-local-minute.md)、[T52](tasks/52-history-minute-repairs.md)、[T53](tasks/53-history-cold-hot-migration.md)、[T54](tasks/54-history-tushare-research.md)、[T55](tasks/55-history-galaxy-runtime-research.md)、[T56](tasks/56-history-galaxy-auction-research.md)、[T57](tasks/57-history-local-minute-research.md)、[T58](tasks/58-history-identity-suspension-research.md)、[T59](tasks/59-history-snapshot-reconstruction.md)、[T60](tasks/60-history-implementation.md)、[T61](tasks/61-history-superseded.md)、[T62](tasks/62-history-reports.md) |
| [T48](tasks/48-history-pilot.md) 三轨计划与单日 Pilot | 历史与证据整理；不作为现行规则 | `docs/archive/backfills/README.md`、`docs/archive/backfills/pilot-2013-and-2026.md` | 可执行 | [T49](tasks/49-history-daily-2023-2026.md)、[T50](tasks/50-history-daily-rebuild.md)、[T51](tasks/51-history-local-minute.md)、[T52](tasks/52-history-minute-repairs.md) |
| [T49](tasks/49-history-daily-2023-2026.md) 首轮日频回填 2023–2026 | 历史与证据整理；不作为现行规则 | `docs/archive/backfills/daily-2023-2026.md` | 可执行 | 无 |
| [T50](tasks/50-history-daily-rebuild.md) 日频重建、延期与 211 基线 | 历史与证据整理；不作为现行规则 | `docs/archive/backfills/daily-rebuild-and-quality-deferrals-2013-2022.md` | 可执行 | 无 |
| [T51](tasks/51-history-local-minute.md) 本地分钟年度与 2025 失败修复 | 历史与证据整理；不作为现行规则 | `docs/archive/backfills/local-minute-2013-2024.md`、`docs/archive/backfills/galaxy-minute-2025-repair.md` | 可执行 | 无 |
| [T52](tasks/52-history-minute-repairs.md) 分钟定向修复及冷 amount 修复 | 历史与证据整理；不作为现行规则 | `docs/archive/backfills/minute-gap-repairs-2013-2025.md`、`docs/archive/backfills/cold-amount-repair-20261126.md` | 可执行 | 无 |
| [T53](tasks/53-history-cold-hot-migration.md) 首次冷热迁移与清理 | 历史与证据整理；不作为现行规则 | `docs/archive/migrations/README.md`、`docs/archive/migrations/first-cold-hot-20261126.md` | 可执行 | 无 |
| [T54](tasks/54-history-tushare-research.md) Tushare 官方探查 | 历史与证据整理；不作为现行规则 | `docs/archive/research/README.md`、`docs/archive/research/tushare-official-202610.md` | 可执行 | [T55](tasks/55-history-galaxy-runtime-research.md)、[T56](tasks/56-history-galaxy-auction-research.md)、[T57](tasks/57-history-local-minute-research.md)、[T58](tasks/58-history-identity-suspension-research.md)、[T59](tasks/59-history-snapshot-reconstruction.md) |
| [T55](tasks/55-history-galaxy-runtime-research.md) 银河接口、性能与比较 | 历史与证据整理；不作为现行规则 | `docs/archive/research/galaxy-interfaces-and-runtime-202610.md` | 可执行 | 无 |
| [T56](tasks/56-history-galaxy-auction-research.md) 竞价、北交所与除权研究 | 历史与证据整理；不作为现行规则 | `docs/archive/research/galaxy-auction-bse-and-preclose-202609-202610.md` | 可执行 | 无 |
| [T57](tasks/57-history-local-minute-research.md) 本地分钟文件调查 | 历史与证据整理；不作为现行规则 | `docs/archive/research/local-minute-surveys-202609-202610.md` | 可执行 | 无 |
| [T58](tasks/58-history-identity-suspension-research.md) 历史身份与停复牌研究 | 历史与证据整理；不作为现行规则 | `docs/archive/research/historical-identity-and-suspension-202611.md` | 可执行 | 无 |
| [T59](tasks/59-history-snapshot-reconstruction.md) 撤销的快照重建研究 | 历史与证据整理；不作为现行规则 | `docs/archive/research/minute-snapshot-reconstruction-20261023.md` | 可执行 | 无 |
| [T60](tasks/60-history-implementation.md) 实现、性能与 Serving 验收历史 | 历史与证据整理；不作为现行规则 | `docs/archive/implementation-notes/README.md`、`docs/archive/implementation-notes/ingestion-validation.md`、`docs/archive/implementation-notes/performance-202611.md`、`docs/archive/implementation-notes/serving-202611.md` | 可执行 | 无 |
| [T61](tasks/61-history-superseded.md) 旧架构与未采用路线导航 | 历史与证据整理；不作为现行规则 | `docs/archive/superseded-designs/README.md`、`docs/archive/superseded-designs/v3.1.1-to-v3.2.md` | 可执行 | [T59](tasks/59-history-snapshot-reconstruction.md) |
| [T62](tasks/62-history-reports.md) 历史失败、空间和分钟报表 | 历史与证据整理；不作为现行规则 | `docs/archive/reports/README.md`、`docs/archive/reports/daily-failure-units-20261112.md`、`docs/archive/reports/storage-usage-20261113.md`、`docs/archive/reports/minute-gap-status-20261125.md` | 可执行 | 无 |
| [T63](tasks/63-report-assets.md) 报表资产目录与身份 | 当前状态引用的有日期和来源的机器附件导航 | `data/reports/README.md` | 可执行 | [T37](tasks/37-daily-gap-status.md)、[T38](tasks/38-minute-gap-status.md) |

## 建议执行顺序与依赖

先处理原文充分的核心规则、各契约、两份数据状态、待决材料和历史主题；继而完成接口／命令／Serving，最后收口运维、指南和入口。两个提案的任务依赖是“已形成可审阅的待决材料”，不是“方案已批准”。U1／U2 不妨碍其他契约，完整恢复缺口不妨碍常规冷维护或状态汇编。

下表按硬依赖计算拓扑层，同层任务没有硬前置关系；这是执行建议，本轮不启动 agent。

| 层 | 可进入最终整合的任务（此前各层已交付相应文稿） | 含义 |
|---|---|---|
| 0 | [T02](tasks/02-agents.md)、[T06](tasks/06-fixture-readme.md)、[T07](tasks/07-architecture.md)、[T08](tasks/08-ingestion-spec.md)、[T09](tasks/09-meta-audit.md)、[T10](tasks/10-quality-disposition.md)、[T11](tasks/11-minute-storage-spec.md)、[T12](tasks/12-source-runtime.md)、[T13](tasks/13-dataset-stock-basic.md)、[T14](tasks/14-dataset-trade-calendar.md)、[T15](tasks/15-dataset-suspend-daily.md)、[T16](tasks/16-dataset-stock-st.md)、[T17](tasks/17-dataset-index-basic.md)、[T18](tasks/18-dataset-index-member-all.md)、[T19](tasks/19-dataset-bse-mapping.md)、[T20](tasks/20-dataset-stock-daily.md)、[T21](tasks/21-dataset-daily-basic.md)、[T22](tasks/22-dataset-adj-factor.md)、[T23](tasks/23-dataset-stk-limit.md)、[T24](tasks/24-dataset-index-daily.md)、[T25](tasks/25-dataset-index-weight.md)、[T26](tasks/26-dataset-stock-1min.md)、[T27](tasks/27-galaxy-minute-source.md)、[T28](tasks/28-local-minute-source.md)、[T32](tasks/32-cli-reference.md)、[T37](tasks/37-daily-gap-status.md)、[T38](tasks/38-minute-gap-status.md)、[T39](tasks/39-suspension-proposal.md)、[T40](tasks/40-backup-recovery-proposal.md)、[T41](tasks/41-0001-unified-validation-publication.md)、[T42](tasks/42-0002-publication-unit-granularity.md)、[T43](tasks/43-0003-minute-research-grid.md)、[T44](tasks/44-0004-canonical-storage-and-reference-view.md)、[T45](tasks/45-0005-audited-quality-disposition.md)、[T46](tasks/46-0006-minute-cold-hot-storage.md)、[T49](tasks/49-history-daily-2023-2026.md)、[T50](tasks/50-history-daily-rebuild.md)、[T51](tasks/51-history-local-minute.md)、[T52](tasks/52-history-minute-repairs.md)、[T53](tasks/53-history-cold-hot-migration.md)、[T55](tasks/55-history-galaxy-runtime-research.md)、[T56](tasks/56-history-galaxy-auction-research.md)、[T57](tasks/57-history-local-minute-research.md)、[T58](tasks/58-history-identity-suspension-research.md)、[T59](tasks/59-history-snapshot-reconstruction.md)、[T60](tasks/60-history-implementation.md)、[T62](tasks/62-history-reports.md) | 可从本包列出的旧原文独立开始 |
| 1 | [T29](tasks/29-serving-daily-industry.md)、[T30](tasks/30-serving-minute-reference.md)、[T31](tasks/31-ingestion-interfaces.md)、[T35](tasks/35-minute-storage-operations.md)、[T36](tasks/36-production-status.md)、[T48](tasks/48-history-pilot.md)、[T54](tasks/54-history-tushare-research.md)、[T61](tasks/61-history-superseded.md)、[T63](tasks/63-report-assets.md) | 先核各任务明确的前置文稿；局部未决按边界引用 |
| 2 | [T04](tasks/04-contributing.md)、[T05](tasks/05-dbt-readme.md)、[T33](tasks/33-data-usage.md)、[T34](tasks/34-daily-operations.md)、[T47](tasks/47-archive-index.md) | 先核各任务明确的前置文稿；局部未决按边界引用 |
| 3 | [T03](tasks/03-docs-index.md) | 先核各任务明确的前置文稿；局部未决按边界引用 |
| 4 | [T01](tasks/01-project-readme.md) | 先核各任务明确的前置文稿；局部未决按边界引用 |

导航责任链：历史主题 → [T48](tasks/48-history-pilot.md) 回填导航／[T54](tasks/54-history-tushare-research.md) 研究导航 → [T47](tasks/47-archive-index.md) 历史总入口 → [T03](tasks/03-docs-index.md) 文档总入口 → [T01](tasks/01-project-readme.md) 项目入口。[T02](tasks/02-agents.md) 只核对沿用协作约束；没有必要差异可以不改 AGENTS。不要为统一模板制造无意义改动。

关键内容责任链：[T07](tasks/07-architecture.md) 架构及 [T08](tasks/08-ingestion-spec.md) ingestion、[T11](tasks/11-minute-storage-spec.md) 存储 → [T31](tasks/31-ingestion-interfaces.md) 接口；[T18](tasks/18-dataset-index-member-all.md) 行业归属＋[T20](tasks/20-dataset-stock-daily.md) 日线 → [T29](tasks/29-serving-daily-industry.md) 行业输出；[T20](tasks/20-dataset-stock-daily.md) 日线＋[T26](tasks/26-dataset-stock-1min.md) 分钟 → [T30](tasks/30-serving-minute-reference.md) 参考价输出；[T32](tasks/32-cli-reference.md) CLI、[T35](tasks/35-minute-storage-operations.md) 冷维护、[T36](tasks/36-production-status.md) 系统状态、[T40](tasks/40-backup-recovery-proposal.md) 恢复待决材料 → [T34](tasks/34-daily-operations.md) 日常手册。引用关系与最终整合依赖均不授权新业务设计。

## 与既定 54 个目标位置的覆盖

前 46 个单文件目标仍各有独立责任。历史目录根据允许的主题／campaign 成组安排；本次细化文件名只是写入分配，不改变文档职责或业务语义，也不是旧文件搬迁清单。

| 既定目标位置 | 唯一文件责任任务／目录内分工 |
|---|---|
| `README.md` | [T01](tasks/01-project-readme.md) |
| `AGENTS.md` | [T02](tasks/02-agents.md) |
| `docs/README.md` | [T03](tasks/03-docs-index.md) |
| `docs/CONTRIBUTING.md` | [T04](tasks/04-contributing.md) |
| `dbt/README.md` | [T05](tasks/05-dbt-readme.md) |
| `tests/fixtures/README.md` | [T06](tasks/06-fixture-readme.md) |
| `docs/architecture/overview.md` | [T07](tasks/07-architecture.md) |
| `docs/specs/ingestion.md` | [T08](tasks/08-ingestion-spec.md) |
| `docs/specs/meta-audit.md` | [T09](tasks/09-meta-audit.md) |
| `docs/specs/quality-disposition.md` | [T10](tasks/10-quality-disposition.md) |
| `docs/specs/minute-storage.md` | [T11](tasks/11-minute-storage-spec.md) |
| `docs/specs/source-runtime.md` | [T12](tasks/12-source-runtime.md) |
| `docs/contracts/datasets/stock_basic.md` | [T13](tasks/13-dataset-stock-basic.md) |
| `docs/contracts/datasets/trade_calendar.md` | [T14](tasks/14-dataset-trade-calendar.md) |
| `docs/contracts/datasets/suspend_daily.md` | [T15](tasks/15-dataset-suspend-daily.md) |
| `docs/contracts/datasets/stock_st.md` | [T16](tasks/16-dataset-stock-st.md) |
| `docs/contracts/datasets/index_basic.md` | [T17](tasks/17-dataset-index-basic.md) |
| `docs/contracts/datasets/index_member_all.md` | [T18](tasks/18-dataset-index-member-all.md) |
| `docs/contracts/datasets/bse_mapping.md` | [T19](tasks/19-dataset-bse-mapping.md) |
| `docs/contracts/datasets/stock_daily.md` | [T20](tasks/20-dataset-stock-daily.md) |
| `docs/contracts/datasets/daily_basic.md` | [T21](tasks/21-dataset-daily-basic.md) |
| `docs/contracts/datasets/adj_factor.md` | [T22](tasks/22-dataset-adj-factor.md) |
| `docs/contracts/datasets/stk_limit.md` | [T23](tasks/23-dataset-stk-limit.md) |
| `docs/contracts/datasets/index_daily.md` | [T24](tasks/24-dataset-index-daily.md) |
| `docs/contracts/datasets/index_weight.md` | [T25](tasks/25-dataset-index-weight.md) |
| `docs/contracts/datasets/stock_1min.md` | [T26](tasks/26-dataset-stock-1min.md) |
| `docs/contracts/sources/galaxy-minute.md` | [T27](tasks/27-galaxy-minute-source.md) |
| `docs/contracts/sources/local-minute-parquet.md` | [T28](tasks/28-local-minute-source.md) |
| `docs/contracts/serving/stock_daily_with_sw_industry.md` | [T29](tasks/29-serving-daily-industry.md) |
| `docs/contracts/serving/stock_1min_with_reference.md` | [T30](tasks/30-serving-minute-reference.md) |
| `docs/reference/ingestion-interfaces.md` | [T31](tasks/31-ingestion-interfaces.md) |
| `docs/reference/cli.md` | [T32](tasks/32-cli-reference.md) |
| `docs/guides/data-usage.md` | [T33](tasks/33-data-usage.md) |
| `docs/operations/daily-incremental.md` | [T34](tasks/34-daily-operations.md) |
| `docs/operations/minute-storage.md` | [T35](tasks/35-minute-storage-operations.md) |
| `docs/status/production.md` | [T36](tasks/36-production-status.md) |
| `docs/status/daily-gaps.md` | [T37](tasks/37-daily-gap-status.md) |
| `docs/status/minute-gaps.md` | [T38](tasks/38-minute-gap-status.md) |
| `docs/proposals/suspend-daily-quality.md` | [T39](tasks/39-suspension-proposal.md) |
| `docs/proposals/backup-recovery.md` | [T40](tasks/40-backup-recovery-proposal.md) |
| `docs/decisions/0001-unified-validation-publication.md` | [T41](tasks/41-0001-unified-validation-publication.md) |
| `docs/decisions/0002-publication-unit-granularity.md` | [T42](tasks/42-0002-publication-unit-granularity.md) |
| `docs/decisions/0003-minute-research-grid.md` | [T43](tasks/43-0003-minute-research-grid.md) |
| `docs/decisions/0004-canonical-storage-and-reference-view.md` | [T44](tasks/44-0004-canonical-storage-and-reference-view.md) |
| `docs/decisions/0005-audited-quality-disposition.md` | [T45](tasks/45-0005-audited-quality-disposition.md) |
| `docs/decisions/0006-minute-cold-hot-storage.md` | [T46](tasks/46-0006-minute-cold-hot-storage.md) |
| `docs/archive/README.md` | [T47](tasks/47-archive-index.md)；具体文件见上表，目录不授予通配写入权 |
| `docs/archive/backfills/` | [T48](tasks/48-history-pilot.md)、[T49](tasks/49-history-daily-2023-2026.md)、[T50](tasks/50-history-daily-rebuild.md)、[T51](tasks/51-history-local-minute.md)、[T52](tasks/52-history-minute-repairs.md)；具体文件见上表，目录不授予通配写入权 |
| `docs/archive/migrations/` | [T53](tasks/53-history-cold-hot-migration.md)；具体文件见上表，目录不授予通配写入权 |
| `docs/archive/research/` | [T54](tasks/54-history-tushare-research.md)、[T55](tasks/55-history-galaxy-runtime-research.md)、[T56](tasks/56-history-galaxy-auction-research.md)、[T57](tasks/57-history-local-minute-research.md)、[T58](tasks/58-history-identity-suspension-research.md)、[T59](tasks/59-history-snapshot-reconstruction.md)；具体文件见上表，目录不授予通配写入权 |
| `docs/archive/implementation-notes/` | [T60](tasks/60-history-implementation.md)；具体文件见上表，目录不授予通配写入权 |
| `docs/archive/superseded-designs/` | [T61](tasks/61-history-superseded.md)；具体文件见上表，目录不授予通配写入权 |
| `docs/archive/reports/` | [T62](tasks/62-history-reports.md)；具体文件见上表，目录不授予通配写入权 |
| `data/reports/` | [T63](tasks/63-report-assets.md)；具体文件见上表，目录不授予通配写入权 |

[T48](tasks/48-history-pilot.md) 独占 backfills/README，[T54](tasks/54-history-tushare-research.md) 独占 research/README；其他主题任务不得共同改这些目录页。[T60](tasks/60-history-implementation.md) 自有三份实现历史与其 README；其他包只引用。JSON／CSV、不可变 2025 基线、脚本及日志均不在任何包的写入白名单。

## 局部待决与用户决策

| 问题 | 需要决定／核实的内容 | 受影响任务与可继续范围 |
|---|---|---|
| U1：stk_limit 字段政策冲突 | 通用质量 Spec §7／专稿开头笼统阻断原始 NULL、部分零值；专稿 §2–3／5、综合实现 §5.9 明确允许普通 pre_close NULL／0、零下限。代码和测试是实现证据，不作裁决。可确认保留已有逐字段语义并修正宽泛表述，或另立更严格政策变更；此处不选。 | [T23](tasks/23-dataset-stk-limit.md) 字段／ERROR／WARNING 以及 [T33](tasks/33-data-usage.md) 对应例子待决；Scope、请求、替换和通用处置机制继续。 |
| U2：无需扣减的 09:30 零成交额 | 分钟质量 Spec §3 排除需竞价扣减的情形；实现 _zero_amount_unknown 排除所有 09:30。要澄清一律排除，还是允许无 925 且无需扣减时满足其他严格条件处置；后者另需代码／测试任务。本轮不改。 | [T26](tasks/26-dataset-stock-1min.md)、[T27](tasks/27-galaxy-minute-source.md) 与 [T33](tasks/33-data-usage.md) 的该边界待决；普通 K 线严格前提、需扣减 930 阻断和其余分钟规则继续。 |
| U3／E2：完整冷热恢复缺口 | 当前 DuckDB＋冷文件一致保护、材料保留及恢复验证设计未定。旧原生备份、staging、本机旧演练不能证明完整恢复；不能补造通用 CLI 或通过一次 cp 声称可用。 | [T40](tasks/40-backup-recovery-proposal.md) 只整理待决设计材料；[T34](tasks/34-daily-operations.md) 的完整恢复／启用步骤局部待决，其他日常顺序可写；[T35](tasks/35-minute-storage-operations.md)、[T36](tasks/36-production-status.md) 如实描述现有能力和风险。 |
| U4：停复牌质量路线 | 诊断、正式门禁、新历史状态表达为选项；需改变依赖、Unit 或模型时用户另确认。诊断优先只是建议，不是批准路线。 | [T39](tasks/39-suspension-proposal.md) 完整整理待评审材料；现行 [T15](tasks/15-dataset-suspend-daily.md)、[T26](tasks/26-dataset-stock-1min.md) 不等待新设计。 |
| E1：历史理由缺证 | 统一验收讨论、TIME／参考价调整的完整原始理由和批准链在本轮材料中不足。只写有出处理由，缺失与事后分析分开；不要求重批所有当前规范。 | [T41](tasks/41-0001-unified-validation-publication.md)、[T44](tasks/44-0004-canonical-storage-and-reference-view.md) 的无依据理由局部待决；行为对照、已有证据、可引用理由和证据缺失小节必须完成。 |

上述七份局部待决包：[T23](tasks/23-dataset-stk-limit.md)、[T26](tasks/26-dataset-stock-1min.md)、[T27](tasks/27-galaxy-minute-source.md)、[T33](tasks/33-data-usage.md)、[T34](tasks/34-daily-operations.md)、[T41](tasks/41-0001-unified-validation-publication.md)、[T44](tasks/44-0004-canonical-storage-and-reference-view.md)。两份仅整理待决材料包：[T39](tasks/39-suspension-proposal.md)、[T40](tasks/40-backup-recovery-proposal.md)。其他 54 包可按来源和文档依赖执行；历史决策／研究出现上述争点时只记录或引用，不替相关契约裁决。

## 证据保护和完成界限

- 三个原 PENDING 已被纳入：历史银河研究 prompt 由 [T55](tasks/55-history-galaxy-runtime-research.md) 处理；旧分钟 analyze.py／analysis.log 由 [T62](tasks/62-history-reports.md) 作为报表附件处理（[T38](tasks/38-minute-gap-status.md) 仅核其旧口径）。原提炼索引不改状态，不称原轮已完成。
- 两份删除研究正文固定在 Git 版本 `6c100266ad7ec932b5363465bd43ad9666a332a4`，各相关包列具体路径／命令；另外两条缺失引用保持缺失，不把 local-quality 冒充 authority 正文。[T62](tasks/62-history-reports.md) 额外列明 `35f49b02a6a5ec52e423c8d43fb5878ebbb8077c` 的 11-25 分钟旧正文，防止与当前更新版混用。
- 54 个 GROUPED 机器附件均在具体包列路径。[T63](tasks/63-report-assets.md) 只写 data/reports/README，现有状态正文、29 个 data/reports 机器附件与日志／脚本均不重生成；测试夹具和供应商文档保留各自身份。
- 后续写作只新建／改写上表允许的 Markdown；历史主题是整理稿及导航，原文和附件仍留原位。T01／T03 负责新文档导航的收口；最终物理归档、JSON／CSV 运行时路径调整、原文批量清理／删除、全仓切换验收、生产恢复设计与任何执行均不在这些写作任务内。
- 写作验收使用文本、目标范围和链接核对；原文自述验收不是任务实际测试结果，未做检查不能写通过。每包要求报告实际核读、检查、未决、未落地链接及接口／假设变动情况。

