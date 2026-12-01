# data/reports/daily_failure_units_20261112T111028+0800/README.md

## 文档画像

2026-11-12 七项日频失败／延期历史快照，按 Dataset/Unit 去重并衔接 Run、请求、Coverage 与 Publication；正文已标记旧 211 个待处理项后来均已发布。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/reports/` | 统计范围、失败与已发布划分、旧延期证据及当时缺失文件 | 开头、各 Dataset 表、文末 |
| `docs/status/daily-gaps.md` | 旧基线与后续状态衔接的来源，不作为当前待办 | 历史快照说明 |

## 必须让任务发布者知道的事项

只包含已有失败或延期的 Unit，不覆盖未请求或未生成失败的空白范围；Unit 粒度按 Dataset 不同。原文只称当时路径检查发现一个历史请求证据缺失，本次未实际检查原始证据；未经重新核对不能当作现在的缺口或完整普查。

## 编写时需要连同读取的材料

同目录附件为历史报表快照：`all_failed_or_deferred_units.csv` 是每 Dataset/Unit 总表，`current_unresolved_units.csv` 是当时未解决子集，列含 Coverage、Run、Publication、错误和证据路径；`summary.json` 为范围和汇总。来源是原文所述只读 Meta 与延期台账；供追溯者核对，非原始供应商响应。CSV 本次只看列名和首行；JSON 看顶层结构，未逐项核对或重算。后续现状见 `data/reports/daily_gap_status_20261127/README.md`。
