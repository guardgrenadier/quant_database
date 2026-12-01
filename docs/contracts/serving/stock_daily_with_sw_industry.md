# stock_daily_with_sw_industry 输出契约

依据[Serving 方案 §1–3](../../archive/originals/docs/design/stock_daily_sw_industry_serving.md)、[行业归属契约](../datasets/index_member_all.md)及静态 [SQL](../../../dbt/models/stock_daily_with_sw_industry.sql)，基线 `deacfbf965dc2a222804dc3e640c71013f3e486d`。历史验收与当前状态分开；本文编写没有运行 dbt。

## 输入、输出和匹配

`serving.stock_daily_with_sw_industry` 是同库普通 View，以已发布 [stock_daily](../datasets/stock_daily.md) 的实际行作为基准，保留 11 个原字段及 `(ts_code, trade_date)` 粒度，只追加可空 `sw_l1_code`、`sw_l2_code`、`sw_l3_code`。不展开日历、不补停牌日线、不使用当前名称或其他日期补历史。

完整 `index_member_all` 的 Y＋N 按证券及闭区间 `in_date <= trade_date <= out_date` 左连接；NULL 结束日为无上界，三级代码来自同一条归属。结束日包含当天是项目依据样本和用户确认的解释，依据及限制见行业归属契约。当前实现以 `coalesce(out_date, DATE 'infinity')` 表达相同无上界语义；[历史等价核验](../../archive/originals/docs/operations/daily_backfill_rebuilt_resume_20261110.md)不改变区间政策。

没有匹配时保留原日线，三个行业代码为 NULL；未匹配测试逐行 WARNING，不设任意缺失比例或全非空门禁，也不猜测供应商为什么没有记录。重复匹配、丢行或新增键由粒度测试 ERROR，不能因接受行业缺口而任选一条或去重；行业 Dataset 本身也阻断重叠。

## 构建与消费边界

项目 `on-run-start` 检查 `index_member_all / SNAPSHOT` 有成功 Coverage，实际日线所涉及的每个日期均有成功 Coverage，且至少有一个成功日线日；不自动获取上游，也不猜测日线中尚未出现的日期。构建前门禁不是每次查询的持续验证，dbt 不监听 ingestion，需显式重跑测试；同一数据库的写入、dbt 和研究读取按约定错开。

`dbt build` 先创建 View 后执行数据测试，测试失败时命令失败但 View 可能已存在，不享有 ingestion Publisher 的原子发布／回滚语义；没有 Serving Publication 或 Coverage。普通 View 查询当前事实，上游修订可改变历史日期结果，不固定跨查询版本、没有历史结果镜像或 PIT 保证。[dbt 入口](../../../dbt/README.md)维护环境和命令，历史单日全匹配或年度缺口不代表所有日期现况。
