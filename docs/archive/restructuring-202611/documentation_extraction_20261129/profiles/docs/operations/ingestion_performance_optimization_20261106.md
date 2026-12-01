# docs/operations/ingestion_performance_optimization_20261106.md

## 文档画像

审计关联 SQL 优化、基于当时账户积分调整七项日频请求间隔和 2025 年单日补缺记录；开头补记 2024 年申万限频例外。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/specs/meta-audit.md`；`docs/archive/implementation-notes/` | 局部与全局检查关联、隔离基准和回归范围 | 「审计关联」 |
| `docs/specs/source-runtime.md` | 当时账户额度依据、请求间隔及后续 sw_daily 例外 | 开头、「配额依据与等待间隔」 |
| `docs/archive/backfills/` | 2025 单日恢复及实测性能 | 「回填恢复及实测」 |

## 必须让任务发布者知道的事项

2024 年 sw_daily 单独改为 0.35 秒，不能只复制七项 0.13 秒旧结论；额度由用户当时提供，账号变化需重核。隔离内存测试与不同月份耗时不是端到端生产 A/B；原始失败审计保留。本次未核查源码、用户确认或供应商最新额度。
