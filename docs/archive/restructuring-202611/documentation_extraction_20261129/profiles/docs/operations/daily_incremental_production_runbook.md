# docs/operations/daily_incremental_production_runbook.md

## 文档画像

2026-11-27 拟稳态每日增量手册，混合静态生产基线、首次补窗、各 Dataset 时序、分钟修订观察、权重延迟轨、维护和恢复点要求；不代表自动调度已实现。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/operations/daily-incremental.md` | 按 Coverage 计算补窗、依赖次序、T/P1、P3 观察、失败隔离和验收 | 第 1–7、10–11 节 |
| `docs/operations/minute-storage.md`；`docs/reference/cli.md` | status/verify、晋级、recover、Meta 维护和参数入口 | 第 4、8、10 节 |
| `docs/proposals/backup-recovery.md`；`docs/status/production.md` | 当前布局完整恢复缺口、单恢复点安全顺序及当时旧备份 | 第 2.3、9 节 |
| `docs/status/daily-gaps.md`；`docs/status/minute-gaps.md` | 11 月 27 日补窗与历史失败快照 | 第 2.1 节 |

## 必须让任务发布者知道的事项

旧恢复点是冷热迁移前原生布局，复制 DuckDB 不包含冷文件；正文要求完整一致恢复材料，同时明确通用日常备份 CLI 尚未实现，不能据步骤宣称完整灾备已解决。每日主链、权重延迟及历史缺口分开；P3 仅首周观察，未观察修订不证明终态。备份只写 D 盘指定目录，新副本验证后才删除旧副本，未知多份停止。所有状态为文档时点，本次未访问生产、执行命令或验证备份。

## 编写时需要连同读取的材料

已读 `AGENTS.md`、冷热手册和 11 月 27 日两份缺口报告；`scripts/run_local_minute_overnight.py`、完整恢复证据及实际 CLI 尚未核查。
