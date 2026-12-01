# docs/design/meta_audit_lifecycle_spec.md

## 文档画像

2026-10-29 审计增量 Spec，兼述中断收尾、银河分钟连带报错抑制、明细生命周期、维护入口和离线验收；文中自述已确认并实现。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/specs/meta-audit.md` | 已提交状态驱动的中断收尾、长期与有限留存、三表整体归档和故障恢复顺序 | 第 2、4–5 节 |
| `docs/specs/ingestion.md`；`docs/contracts/datasets/stock_1min.md` | 输入前提与独立检查、未执行检查不能放行 | 第 3 节 |
| `docs/reference/cli.md` | reconcile 和 retain 的入口、预览与显式应用 | 第 7 节 |
| `docs/archive/implementation-notes/` | 分批实施及临时库、离线测试范围 | 第 6–7 节 |

## 必须让任务发布者知道的事项

- 原文所述确认及测试结果仅依据本文；本次未核查独立确认、源码或测试。收尾不推断真实中断位置、不恢复请求、不治理孤儿 worker；全 Unit 已发布但 Run 未汇总仍为 PARTIAL。
- 60 天后允许归档、结束满 365 天后允许过期，不是归档后再保留一年；Publication 处置档案长期保存。文件与数据库操作顺序和失败重试边界见第 4 节。

## 编写时需要连同读取的材料

原文引用 `docs/design/core_design.md` 和 `docs/design/ingestion_v3.2_implementation.md`；后者及原文列出的 `src/quant_data/core/audit.py`、`maintenance.py`、CLI 与测试尚未为此画像核查。
