# docs/design/ingestion_v3.2_implementation.md

## 文档画像

截至 2026-11-22 的综合实现边界，混合控制模型、接口、统一验收与事务、十四 Dataset、Meta/证据生命周期、CLI、Serving 及多时期历史验收。原文称依据当前代码；本次未逐项核验代码。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/reference/ingestion-interfaces.md`；`docs/architecture/overview.md` | 代码地图、控制模型、Protocol 和阶段调用 | 一至三节 |
| `docs/specs/ingestion.md`；`docs/specs/quality-disposition.md` | 依赖固定、准备、唯一许可、合格 Unit 同事务及失败保护 | 二、四、六节及文首修订 |
| `docs/contracts/datasets/stock_basic.md`；`docs/contracts/datasets/trade_calendar.md`；`docs/contracts/datasets/suspend_daily.md` | 三个缺独立页面的业务、请求与零行契约 | 5.1–5.5 |
| `docs/contracts/datasets/stock_st.md`；`docs/contracts/datasets/index_basic.md`；`docs/contracts/datasets/index_member_all.md`；`docs/contracts/datasets/stock_daily.md`；`docs/contracts/datasets/daily_basic.md`；`docs/contracts/datasets/adj_factor.md`；`docs/contracts/datasets/stk_limit.md`；`docs/contracts/datasets/index_daily.md`；`docs/contracts/datasets/index_weight.md` | 其他日频／快照契约概览及原始专稿链接 | 5.6–5.13 |
| `docs/contracts/datasets/bse_mapping.md`；`docs/contracts/datasets/stock_1min.md`；`docs/contracts/sources/local-minute-parquet.md`；`docs/specs/minute-storage.md` | 分钟 Scope、两源、文件身份和冷热发布 | 一、四、六节 |
| `docs/specs/meta-audit.md`；`docs/specs/source-runtime.md`；`docs/reference/cli.md` | 状态、留存、请求恢复、参数和退出码 | 六至八节 |
| `docs/contracts/serving/stock_daily_with_sw_industry.md`；`docs/contracts/serving/stock_1min_with_reference.md`；`dbt/README.md` | 两 View 和非 PIT／非原子构建边界 | 十节 |
| `docs/CONTRIBUTING.md`；`docs/archive/implementation-notes/` | 开发与生产产物边界、各阶段验收 | 七至九节 |

## 必须让任务发布者知道的事项

同一批合格 Unit 在同一事务提交；可部分成功来自验收许可，不是每 Unit 分别提交。UNKNOWN 局部检查、无 Candidate、合法零行和证据写入失败均有不同语义；冷文件不与 DuckDB 同一事务。生产禁止 `--keep-artifacts`，开发专用门禁仍是 TODO。旧 1.3 秒、旧库路径、阶段性“无恢复点”和 dbt 演示均需按时间辨认；真实样本验证范围及跳过项各自不同。原文引用的三份基础研究当前工作树缺失，未查 Git 历史。

## 编写时需要连同读取的材料

架构、质量和 Meta Spec、本地分钟与冷热 Spec、两 Serving 入口已读；一节代码地图及八节原始探针和测试尚未逐项核查。各 Dataset 专稿和旧架构仅部分已读，不能把本画像当完整契约。
