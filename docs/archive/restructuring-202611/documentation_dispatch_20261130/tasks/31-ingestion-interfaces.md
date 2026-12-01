# T31 Ingestion 接口参考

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

文档地位：**当前实现与接口参考**。允许创建／修改的文件仅为：

- `docs/reference/ingestion-interfaces.md`

- 控制模型、Dataset／SourceAdapter Protocol、阶段输入输出、调用约定、代码地图及局部实现限制。
- 准确区分 table、可选 write_table 的默认回退和 Runner publish_fn；不通过文档新增 Protocol 必填属性。

## 必读原文与具体定位

- `docs/design/ingestion_v3.2_implementation.md`：一至三。
- `docs/design/stock_1min_ingestion_proposal.md`：§10 决议 #24、#27，§12–13；必须补回共享接口来源。
- `docs/design/stock_1min_cold_hot_storage_spec.md`：§5、8。

## 必要附件与静态代码／测试

- `src/quant_data/core/models.py`：Scope.request_units、Dataset.dependencies(params, con)、SourceAdapter.prepare(delivery, scope, con, pins) 等签名。
- `src/quant_data/core/deps.py`：阶段调用及可选属性／注入。
- `src/quant_data/core/runner.py`：阶段调用及可选属性／注入。
- `src/quant_data/core/validation.py`：阶段调用及可选属性／注入。
- `src/quant_data/core/publisher.py`：阶段调用及可选属性／注入。
- `src/quant_data/datasets/stock_1min_storage.py`：publish_fn 冷发布接缝。
- `tests/test_ingestion.py`：控制集合和调用边界。
- `tests/test_stock_1min_storage.py`：热／冷写入与元数据复用。

## 维护边界、引用与任务依赖

- `docs/architecture/overview.md`（写入责任 T07）：系统职责、术语、架构 invariant 与保证边界。本任务引用、不复制维护，也不修改该页。
- `docs/specs/ingestion.md`（写入责任 T08）：依赖固定／复核、Scope、唯一验收许可、原子发布与失败保护。本任务引用、不复制维护，也不修改该页。
- `docs/specs/minute-storage.md`（写入责任 T11）：逻辑 View／冷热边界、日文件、晋级、冷发布提交点及 recover 协议。本任务引用、不复制维护，也不修改该页。
- `docs/specs/meta-audit.md`（写入责任 T09）：审计对象、执行结局、中断收尾、证据和留存期限。本任务引用、不复制维护，也不修改该页。

最终整合的写作前置任务：

- T07：架构与 invariant；交付 `docs/architecture/overview.md`。
- T08：Ingestion 机制；交付 `docs/specs/ingestion.md`。
- T11：分钟物理存储协议；交付 `docs/specs/minute-storage.md`。

这些是文档交付依赖，不是 Dataset 的业务依赖。不要求等待所有相互引用页才开始起草；原文已足够时先完成无争议正文。硬依赖尚未交付则报告最终整合未完成；已交付但含局部待决／仅方案材料时，引用其明确边界即可，不等同要求先裁决所有政策。其他相互引用仅是引用核对，不能构造循环阻塞。

## 待决问题与可继续部分

- 无已知必须先裁决的本任务语义问题。新发现只影响相关章节；明确报告后继续其余内容。

## 交付物与通用验收

- 交付上述允许路径中的完整文稿（AGENTS 核对任务可无差异交付），不另建覆盖日志、决策或辅助实现文件。必要的关键来源、例外和待决在正文合理位置或文末注明；入口保持简洁，AGENTS 不为统一模板加说明段。
- 文档地位、维护责任和跨页引用清楚；不得只扩写画像或引用本任务包冒充业务来源。每项关键 invariant、政策、特殊授权、状态数字和验证结论须能定位原文／版本；未知依据明确缺失。
- 若有待决章节，必须给出双方来源、未决范围和可继续部分；这属于可审阅交付，不用空实现／笼统 TODO 替代无争议正文。不能声称争议已解决或生产可启用。
- 用静态文本、目标文件差异和相对链接检查验收；区分目标未生成、既有断链、历史缺失和新断链。引用尚未交付时可以标“目标待落地”，最终回复列出，不能擅自代写其他目标。文档交付不需要运行全量测试或生产命令。
- 最终回复列出改动文件、实际核读／检查、未执行验证、局部待决／链接依赖、是否新增抽象／改接口／设计假设（本任务不允许这些变更）。不要把核读原文中的旧验收报告说成本任务测试通过，不修改共享 task-index 记录状态。

## 本任务专属验收条件

- 决议 #24／27 与当前签名均有明确来源；prepare 上游读取 pin/recheck，不引入隐式连接旁路。
- frozen dataclass 不描述为内部 dict／DataFrame 深不可变。
- 职责／业务规则引用其他页，本页不成为第二套架构规范。

