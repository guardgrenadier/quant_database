# 风险模型维护与上线

本页描述[风险模型契约](../contracts/serving/risk_model.md)的人工维护流程。**2026-12-05 已完成[逐年全历史生产验收](../archive/implementation-notes/risk-model-production-20261205.md)，未启用自动调度。** 以下命令为后续维护指引，实际操作仍须明确任务授权和维护窗口。

## 首次上线

[一年批次资源预演](../archive/implementation-notes/risk-model-year-stress-20261205.md)已通过：252 日输出、526 日输入，整个命令 3 分 29 秒、峰值 RSS 3.28 GiB。当前主机可据此优先采用按年分批的首次构建安排；一次加载全历史的峰值仍未经验证。

1. 确认提交版本、目标库、维护窗口及容量，暂停其他同库读写、dbt 和 Parquet 扫描；确认没有活动分钟 Run 或未闭合冷修复。生产权威恢复点沿用既有管理规则；若另需生产 DuckDB 全文件备份，只能写 `/mnt/d/quant_data_backups/`，发现多份或未知备份即停止，不自动轮换。
2. 只读检查上游快照、前置日历和四张日频输入的成功 Coverage，确认完整 275 日窗口及可算区间。风险 CLI 不依赖 `adj_factor/stk_limit` 或交易状态物化表，也不自动补采。
3. 先选择代表日期做限定范围构建并检查四表，再逐年指定日期范围同步；全部年份完成后，才省略日期过滤确认全库无待重算日。首次指定绝对 `--root`，后续省略沿用登记目录；不得指向备份、分钟冷目录或五分钟目录及其父子目录。
4. 全量 `verify --with-hashes` 与 dbt 零宽限巡检通过后，核验行数、占用、耗时、回归诊断分布及累计风格收益，记录输入版本、文件身份和告警。样本成功不能代替全量验收；全量统计结果不预设必须落入某个经验 R²/VIF 区间。
5. 留存生产实施记录，再将风险维护加入日常主链。尚未首次验收时，生产状态须继续标明未就绪。

从仓库根目录执行，下列路径须在已获授权的维护窗口内核实：

```bash
uv run --frozen --no-sync python -m quant_data risk status --db data/warehouse.duckdb
uv run --frozen --no-sync python -m quant_data risk sync --db data/warehouse.duckdb \
  --root "$PWD/data/risk_model" --start-date 20261203 --end-date 20261203
# 首次构建逐年执行；任一失败即停，保留已提交日期并按错误处理。
for risk_model_year in {2014..2026}; do
  uv run --frozen --no-sync python -m quant_data risk sync --db data/warehouse.duckdb \
    --start-date "${risk_model_year}0101" --end-date "${risk_model_year}1231" || exit 1
done
# 全部年度成功后，省略日期确认无待重算日。
uv run --frozen --no-sync python -m quant_data risk sync --db data/warehouse.duckdb
uv run --frozen --no-sync python -m quant_data risk verify --db data/warehouse.duckdb --with-hashes
QUANT_DATA_DB="$PWD/data/warehouse.duckdb" uv run --frozen --no-sync dbt test \
  --project-dir dbt --profiles-dir dbt --select risk_model_sync_staleness \
  --vars '{"risk_sync_tail_grace_days": 0}'
```

dbt 的既有全局 Hook 仍检查其他 Serving 所需依赖；选择风险测试不会绕过该门禁。测试为 WARN，退出码 0 也可能包含告警，必须检查具体测试结果和失败日期，而不能只看命令退出码。

## 上线后的日常顺序

上游 ingestion 完成后，串行执行 `dbt build`、已有分钟与五分钟维护，再执行 `risk sync` 和 `risk verify`。日常 sync 省略日期参数，以发现历史修订；只重算脏日期。每周或疑似文件损坏时运行 `risk verify --with-hashes`。读取研究输入应在同步和验收完成之后。

dbt 的 `risk_model_sync_staleness` 在尚未初始化风险状态表时返回空集。初始化后，内部缺日、历史指纹变化和已登记日失去上游窗口立即告警；尾部默认容忍两个开市日，以适应先 dbt、后 risk sync 的顺序。首次验收或严格核查传 `risk_sync_tail_grace_days: 0`。

## 故障处理

| 现象 | 处理 |
|---|---|
| `upstream_unavailable_days` 或 Coverage 门禁失败 | 保留文件和登记，按原 Dataset 机制修复发布状态及事实，再 sync。 |
| 缺文件、Schema／行数异常、源指纹过期 | 普通 sync 从已发布上游整日重建四表。 |
| 同行数内容差异、SHA-256 不匹配 | `risk sync --with-hashes` 重建，随后再次 `verify --with-hashes`。 |
| 替换文件或提交状态期间中断 | 先确认原进程退出，保持停读写，重跑 sync；仍有内容身份差异时加 `--with-hashes`。 |
| 不明路径、链接、根目录冲突 | 停止并核实归属，不删除陌生文件或切换已登记根目录。 |
| 描述符常数、估计池为空、缺行业或矩阵秩亏 | 保留现场并报告日期及原因，不改约束、删列或填零以通过验收。 |

`status/verify` 为只读检查。限定日期 sync 不豁免其他已登记日期的上游可用性检查，也不改变全库 verify 的检查范围。修复完成前不得将新旧混杂的文件作为研究样本。
