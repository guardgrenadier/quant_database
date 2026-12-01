# docs/research/tushare-official-probe-summary-2026-10-13.json

## 文档画像

2026-10-13 官方 Tushare 股票基础和停复牌探查的机器摘要；对应的旧研究正文 `docs/research/tushare-official-stock-suspend-2026-10-13.md` 当前工作树缺失，未查 Git 历史。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/stock_basic.md`；`docs/contracts/datasets/suspend_daily.md` | 请求参数、字段、行数、联合比较的历史证据入口 | `checks`、`requests`、`canonical_ddl_load` |
| `docs/archive/research/` | 官方接口试验快照与各原始响应路径／哈希 | `observed_on`、`requests` |

## 必须让任务发布者知道的事项

附件记录 56 次请求，按单次请求保存 API、参数、状态、字段、行数、has_more 和原文件 SHA-256，另含布尔对照与 DDL 加载摘要；是研究者的派生摘要，不是完整供应商原始响应，也不是全历史覆盖保证。原始路径指向 `data/probes/`，本次未核验其存在或内容。已解析顶层、请求类型和首项结构，未逐请求核对、重算比较或验证原哈希；后续使用者须结合当前契约及缺失正文状态。
