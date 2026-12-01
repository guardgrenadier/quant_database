# docs/design/index_member_all_ingestion_proposal.md

## 文档画像

申万行业归属全量 Y＋N 快照契约，含闭区间端点的样本与用户确认记录、分页和独立库验收。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/index_member_all.md` | 双状态完整快照、键、区间重叠／断档、非空和分页 | 第 1–4 节 |
| `docs/contracts/serving/stock_daily_with_sw_industry.md` | out_date 包含当天、闭区间及样本依据 | 第 5–5.1 节 |
| `docs/archive/implementation-notes/` | 两次真实运行和离线合成分类迁移 | 第 6–7 节 |

## 必须让任务发布者知道的事项

2,006 对相邻记录支持用户确认的端点解释，并非官方明文保证；允许断档，区间重叠阻断。多页／Y N 无远端快照令牌，本地原子发布不保证远端同一时点，也不提供 PIT。原文自述确认，本次未查原始确认或响应；离线合成迁移不是真实事件。

## 编写时需要连同读取的材料

`docs/research/index-member-all-ingestion-summary-2026-11-02.json` 为运行、离线实验与测试的机器摘要，本次查看顶层结构与首项，未逐项核对或查看原产物。
