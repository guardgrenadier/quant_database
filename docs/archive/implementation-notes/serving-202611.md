# Serving 构建与验收历史（2026-11）

[Serving 方案 §4–6](../originals/docs/design/stock_daily_sw_industry_serving.md)和[综合实现 §10](../originals/docs/design/ingestion_v3.2_implementation.md)记录日线申万行业 View：按证券及包含结束日的闭区间关联，缺匹配保留 NULL，重复匹配由粒度测试阻断。当前输出规则见[行业契约](../../contracts/serving/stock_daily_with_sw_industry.md)，不由本历史页重复维护。

2026-11-02 [离线验证摘要](../originals/docs/research/dbt-serving-validation-2026-11-02.json)记录独立新库重放既有真实日历、日线和行业响应后构建；[实时演示摘要](../originals/docs/research/dbt-warehouse-live-validation-2026-11-02.json)则记录另一次真实获取和经用户确认的当时库路径替换。二者不是同一次运行；基线 `dbt/README.md`（Git `deacfbf965dc2a222804dc3e640c71013f3e486d`）说明演示库、旧备份与响应随后已删除，不能称现可重放。摘要仅核查顶层结构，未重验原响应。

[11-10 续跑记录](../originals/docs/operations/daily_backfill_rebuilt_resume_20261110.md)记录将 `out_date IS NULL OR trade_date<=out_date` 改为 `trade_date<=coalesce(out_date, DATE 'infinity')`，当时对实际候选日期及边界核对等价，查询计划从 BLOCKWISE_NL_JOIN 变为 HASH_JOIN；未改变闭区间、NULL 或数据。当前 SQL 和端点测试仅静态核查，不替代当时完整验证。

11-08 分钟参考价 View 按当前已发布日线及日内成交派生，不固定历史版本，详情见[分钟 Serving 契约](../../contracts/serving/stock_1min_with_reference.md)。[决策整理](../../decisions/0004-canonical-storage-and-reference-view.md)保留 TIME／参考价原始动机和批准链缺证，不以 SQL 反推。本文没有运行 dbt 或声称生产当前状态。
