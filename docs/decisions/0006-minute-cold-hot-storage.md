# 0006：分钟冷热布局与一致性代价

**发生时期：** 2026-11-19 冷热设计、11-26 首次迁移及一次性例外；**补写：2026-11-30**。现行协议由[分钟存储 Spec](../specs/minute-storage.md)维护；本页只整理有出处的选择和边界。

## 问题与选择

[11-13 存储报告](../archive/originals/data/reports/storage_usage_20261113T185944+0800/README.md)记录当时分钟数据块占库文件的主要部分；其块统计包含块内空隙、不完整拆分索引和元数据，不能直接等同可释放空间或预测迁移后容量。[冷热 Spec §1–2](../archive/originals/docs/design/stock_1min_cold_hot_storage_spec.md)以降低存储成本、保留查询和修订能力为目标，选择近期 DuckDB 热表、历史按日 Canonical Parquet、十列只读逻辑 View；继续受控串行访问，不引入长期文件版本或通用事务性数据湖。

cutoff 区分物理位置而非业务成功：Coverage 仍解释缺口。晋级只搬移事实、不生成 Publication；冷修复仍通过 Validator，按合格股票日替换并生成新版本。文件与 DuckDB 无法同一事务，代价是停读写窗口、操作日志、旧文件暂存副本及按提交点 recover；这些材料不是完整灾备。

## 标准门禁与一次性例外

[首次迁移 Spec §3](../archive/originals/docs/design/stock_1min_cold_hot_migration_spec.md)的标准门禁包括逐日双向全字段对账、其他 Canonical／Meta／序列核对、文件及布局验证和代表查询／dbt。2026-11-26 因中断候选与空间限制，用户对指定 **11-21 旧原生备份、cutoff 2026-09-30 和该次候选**批准 [REDUCED 例外](../archive/originals/docs/design/stock_1min_cold_hot_migration_spec.md)：全日期行数加边界／年度抽样全字段，其他表、Meta 和序列仍核对。未抽样日期可能存在行数相同但字段值不同；它不是标准全字段门禁，也不适用于其他备份或候选。

历史[迁移及清理记录](../archive/migrations/first-cold-hot-20261126.md)应按发生时点区分候选、激活、冷文件搬迁和用户另行授权的旧产物清理。11-26 [amount 冷修复](../archive/originals/docs/operations/stock_1min_cold_amount_repair_20261126.md)记录真实成功路径及独立测试库故障分支，不补足迁移未抽样日期的全历史等价证明。本轮只静态核读原文与测试，未重跑验收或盘点生产。

## 剩余问题

旧原生恢复点不含后续冷修复；操作 staging 不等于当前 DuckDB＋冷文件的一致备份。完整恢复材料、保留方式、异机及恢复后写入验证仍在[待决设计](../proposals/backup-recovery.md)，不能凭此决策或一次迁移宣称完整灾备。具体时点状态见[生产状态](../status/production.md)。原文记载的用户授权限于其当时范围；没有证据的其他批准和动机不在此补造。
