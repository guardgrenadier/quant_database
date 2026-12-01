# data/reports/daily_gap_status_20261127/README.md

## 文档画像

2026-11-27 只读快照，覆盖 13 个非分钟 Dataset，区分七项主日频覆盖、未执行尾部、指数权重失败与未初始化、已恢复历史失败和成功发布后仍未知字段。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/status/daily-gaps.md` | 各类范围与粒度、权重失败、质量残余和快照时间 | 开头至「日历与四个参考快照」 |
| `docs/guides/data-usage.md` | Coverage、合法零行、未知值与快照新鲜度的消费边界 | 「七项主日频的当前历史覆盖」「指数日线合法空发布的含义」 |
| `docs/archive/reports/` | 历史失败及 211 项恢复证据 | 「历史失败现在解决了多少」「旧211个延期Unit已发布」 |

## 必须让任务发布者知道的事项

原文称已覆盖历史无内部漏登记，但不证明供应商证券行完整；未执行尾部不是执行失败，指数代码日不是交易日。5 个权重失败的 10 条原响应路径未找到，旧请求不能证明现时仍不可取。330 条已发布处置记录仍有未知字段，不能视作恢复真值；本次不复核生产或原始证据。

## 编写时需要连同读取的材料

同目录附件来源为原文所述 Scope、Meta、Publication 和 Canonical 只读快照，供状态使用者追溯，非源响应：`current_failed_units.csv`／`historical_failed_units.csv` 按 Unit 表达失败和版本；`original_211_resolution.csv` 衔接旧基线；`published_quality_records.csv` 按记录保存政策及前后值；`unregistered_scope_units.csv` 为未登记 Unit，`unregistered_days.csv` 为日期汇总，须区分主链与权重角色；`summary.json` 汇总日期、核验及权重请求。CSV 仅读列名及首行、JSON 查看顶层键；未逐行核对或重算。
