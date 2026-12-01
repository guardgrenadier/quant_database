# dbt/README.md

## 文档画像

dbt 使用入口兼模型契约及 2026-11 历史验收，含已清理的演示数据库和产物说明。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `dbt/README.md` | 环境、显式库路径、build/test、进程访问、产物与回滚边界 | 「环境与运行」「View 与测试边界」 |
| `docs/contracts/serving/stock_daily_with_sw_industry.md`；`docs/contracts/serving/stock_1min_with_reference.md` | 来源、输出粒度、有效期、空值、重复与参考价 | 「模型契约」 |
| `docs/archive/implementation-notes/` | 构建和真实样本历史验收、已删除证据路径 | 各日期验收段及两个「历史」章节 |

## 必须让任务发布者知道的事项

历史单日全匹配不能外推其他日期；未匹配保留 NULL/WARN，重复匹配阻断。View 使用当前发布版本，不提供 PIT；build 先建 View 再测试，失败不自动回滚 View。原文报告 2026-11-02 演示库和备份已删除，不能当现存恢复材料；本次未核查 dbt 实现或运行环境。

## 编写时需要连同读取的材料

原文引用 `docs/design/stock_daily_sw_industry_serving.md` 和各日期验收及 `docs/research/dbt-warehouse-live-validation-2026-11-02.json`；本画像未核验其内容。
