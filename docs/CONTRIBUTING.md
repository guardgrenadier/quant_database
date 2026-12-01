# 开发与维护

开始前阅读 [AGENTS.md](../AGENTS.md)、[架构概览](architecture/overview.md)和相关 Dataset 契约。冻结架构与 invariant 不能自行改写；涉及共享接口先提出方案并按协作规则确认。已有调用面见[接口参考](reference/ingestion-interfaces.md)，命令参数见 [CLI 参考](reference/cli.md)。

## 新 Dataset 的契约

每个新 Dataset 先形成专属接入文档，逐项记录结论、证据、待决与首版边界，再实现：

1. 定义一行的业务事实、快照／日集合／事件／有效期边界，以及 Canonical 和 Serving 的职责。
2. 确认 Schema、字段类型、单位／币种、时间和时区、NULL、枚举及 Record Key，明确重复与冲突处理。
3. 确认输入和 Scope 的市场、资产、历史与未来范围，分别表达纳入、排除与未知；列出所需上游 Dataset、Unit 和版本，包括排除所用依赖及缺失行为。
4. 确认 Publication Unit、完整替换和重跑范围、请求分片与 Unit 的关系；区分合法零行、未发布、供应商未覆盖与坏交付，明确能否清除旧数据。
5. 确认获取字段、请求参数、分片、分页、上限、终止与限频，保留证据并发现截断、忽略过滤和范围越界。
6. 明确映射、类型和日期解析、空白／NULL、Raw 原值和转换诊断归属；分别列出 ERROR／WARNING、影响范围与 Dataset 规则。最终发布许可由统一 Validator 给出。
7. 说明可用时间、终态与修订边界、重抓政策、CLI、退出结果、消费者如何结合 Coverage，以及真实样本、故障注入和独立库验证计划。

完整原清单见[接入检查表](archive/originals/docs/design/dataset_onboarding_checklist.md)。供应商文档声明、真实探查和项目选择要分别标明，未确认语义保留待决；获取完成、准备成功、验收通过和发布成功是不同结论。

## 验证与证据

选择能验证变更和关键 invariant 的必要测试，覆盖成功、合法空、失败保护、范围及依赖变动等相关边界；真实来源重放、合成或离线故障注入、生产观察分别报告。未执行、跳过或缺失的样本不能写成通过。[固定夹具说明](../tests/fixtures/README.md)列出 48 个真实响应的来源和哈希；其缺失应失败。原 stock_basic walkthrough 本来缺失，其既有跳过不能用合成数据冒充。

请求原始证据写入失败在发布前阻断；可选阶段导出或清理故障单独报告，不撤销已提交业务。开发新 pipeline 的完整 walkthrough 才可在规模受控的独立库及专用 Landing 使用 `--keep-artifacts`；生产 ingestion、回填、修复及例行运维均禁用。CLI 当前不会自动识别环境；开发专用技术门禁和缩小导出范围仍是[待评审事项](archive/originals/docs/design/ingestion_v3.2_implementation.md#后续-todokeep-artifacts-边界与导出成本)，未实现。历史 [2025 修复记录](archive/originals/docs/operations/stock_1min_2025_failure_repair.md)记载生产全表导出后 OOM、业务已提交而 manifest 缺失；流式哈希修复并未消除整表导出成本。

性能结论应给出数据规模、环境、测量方式和适用范围；[11-10 验证调优记录](archive/originals/docs/operations/daily_backfill_validation_tuning_20261110.md)是特定实测，不是未来性能保证。不要为通过检查跳过规则、补造事实或改写证据。

## 文档维护

每条规则只在其主要责任文档维护，其他页面链接；更改时同步相关导航与引用，区分规范、实现观察、历史授权和有时间戳的状态。来源、例外、尚未核实的材料和验证深度应可追溯；历史验证不要写成本轮重跑。业务文档与接口的变更按各自权限处理，旧证据和机器附件不因整理而擅自覆盖。
