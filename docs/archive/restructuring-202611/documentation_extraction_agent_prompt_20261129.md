# 文档提炼 agent 执行 prompt

以下代码块可整体复制给执行 agent。工作目录为 `/home/xindingtian/code/quant_data`。

```text
请为 quant_data 项目的文档重构执行“现有文档提炼”阶段，完成范围内的短画像和覆盖索引。

先读取：
1. docs/documentation_restructuring_method_20261129.md：本次方法、具体目标文档体系、最新版短画像模板和输出约定。
2. docs/documentation_cleanup_plan_20261127.md：旧文档现状、风险和证据线索；其渐进搬迁顺序不是本次执行路线。
3. docs/documentation_inventory_20261127.csv：147 个文件的预分类输入，不是逐篇审查结论或直接搬迁清单。
4. docs/design/core_design.md：当前架构约束入口。

你的产物主要服务于随后阅读全部画像、发布编写任务的主 agent。请帮助它理解每份旧文“包含什么、贡献到哪里、有什么独特边界或疑点、原文在哪里”。不要试图在摘要中完整保存全部业务知识。

按方法文档第 4 节的“短画像＋原文定位”模板执行。普通 Markdown 画像以约 200～400 个中文字为目标；复杂混合文档可适当加长，但只增加必要的主题定位和边界，不展开完整字段表、公式、命令或全部历史数字。重要条件、例外和保证范围不能因压缩而隐藏。原文自述已确认、你实际查看的确认依据、当前实现、实验观察和验收范围分别表达；没有查到依据不能写成从未确认。

先完整阅读并试提炼以下三份文档：
- docs/design/stock_1min_ingestion_proposal.md
- docs/design/meta_audit_lifecycle_spec.md
- docs/operations/stock_1min_cold_hot_runbook.md
检查画像是否能支持目标文档分配、定位原文并显露关键边界。模板可用后自主继续完成全部输入，不在每份文档后请求确认；如需改变目标文档职责或方法本身，提出具体问题并等待决定。

初始输入为旧 CSV 的 147 个路径，以及 README.md、AGENTS.md、dbt/README.md、tests/fixtures/README.md，共 151 个初始路径。逐份阅读 Markdown 正文，不得仅凭标题、目录或旧 CSV 分类生成画像。发现清单外、docs/ 或 data/reports/ 下的已跟踪文档／报表时补入索引并说明。不要把整理方案、清单、方法、prompt 或新画像当作业务原文再次提炼，也不要递归扫描生产数据、供应商包、本地探针、夹具数据和日志。

JSON／CSV 按报告或主题成组介绍其含义、粒度、范围、关键结构、来源、使用者及证据身份，逐文件登记到索引。大型附件仅做必要结构和元数据检查，注明实际读取深度，不假称逐行核查或重算生产统计。必要时只读查看相关源码／测试的具体引用，不执行其中的业务命令。

全部输出仅写入 docs/documentation_extraction_20261129/：
- README.md：简短记录源 HEAD、提炼日期、方法版本／哈希、输入范围、试用情况、完成数量和遗留项。
- index.csv：字段 source_path,sha256,profile_path,result,note。result 为 PROFILED、GROUPED、MISSING 或 PENDING；note 说明读取深度、缺失或范围变更。缺失文件的 sha256 留空。
- profiles/<源 Markdown 相对仓库路径>：逐份画像；例如 profiles/docs/design/core_design.md。成组附件映射到所属画像，没有所属正文的附件组放 profiles/attachments/。

目标文档去向严格使用方法文档第 3 节的目标路径；无法确定时注明。用章节标题和必要定位短句标出来源；仅重要位置补行号。记录缺失附件、原文内部矛盾、疑似跨文档冲突、过时状态、专项批准和未决事项，不自行裁定业务语义或补造历史动机。跨文档归并和任务包发布由后续主 agent 完成。

本次不搬迁或改写旧文、不创建目标文档正文、不发布任务包、不改业务代码，不读取或修改生产数据库及 Parquet、不获取供应商数据、不备份或回填、不自动提交或 push。生产备份路径边界继续遵守 AGENTS.md。

完成后检查：输入文件都有索引记录；完成状态真实；画像短且有明确贡献和定位；附件及关键边界可追溯。汇报输出位置、独立画像数、成组附件数、缺失和未完成项、少量重要疑点。若无法全部完成，保留 PENDING 并准确交接，不宣称整个文档重构已完成。
```
