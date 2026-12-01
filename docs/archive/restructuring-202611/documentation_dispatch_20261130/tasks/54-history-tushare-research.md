# T54 Tushare 官方探查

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

- `docs/archive/research/README.md`
- `docs/archive/research/tushare-official-202610.md`

- 保存官方接口探查的问题、来源分层、56／105 请求、176 HTTP 尝试、各场景结果与范围局限；早期 Schema／Scope／Unit 建议按版本身份保存。
- research/README 导航六组研究主题及各自摘要／缺失正文状态；供应商随包资料保持第三方身份。

历史新文件是主题整理稿／导航，不代表旧原文和附件已物理归档。按来源组保留原路径、版本、日期、授权范围和验证深度；未搬迁的附件继续链接原位置。不可变基线、JSON／CSV 和运行时消费者不拆散、不改字节；物理迁移与最终入口切换另立任务。

## 必读原文与具体定位

- `docs/research/tushare-official-stock-suspend-2026-10-13.md`，固定 Git 版本 `6c100266ad7ec932b5363465bd43ad9666a332a4`：全文，特别 §1–4 观察、§5–6 当时契约／建议。只读定位：`git show 6c100266ad7ec932b5363465bd43ad9666a332a4:docs/research/tushare-official-stock-suspend-2026-10-13.md`；不要恢复／覆盖旧工作树路径。
- `docs/research/tushare-official-trade-calendar-2026-10-16.md`，固定 Git 版本 `6c100266ad7ec932b5363465bd43ad9666a332a4`：全文，§1–4 观察、项目选择和真实运行自述。只读定位：`git show 6c100266ad7ec932b5363465bd43ad9666a332a4:docs/research/tushare-official-trade-calendar-2026-10-16.md`；不要恢复／覆盖旧工作树路径。
- `docs/research/tushare-official-daily-index-2026-10-14.md`：全文；分别 §1–3／4 旧建议，及 §1–7／8 旧建议／9 中断。
- `docs/research/tushare-official-st-index-2026-10-20.md`：全文；分别 §1–3／4 旧建议，及 §1–7／8 旧建议／9 中断。

## 必要附件与静态代码／测试

- `docs/research/tushare-official-probe-summary-2026-10-13.json`：历史派生摘要；看顶层、场景和必要样本，不逐请求重验。
- `docs/research/tushare-official-daily-index-probe-summary-2026-10-14.json`：历史派生摘要；看顶层、场景和必要样本，不逐请求重验。
- `docs/research/tushare-official-st-index-summary-2026-10-20.json`：历史派生摘要；看顶层、场景和必要样本，不逐请求重验。
- `docs/research/tushare-official-trade-calendar-summary-2026-10-16.json`，固定 Git 版本 `6c100266ad7ec932b5363465bd43ad9666a332a4`：10 请求结构摘要，额外历史来源，未恢复工作树。只读定位：`git show 6c100266ad7ec932b5363465bd43ad9666a332a4:docs/research/tushare-official-trade-calendar-summary-2026-10-16.json`；不要恢复／覆盖旧工作树路径。

## 维护边界、引用与任务依赖

- `docs/contracts/datasets/stock_basic.md`（写入责任 T13）：该 Dataset 的最终业务含义、Scope／依赖／Unit、字段／单位／NULL、零行、验收及修订政策。本任务引用、不复制维护，也不修改该页。
- `docs/contracts/datasets/trade_calendar.md`（写入责任 T14）：该 Dataset 的最终业务含义、Scope／依赖／Unit、字段／单位／NULL、零行、验收及修订政策。本任务引用、不复制维护，也不修改该页。
- `docs/contracts/datasets/suspend_daily.md`（写入责任 T15）：该 Dataset 的最终业务含义、Scope／依赖／Unit、字段／单位／NULL、零行、验收及修订政策。本任务引用、不复制维护，也不修改该页。
- `docs/archive/research/galaxy-interfaces-and-runtime-202610.md`（写入责任 T55）：银河接口、性能与比较的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/research/galaxy-auction-bse-and-preclose-202609-202610.md`（写入责任 T56）：竞价、北交所与除权研究的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/research/local-minute-surveys-202609-202610.md`（写入责任 T57）：本地分钟文件调查的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/research/historical-identity-and-suspension-202611.md`（写入责任 T58）：历史身份与停复牌研究的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/research/minute-snapshot-reconstruction-20261023.md`（写入责任 T59）：撤销的快照重建研究的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。

最终整合的写作前置任务：

- T55：银河接口、性能与比较；交付 `docs/archive/research/galaxy-interfaces-and-runtime-202610.md`。
- T56：竞价、北交所与除权研究；交付 `docs/archive/research/galaxy-auction-bse-and-preclose-202609-202610.md`。
- T57：本地分钟文件调查；交付 `docs/archive/research/local-minute-surveys-202609-202610.md`。
- T58：历史身份与停复牌研究；交付 `docs/archive/research/historical-identity-and-suspension-202611.md`。
- T59：撤销的快照重建研究；交付 `docs/archive/research/minute-snapshot-reconstruction-20261023.md`。

这些是文档交付依赖，不是 Dataset 的业务依赖。不要求等待所有相互引用页才开始起草；原文已足够时先完成无争议正文。硬依赖尚未交付则报告最终整合未完成；已交付但含局部待决／仅方案材料时，引用其明确边界即可，不等同要求先裁决所有政策。其他相互引用仅是引用核对，不能构造循环阻塞。

## 待决问题与可继续部分

- 无已知必须先裁决的本任务语义问题。新发现只影响相关章节；明确报告后继续其余内容。
- 只新写列明的主题文档／导航；旧文、JSON／CSV、脚本、日志和固定夹具不搬迁、不删除、不复制替代原件、不改路径或字节。正式物理归档／路径切换留后续实施；本阶段用原路径和 Git 固定版本保留追溯。

## 交付物与通用验收

- 交付上述允许路径中的完整文稿（AGENTS 核对任务可无差异交付），不另建覆盖日志、决策或辅助实现文件。必要的关键来源、例外和待决在正文合理位置或文末注明；入口保持简洁，AGENTS 不为统一模板加说明段。
- 文档地位、维护责任和跨页引用清楚；不得只扩写画像或引用本任务包冒充业务来源。每项关键 invariant、政策、特殊授权、状态数字和验证结论须能定位原文／版本；未知依据明确缺失。
- 若有待决章节，必须给出双方来源、未决范围和可继续部分；这属于可审阅交付，不用空实现／笼统 TODO 替代无争议正文。不能声称争议已解决或生产可启用。
- 用静态文本、目标文件差异和相对链接检查验收；区分目标未生成、既有断链、历史缺失和新断链。引用尚未交付时可以标“目标待落地”，最终回复列出，不能擅自代写其他目标。文档交付不需要运行全量测试或生产命令。
- 最终回复列出改动文件、实际核读／检查、未执行验证、局部待决／链接依赖、是否新增抽象／改接口／设计假设（本任务不允许这些变更）。不要把核读原文中的旧验收报告说成本任务测试通过，不修改共享 task-index 记录状态。

## 本任务专属验收条件

- Git 两份可读正文不等于原响应仍存在；suspend-daily-ingestion-validation 引用仍未找到，不补造。
- Tushare 月权重分页未取尽、人为中断和完整零行分别表达；旧因子改写推断与后续契约区别。
- 研究目录导航不复制当前规则；不把单次文档自述已确认升级为独立批准证据。

