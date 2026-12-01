# T33 研究使用指南

状态：**局部待决**。状态表示材料／决策准备度，不表示本任务已执行。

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

文档地位：**研究使用指南**。允许创建／修改的文件仅为：

- `docs/guides/data-usage.md`

- 查询 Canonical／Serving，用 Coverage 解释缺行与合法零行，分钟状态和特殊首根，未知聚合、修订、历史身份／属性和非 PIT。
- 示例 SQL 静态核字段／关系；写明完整成交额和 VWAP 对未知传播，不让 SUM 忽略 NULL 返回部分和。

## 必读原文与具体定位

- `docs/design/core_design.md`：三、六。
- `README.md`：数据查询和 dbt 示例。
- `dbt/README.md`：两模型契约。
- `data/reports/daily_gap_status_20261127/README.md`：合法空发布、质量处置、参考快照。
- `data/reports/minute_gap_status_20261125/README.md`：开头、量额未知和历史覆盖含义。
- `docs/design/stock_1min_quality_disposition_spec.md`：§6。
- `docs/design/ingestion_quality_disposition_spec.md`：§8。
- `docs/design/stock_1min_ingestion_proposal.md`：§4、7.4。
- `docs/design/stock_1min_local_parquet_contract.md`：§9。
- `docs/design/adj_factor_ingestion_proposal.md`：§1、5。

## 必要附件与静态代码／测试

- `dbt/models/stock_daily_with_sw_industry.sql`：实际输出。
- `dbt/models/stock_1min_with_reference.sql`：参考价表达。
- `data/reports/daily_gap_status_20261127/summary.json`：仅作注明日期的示例，不能重算现状。
- `data/reports/minute_gap_status_20261127/summary.json`：同上。

## 维护边界、引用与任务依赖

- `docs/contracts/datasets/stock_1min.md`（写入责任 T26）：该 Dataset 的最终业务含义、Scope／依赖／Unit、字段／单位／NULL、零行、验收及修订政策。本任务引用、不复制维护，也不修改该页。
- `docs/contracts/datasets/stk_limit.md`（写入责任 T23）：该 Dataset 的最终业务含义、Scope／依赖／Unit、字段／单位／NULL、零行、验收及修订政策。本任务引用、不复制维护，也不修改该页。
- `docs/contracts/datasets/adj_factor.md`（写入责任 T22）：该 Dataset 的最终业务含义、Scope／依赖／Unit、字段／单位／NULL、零行、验收及修订政策。本任务引用、不复制维护，也不修改该页。
- `docs/contracts/serving/stock_daily_with_sw_industry.md`（写入责任 T29）：行业输出粒度、闭区间 join、NULL／重复匹配、构建门禁和非 PIT。本任务引用、不复制维护，也不修改该页。
- `docs/contracts/serving/stock_1min_with_reference.md`（写入责任 T30）：参考价初值／日内派生、NULL、当前发布版本及查询成本。本任务引用、不复制维护，也不修改该页。
- `docs/status/daily-gaps.md`（写入责任 T37）：非分钟各粒度覆盖、失败／未执行尾部、质量残余及参考快照新鲜度。本任务引用、不复制维护，也不修改该页。
- `docs/status/minute-gaps.md`（写入责任 T38）：分钟股票日互斥缺口、未知状态、尾部和质量残余的有时点事实。本任务引用、不复制维护，也不修改该页。

最终整合的写作前置任务：

- T29：日线行业输出；交付 `docs/contracts/serving/stock_daily_with_sw_industry.md`。
- T30：分钟参考价输出；交付 `docs/contracts/serving/stock_1min_with_reference.md`。
- T37：非分钟覆盖与缺口；交付 `docs/status/daily-gaps.md`。
- T38：分钟覆盖与缺口；交付 `docs/status/minute-gaps.md`。

这些是文档交付依赖，不是 Dataset 的业务依赖。不要求等待所有相互引用页才开始起草；原文已足够时先完成无争议正文。硬依赖尚未交付则报告最终整合未完成；已交付但含局部待决／仅方案材料时，引用其明确边界即可，不等同要求先裁决所有政策。其他相互引用仅是引用核对，不能构造循环阻塞。

## 待决问题与可继续部分

- U1（字段政策文字冲突，未裁决）：docs/design/ingestion_quality_disposition_spec.md §7 及 docs/design/stk_limit_ingestion_proposal.md 开头笼统称原始 NULL／部分零值阻断；专稿 §2–3／5、综合实现 §5.9 却允许普通 pre_close NULL／0 和 down_limit=0 并告警。Adapter 只拒绝原始上下限 NULL；test_source_values_null_zero_open_categories_and_extremes 保留普通值。不得以日期、代码或自述确认选择一边。用户可确认保留专属逐字段语义并修正宽泛表述，或另立更严格政策变更；本任务不选择、不改实现。
- U2（无须扣减 09:30 的政策范围未明）：docs/design/stock_1min_quality_disposition_spec.md §3 排除需要 925/930 扣减且金额不可用的情形；src/quant_data/sources/galaxy/stock_1min.py 的 _zero_amount_unknown（第 70–80 行，按函数定位）使用 kline_time%10000<>930 一律排除 09:30。现有测试验证 930 阻断，未找到无 925、无需扣减 09:30 的独立批准或专门测试。不可擅自纳入政策，也不可用代码把原文改成新的全面禁令；仅该边界待决。其余完整交付、可信身份/OHLC、正量精确缩放、源零额、其他 ERROR 阻断等条件可写。

## 交付物与通用验收

- 交付上述允许路径中的完整文稿（AGENTS 核对任务可无差异交付），不另建覆盖日志、决策或辅助实现文件。必要的关键来源、例外和待决在正文合理位置或文末注明；入口保持简洁，AGENTS 不为统一模板加说明段。
- 文档地位、维护责任和跨页引用清楚；不得只扩写画像或引用本任务包冒充业务来源。每项关键 invariant、政策、特殊授权、状态数字和验证结论须能定位原文／版本；未知依据明确缺失。
- 若有待决章节，必须给出双方来源、未决范围和可继续部分；这属于可审阅交付，不用空实现／笼统 TODO 替代无争议正文。不能声称争议已解决或生产可启用。
- 用静态文本、目标文件差异和相对链接检查验收；区分目标未生成、既有断链、历史缺失和新断链。引用尚未交付时可以标“目标待落地”，最终回复列出，不能擅自代写其他目标。文档交付不需要运行全量测试或生产命令。
- 最终回复列出改动文件、实际核读／检查、未执行验证、局部待决／链接依赖、是否新增抽象／改接口／设计假设（本任务不允许这些变更）。不要把核读原文中的旧验收报告说成本任务测试通过，不修改共享 task-index 记录状态。

## 本任务专属验收条件

- 涨跌停特例和无须扣减 09:30 的争议示例留待决，其他查询方法完成；不得发明实测查询结果。
- 零记录、合法空发布、失败保留旧版、未执行、UNKNOWN 分开；PUBLISHED 不等于真值无缺或当日终态。

