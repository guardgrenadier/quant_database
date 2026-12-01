# docs/design/index_weight_ingestion_proposal.md

## 文档画像

银河指数权重首版契约、获取验收及 2026-11-02 独立库真实验证，面向固定五指数、单指数单日集合。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/index_weight.md` | 支持集合、代码日 Unit、依赖、非空、单位与权重校验 | 第 1–3 节 |
| `docs/specs/source-runtime.md`；`docs/reference/cli.md` | 银河单日串行请求、worker 及入口 | 第 2、4 节 |
| `docs/archive/implementation-notes/` | 五指数单日真实验证与离线故障注入 | 第 5 节 |

## 必须让任务发布者知道的事项

多日范围实测有重复和缺失，单次空交付不等于合法空发布；权重和门禁不单独证明供应商完整或终态。独立库仅验证一个交易日，未执行全历史；后续生产五个失败及旧证据缺失另见日频状态报告，不能由此断定当前不可取。本次未核验生产或外部原响应。

## 编写时需要连同读取的材料

`docs/research/index-weight-ingestion-summary-2026-11-02.json` 为该验收机器摘要，含实现、测试、单日五指数获取、逐指数和离线故障注入结构；本次解析并查看顶层及部分样本，未核对全部试验或外部 `data/probes/` 证据。供契约编写和验收追溯，不是原始响应。
