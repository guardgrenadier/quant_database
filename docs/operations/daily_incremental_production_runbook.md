# 每日增量更新生产手册

**版本：2026-11-27｜适用库：`data/warehouse.duckdb`｜时区：Asia/Shanghai**

本文是当前十四个正式 Dataset 的稳态更新顺序和运维口径。它只编排现有正式 CLI，不改变 Dataset 契约、发布语义或冷热存储架构，也不表示自动调度器已经实现。

## 1. 固定结论

1. **主批次在每个开市日 18:30 后运行。** 此时已晚于 `stock_daily` 的 15–16 点、`daily_basic` 的 15–17 点、`index_basic` 的 18 点更新说明，也满足分钟建议的不早于 15:30。供应商更新时点不是终态 SLA。
2. **日频采用“当日 T + 上一开市日 P1”重叠更新。** 每个 Dataset 仍按完整交易日替换，既获取新日期，也给近期修订一次覆盖机会。T、P1、P3 均指 SSE 开市日，不是自然日加减。
3. **分钟按单日、单 Run 执行，默认 `--parallel 2`。** 先发布 T，再重取 P1；不把多日分钟合并成默认内存批次。上线首周另做 P3 重取观察。
4. **严格串行访问 DuckDB。** ingestion、dbt、备份、冷晋级/修复和外部研究进程不得同时访问生产文件；同一时刻只运行一个 ingestion。
5. **`index_weight` 是独立延迟轨。** 不请求当日权重，不用固定 `T-30` 猜测可用日，也不让权重滞后阻断其余十三个 Dataset 和行业 Serving。
6. **失败按依赖范围阻断，不用旧 Coverage 冒充本批成功。** CLI 只有业务 `SUCCESS` 返回 0；`PARTIAL` 和 `FAILED` 都返回非零。旧成功版本受保护，但本批是否更新成功必须看 Run 和 Unit。
7. **生产命令一律不传 `--keep-artifacts`。** 成功 Landing 默认清理，失败/部分成功保留证据；不得为了排障临时打开全表导出，分钟尤其禁止。

## 2. 首次启用前的补窗与门禁

### 2.1 当前基线（2026-11-27 08:26 只读核查）

以下是文档编写时的静态基线，执行前必须用 Meta 重新计算，不能在以后日期照抄。

| Dataset / 组 | 当前成功覆盖终点 | 截至 2026-11-26 已收盘日期的待补范围 |
|---|---|---|
| `trade_calendar` | 2026-12-31 | 无；先刷新近期日历 |
| `stock_st`、`daily_basic`、`adj_factor`、`stk_limit`、`index_daily` | 2026-10-30 | 2026-11-02～2026-11-26，共 19 个开市日 |
| `suspend_daily`、`stock_daily` | 2026-11-19 | 2026-11-20～2026-11-26，共 5 个开市日 |
| `stock_1min` | 热区事实到 2026-11-19 | 2026-11-20～2026-11-26，逐日补；必须先补齐同日停复牌和日线 |
| 四个完整快照 | 均有成功版本 | 首次批次开始仍统一刷新，不沿用旧抓取时点 |
| `index_weight` | 生产库 0 个 PUBLISHED Unit；5 个 FAILED Unit | 独立初始化/补数，不跟随主链盲扫当前日 |

分钟当前为 `COLD_HOT`，`cold_cutoff=2026-09-30`，`cold_root=data/stock_1min_cold`，正式 `minute-storage status` 为 `OK`，无待恢复冷修复、无 RUNNING Run。分钟全历史仍有 **13,174 个 FAILED 和 40 个 UNKNOWN Unit**；这些历史缺口与每日新增是否成功分开管理，不能因日常链路启动而宣称历史已经完整。

### 2.2 首次补窗顺序

1. 停止其他读写，确认有效恢复点和容量。
2. 刷新近期 `trade_calendar`，再依次刷新 `stock_basic`、`bse_mapping`、`index_basic`、`index_member_all`。
3. 先补 `suspend_daily`、`stock_daily`；再补 `stock_st`、`daily_basic`、`adj_factor`、`stk_limit`、`index_daily`。日频可按月或更小窗口执行，任何非 SUCCESS 都先处理失败日期。
4. 对每个分钟日期，确认其 SSE 日历、停复牌、日线以及 `stock_basic`、`bse_mapping` 两份实际依赖快照均为本批成功版本后，按日期从早到晚逐日运行 `stock_1min`。普通入口只能写 cutoff 之后的热区。
5. 运行 dbt、Coverage/Run Unit 验收和分钟存储检查。全部主链范围合格后才进入稳态日循环。
6. `index_weight` 另按第 7 节确定起始日；分钟历史 FAILED/UNKNOWN 另走修复计划，不夹带进首次每日补窗。

**不能只用 `max(trade_date)` 或 `max(unit_key)` 决定起点。** 最大日期可能掩盖中间空洞，`stock_1min` 和 `index_daily` 的字符串最大 Unit 甚至首先受代码排序影响。补窗必须按每个 Dataset 的成功 Coverage 逐日计算。

### 2.3 当前恢复点不是现布局的同等副本

`/mnt/d/quant_data_backups/` 当前唯一的全文件备份是 `warehouse-20261121T231122+0800-before-cold-hot.duckdb`，属于冷热切换前的原生分钟表布局。当前生产已是 DuckDB 热表加外部冷 Parquet，不能把该旧文件当作现布局的直接同等副本。

首次日常批次前，应按第 9 节建立并验证**当前布局**的新恢复点。冷文件不在 DuckDB 全文件备份内，恢复方案必须同时覆盖冷目录、文件身份和数据库中的 cutoff/View；只复制 `warehouse.duckdb` 不构成完整冷热恢复方案。

## 3. 每个 Dataset 的频率与顺序

| 顺序 | Dataset | 数据特性与已核对更新时间 | 稳态频率 | 依赖与修订策略 |
|---:|---|---|---|---|
| 1 | `trade_calendar` | SSE 自然日日历，含休市日；未来安排可修订 | 每批次先刷新近期区间；每月扩展长期 horizon | 所有日集合的共同上游；目标闭区间每个自然日都要成功 Coverage |
| 2 | `stock_basic` | 当前完整股票快照，不是 PIT 日快照 | 每开市日一次 | 分钟 Scope 的在市证券来源；新上市、退市和代码信息必须先于分钟刷新 |
| 3 | `bse_mapping` | 北交所新旧代码完整映射，变化少但影响身份 | 每开市日一次 | 分钟固定上游；一次完整替换，失败时分钟停止，其余独立日频可继续 |
| 4 | `index_basic` | 24 宽基 + 申万目标集合；官方说明每日 18 点更新 | 每开市日 18:30 后一次 | `index_daily`、`index_weight` 的 universe 固定版本；必须先于二者 |
| 5 | `index_member_all` | 当前 Y + 历史 N 完整行业归属，无增量游标 | 每开市日盘后完整刷新 | 行业 Serving 来源；每次同步新增、迁移、历史改值和删除，不能只取 Y 或最大日期 |
| 6 | `suspend_daily` | 稀疏停复牌日集合；零行可为合法完整交付 | 每开市日 T+P1 | 依赖日历，必须先于同日分钟；重跑替换完整日 |
| 7 | `stock_daily` | 未复权全市场日线；官方 15–16 点更新 | 每开市日 T+P1 | 依赖日历，必须先于同日分钟；停牌个股不补行 |
| 8 | `stock_st` | 每日 ST 名单；官方 9:20 更新 | 每开市日 T+P1 | 仅依赖日历，不阻断分钟；开市日零行按现契约失败 |
| 9 | `daily_basic` | 每日指标；官方 15–17 点更新 | 每开市日 T+P1 | 仅依赖日历，不阻断分钟；估值等合法 NULL 不当异常修补 |
| 10 | `adj_factor` | 原始复权因子；官方盘前 9:15–9:20 更新，可发生历史修订 | 每开市日 T+P1 | 仅依赖日历，不阻断分钟；不归一化、不填 1；更老修订仍须显式重抓 |
| 11 | `stk_limit` | 涨跌停价格，含 B 股/基金/停牌证券；约 9 点更新 | 每开市日 T+P1 | 仅依赖日历，不阻断分钟；不能据其集合推断交易状态 |
| 12 | `index_daily` | 宽基 `index_daily` + 申万 `sw_daily`，盘后更新 | 每开市日 T+P1 | 固定 `index_basic` 和日历版本；合法零行代码日也占成功 Coverage |
| 13 | `stock_1min` | 银河分钟+开盘快照构造完整网格；建议收盘后至少 15:30 | 每开市日先 T、后 P1；首周加 P3 | 固定日历、停复牌、股票日线、股票快照和 BJ 映射；只写热区，默认并行 2 |
| 独立 | `index_weight` | 银河五宽基日权重；当前供应商约一个月滞后 | 每周延迟探测；可用后按最多 5 个开市日小批补数 | 固定 `index_basic` 和日历；不请求当前日、不阻断主链；失败保留旧版 |

说明：

- “不阻断分钟”只表示没有代码依赖，不表示该 Dataset 当日可以静默缺失。当日主链总体验收仍应逐项列为成功或明确的降级项。
- 全部快照每次重跑都会产生新版本，即使内容相同；日集合也是完整替换，不是只插新增行。
- T+P1 是有界的近期修订策略，不证明更早数据不会被供应商修改。历史重定标、公司行为专项和其他旧值修订仍需显式回填/修复。

## 4. 标准交易日执行手册

### 4.1 预检与业务日期

在仓库根目录执行，所有命令使用同一个绝对数据库路径：

```bash
cd /home/xindingtian/code/quant_data
export DB="$PWD/data/warehouse.duckdb"
test -f "$DB"
test -r .env
```

预检必须全部满足：

- 当前时间已到目标开市日 18:30 后；不要让 UTC 日期或跨午夜机器时间代替上海业务日。
- 无其他 ingestion、dbt、研究读取、备份、冷晋级或修复进程；`${DB}.wal` 存在时先停下查明来源，不直接删除。
- `meta.run` 无未解释的 RUNNING；`minute-storage status` 为 `OK` 且无 `pending_repairs`。
- Tushare 和银河凭据可用；不打印 token、密码或完整 `.env`。
- Windows 宿主 C/D 盘实际余量足够，D 盘能容纳备份安全轮换期间的新旧副本及额外余量；WSL 内部 `df /` 不代替宿主容量核查。

先设本次候选日和近期日历起点。`CAL_START` 可取 T 前 31 个自然日，用于刷新近期安排；它不是分钟或日频的默认重取窗口。

```bash
export T=YYYYMMDD          # 必须替换为本次候选业务日
export CAL_START=YYYYMMDD  # 必须替换为 T 前约 31 个自然日
uv run --frozen --no-sync python -m quant_data ingest trade_calendar \
  --start-date "$CAL_START" --end-date "$T" --db "$DB"
```

在只读连接中核对：

```sql
SELECT cal_date, is_open
FROM canonical.trade_calendar
WHERE exchange='SSE' AND cal_date=strptime('<T>', '%Y%m%d')::DATE;

SELECT max(cal_date) AS p1
FROM canonical.trade_calendar
WHERE exchange='SSE' AND is_open
  AND cal_date<strptime('<T>', '%Y%m%d')::DATE;
```

- 若 T 为休市日，本批日频和分钟不请求、不生成 Coverage，记录 `CLOSED_DAY` 后结束。快照无需为了周末重复刷新。
- 若 T 开市，设 `P1` 为查询所得的上一开市日，并设稳态日频起点：

```bash
export P1=YYYYMMDD  # 日历查询所得，禁止按自然日猜
export START="$P1"
```

若处理首次补窗或故障补数，`START` 改为该 Dataset 实际待补区间的首个自然日；闭区间中的休市日由 Dataset 排除，但日历必须覆盖整个区间。

### 4.2 A 阶段：日历之后的完整快照

严格按以下顺序串行执行，不得并发；任一失败先按下方分支规则决定哪些后续任务仍可运行：

```bash
uv run --frozen --no-sync python -m quant_data ingest stock_basic --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest bse_mapping --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest index_basic --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest index_member_all --db "$DB"
```

阻断规则：

- `stock_basic` 或 `bse_mapping` 失败：停止分钟，其他不依赖它们的分支可以单独继续。
- `index_basic` 失败：停止 `index_daily` 和 `index_weight`。
- `index_member_all` 失败：停止本批 dbt 验收，保留旧行业成功版本并明确报告，不用旧 Coverage 宣称本批刷新成功。

### 4.3 B 阶段：七项日频

前两项是分钟直接依赖，先执行；其余顺序固定以便审计和限流：

```bash
uv run --frozen --no-sync python -m quant_data ingest suspend_daily \
  --start-date "$START" --end-date "$T" --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest stock_daily \
  --start-date "$START" --end-date "$T" --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest stock_st \
  --start-date "$START" --end-date "$T" --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest daily_basic \
  --start-date "$START" --end-date "$T" --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest adj_factor \
  --start-date "$START" --end-date "$T" --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest stk_limit \
  --start-date "$START" --end-date "$T" --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest index_daily \
  --start-date "$START" --end-date "$T" --db "$DB"
```

稳态时 `START=P1`，因此每个开市日会更新 T 并重取 P1。周一的 P1 通常是周五，区间包含周末是自然且必要的日历依赖，不能改成周五单独一天而漏掉日历版本。

若某个多日期 Run 为 PARTIAL，只从 `meta.run_unit` 找出失败日期并定向重跑；不要无条件把整段成功日期再抓一遍。`stock_daily` 或 `suspend_daily` 在某日未成功时，该日分钟禁止启动；其他独立 Dataset 已成功的 Unit 不回滚。

### 4.4 C 阶段：分钟热发布

目标日必须整体晚于当前 cutoff。先查：

```bash
uv run --frozen --no-sync python -m quant_data minute-storage status --db "$DB"
```

稳态先跑 T，再跑 P1，两个 Run 都默认并行 2：

```bash
uv run --frozen --no-sync python -m quant_data ingest stock_1min \
  --start-date "$T" --end-date "$T" --parallel 2 --db "$DB"
uv run --frozen --no-sync python -m quant_data ingest stock_1min \
  --start-date "$P1" --end-date "$P1" --parallel 2 --db "$DB"
```

规则：

- T 的分钟失败时，保留已成功的其他日频，但不把本日记为分钟就绪；先处理 T，再决定是否继续 P1。
- P1 重取失败不影响已提交的 T，但本批结局为降级，P1 仍需补试。
- 不用 `--parallel 4` 追进度；只有实测资源和配额允许并经明确批准后调整。
- 配额、熔断或会话异常时停止，不踢会话、不增加并发、不无限重启。
- cutoff 及更早日期不能用普通 ingest 重取；热区缺口走本入口，冷区修订走 `minute-storage repair`，跨 cutoff 请求先人工拆分。
- 本地 Parquet 是历史回填来源，不是默认每日来源；每日稳态使用银河。

### 4.5 D 阶段：Serving 与当日验收

主链所需 ingestion 全部成功后，串行执行：

```bash
QUANT_DATA_DB="$DB" \
  uv run --frozen --no-sync dbt build --project-dir dbt --profiles-dir dbt
uv run --frozen --no-sync python -m quant_data minute-storage status --db "$DB"
```

`dbt build` 会重建两个 View 并运行行业粒度/未匹配测试。行业未匹配保留 NULL、测试为 WARNING；应比较新增数量并保留代码清单，不能为消除告警填造行业。测试失败不会自动回滚 View，因此失败时必须报告，不能只看 View 是否存在。

至少保存以下本批审计结果：

```sql
-- 最近的 Run 应与本批 Dataset 清单一致；SUCCESS 之外都要解释。
SELECT dataset,run_id,status,started_at,finished_at,error,artifact_status
FROM meta.run
ORDER BY started_at DESC
LIMIT 30;

-- 对每个非 SUCCESS Run 替换 run_id，定位异常范围；OUT_OF_SCOPE 休市排除不算失败。
SELECT dataset,unit_key,scope_decision,status,stage,delivery_state,error
FROM meta.run_unit
WHERE run_id='<run_id>'
  AND status IN ('PENDING','FAILED','UNKNOWN')
ORDER BY dataset,unit_key;

-- 检查本批阻断与告警；WARNING 也纳入趋势，不等同于忽略。
SELECT level,rule,stage,detail
FROM meta.validation_check
WHERE run_id='<run_id>'
ORDER BY level,rule;

-- 分钟按本次 Run 对账 Scope、发布 Unit 和行数，不写死全市场股票数。
SELECT scope_decision,status,count(*) AS units,sum(row_count) AS rows
FROM meta.run_unit
WHERE run_id='<minute_run_id>'
GROUP BY scope_decision,status
ORDER BY scope_decision,status;

-- 指数也按本次 Run 对账；合法零行 Unit 计 PUBLISHED。
-- 不以全历史 Coverage 总数设门禁，因为 universe 收缩不会删除既有历史代码日。
SELECT scope_decision,status,count(*) AS units,sum(row_count) AS rows
FROM meta.run_unit
WHERE run_id='<index_daily_run_id>'
GROUP BY scope_decision,status
ORDER BY scope_decision,status;
```

当日记录至少包含：业务日期、每个 Run ID/结局、成功和失败 Unit 数、Publication 行数、ERROR/WARNING 规则、行业未匹配数、分钟 cutoff/热行数、dbt 结局、补数事项和操作者。`artifact_status` 为 `CLEANUP_FAILED` 时业务可能已成功，但清理问题仍须单独处理。

## 5. 上线首周的分钟修订观察

既有分钟契约仍保留 T+N 修订观察，不能以历史回填完成代替该验收。上线后的前五个连续开市日，在 T 和 P1 之外增加 P3（不含 T、向前数第三个开市日）的单日重取：

```bash
export P3=YYYYMMDD  # 由已发布 SSE 日历确定，不按自然日减 3
uv run --frozen --no-sync python -m quant_data ingest stock_1min \
  --start-date "$P3" --end-date "$P3" --parallel 2 --db "$DB"
```

每个观察日在重取前保存目标日轻量字段摘要/哈希，重取后比较并记录实际差异、Publication 和 Run 时间。Canonical 没有历史行镜像，Publication 只证明替换发生，**重跑后仅凭新 Publication 无法还原或证明旧值是否变化**。摘要文件放在本次运维报告目录，不作为第二份生产数据库或全文件备份。

首周完成后评估：

- 未观察到修订：可维持 T+P1 的稳态策略，但不能宣称 T+3 后永远终态。
- 观察到修订：扩大重取窗口和样本，记录受影响代码/字段，再决定长期频率；不静默改成“源偶尔如此”。
- 银河配额不足：暂停放大并报告实际请求量，不能偷偷删除修订环节或提高并发。

## 6. 非交易日与可选盘前小批次

默认生产目标是盘后研究库，**不安排盘中连续轮询**。调度器可以每个自然日启动，但先刷新/读取 SSE 日历，休市只记录 `CLOSED_DAY`，不能用空响应替代休市事实。

若未来策略在开盘前就需要 T 日 `stock_st`、`stk_limit`、`adj_factor`，可增加 09:35 的可选小批次，先刷新日历，再按各自依赖运行。该批次不获取尚未完整收盘的 `stock_daily`、`daily_basic`、`index_daily` 或 `stock_1min`，18:30 后主批次仍须完整执行。当前默认手册不启用这一额外频率。

## 7. `index_weight` 延迟数据轨

### 7.1 频率和选日

- 每周第一个开市日，在主链结束并释放数据库后执行一次延迟探测。
- 候选是**已有日历和 `index_basic` 成功依赖、按业务判断可能已到货、但尚无成功 Coverage 的最早开市日**。不要机械使用当前日减 30 天。
- 五指数单日探测成功后，按时间顺序补后续日期，每批最多五个开市日；每天可继续一批，直到追上实际供应商可用边界。
- 每周同时重取最近一个已成功权重日，给近期修订一次覆盖机会。它与新缺口分批执行，避免一个 PARTIAL 混淆两类目的。
- 当前生产没有成功权重版本，首次启用先明确业务起始日并做五指数单日验证；不跨数千个未知日期盲扫。

命令模板，`W_START/W_END` 必须是明确闭区间，最多包含五个开市日：

```bash
export W_START=YYYYMMDD
export W_END=YYYYMMDD
uv run --frozen --no-sync python -m quant_data ingest index_weight \
  --start-date "$W_START" --end-date "$W_END" --db "$DB"
```

### 7.2 结果解释

- 空响应、`-76`、零行或权重和异常都会使相应指数日 FAILED，这是现契约的明确保护，不得改放空版本。
- 供应商尚未到货的 FAILED 保留在延迟台账，不升级为主链故障，也不阻塞分钟和 dbt。
- 某指数失败不阻断其他合格指数；只重试失败指数日时可使用重复的 `--index-code`，不反复重抓已成功指数。
- 连续多周完全无进展、错误形态改变或权限/熔断异常时停止探测并报告供应商问题，不扩大扫描范围。

## 8. 周期性维护

| 频率 | 动作 | 通过条件 |
|---|---|---|
| 每开市日 | T+P1 日频、T+P1 分钟、dbt、`minute-storage status`、Run/Coverage 验收 | 所有主链目标 Unit 成功；异常有明确降级记录 |
| 每周 | `minute-storage verify`；权重延迟探测；检查 Landing 失败证据和容量趋势 | 存储为 OK；无来源不明文件；失败证据有处理负责人 |
| 每月首个交易日 | 把日历从当月起刷新至次年 12 月 31 日；`meta retain` 预览后按需 `--apply`；安排冷晋级 | 来年安排完整；审计归档符合 60/365 天政策；冷热边界正常 |
| 每月维护窗口 | 将 cutoff 推进到“上上月最后一个 SSE 开市日” | 当月和上月保留热区；目标日分钟无未解决 FAILED/UNKNOWN；plan/promote/verify 全部通过 |
| 冷修复/迁移后 | `minute-storage verify`；必要时 `--with-hashes`，并更新恢复材料 | 文件、View、Coverage/Publication 行数和操作日志闭合 |
| 每年年末前 | 确认下一年完整 SSE 日历已发布 | 不依赖 12 月 31 日临时补日历 |

月度日历命令示例，起止日期必须显式替换：

```bash
uv run --frozen --no-sync python -m quant_data ingest trade_calendar \
  --start-date YYYYMM01 --end-date YYYY1231 --db "$DB"
# end-date 是次年 12 月 31 日，不是当年；跨年请求由 Adapter 按年分片。
```

冷晋级采用“保留当月和上月热区”的规则。例如 12 月初只把 cutoff 推进到 10 月最后一个开市日，而不是 11 月末；这样 P1/P3 和近期修订仍可使用普通热入口。执行：

```bash
export NEW_CUTOFF=YYYY-MM-DD
uv run --frozen --no-sync python -m quant_data minute-storage plan-promotion \
  --db "$DB" --cutoff "$NEW_CUTOFF"
uv run --frozen --no-sync python -m quant_data minute-storage promote \
  --db "$DB" --cutoff "$NEW_CUTOFF"
uv run --frozen --no-sync python -m quant_data minute-storage verify --db "$DB"
```

已有状态时无需重复传 `--cold-root`。晋级前必须停读写、核对计划中的日期和行数；晋级不创建 Publication，也不修复业务缺口。任何目标日仍有未解决分钟失败时先暂停晋级。

Meta 留存命令：

```bash
uv run --frozen --no-sync python -m quant_data meta retain --db "$DB"
uv run --frozen --no-sync python -m quant_data meta retain --db "$DB" --apply
```

先审阅预览再应用。归档针对 Run 结束满 60 天的明细，365 天后允许过期；不会按行情的历史日期清理刚产生的回填审计。

## 9. 恢复点与备份边界

### 9.1 稳态频率

**每个主链完整成功且验收通过的交易日轮换一次恢复点；失败日不轮换，保留上一份已验证恢复点。** 这是稳态生产策略，历史回填文档中的“不做每日备份”仅描述对应回填任务。

所有生产 DuckDB 全文件备份及临时文件只能写入：

```text
/mnt/d/quant_data_backups/
```

稳定只保留一份当前恢复点，轮换时允许旧、新临时共存。禁止写入 `data/backups/`、 `/home/`、`/tmp/` 或其他目录，禁止 `--backup-dir` 改道。发现多份或来源不明的备份时停止并列明，不自动删除。

### 9.2 安全顺序

1. 停止所有读写，确认无活动 Run、无 WAL、无未完成冷修复。
2. 持有源库只读连接，在 D 盘创建唯一临时副本并 fsync；核对复制前后源文件身份。
3. 核对源/新副本 SHA-256，以只读方式打开新副本，核对 Canonical、Meta、序列和最新 Run。
4. 普通热更新日同时记录 cold_root、cutoff 和冷文件清单身份；冷文件虽不变化，也必须确认仍然可读。
5. 关闭副本连接后原子发布新恢复点并 fsync 目录；只有新副本完整验证后才删除旧副本。
6. 冷晋级、冷修复或迁移当天，还必须保存对应文件清单/哈希和操作日志，并完成 `minute-storage verify`。不能只按普通热更新日复制 DuckDB 文件。

当前没有通用的日常备份 CLI；`scripts/run_local_minute_overnight.py` 是年度本地分钟回填执行器，不能直接当作日常备份命令。正式启用前应复用其已验证的复制/核验顺序形成通用操作，不得用一条覆盖式 `cp` 冒充安全轮换，也不得未经确认删除现有旧恢复点。

## 10. 故障阻断与恢复

| 情况 | 允许的动作 | 禁止的动作 |
|---|---|---|
| CLI 返回 1 / PARTIAL / FAILED | 查 Run、Unit、Check 和保留的 Landing；按失败日期/代码定向重跑 | 把非零当成功、整库回滚、盲目重抓全部成功 Unit |
| 日历失败或缺 Coverage | 停止所有需要该区间的日集合 | 自动假定休市、跳过自然日依赖 |
| 停复牌或日线某日失败 | 同日分钟不运行；其他独立 Dataset 可验收 | 用旧日线/旧停复牌冒充本批新版本 |
| 股票快照/BJ 映射失败 | 分钟停止，修复快照后重跑 | 用局部股票清单替换完整快照 |
| 指数快照失败 | 指数日线和权重停止 | 让 universe 在运行中悄悄变化 |
| 行业快照失败 | 本批 dbt 验收停止并标记行业版本滞后 | 因旧 Coverage 仍存在就记本批成功 |
| 权重未到货 | 延迟轨留 FAILED，主链继续 | 放空、借用其他日期、阻断其余 Dataset |
| dbt 测试失败 | 查粒度/行业来源和门禁；保留问题报告 | 认为 View 已创建就等于验收通过 |
| 进程退出后遗留 RUNNING | 确认进程确实结束；普通 Run 用 `meta reconcile` 收尾后再补数 | 在进程仍活动时收尾或并发启动下一批 |
| 有未完成冷修复 | 先 `minute-storage recover`，成功后再考虑普通 reconcile | 先直接 `meta reconcile`、手工替换冷文件 |
| 备份/容量不满足 | 停止新写入并报告 | 先删旧备份、改写到 WSL、压缩生产库冒险腾空间 |

普通中断收尾命令：

```bash
uv run --frozen --no-sync python -m quant_data meta reconcile --db "$DB"
```

它只收尾遗留 RUNNING，不恢复请求、不续跑、不发布缺失数据。冷修复入口发现 pending 时必须先运行：

```bash
uv run --frozen --no-sync python -m quant_data minute-storage recover --db "$DB"
```

`recover` 无法唯一判断提交点、存在多操作或路径/文件身份不明时会拒绝；此时保留现场并报告，不手工选择新旧版本。

## 11. 每日完成判定

只有同时满足以下条件，才可记录 `DAILY_CORE_READY`：

- T 的近期日历和四份快照本批 SUCCESS。
- 七项日频在 T 以及计划重取的 P1 均为 SUCCESS，目标日期 Coverage 与 Publication/Run Unit 一致。
- T、P1 分钟均为 SUCCESS；首周 P3 观察另记结果。
- dbt build 通过，行业未匹配数量及代码清单已记录，分钟 `status=OK`。
- 无未解释的 RUNNING、PENDING、FAILED、UNKNOWN、ERROR 或产物清理异常；WARNING 已分类并纳入趋势。
- 当日恢复点按第 9 节轮换并验证，或明确记录因降级而保留上一恢复点。

`index_weight` 单独记录 `WEIGHT_DELAYED` / `WEIGHT_READY`，不计入 `DAILY_CORE_READY` 的阻断项。历史分钟 FAILED/UNKNOWN 单独记入修复台账，也不得被 `DAILY_CORE_READY` 隐去。

当前自动化边界：CLI 不自动选择日期、不自动运行上游、不做跨 Run 断点续传、不生成补数计划，也没有统一的每日调度与备份执行器。把手册自动化前，应先将“日历选日、Coverage 缺口规划、失败阻断、近期重取、验收汇总和恢复点轮换”逐项映射为明确的调度步骤，而不是简单把全部命令无判断地放进 cron。
