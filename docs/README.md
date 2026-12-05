# 文档目录

本目录按用途区分现行规范、实现参考、操作手册、有时点状态、待决方案及历史证据。项目入口见[根 README](../README.md)；协作和生产保护边界见 [AGENTS](../AGENTS.md)。

## 开发与架构

- [开发维护指南](CONTRIBUTING.md)、[固定测试夹具](../tests/fixtures/README.md)。
- [架构与 invariant](architecture/overview.md)；机制规范：[Ingestion](specs/ingestion.md)、[Meta 审计](specs/meta-audit.md)、[质量处置](specs/quality-disposition.md)、[分钟物理存储](specs/minute-storage.md)、[源运行机制](specs/source-runtime.md)。
- 当前实现参考：[Ingestion 接口](reference/ingestion-interfaces.md)、[CLI](reference/cli.md)、[dbt 就地入口](../dbt/README.md)。

## Dataset 契约

- 完整快照：[stock_basic](contracts/datasets/stock_basic.md)、[index_basic](contracts/datasets/index_basic.md)、[index_member_all](contracts/datasets/index_member_all.md)、[bse_mapping](contracts/datasets/bse_mapping.md)。
- 日期与股票日集合：[trade_calendar](contracts/datasets/trade_calendar.md)、[suspend_daily](contracts/datasets/suspend_daily.md)、[stock_st](contracts/datasets/stock_st.md)、[stock_daily](contracts/datasets/stock_daily.md)、[daily_basic](contracts/datasets/daily_basic.md)、[adj_factor](contracts/datasets/adj_factor.md)、[stk_limit](contracts/datasets/stk_limit.md)。
- 指数与分钟：[index_daily](contracts/datasets/index_daily.md)、[index_weight](contracts/datasets/index_weight.md)、[stock_1min](contracts/datasets/stock_1min.md)；来源转换：[银河分钟](contracts/sources/galaxy-minute.md)、[本地分钟 Parquet](contracts/sources/local-minute-parquet.md)。
- 输出契约：[日线研究面板](contracts/serving/stock_daily_panel.md)、[分钟参考价](contracts/serving/stock_1min_with_reference.md)、[五分钟行情](contracts/serving/stock_5min.md)、[股票日频交易状态](contracts/serving/stock_trading_status.md)。

`stk_limit` 的源 NULL／部分零值政策（U1）及分钟无须扣减的 09:30 零额范围（U2）在各契约中有据待决，不妨碍其他规则阅读。

[日频风险模型输出契约](contracts/serving/risk_model.md)及[设计方案](proposals/risk-model.md)：已于 2026-12-05 完成[逐年全历史上线验收](archive/implementation-notes/risk-model-production-20261205.md)。

## 研究与运维

- [研究使用指南](guides/data-usage.md)：Coverage、缺失、分钟状态、未知聚合和非 PIT。
- [2026-12-03 复权因子源比较](archive/research/adj-factor-galaxy-tushare-20261203.md)：银河与 Tushare 的倍率、覆盖及历史修订观察，含原报告与证据归档；研究建议未改变现行来源契约。
- 操作手册：[日常增量](operations/daily-incremental.md)、[分钟存储](operations/minute-storage.md)。完整冷热恢复及日常启用门禁仍待设计，不表示自动调度已启用。
- [风险模型维护与上线](operations/risk-model.md)：独立派生同步、哈希修复、dbt 告警与首次全量验收。
- 有时点状态：[生产部署与风险](status/production.md)、[非分钟覆盖](status/daily-gaps.md)、[分钟覆盖](status/minute-gaps.md)、[指数权重源可用性](status/index-weight-availability.md)。报告截至各页注明的快照，并非实时盘点。
- 待评审／待决材料：[停复牌质量方案](proposals/suspend-daily-quality.md)（U4 未批准）、[冷热备份恢复](proposals/backup-recovery.md)（U3 未定）、[北交所分钟 11:30／15:00 边界槽位](proposals/bj-minute-boundary-bars.md)（Canonical 改造未批准）。[五分钟行情表设计](proposals/stock-5min.md)已确认，2026-12-05 完成[全量生产及容量验收](archive/implementation-notes/stock-5min-20261205.md)。

## 决策与历史

决策页整理可追溯的历史选择，不代替现行规范：[统一验收](decisions/0001-unified-validation-publication.md)、[Unit 粒度](decisions/0002-publication-unit-granularity.md)、[分钟网格](decisions/0003-minute-research-grid.md)、[物理键和参考价](decisions/0004-canonical-storage-and-reference-view.md)、[质量处置](decisions/0005-audited-quality-disposition.md)、[冷热存储](decisions/0006-minute-cold-hot-storage.md)。部分原始动机及批准链缺证（E1），不补造。

[历史总导航](archive/README.md)涵盖回填、迁移、各主题研究、实现验收、旧设计和报表；[报表资产](../data/reports/README.md)说明机器附件的时点和身份。旧原文及历史附件已归档，原路径与新路径见[映射](archive/relocation-map.csv)；新增 12-03 比较使用其专属归档清单。两份删除的 Tushare 正文可从固定 Git 版本读取；停复牌独立验收及银河 authority 两份被引用正文在已查可达材料中仍未找到，详见历史导航。
