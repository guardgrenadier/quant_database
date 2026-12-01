# docs/operations/daily_backfill_rebuilt_resume_20261110.md

## 文档画像

重建后日频继续执行的历史交接，含等价 Serving SQL 调整、2020 年部分进度和 daily_basic close 缺失导致的新硬错误停止。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/backfills/`；`docs/archive/implementation-notes/` | 重建基线、旧范围复用、停止证据和 SQL 等价验证 | 「新生产基线」「等价Serving实现调整」「新硬错误」 |
| `docs/decisions/0005-audited-quality-disposition.md` | 2020-09-18 的完整交付但 close 缺失及当时未批准延期 | 「新硬错误」 |
| `docs/contracts/serving/stock_daily_with_sw_industry.md` | 无界结束日等价表达与端点测试 | 「等价Serving实现调整」 |

## 必须让任务发布者知道的事项

44 次请求成功但 90 条 close NULL 使整日失败；不能把源行数当发布成功。文中当时新增延期选项尚待确认，后续受控处置和成功发布须另见较晚资料。只修改 SQL 表达式的等价验收不证明原业务历史正确；本次未核查代码、生产或批准记录。
