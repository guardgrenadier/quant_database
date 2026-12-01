# docs/operations/daily_backfill_2025_validation_20261106.md

## 文档画像

2025 年七项日频年度回填及验收，含年度指数试跑、月度执行、停牌请求失败后单日补缺、行业残缺和滚动恢复点。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/backfills/` | 年度 Scope、固定依赖、资源、停止与恢复、逐 Unit 验收 | 「已确认范围与执行方式」「性能统计与停止记录」「最终年度结果」 |
| `docs/archive/reports/`；`docs/contracts/serving/stock_daily_with_sw_industry.md` | 不同行业缺口与保留 NULL 的年度证据 | 「行业缺口年度集中汇报」 |
| `docs/operations/daily-incremental.md` | 单恢复点的新副本核验后替换旧副本顺序 | 「唯一滚动备份」「最小备份最终状态」 |

## 必须让任务发布者知道的事项

2025 年指数合法零行不等于实际行情；一个历史 PARTIAL 在单日重跑后当前 Coverage 成功，但失败审计仍在。691 行行业缺口不证明供应商原因；时间首末不代表期间每自然日都有行情。历史 WSL 备份路径不能作为当前路径，备份须遵守 `AGENTS.md`。本次未验证生产或原始授权。

## 编写时需要连同读取的材料

`docs/operations/stock_daily_industry_unmatched_2025_20261106.csv` 是当年逐证券日行情、NULL 行业及当前快照名称的历史验收清单；本次仅看表头和首行，未逐行核验。原文引用性能优化记录和本地控制目录，尚未核查。
