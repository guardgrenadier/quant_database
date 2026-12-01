# T47 历史总导航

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

- `docs/archive/README.md`

- 历史主题总目录、时间范围、原路径／Git 版本说明、缺失材料及当前规范／状态的返回入口。
- 五组回填、迁移、六组研究、实现历史、旧设计和报表各有主保存位置；不重写各主题正文。

历史新文件是主题整理稿／导航，不代表旧原文和附件已物理归档。按来源组保留原路径、版本、日期、授权范围和验证深度；未搬迁的附件继续链接原位置。不可变基线、JSON／CSV 和运行时消费者不拆散、不改字节；物理迁移与最终入口切换另立任务。

## 必读原文与具体定位

- `docs/documentation_restructuring_method_20261129.md`：§3.8 的历史职责与保护边界。
- `docs/archive/backfills/README.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/backfills/pilot-2013-and-2026.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/backfills/daily-2023-2026.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/backfills/daily-rebuild-and-quality-deferrals-2013-2022.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/backfills/local-minute-2013-2024.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/backfills/galaxy-minute-2025-repair.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/backfills/minute-gap-repairs-2013-2025.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/backfills/cold-amount-repair-20261126.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/migrations/README.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/migrations/first-cold-hot-20261126.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/research/README.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/research/tushare-official-202610.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/research/galaxy-interfaces-and-runtime-202610.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/research/galaxy-auction-bse-and-preclose-202609-202610.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/research/local-minute-surveys-202609-202610.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/research/historical-identity-and-suspension-202611.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/research/minute-snapshot-reconstruction-20261023.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/implementation-notes/README.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/implementation-notes/ingestion-validation.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/implementation-notes/performance-202611.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/implementation-notes/serving-202611.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/superseded-designs/README.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/superseded-designs/v3.1.1-to-v3.2.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/reports/README.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/reports/daily-failure-units-20261112.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/reports/storage-usage-20261113.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/archive/reports/minute-gap-status-20261125.md`：由唯一责任任务生成的历史正文／导航，完整核目录、时期、原路径和证据边界。
- `docs/documentation_extraction_20261129/index.csv`：覆盖导航与原路径／身份，不当业务证据。

## 必要附件与静态代码／测试

- 无额外附件或代码；不得为补证访问生产或外部服务。

## 维护边界、引用与任务依赖

- `docs/archive/backfills/README.md`（写入责任 T48）：三轨计划与单日 Pilot的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/migrations/README.md`（写入责任 T53）：首次冷热迁移与清理的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/research/README.md`（写入责任 T54）：Tushare 官方探查的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/implementation-notes/README.md`（写入责任 T60）：实现、性能与 Serving 验收历史的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/superseded-designs/README.md`（写入责任 T61）：旧架构与未采用路线导航的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `docs/archive/reports/README.md`（写入责任 T62）：历史失败、空间和分钟报表的来源、发生时期、执行／观察范围及证据局限；历史授权不转成当前权限。本任务引用、不复制维护，也不修改该页。
- `data/reports/README.md`（写入责任 T63）：机器附件的日期、粒度、来源、身份与消费者，旧新快照分别导航。本任务引用、不复制维护，也不修改该页。

最终整合的写作前置任务：

- T48：三轨计划与单日 Pilot；交付 `docs/archive/backfills/README.md`、`docs/archive/backfills/pilot-2013-and-2026.md`。
- T49：首轮日频回填 2023–2026；交付 `docs/archive/backfills/daily-2023-2026.md`。
- T50：日频重建、延期与 211 基线；交付 `docs/archive/backfills/daily-rebuild-and-quality-deferrals-2013-2022.md`。
- T51：本地分钟年度与 2025 失败修复；交付 `docs/archive/backfills/local-minute-2013-2024.md`、`docs/archive/backfills/galaxy-minute-2025-repair.md`。
- T52：分钟定向修复及冷 amount 修复；交付 `docs/archive/backfills/minute-gap-repairs-2013-2025.md`、`docs/archive/backfills/cold-amount-repair-20261126.md`。
- T53：首次冷热迁移与清理；交付 `docs/archive/migrations/README.md`、`docs/archive/migrations/first-cold-hot-20261126.md`。
- T54：Tushare 官方探查；交付 `docs/archive/research/README.md`、`docs/archive/research/tushare-official-202610.md`。
- T55：银河接口、性能与比较；交付 `docs/archive/research/galaxy-interfaces-and-runtime-202610.md`。
- T56：竞价、北交所与除权研究；交付 `docs/archive/research/galaxy-auction-bse-and-preclose-202609-202610.md`。
- T57：本地分钟文件调查；交付 `docs/archive/research/local-minute-surveys-202609-202610.md`。
- T58：历史身份与停复牌研究；交付 `docs/archive/research/historical-identity-and-suspension-202611.md`。
- T59：撤销的快照重建研究；交付 `docs/archive/research/minute-snapshot-reconstruction-20261023.md`。
- T60：实现、性能与 Serving 验收历史；交付 `docs/archive/implementation-notes/README.md`、`docs/archive/implementation-notes/ingestion-validation.md`、`docs/archive/implementation-notes/performance-202611.md`、`docs/archive/implementation-notes/serving-202611.md`。
- T61：旧架构与未采用路线导航；交付 `docs/archive/superseded-designs/README.md`、`docs/archive/superseded-designs/v3.1.1-to-v3.2.md`。
- T62：历史失败、空间和分钟报表；交付 `docs/archive/reports/README.md`、`docs/archive/reports/daily-failure-units-20261112.md`、`docs/archive/reports/storage-usage-20261113.md`、`docs/archive/reports/minute-gap-status-20261125.md`。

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

- 导航覆盖所有主题／campaign，新稿存在性与旧文尚未物理搬迁分别说明。
- 四条缺失引用：两份可按固定 Git 版本读取，两份所查可达历史尚未找到；不补造，也不把缺失等同从未存在。
- 重构画像／矩阵／任务包是工作材料，后续收尾退出日常入口，不建平行规范。

