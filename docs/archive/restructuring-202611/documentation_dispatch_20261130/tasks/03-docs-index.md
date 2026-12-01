# T03 文档总入口

状态：**可执行**。状态表示材料／决策准备度，不表示本任务已执行。

## 执行边界与来源基线

工作目录：`/home/xindingtian/code/quant_data`。本包供独立 fresh agent 执行；本包本身不是业务设计批准、生产执行或文件搬迁授权。

先读 `AGENTS.md` 全文、`docs/design/core_design.md` 全文，以及 `docs/documentation_restructuring_method_20261129.md` §1、§2.2、§3 对应目标职责、§6。下文已列齐本任务原文和边界，不依赖来源矩阵的简称或父会话。

- 读取基线为 HEAD `deacfbf965dc2a222804dc3e640c71013f3e486d`，材料归并日期 2026-11-30（上海）。若一个原文路径已被其他写作任务改写，使用 `git show deacfbf965dc2a222804dc3e640c71013f3e486d:<路径>` 读取旧版本，再核工作区差异；未跟踪的方法／工作材料按现有版本读取。固定历史 Git 输入另见各条。基线不等于源状态已在写作日重新核查。
- 只写下文允许文件。其他正式目标、原文、画像、覆盖索引、任务包和 task-index 均只读；不得因断链顺手修改其他责任页。若自己的目标也是既有原文，只能在该文件范围内重写并保留有据语义。不要启动或委派其他 agent。
- 不改冻结架构、共享接口、业务语义；不凭日期更晚、当前代码或原文自述“已确认”裁决冲突。可以归并重复、调整文内组织；发现新冲突时保留证据和影响章节，继续完成无争议部分。
- 仅阅读所列文档、静态代码／测试、报告 JSON／CSV 附件和 Git。不要运行／导入业务或分析脚本、CLI、dbt、测试或环境烟测；不打开生产 DuckDB、业务 Parquet、备份、源文件或探针原响应，不请求供应商，不读取凭据值，不备份／回填，不提交／push。
- 机器附件以结构、表头和必要样本核读，明确深度，不假称逐行复验或重算统计。脚本和日志是历史证据对象，不执行其中的命令；供应商资料及公告的原文引用若未核验，应保留“仅原文引用”地位。
- 当前规则、实现观察、研究建议、历史授权、真实／离线／合成验证和有时间戳状态分开。Publication 不等于历史行快照；成功不保证真实业务无遗漏、供应商终态或 PIT。特殊授权和例外只按原范围记述。
- 生产全文件备份及临时文件路径约束沿用 `/mnt/d/quant_data_backups/`，新副本验证后再删旧副本；未知多份停止报告。本文仅描述约束，不执行备份。历史 WSL 路径不构成现在指引。

## 目标、地位与唯一写入范围

文档地位：**文档总入口**。允许创建／修改的文件仅为：

- `docs/README.md`

- 按开发、运维、研究使用、待决方案、决策及历史调查编排完整目录，明确各类文档的地位。
- 正式文件仅导航一次；目录中的草稿、局部待决和未完成目标如实标注。重构画像、任务包不成为平行规范或日常主入口。

## 必读原文与具体定位

- `docs/documentation_restructuring_method_20261129.md`：§3.1–3.8 全部目标路径、地位和维护边界。
- `README.md`：原导航、旧项目归档。
- `docs/documentation_dispatch_20261130/task-index.md`：仅核写入责任与最终文件清单；本包已给出职责，不把索引当业务规范。

## 必要附件与静态代码／测试

- 无额外附件或代码；不得为补证访问生产或外部服务。

## 维护边界、引用与任务依赖

- `README.md`（写入责任 T01）：项目定位和最小使用入口，不承载完整规范或生产覆盖数。本任务引用、不复制维护，也不修改该页。
- `docs/CONTRIBUTING.md`（写入责任 T04）：接入确认、开发验证、真实证据和文档维护流程。本任务引用、不复制维护，也不修改该页。
- `docs/architecture/overview.md`（写入责任 T07）：系统职责、术语、架构 invariant 与保证边界。本任务引用、不复制维护，也不修改该页。
- `docs/archive/README.md`（写入责任 T47）：历史总导航的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `data/reports/README.md`（写入责任 T63）：机器附件的日期、粒度、来源、身份与消费者，旧新快照分别导航。本任务引用、不复制维护，也不修改该页。

最终整合的写作前置任务：

- T02：协作约束核对与沿用；交付 `AGENTS.md`。
- T04：开发维护指南；交付 `docs/CONTRIBUTING.md`。
- T05：dbt 就地入口；交付 `dbt/README.md`。
- T06：固定测试资产说明；交付 `tests/fixtures/README.md`。
- T07：架构与 invariant；交付 `docs/architecture/overview.md`。
- T08：Ingestion 机制；交付 `docs/specs/ingestion.md`。
- T09：Meta 审计；交付 `docs/specs/meta-audit.md`。
- T10：通用质量处置；交付 `docs/specs/quality-disposition.md`。
- T11：分钟物理存储协议；交付 `docs/specs/minute-storage.md`。
- T12：源运行机制；交付 `docs/specs/source-runtime.md`。
- T13：证券完整快照；交付 `docs/contracts/datasets/stock_basic.md`。
- T14：SSE 自然日日历；交付 `docs/contracts/datasets/trade_calendar.md`。
- T15：稀疏停复牌；交付 `docs/contracts/datasets/suspend_daily.md`。
- T16：全市场 ST 日名单；交付 `docs/contracts/datasets/stock_st.md`。
- T17：目标指数完整快照；交付 `docs/contracts/datasets/index_basic.md`。
- T18：申万完整归属快照；交付 `docs/contracts/datasets/index_member_all.md`。
- T19：北交所代码映射；交付 `docs/contracts/datasets/bse_mapping.md`。
- T20：未复权股票日集合；交付 `docs/contracts/datasets/stock_daily.md`。
- T21：每日指标集合；交付 `docs/contracts/datasets/daily_basic.md`。
- T22：原始复权因子；交付 `docs/contracts/datasets/adj_factor.md`。
- T23：涨跌停源价格；交付 `docs/contracts/datasets/stk_limit.md`。
- T24：固定 universe 指数代码日；交付 `docs/contracts/datasets/index_daily.md`。
- T25：银河指数日权重；交付 `docs/contracts/datasets/index_weight.md`。
- T26：完整分钟研究网格；交付 `docs/contracts/datasets/stock_1min.md`。
- T27：银河分钟源转换；交付 `docs/contracts/sources/galaxy-minute.md`。
- T28：本地分钟源转换；交付 `docs/contracts/sources/local-minute-parquet.md`。
- T29：日线行业输出；交付 `docs/contracts/serving/stock_daily_with_sw_industry.md`。
- T30：分钟参考价输出；交付 `docs/contracts/serving/stock_1min_with_reference.md`。
- T31：Ingestion 接口参考；交付 `docs/reference/ingestion-interfaces.md`。
- T32：正式 CLI 参考；交付 `docs/reference/cli.md`。
- T33：研究使用指南；交付 `docs/guides/data-usage.md`。
- T34：日常增量运维；交付 `docs/operations/daily-incremental.md`。
- T35：分钟存储维护；交付 `docs/operations/minute-storage.md`。
- T36：生产部署与系统风险；交付 `docs/status/production.md`。
- T37：非分钟覆盖与缺口；交付 `docs/status/daily-gaps.md`。
- T38：分钟覆盖与缺口；交付 `docs/status/minute-gaps.md`。
- T39：停复牌质量待评审材料；交付 `docs/proposals/suspend-daily-quality.md`。
- T40：冷热完整恢复待决材料；交付 `docs/proposals/backup-recovery.md`。
- T41：统一验收与发布许可；交付 `docs/decisions/0001-unified-validation-publication.md`。
- T42：Publication Unit 粒度；交付 `docs/decisions/0002-publication-unit-granularity.md`。
- T43：分钟完整研究网格；交付 `docs/decisions/0003-minute-research-grid.md`。
- T44：物理键、TIME 与参考价位置；交付 `docs/decisions/0004-canonical-storage-and-reference-view.md`。
- T45：可追溯质量处置取舍；交付 `docs/decisions/0005-audited-quality-disposition.md`。
- T46：分钟冷热布局选择；交付 `docs/decisions/0006-minute-cold-hot-storage.md`。
- T47：历史总导航；交付 `docs/archive/README.md`。
- T63：报表资产目录与身份；交付 `data/reports/README.md`。

这些是文档交付依赖，不是 Dataset 的业务依赖。不要求等待所有相互引用页才开始起草；原文已足够时先完成无争议正文。硬依赖尚未交付则报告最终整合未完成；已交付但含局部待决／仅方案材料时，引用其明确边界即可，不等同要求先裁决所有政策。其他相互引用仅是引用核对，不能构造循环阻塞。

## 待决问题与可继续部分

- 无已知必须先裁决的本任务语义问题。新发现只影响相关章节；明确报告后继续其余内容。
- 这是最后一轮导航收口任务。可以先起草；最终链接验收等待所列任务交付，不要求其争议全部已裁决。

## 交付物与通用验收

- 交付上述允许路径中的完整文稿（AGENTS 核对任务可无差异交付），不另建覆盖日志、决策或辅助实现文件。必要的关键来源、例外和待决在正文合理位置或文末注明；入口保持简洁，AGENTS 不为统一模板加说明段。
- 文档地位、维护责任和跨页引用清楚；不得只扩写画像或引用本任务包冒充业务来源。每项关键 invariant、政策、特殊授权、状态数字和验证结论须能定位原文／版本；未知依据明确缺失。
- 若有待决章节，必须给出双方来源、未决范围和可继续部分；这属于可审阅交付，不用空实现／笼统 TODO 替代无争议正文。不能声称争议已解决或生产可启用。
- 用静态文本、目标文件差异和相对链接检查验收；区分目标未生成、既有断链、历史缺失和新断链。引用尚未交付时可以标“目标待落地”，最终回复列出，不能擅自代写其他目标。文档交付不需要运行全量测试或生产命令。
- 最终回复列出改动文件、实际核读／检查、未执行验证、局部待决／链接依赖、是否新增抽象／改接口／设计假设（本任务不允许这些变更）。不要把核读原文中的旧验收报告说成本任务测试通过，不修改共享 task-index 记录状态。

## 本任务专属验收条件

- 包含方法全部目标体系及每个新历史主题入口；不把尚未落地的路径伪称已存在。
- 四条旧缺失引用区分 Git 可读两份与仍未找到两份；局部争议不把整个目录标为阻塞。

