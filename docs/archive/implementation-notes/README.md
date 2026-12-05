# 实现与验收历史

本目录按证据主题整理实现记录，不代替当前规范；旧原文及清单内附件已移入[原文归档](../originals/)。

- [Ingestion 切片与统一验收](ingestion-validation.md)：离线重放、独立库真实请求及已知跳过。
- [2025 日频性能与验收优化](performance-202611.md)：计时范围、只读原型、实现与后来运维调整。
- [Serving 验收](serving-202611.md)：离线重放、实时演示及等价 SQL 调整。
- [2026-12-04 股票日频交易状态](stock-trading-status-20261204.md)：独立库回归、生产只读预演、正式 Table 构建及源／Meta 不变核查。
- [2026-12-05 五分钟行情全量上线](stock-5min-20261205.md)：交易状态复验、三个样本日与独立核对、3,379 个日文件及 14.6024 GiB 容量、全文件哈希和输入保护核查。
- [2026-12-05 风险模型实现验证](risk-model-20261205.md)：隔离测试、生产规模指纹性能及四个真实日期的只读输入／独立文件验证；未执行生产全量构建。

当前接口、审计和源执行行为分别见[接口参考](../../reference/ingestion-interfaces.md)、[Meta](../../specs/meta-audit.md)和[源运行机制](../../specs/source-runtime.md)；历史回填见[回填导航](../backfills/README.md)。
