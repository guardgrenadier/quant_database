# stock_1min 零成交额质量处置 Spec

日期：2026-11-18。状态：**正式实现与独立库真实证据验收已完成，尚未用于生产发布。**

依据：[通用质量处置 Spec](ingestion_quality_disposition_spec.md)和[股票分钟契约](stock_1min_ingestion_proposal.md)。本 Spec 只新增银河分钟的一种专属质量政策，不改变 Publication Unit、Runner、Validator 或 Meta 状态语义。

## 1. 问题与目标

银河历史样本 `600747.SH / 2019-11-14 09:50` 的原始 K 线包含：

- 价格 0.25 元；
- `volume_trade=100`，按既有量纲转换为 1 股；
- `value_trade=0`，按既有量纲转换为 0 元。

正价格、正成交量下的零成交额不能作为可信成交额发布，但现有证据也不足以恢复精确成交额。当前 `source.volume_scale` 因此阻断该股票日 Unit。

目标是允许这种**成交事实可知、成交额未知**的记录以 `TRADED + amount=NULL` 进入完整分钟网格，同时保留 Raw、处置动作和最终 Publication 的追溯关系。成交量、OHLC、其他 bar 和其他 Unit 不得因此被改写。

分钟 Unit 已是一股票×一交易日；本政策只影响命中记录所属 Unit。运维任务是否因新异常停止属于独立调度政策，不得扩大为全市场单日阻断。

## 2. 复用现有处置架构

不增加物理处置阶段，沿用：

```text
银河获取与最终 Unit 交付
  → prepare：发现精确问题、执行受控处置并留痕
  → validate：对最终 Candidate 完整验收
  → publish：Canonical / Coverage / Publication / 处置档案原子提交
```

Meta 复用现有 `publication.dispositions`，不新增表、Run 状态、Unit 状态或 Coverage 状态。

## 3. 精确适用条件

政策名：`stock_1min.zero_amount_to_null`；版本：`v1`；动作：`NULLIFY_INVALID_AMOUNT`。

仅当以下条件同时满足时才可处置：

1. 最终 K 线响应和所属 Unit 均为 COMPLETE，请求身份、证券代码、业务日期和分钟槽位可信。
2. `volume_trade>0` 且 `volume_trade%100=0`，成交量能按既有政策精确转换为股。
3. `value_trade=0`。
4. 原始 OHLC 可严格解码，非空、有限、为正并满足既有价格区间规则。
5. 属于不涉及 925/930 竞价量额扣减的普通 K 线。

以下情况不得借此放行：

- 成交量非正、缩放精度不符或无法可信转换；
- 成交额为负、非有限值、坏类型或缺失；
- 错代码、错日、越界分钟、请求失败或交付不完整；
- 09:30 需要竞价守恒／扣减而成交额不可用；
- 任何其他政策外 ERROR 仍存在。

本政策不解释银河产生零成交额的原因，也不把它视为正常交易编码。

## 4. Candidate 与 Canonical 语义

命中记录的处置结果为：

```text
status = TRADED
OHLC   = 保留银河源价格
volume = 按既有量纲转换后的正成交量
amount = NULL
```

禁止：

- 将 amount=0 当作确定成交额；
- 用 OHLC×volume 或其他价格估算成交额；
- 改为 NO_TRADE、删除 bar 或补造其他字段；
- 修改 Raw 或同 Unit 的其他正常 bar。

实现时需同步完成：

1. 银河 `_source_checks` 将精确命中记录转入处置，不再产生对应 `source.volume_scale` ERROR；其他量额／缩放错误不变。
2. 银河 Candidate 构造保留 `volume>0 AND amount IS NULL` 的已处置 TRADED 行，不再被正成交额过滤条件删除。
3. 共用网格只对 NO_TRADE/SUSPENDED 构造 amount=0；TRADED 的 amount NULL 不得被 `COALESCE` 改为 0。
4. Canonical `amount` 改为可空；最终 Dataset／DDL 允许 `TRADED` 的正成交量搭配正 amount 或 NULL amount。NO_TRADE/SUSPENDED 仍要求量额为 0，非 NULL amount 仍须有限且非负。

NULL 仅表示“成交额未知／不可用”，不表示零成交、无成交或成交额为零。

## 5. 处置留档

每个受影响 bar 都必须进入所属股票日 Publication 的 `dispositions`，至少记录：

- `policy=stock_1min.zero_amount_to_null`、`policy_version=v1`、`action=NULLIFY_INVALID_AMOUNT`；
- `source_rule=source.volume_scale`；
- 完整键 `(ts_code, trade_date, bar_time)`；
- `fields=['amount']`、规范化后的 `before={'amount':0}` 和 `after={'amount':NULL}`；
- 原始 `volume_trade/value_trade`；
- 最终实际消费响应的 `request_id/attempt/evidence_sha256`。

Galaxy 发生单股单日补取时，只能引用最终进入 Raw 的响应；被替换父请求不得作为本次 Candidate 的处置来源。无处置的成功 Publication 仍为 `[]`，失败 Unit 不产生成功 Publication，旧失败 Run 不改写。

## 6. 下游聚合语义

含 `TRADED + amount IS NULL` 的股票日：

- 成交量仍可按既有规则聚合；
- 日成交额必须解释为未知，不能把其他 bar 的部分求和当成完整总额；
- 依赖完整成交额的日 VWAP 等派生结果也应为 NULL；
- 分钟参考价 View 只追加参考价，不改变 amount，无需为该 View 增加修复逻辑。

日成交额聚合必须采用显式未知传播，例如：

```sql
CASE WHEN count(*) FILTER (WHERE status='TRADED' AND amount IS NULL)>0
     THEN NULL
     ELSE sum(amount)
END
```

普通 `sum(amount)` 会忽略 NULL，不得再将其结果解释为受影响 Unit 的完整日成交额。既有“日量额直接聚合”的文档和检查需按此修订。

## 7. 必要验收

1. 重放 `600747.SH / 2019-11-14 09:50` 真实证据，确认 Raw 不变、最终行保持 TRADED、volume=1、amount=NULL，完整股票日网格成功发布。
2. 核对实际 Raw、Candidate、Canonical、Publication、Coverage 和完整 bar 级处置档案。
3. 覆盖非正成交量、缩放错误、负／NULL／坏类型成交额、错日错码和不完整交付，均不得放行。
4. 覆盖 09:30 竞价扣减场景，成交额不可用时仍阻断。
5. 验证 NULL amount 不会在网格中变成 0，其他状态和其他正常 bar 不变。
6. 验证一个 Unit 失败不影响其他合格 Unit，带处置发布回滚时旧事实与版本完整保留。
7. 验证受影响日的成交额聚合和 VWAP 返回 NULL，成交量及参考价行为保持明确。

## 8. 边界

本 Spec 不实现任意分钟质量修复、跨源补值、成交额估算、通用规则框架或生产自动调度。完成代码、正式回归和独立库真实证据验收后，才可提出生产定向重跑；生产写库前仍须建立并校验恢复点。

## 9. 实现与真实证据验收记录

正式实现位于银河分钟 Adapter、共用完整网格、`Stock1MinDataset` 和分钟 DDL；现有处置证据 helper 移至 `sources/disposition.py`，供 Tushare 与银河复用。未改变 Dataset／Adapter Protocol、Runner、Publisher 调用接口或 Meta 表结构。

分钟专属测试覆盖精确命中、Raw／Candidate／Canonical、bar 级 before/after、最终 Attempt 证据哈希、日成交额未知传播、带处置发布回滚，以及 09:30、负值、原始 NULL、缩放和坏 OHLC 的政策外阻断。

真实证据离线重放位于 `data/probes/stock-1min-quality-disposition-validation-20261118/`。正式 Runner／Adapter／Validator／Publisher 对 `600747.SH:2019-11-14` 生成一个成功 Publication，共 241 行；09:50 实际结果为 `TRADED / OHLC=0.25 / volume=1 / amount=NULL`，一项 bar 级处置档案完整。输入 K 线／快照证据 SHA-256 在运行前后不变，无网络请求；生产库仅作为只读上游夹具，未写入。

`scripts/check_environment.py` 已通过 Canonical DDL、业务键、Arrow/Parquet、DuckDB 和 dbt Serving 检查。生产 Schema 迁移及目标 Unit 正式发布不在本次实现范围内。

最终完整项目回归 `uv run --frozen python -m unittest discover -s tests -v` 共 260 项通过、1 项既有本地真实样本缺失跳过。
