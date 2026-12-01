# docs/research/galaxy-amazingdata-interface-probe-2026-10-19.md

## 文档画像

银河 AmazingData/tgw 综合接口探查，混合官方声明、SDK 静态分析、真实样本、失败实验及尚待确认的早期接入建议。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/specs/source-runtime.md` | 直连、登录、同步阻塞、worker、错误码与证据恢复的历史线索 | 第 2–4、8、10 节 |
| `docs/contracts/sources/galaxy-minute.md`；`docs/contracts/datasets/stock_1min.md` | 缩放、开始分钟、源补齐、竞价与空响应的样本 | 第 5–7 节 |
| `docs/contracts/datasets/index_weight.md` | 多日范围响应重复且缺失的反例 | 第 4、6、8 节 |
| `docs/archive/research/` | 假设、已失败实验、样本证据目录及历史未决 | 第 7–13 节 |

## 必须让任务发布者知道的事项

第 9–12 节是早期建议：逐 Unit 请求、同源日线数值硬门禁和全天停牌零行均不能覆盖后续确认的分钟契约。银河与逐笔参考比较仅限指定样本，不能证明所有市场／日期；同源日线一致也不证明交付完整。文中 `galaxy-authority-20260903-quality.md` 当前工作树缺失，本次未查 Git 历史或本地证据。各样本、官方声明与 SDK 推断须分开使用。
