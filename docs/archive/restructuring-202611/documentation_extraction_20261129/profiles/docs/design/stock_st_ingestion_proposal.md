# docs/design/stock_st_ingestion_proposal.md

## 文档画像

Tushare 逐交易日全市场 ST 名单的首版契约，含范围、源交付、逐日发布和 2026-10-21 独立库验收。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/stock_st.md` | 名单而非变更事件、日历依赖、非空政策、历史名称和类型 | 第 1–3 节 |
| `docs/reference/cli.md`；`docs/archive/implementation-notes/` | 入口和真实样本、单日空交付故障验收 | 第 4 节 |

## 必须让任务发布者知道的事项

开市日零行阻断是证据不足下的首版政策，不是断言每天必有 ST；完整空交付仍记 COMPLETE，业务非空独立失败。早于 2000 年不请求不发布，成功也不承诺历史无遗漏、终态或 PIT。原文称会话确认与实施完成，独立批准及探针本次未核验。

## 编写时需要连同读取的材料

`docs/research/stock-st-ingestion-summary-2026-10-21.json` 保存单日／重跑结果、历史空交付检查、测试和证据根路径；是独立库验收机器摘要，供契约编写追溯，非原始响应。本次解析顶层结构与首项，未逐项核对或访问原产物。
