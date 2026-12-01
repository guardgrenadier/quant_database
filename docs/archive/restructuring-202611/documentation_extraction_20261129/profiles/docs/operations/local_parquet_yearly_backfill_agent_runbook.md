# docs/operations/local_parquet_yearly_backfill_agent_runbook.md

## 文档画像

本地分钟历史回填专项执行参考，自述是后续该专项的执行权威，涵盖 Meta 优先、逐日继续／停止、夜间执行器及冷热入口。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/backfills/` | 历史专项自动化、已授权继续与熔断的精确范围 | 第 1–2、5–7 节 |
| `docs/operations/minute-storage.md`；`docs/contracts/sources/local-minute-parquet.md` | 冷区 repair/recover、一日一文件、源身份与未完成修复 | 第 2、6 节 |
| `docs/operations/daily-incremental.md`；`docs/proposals/backup-recovery.md` | 备份和独立对账的历史专项边界 | 第 3–4 节 |

## 必须让任务发布者知道的事项

常规 Meta 验收不能证明非目标旧事实逐行不变；只有列明的较大损坏风险触发独立检查，未做须明示。已知局部／全局错误继续、未发布依赖跳过与连续熔断各有严格条件，不可泛化为放行失败。本文提及先删旧备份须另授权，但当前 `AGENTS.md` 明确要求新副本验证后再删除旧副本，整理时不得用历史例外削弱该边界。本文是专项参考，不是本次授权；本次未检查执行器或生产。

## 编写时需要连同读取的材料

已读本地源契约、冷热手册和 AGENTS；`scripts/run_local_minute_overnight.py` 与本地执行器状态未核查。
