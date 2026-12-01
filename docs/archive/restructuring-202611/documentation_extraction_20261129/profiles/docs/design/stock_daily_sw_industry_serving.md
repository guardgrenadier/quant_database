# docs/design/stock_daily_sw_industry_serving.md

## 文档画像

日线申万行业 dbt View 契约、环境搭建离线验证及其后真实请求与数据库切换历史。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/serving/stock_daily_with_sw_industry.md` | 闭区间归属匹配、缺失、粒度阻断、构建门禁和非 PIT | 第 1–3 节 |
| `dbt/README.md` | 环境、执行及测试边界 | 第 3–4 节 |
| `docs/archive/implementation-notes/` | 离线重放、真实演示和经确认切换的证据线索 | 第 5–6 节 |

## 必须让任务发布者知道的事项

未匹配保留原日线和 NULL/WARN，重复匹配仍为 ERROR；build 创建 View 后测试，失败不保证回滚，也没有 Serving Publication。第 5 节是无网络离线重放，第 6 节为后续实时演示，不能把两次验证混为一谈。`dbt/README.md` 自述该演示库和旧备份已于 11 月 3 日删除；本次未检查生产或授权原记录。

## 编写时需要连同读取的材料

`docs/research/dbt-serving-validation-2026-11-02.json` 为离线真实响应重放、单日 5,568 行及环境摘要；`docs/research/dbt-warehouse-live-validation-2026-11-02.json` 为后续两日实时获取及切换摘要。均为机器验收结果而非原响应；本次解析顶层与部分样本，未核对全部或本地库。
