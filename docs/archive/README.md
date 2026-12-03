# 历史与证据导航

这里整理 2026 年 10–12 月的研究、计划、实现和验收记录。各主题新稿为导航或归并说明；旧原文和历史附件按原目录层次移至 [originals](originals/)，与主题稿分开。当前状态仍使用的 11-27 附件留在 `data/reports/`。历史授权只适用于原范围，历史测试及生产验收不是本轮重新验证。现行规则从[文档总入口](../README.md)进入，时点状态见[生产](../status/production.md)、[日频](../status/daily-gaps.md)和[分钟](../status/minute-gaps.md)。

- [回填与修复](backfills/README.md)：三轨和单日 Pilot；2023–2026 日频；2013–2022 重建与延期；2013–2024 本地分钟、2025 银河修复；2013–2025 定向缺口与 11-26 冷 amount 修复。
- [迁移](migrations/README.md)：2026-11-26 首次冷热切换、REDUCED 例外及清理；其未抽样风险和恢复材料边界保留。
- [研究](research/README.md)：Tushare 官方接口、银河接口运行、竞价／北交所／除权、本地分钟文件、历史身份停复牌、撤销的快照重建，以及 [12-03 复权因子源比较](research/adj-factor-galaxy-tushare-20261203.md)。
- [实现、性能与 Serving 验收](implementation-notes/README.md)：历史切片、不同规模性能和两 View 的来源及验证深度。
- [旧架构与未采用方案](superseded-designs/README.md)：V3.1.1 原稿、附录对照和未采用路线。
- [历史报表](reports/README.md)：11-12 失败、11-13 空间、11-25 分钟快照；[机器附件目录](../../data/reports/README.md)分别说明 11-27 更新与旧附件。

两篇删除的 Tushare 正文可在 Git `6c100266ad7ec932b5363465bd43ad9666a332a4` 按研究页所列原路径读取；这不代表原始响应仍存在。`suspend-daily-ingestion-validation` 与 `galaxy-authority-20260903-quality.md` 两份被引用正文在已查工作树和可达历史未找到；不等于证明它们从未存在，也不能用其他材料冒充。其他证据缺口由各主题注明。文档提炼索引、任务包及矩阵是本次整理工作材料，不是平行规范或日常入口。

[12 月 1 日归档验收](archive-completion-20261201.md)记录当次范围和检查；[旧新路径及 SHA-256 映射](relocation-map.csv)覆盖旧原文、历史附件和工作材料，[移动前已有的缺失链接](preexisting-broken-links.csv)单独登记。[归档工作材料](restructuring-202611/)保留提炼、任务包和执行记录。历史 Markdown 为修复链接而改写相对目标，机器附件保留字节身份；不能按映射推断此前已缺失的探针产物已经恢复。

2026-12-03 新增的复权因子比较按同一目录分工归档，使用[独立路径及前后哈希清单](research/adj-factor-galaxy-tushare-20261203-files.csv)。原 HTML、机器附件和研究脚本的保存边界与本次核验见[研究正文](research/adj-factor-galaxy-tushare-20261203.md)；不改写 12 月 1 日那次固定验收计数。
