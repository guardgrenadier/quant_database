# 2026-12-03 复权因子比较附件

[研究正文](../../../../research/adj-factor-galaxy-tushare-20261203.md)是本次比较的正式入口；[原 HTML 报告](report.html)保留完整表格。业务截止 2026-12-02，统计时点 2026-12-03 18:26:53 +08:00，不能作为当前生产状态。

本组原有 21 个文件：HTML 1 个、CSV 18 个、JSON 2 个。CSV／JSON 保持字节不变，HTML 仅因归档修复相对链接和脚本命令路径。具体旧新路径及前后哈希见[搬迁清单](../../../../research/adj-factor-galaxy-tushare-20261203-files.csv)。本 README 和[归档核验记录](archive_checks.json)为本轮新增，不属于原 21 个产物。

| 用途 | 附件 |
|---|---|
| 机器汇总与原始证据身份 | [summary.json](summary.json)、[6,686 个 JSON 的哈希](evidence_manifest.json) |
| 连续性 | [库内告警](continuity_flags.csv)、[当前 Tushare 告警](current_continuity_flags.csv)、[银河告警](galaxy_continuity_flags.csv) |
| 当前供应商对照 | [唯一实质倍率差异](galaxy_vs_current_ratio_differences.csv)、[基点及倍率按代码统计](galaxy_vs_current_scale_by_code.csv)、[指定案例](galaxy_vs_current_examples.csv) |
| 历史修订与集合变化 | [逐日数值修订](current_vs_stored_by_day.csv)、[35 个全市场日的键变化](current_key_changes.csv)、[无参考价变化的因子变动](nonaction_changes_by_day.csv)、[发布批次](publication_boundaries.csv)、[重查示例](revision_examples.csv) |
| 覆盖 | [库内缺因子日线](missing_factors.csv)、[银河缺失按代码汇总](galaxy_missing_by_code.csv)、[北交所新旧标识](galaxy_bse_alias_coverage.csv) |
| 银河交付及事件表 | [响应状态](galaxy_response_status.csv)、[重复事件键](galaxy_event_duplicates.csv)、[单次／累计值不一致](galaxy_event_factor_inconsistencies.csv) |
| 现金分红与送转复算 | [五个案例](event_checks.csv) |

`evidence_manifest.json` 的键是仓库根目录相对路径，不是相对本文件的路径。原始响应、诊断 JSON 和大型逐行对账仍位于本机 `data/probes/adj_factor_comparison_20261203/`，该目录被 Git 忽略；归档了清单不等于将响应写入版本库或建立了异机备份。大型对账为 `current_revisions.csv`、`galaxy_vs_stored_ratio_differences.csv`，未加入本组 18 个 CSV 的计数。

主探针和辅助材料的身份、运行边界及未保存生产行快照的限制见研究正文。本次只整理和校验已有材料，没有重跑供应商请求或生产分析。
