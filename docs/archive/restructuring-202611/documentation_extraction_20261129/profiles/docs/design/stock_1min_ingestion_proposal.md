# docs/design/stock_1min_ingestion_proposal.md

## 文档画像

银河分钟接入提案多次修订，混合 Dataset 契约、源转换、运行机制、研究结论、决议与实施验收；另有本地 Parquet 来源。当前完整研究网格是分钟 Dataset 的专属例外，不扩展至其他事实表。

## 对目标文档的贡献

| 目标文档 | 本文提供什么 | 原文位置 |
|---|---|---|
| `docs/contracts/datasets/stock_1min.md` | Scope 与请求子集、股票日 Unit、停牌与日线冲突、完整网格、状态和验收 | 第 3、5、7.4、9 节；第 10 节决议 |
| `docs/contracts/sources/galaxy-minute.md` | 起始标签、源身份、竞价锚点与 09:30 扣减、历史不可得 | 第 2、6、7.1、7.3、8 节；2026-11-17 追加 |
| `docs/specs/source-runtime.md` | 请求分片、单股日补取、熔断、worker 换进程与证据恢复 | 第 7.1–7.2 节 |
| `docs/contracts/serving/stock_1min_with_reference.md` | 日线初始化、日内前填、查询时使用当前日线 | 第 4、7.4 节 |
| `docs/decisions/0003-minute-research-grid.md`；`docs/decisions/0004-canonical-storage-and-reference-view.md` | 网格例外、放弃方案、存储与参考价修订的决议记录 | 第 1、4、10 节及开头 2026-11-08 修订 |
| `docs/archive/implementation-notes/` | 不同时期的样本及实现验收 | 第 11、13 节及 2026-11-17 追加 |

## 必须让任务发布者知道的事项

- 原文第 10 节自述用户确认；本次实际读到的是该记录，未另查原始确认。早期物理键与参考价描述被开头及第 4 节修订，不能不加时间区分地拼接。
- 仅底层状态码确认的历史快照不可得可降级并保留原始 09:30 量额；当前批次意外缺席仍阻断。09:30 OHLC 与扣减后的量额组成不同；受控 NULL 成交额须传播未知。半日交易模板未支持；当前股票快照不是完整 PIT。
- 文中单日全市场 Pilot 的 stock_basic 使用已有快照夹具；T+N 观察及全部历史验收不能由此推定完成。研究数字有具体样本范围，不能当普遍保证。

## 编写时需要连同读取的材料

已阅读 `docs/design/stock_1min_local_parquet_contract.md`、`stock_1min_quality_disposition_spec.md`、冷热存储 Spec 及第 2、6 节所列研究正文；未核查所引生产探针或原始响应。
