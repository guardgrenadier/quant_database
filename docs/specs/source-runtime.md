# 源通信与运行机制

本文区分已记录的运行约束、基线实现默认值和历史研究观察；Dataset 的请求分片、分页与业务交付条件由各自契约维护。依据 [V3.2 实现说明](../archive/originals/docs/design/ingestion_v3.2_implementation.md)、[分钟接入提案](../archive/originals/docs/design/stock_1min_ingestion_proposal.md)、[指数权重提案](../archive/originals/docs/design/index_weight_ingestion_proposal.md)，代码基线为 `deacfbf965dc2a222804dc3e640c71013f3e486d`。凭据名称与命令入口见 [CLI 参考](../reference/cli.md)；不在证据或日志中保存凭据值。

## Tushare 通信与限频

Client 处理 HTTP、鉴权、协议信封和有限重试，Adapter 负责业务请求及交付判断。默认单次请求超时 40 秒，最多三次尝试；429、5xx 和超时可重试，其他 HTTP、非超时连接、JSON、信封及供应商状态错误不被当作空交付。`Retry-After` 支持秒数或 HTTP 日期，等待须有限且不超过 60 秒；无该头时按尝试序号退避。每次尝试分别记录脱敏控制信息和响应证据，证据回调失败不得静默忽略。HTTP 成功不等于供应商交付成功，信封格式正确也不替代 Dataset 验收。

| 记录 | 范围与地位 |
|---|---|
| 0.13 秒 | 2026-11-06 对 `suspend_daily`、`stock_st`、`stock_daily`、`daily_basic`、`adj_factor`、`stk_limit`、`index_daily` 的请求起点间隔调整；非所有接口的统一间隔。 |
| 0.35 秒 | 2026-11-07 因 `sw_daily` 实际返回 200 次／分钟超限，批准该内部路由的例外；其他已列路由保持 0.13 秒。 |
| 1.3 秒 | 前述七项的旧间隔；其他接口仍须按自身实现和契约核对，不能推断全部已改为 0.13 秒。 |
| 账户额度 | 当时用户确认 10,000 积分，记录引用当时通用频次表；不是本轮核实，也不代表当前权限或供应商最高能力。更换凭据或权限变化须重新核频。 |

依据 [11-06 性能记录](../archive/originals/docs/operations/ingestion_performance_optimization_20261106.md)及 [2024 回填验收](../archive/originals/docs/operations/daily_backfill_2024_validation_20261107.md)。历史观察中的约 0.2 秒请求间隔和进程轮询 0.2 秒均不构成新的供应商限频政策。

## 银河隔离与故障恢复

银河底层会话及可能挂起的 SDK 调用置于隔离 worker；一个会话由单进程管理，使用非踢出登录。基线 Client 默认并发 2，可选 1、2、4；单请求回调超时 30 秒、worker 硬超时 3600 秒，异常时终止进程，默认等待 60 秒后更换 worker，最多新建两次，关闭等待默认 5 秒。这些是实现默认值，不是供应商额度保证。会话故障不在可能受污染的同一进程无限重试。

worker 每条响应先保存本 Run 的证据；替换进程时须核验并恢复已完成响应、原始行及请求／Unit 归属，不能只跳过已请求项。证据身份不匹配或损坏应失败，不能冒充空响应。补取波次与父请求身份需明确区分，最终进入 Raw 的响应才是相应处置证据来源。请求级失败、未完成及合法空结果由源契约结合请求状态解释；重试本身不证明空交付合法。出现流量耗尽、最大查询数或过载等熔断码时停止后续调度，已在途结果仍记录；未调度范围不得伪称成功。

请求尝试、证据与审计的生命周期见 [Meta 审计](meta-audit.md)；分钟具体交付及补取见[银河分钟源契约](../contracts/sources/galaxy-minute.md)，指数权重见[Dataset 契约](../contracts/datasets/index_weight.md)。

## 历史实验和未知范围

[2026-10-19 性能探查](../archive/originals/docs/research/galaxy-perf-probe-2026-10-19.md)以单账号、单会话、小样本比较并发；吞吐外推、无间隔观察以及旧脚本的 0.2 秒等待都不是正式额度承诺。SDK 的 500 请求分批参数不是已确认并发额度。报告记录周流量、查询次数及会话数存在限制线索，但阈值、计量、重置时点和当前剩余额度未知；未对额度压测。另见[接口探查](../archive/originals/docs/research/galaxy-amazingdata-interface-probe-2026-10-19.md)，其早期建议与样本结果不自动覆盖后续已确认契约。历史实验和回填结果未在本文编写时重新运行。
