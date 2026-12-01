# docs/research/galaxy-vs-tushare-daily-quality-2026-10-22.md

## 文档画像

银河与 Tushare 股票／指数日线真实样本比较及来源选型建议，包含历史深度、量价口径、第三方仲裁和工程边界。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/archive/research/` | 七股六指数对照、样本和第三方仲裁 | 第 2–5、8–9 节 |
| `docs/contracts/datasets/stock_daily.md`；`docs/contracts/datasets/index_daily.md` | 选型证据、源单位和旧沪市收盘口径差异 | 第 3–5、7 节 |
| `docs/specs/source-runtime.md` | 当时源通信、超时与会话问题观察 | 第 6 节 |

## 必须让任务发布者知道的事项

样本量有限，搜狐只仲裁 4 个样本日，分钟源只对 16 个分歧日；银河指数自行计算是未证实推测。原文称 920 代码前历史未测，后续北交所研究已补查旧代码，不能沿用“银河仅自 2025 起”的无条件结论。该报告本身不冻结 Scope/Unit；本次未访问原始证据或数据商。
