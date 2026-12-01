# README.md

## 文档画像

项目入口兼综合使用说明：十四项 Dataset、各 CLI 示例与部分契约、审计、dbt、环境、数据商和多阶段生产回填／清理历史。多个“当前”描述实际对应不同日期。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `README.md`；`docs/README.md` | 项目定位、环境准备和原有导航 | 开头、「开发环境与接口探查」 |
| `docs/contracts/datasets/stock_basic.md`；`docs/contracts/datasets/trade_calendar.md`；`docs/contracts/datasets/suspend_daily.md` | 缺独立提案的基础 Dataset 规则和边界线索 | 各自 Ingestion 章节 |
| `docs/contracts/datasets/stock_st.md`；`docs/contracts/datasets/index_basic.md`；`docs/contracts/datasets/index_member_all.md`；`docs/contracts/datasets/stock_daily.md`；`docs/contracts/datasets/index_daily.md`；`docs/contracts/datasets/index_weight.md`；`docs/contracts/datasets/daily_basic.md`；`docs/contracts/datasets/adj_factor.md`；`docs/contracts/datasets/stk_limit.md`；`docs/contracts/datasets/bse_mapping.md`；`docs/contracts/datasets/stock_1min.md` | 各 Dataset 使用、范围及交付摘要 | 各 Dataset 章节 |
| `docs/reference/cli.md`；`docs/specs/meta-audit.md`；`dbt/README.md` | 示例、审计维护与 Serving 入口 | 各 Ingestion 章节、「Meta 审计维护」「dbt Serving」 |
| `docs/status/production.md`；`docs/archive/backfills/` | 有日期的生产准备、回填与清理记录 | 「日频回填状态」「生产准备状态」「本地生产数据与旧分钟清理」 |
| `docs/archive/research/` | 已归档旧中转源与官方源证据关系 | 「数据商接口」「旧项目归档」 |

## 必须让任务发布者知道的事项

- 文中 11 月 3 日生产准备、11 月 6 日回填及末尾 Pilot 等是历史阶段；部分后续状态已变，不能将不同日期的数字拼成现状。旧 WSL 全库备份仅为历史路径；现行路径受 `AGENTS.md` 约束。
- `daily_basic` 章节称 close 必填，`stk_limit` 章节称上下限必填；较后质量处置及 11 月 27 日状态报告描述精确政策下的 NULL，需连同政策条件核对，不自行判定旧语句与现行契约的关系。
- README 引用三份旧研究 Markdown：`tushare-official-stock-suspend-2026-10-13.md`、`tushare-official-trade-calendar-2026-10-16.md`、`suspend-daily-ingestion-validation-2026-10-16.md`；本次检查当前工作树路径均不存在，未检查 Git 历史，不能推断从未存在。

## 编写时需要连同读取的材料

`docs/design/core_design.md`、`docs/design/meta_audit_lifecycle_spec.md`、`dbt/README.md`、`AGENTS.md`、两份 11 月 27 日缺口正文已在本次阅读；README 所列其余契约、历史执行和源码链接仍须逐项核查。
