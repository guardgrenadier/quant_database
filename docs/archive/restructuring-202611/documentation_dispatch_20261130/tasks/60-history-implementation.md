# T60 实现、性能与 Serving 验收历史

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

文档地位：**历史与证据整理；不作为现行规则**。允许创建／修改的文件仅为：

- `docs/archive/implementation-notes/README.md`
- `docs/archive/implementation-notes/ingestion-validation.md`
- `docs/archive/implementation-notes/performance-202611.md`
- `docs/archive/implementation-notes/serving-202611.md`

- 按切片实现验收、性能／SQL 优化、Serving 离线→实时验收三主题整理，保留方法、样本、跳过／未执行及独立库／生产的区别。
- 现行规则移由目标规范维护，本组保留历史版本和原证据入口，不复制综合实施稿规则。

历史新文件是主题整理稿／导航，不代表旧原文和附件已物理归档。按来源组保留原路径、版本、日期、授权范围和验证深度；未搬迁的附件继续链接原位置。不可变基线、JSON／CSV 和运行时消费者不拆散、不改字节；物理迁移与最终入口切换另立任务。

## 必读原文与具体定位

- `docs/design/ingestion_v3.2_implementation.md`：八及十的历史验收；一至四仅识别当前规则分流。
- `docs/design/meta_audit_lifecycle_spec.md`：§6–7。
- `docs/design/ingestion_quality_disposition_spec.md`：§12、14。
- `docs/design/stock_1min_quality_disposition_spec.md`：§7–9。
- `docs/design/stock_1min_ingestion_proposal.md`：§11、13、11-17 追加。
- `docs/design/stock_1min_local_parquet_contract.md`：§10。
- `docs/design/stock_st_ingestion_proposal.md`：实现／验收段；完整章节定位：§1–3、§4 验收边界。
- `docs/design/index_basic_ingestion_proposal.md`：实现／验收段；完整章节定位：§1–4，§5 的方案修订及验证范围。
- `docs/design/index_member_all_ingestion_proposal.md`：实现／验收段；完整章节定位：§1–5.1，§6–7 实验范围。
- `docs/design/bse_mapping_ingestion_proposal.md`：实现／验收段；完整章节定位：§1–3，§4–5 验收来源。
- `docs/design/stock_daily_ingestion_proposal.md`：实现／验收段；完整章节定位：开头 11-12 修订、§1–3、§5，§4–6 验收范围。
- `docs/design/daily_basic_ingestion_proposal.md`：实现／验收段；完整章节定位：开头修订、§2–5，§6–8 验收范围。
- `docs/design/adj_factor_ingestion_proposal.md`：实现／验收段；完整章节定位：§1、3–5，§2、6–8 证据与验收范围。
- `docs/design/stk_limit_ingestion_proposal.md`：实现／验收段；完整章节定位：开头、§2–3、§5，§6 的零下限修订／历史验收。
- `docs/design/index_daily_ingestion_proposal.md`：实现／验收段；完整章节定位：§2–4、6、8，§7 验收范围。
- `docs/design/index_weight_ingestion_proposal.md`：实现／验收段；完整章节定位：§1–3，§4 入口和 §5 验收范围。
- `docs/operations/daily_backfill_2025_timing_20261106.md`：统计范围、瓶颈、SQL 原型和暂停。
- `docs/operations/ingestion_performance_optimization_20261106.md`：审计关联、配额依据、恢复实测。
- `docs/operations/daily_backfill_validation_tuning_20261110.md`：实测／可复用经验、暂停未实现。
- `docs/operations/daily_backfill_rebuilt_resume_20261110.md`：等价 Serving 实现调整。
- `docs/design/stock_daily_sw_industry_serving.md`：§4–6。
- `dbt/README.md`：各日期历史验收、已删演示产物。

## 必要附件与静态代码／测试

- `docs/research/adj-factor-ingestion-summary-2026-10-30.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/adj-factor-onboarding-summary-2026-10-30.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/daily-basic-ingestion-summary-2026-10-30.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/daily-basic-onboarding-summary-2026-10-30.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/daily-ingestion-summary-2026-10-22.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/dbt-serving-validation-2026-11-02.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/dbt-warehouse-live-validation-2026-11-02.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/index-basic-ingestion-summary-2026-10-21.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/index-basic-simple-summary-2026-10-22.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/index-daily-batch-summary-2026-10-22.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/index-member-all-ingestion-summary-2026-11-02.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/index-weight-ingestion-summary-2026-11-02.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/stk-limit-ingestion-summary-2026-10-29.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/stk-limit-onboarding-summary-2026-10-29.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `docs/research/stock-st-ingestion-summary-2026-10-21.json`：历史研究／实现摘要：核顶层、场景和必要样本；早新版、离线／实时区分，不逐请求重验。
- `dbt/models/stock_daily_with_sw_industry.sql`：只静态核等价表达的当前形式。
- `tests/test_dbt_serving.py`：静态核端点／输出用例。

## 维护边界、引用与任务依赖

- `docs/reference/ingestion-interfaces.md`（写入责任 T31）：控制模型、Protocol 签名、阶段输入输出、可选写入关系和注入调用约定。本任务引用、不复制维护，也不修改该页。
- `docs/specs/meta-audit.md`（写入责任 T09）：审计对象、执行结局、中断收尾、证据和留存期限。本任务引用、不复制维护，也不修改该页。
- `docs/specs/source-runtime.md`（写入责任 T12）：通信、超时／有限重试、worker／会话隔离、并发熔断及请求证据。本任务引用、不复制维护，也不修改该页。
- `docs/contracts/serving/stock_daily_with_sw_industry.md`（写入责任 T29）：行业输出粒度、闭区间 join、NULL／重复匹配、构建门禁和非 PIT。本任务引用、不复制维护，也不修改该页。
- `docs/contracts/serving/stock_1min_with_reference.md`（写入责任 T30）：参考价初值／日内派生、NULL、当前发布版本及查询成本。本任务引用、不复制维护，也不修改该页。
- `docs/archive/backfills/README.md`（写入责任 T48）：三轨计划与单日 Pilot的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。

最终整合的写作前置任务：

- 无必须先交付的写作任务。

这些是文档交付依赖，不是 Dataset 的业务依赖。不要求等待所有相互引用页才开始起草；原文已足够时先完成无争议正文。硬依赖尚未交付则报告最终整合未完成；已交付但含局部待决／仅方案材料时，引用其明确边界即可，不等同要求先裁决所有政策。其他相互引用仅是引用核对，不能构造循环阻塞。

## 待决问题与可继续部分

- 无已知必须先裁决的本任务语义问题。新发现只影响相关章节；明确报告后继续其余内容。
- 只新写列明的主题文档／导航；旧文、JSON／CSV、脚本、日志和固定夹具不搬迁、不删除、不复制替代原件、不改路径或字节。正式物理归档／路径切换留后续实施；本阶段用原路径和 Git 固定版本保留追溯。


关联问题（本任务仅按职责记录或引用，不维护争议规则，不因此扩大待决范围）：

- E1（历史理由缺证）：所读材料可重建行为变化，但不足以证明最初统一验收讨论以及 TIME／参考价位置调整的完整动机和原始批准链。发生时期、实际补写日期、原文自述确认、独立批准依据与事后分析分开；只有有出处的理由进入已记录决策，无依据处明确写证据缺失，不用现代码反推当时想法。可继续写已证事实、前后行为、可引用的理由和证据缺失，不因缺证放弃整个页面。

## 交付物与通用验收

- 交付上述允许路径中的完整文稿（AGENTS 核对任务可无差异交付），不另建覆盖日志、决策或辅助实现文件。必要的关键来源、例外和待决在正文合理位置或文末注明；入口保持简洁，AGENTS 不为统一模板加说明段。
- 文档地位、维护责任和跨页引用清楚；不得只扩写画像或引用本任务包冒充业务来源。每项关键 invariant、政策、特殊授权、状态数字和验证结论须能定位原文／版本；未知依据明确缺失。
- 若有待决章节，必须给出双方来源、未决范围和可继续部分；这属于可审阅交付，不用空实现／笼统 TODO 替代无争议正文。不能声称争议已解决或生产可启用。
- 用静态文本、目标文件差异和相对链接检查验收；区分目标未生成、既有断链、历史缺失和新断链。引用尚未交付时可以标“目标待落地”，最终回复列出，不能擅自代写其他目标。文档交付不需要运行全量测试或生产命令。
- 最终回复列出改动文件、实际核读／检查、未执行验证、局部待决／链接依赖、是否新增抽象／改接口／设计假设（本任务不允许这些变更）。不要把核读原文中的旧验收报告说成本任务测试通过，不修改共享 task-index 记录状态。

## 本任务专属验收条件

- 869 秒与 77 秒等不同资源／范围结果非严格 A/B；墙钟和单调时钟、缺 prepare 计时、只读原型均说明。
- 所有原文自述测试结果标当时记录，不能说本任务运行通过；既有 stock_basic 跳过保留。
- dbt 两份摘要分离线／实时，不把已删演示库当可重放材料；E1 历史理由缺证不补造。

