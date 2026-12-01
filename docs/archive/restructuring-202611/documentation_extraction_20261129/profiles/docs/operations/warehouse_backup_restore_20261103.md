# docs/operations/warehouse_backup_restore_20261103.md

## 文档画像

2026-11-03 生产 DuckDB 全文件备份及本机临时恢复查询演练记录，覆盖表、Meta、View 与版本计数。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/backfills/` | 当时的备份身份与临时恢复核验 | 「保留备份」「临时恢复核验」 |
| `docs/proposals/backup-recovery.md`；`docs/status/production.md` | 旧原生库演练范围和不包括的恢复材料 | 「当前边界」 |

## 必须让任务发布者知道的事项

该演练只读验证本机临时恢复，没有生产路径替换或异机恢复；备份不含凭据、SDK 和独立 Landing，不证明当前冷热布局的一致恢复。文中 WSL 备份及临时路径仅为历史，现行生产全库备份边界以 `AGENTS.md` 为准。本次未访问相关数据库或备份。
