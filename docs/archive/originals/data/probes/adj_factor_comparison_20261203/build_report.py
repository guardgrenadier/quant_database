"""将本次已完成的统计与已核实证据整理为静态报告。"""
import csv
import html
import json
from pathlib import Path

root = Path.cwd()
out = root / 'data/reports/adj_factor_comparison_20261203'
raw = root / 'data/probes/adj_factor_comparison_20261203'
s = json.loads((out / 'summary.json').read_text())
plan = json.loads((raw / 'sample_plan.json').read_text())
assert s['galaxy_status']['state'] == 'COMPLETE'
esc = lambda x: html.escape(str(x))

def table(headers, rows):
    return '<div class="scroll"><table><thead><tr>' + ''.join('<th>'+esc(x)+'</th>' for x in headers) + '</tr></thead><tbody>' + ''.join('<tr>'+''.join('<td>'+esc(x)+'</td>' for x in row)+'</tr>' for row in rows) + '</tbody></table></div>'

def readcsv(name):
    return list(csv.DictReader((out / name).open()))

common = sum(r['common_pairs'] for r in s['galaxy_vs_current'])
diff01 = sum(r['diff_gt_0_1bp'] for r in s['galaxy_vs_current'])
diff1 = sum(r['diff_gt_1bp'] for r in s['galaxy_vs_current'])
assert diff1 == 1
stored_flags = sum(r['stored_flags'] for r in s['current_continuity'])
current_flags = sum(r['current_flags'] for r in s['current_continuity'])
assert (stored_flags, current_flags) == (218, 7)

coverage = table(['市场','库内日线','库内 Tushare 缺因子','银河按原代码缺因子','银河缺失的分类'],[
    [r['market'],f"{r['daily_rows']:,}",f"{next(x['missing'] for x in s['by_market'] if x['market']==r['market']):,}",f"{r['galaxy_missing']:,}",
     '全部为上市前挂牌期' if r['market']=='BJ' else ('三个旧代码；上市信息未直接匹配' if r['market']=='SZ' else '无')]
    for r in s['galaxy_coverage_and_continuity']])
ratios = table(['市场','相邻日可比样本','差异 > 0.1 bp','差异 > 1 bp','当前 Tushare 连续性告警','银河连续性告警'],[
    [r['market'],f"{r['common_pairs']:,}",r['diff_gt_0_1bp'],r['diff_gt_1bp'],r['current_flags_common_post_listing'],r['galaxy_flags_common_post_listing']]
    for r in s['galaxy_vs_current']])
revision = table(['市场','当前源与库内同键行','数值已改变','库内上市后严重告警','重查后仍告警'],[
    [r['market'],f"{r['common_rows']:,}",f"{r['changed_rows']:,}",
     next(x['stored_flags'] for x in s['current_continuity'] if x['market']==r['market']),
     next(x['current_flags'] for x in s['current_continuity'] if x['market']==r['market'])]
    for r in s['current_vs_stored']])
events = table(['股票 / 除权日','参考昨收','银河因子反推参考价','Tushare 当前因子反推参考价','双方倍率差异 / bp'],[
    [r['ts_code']+' / '+r['trade_date'],r['pre_close'],f"{float(r['galaxy_implied_reference']):.6f}",
     f"{float(r['tushare_current_implied_reference']):.6f}",f"{float(r['ratio_difference_bp']):.4f}"]
    for r in readcsv('event_checks.csv')])
shifts = table(['业务日','参考昨收未变但因子变化的股票数','最大因子变化幅度'],[
    [r['trade_date'],r['stocks'],f"{r['max_relative_factor_change']:.4%}"] for r in s['major_shift_days'][:7]])

body = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>银河与 Tushare 复权因子质量比较 · 2026-12-03</title>
<style>
:root{{font:16px/1.8 system-ui,-apple-system,"Noto Sans CJK SC",sans-serif;color:#192b3d;background:#f3f6f8}}body{{max-width:1120px;margin:36px auto;padding:0 24px 60px}}h1{{font-size:30px;line-height:1.4}}h2{{font-size:23px;margin-top:36px}}h3{{font-size:18px}}p{{max-width:1000px}}a{{color:#086b91}}.intro,.callout{{padding:20px 24px;background:white;border-left:5px solid #16818b;border-radius:8px}}.meta{{color:#53697b}}.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;background:white;font-size:14px;margin:16px 0}}th,td{{text-align:left;padding:11px 14px;border-bottom:1px solid #dbe4e9;vertical-align:top}}th{{background:#e5eff4}}code,pre{{background:#e6edf2;border-radius:4px}}code{{padding:2px 5px}}pre{{padding:16px;overflow:auto}}li{{margin:8px 0}}.small{{font-size:14px;color:#53697b}}footer{{margin-top:40px;border-top:1px solid #cbd7de;padding-top:18px}}
</style>
<h1>银河与 Tushare 复权因子数据质量比较</h1>
<p class="meta">调查日期：2026-12-03（Asia/Shanghai） · 业务对照截止：2026-12-02 · 生产库全程只读</p>
<div class="intro"><strong>建议：暂不整体切换。保留 Tushare 作为现行原始日因子来源；先解决库内历史版本接缝和旧代码身份问题。</strong>
<p>银河累计因子的精度更高，在已核实的中毅达股改追送权益案例上处理更完整，值得作为交叉核查来源和后续候选；这项优势不能被“连续性告警多一次”掩盖。但普通复权倍率几乎一致，整体切换不能替代历史版本治理，也会触及现有原始日集合契约。</p></div>
<h2>1. 本轮实际做了什么</h2>
<ul><li>全量扫描 <code>canonical.adj_factor</code>：13,728,090 行、5,855 个代码、3,378 个业务日期，范围 2013-01-04—2026-12-02；扫描对应 13,151,227 条实际日线。</li>
<li>对库内历史代码和北交所新旧代码共 6,103 个标识逐一请求银河 <code>QueryExFactorTable</code>，保留状态码、原始单次因子和累计因子。5,849 个标识返回 66,195 条事件，其余明确返回 -76 空数据。</li>
<li>Tushare 当前接口重查 {len(plan['days'])} 个全市场日期、{len(plan['codes'])} 个代表及异常证券标识的历史，并补查全部 218 个库内上市后严重告警的两个交易端点。历史区间按 1990—2012、2013—2019、2020—2026 分片并完整分页。</li>
<li>当前 Tushare 与银河比较了 {common:,} 个实际相邻交易日的因子倍率。当前源与库内旧值共有 320,658 个同键观察。前者是有针对性的样本比较，不能写成双方当前因子全历史逐日全量一致。</li></ul>
<p class="small">固定样本、分市场和上市状态的确定性抽样、严重告警追查与三组历史代码变更共同组成样本；含退市股。无生产写入、无源切换、无 Canonical 补值、无架构或接口修改。</p>
<h2>2. 比较口径：先区分原始事件、累计基点和倍率</h2>
<p>项目保存 Tushare 的原始累计日因子。银河高层 <code>get_adj_factor</code> 指单次因子，<code>get_backward_factor</code> 指累计后复权因子；本轮读取底层原始事件的 <code>cum_factor</code>。这一点由已安装 SDK 和<a href="https://amazing.ptradeapi.com/">API 说明</a>交叉核对；公开说明网站为文档镜像，实际调用以项目固定 SDK 为准。</p>
<p>累计因子绝对值不能直接排名。例如平安银行当前 Tushare / 银河因子比例约 1.629，主要是累计基点不同；重标同一基点后才具有可比性。真正影响区间复权收益的是 <code>A(t) / A(prev)</code>：</p>
<pre>复权区间收益 = close(t) / close(prev) × A(t) / A(prev) − 1
倍率差异 = abs((G(t)/G(prev)) / (T(t)/T(prev)) − 1)
1 bp = 0.01%</pre>
<p>银河事件按 <code>ex_date</code> 当日生效，在研究投影内取同代码不晚于行情日的最后一个累计因子；不在首事件之前填 1，不跨代码拼接，不把这种投影发布为生产数据。累计因子本轮均保留六位小数；Tushare 官方在 <a href="https://tushare.pro/document/1?doc_id=9">2026-11-23 变更记录</a>中披露从三位调整为四位。精度位数更多并不等于所有经济口径更正确。</p>
<h2>3. 当前供应商因子的实际一致程度</h2>
{ratios}
<p>{common-diff01:,} / {common:,}（{(common-diff01)/common:.4%}）的相邻倍率差异不超过 0.1 bp；仅 1 个相邻交易区间超过 1 bp，见下一节。其余差异在本样本中很小，五个现金分红、送转样本的倍率差异绝对值均小于 0.051 bp。</p>
{events}
<p class="small">反推参考价 = 上个实际交易日 close × 上日因子 / 当日因子。分红要素也做了复算，见 <a href="event_checks.csv">event_checks.csv</a>。股利来自 Tushare，行情来自项目日线，所以这是交叉核查，不是独立交易所全量真值。舍入到分位和特殊分配口径会造成细小差异，不按 1e-6 元等值作为质量标准。</p>
<h2>4. 唯一实质分歧：中毅达的股改追送权益</h2>
<div class="callout"><strong>600610.SH，2015-07-07 → 2015-11-10（中间停牌）：银河计入 10% 追送，Tushare 当前因子没有计入。</strong>
<p>银河在 2015-08-19 记录 <code>cum_factor: 72.135958 → 79.349554</code>，倍率约 1.1；Tushare 在上述两个实际交易日均为 72.136。未复权收盘从 7.43 到 8.17：Tushare 因子对应约 9.96% 区间收益，银河对应约 20.96%。</p>
<p><a href="https://static.cninfo.com.cn/finalpage/2015-10-27/1201727396.PDF#page=48">公司披露材料第 48 页</a>确认了流通 A 股股东每 10 股追送 1 股，股份于 2015-08-19 上市流通。因此，银河这一调整有真实权益事件支持；对持有并取得追送股份的流通股投资者，银河更完整体现该项股份权益。</p></div>
<p>这不是已经证明的银河数据错误。项目日线中的参考昨收仍为 7.43，因此按“复权后参考昨收应衔接前次收盘”的诊断会对银河发出额外告警。特殊股改权益与交易所参考价是否调整是不同问题。两家当前因子共同触发的其余 7 个历史告警也不能直接判定为两家因子都错，需逐案复核股改、重整及日线参考昨收。</p>
<p>本轮核实了上述一例，尚未穷举全部特殊权益事件。因此不能把它推广为银河已覆盖所有股改补偿、Tushare 全部遗漏，也不能擅自修改现有连续性规则或全收益语义。</p>
<h2>5. 当前最严重的问题在库内历史版本，而非普通供应商倍率</h2>
{revision}
<p>库内共 578 个连续性告警，其中 218 个符合本轮“前后两个交易日均不早于已知上市日”的上市后分类。全部 218 个已重查；替换为当前源观察后，仅 7 个仍触发原阈值，211 个不再触发。这里只计算研究结果，未替换生产事实。</p>
<p>诊断沿用项目阈值：相对误差 &gt; 0.5%，并且折回未复权参考价的绝对偏差 &gt; 0.02 元。阈值用于筛查；余下 360 个上市前或上市衔接告警单列，不能混入上市后质量排名，也不据此删除挂牌期日线。</p>
{shifts}
<p><strong>11 月 2 日是已确认的抓取批次接缝。</strong> 元数据表明，2026-10-30 的因子在 11 月 3 日发布，而 2026-11-02 及之后的数据在 12 月 1 日重抓发布。方盛股份 10 月 30 日旧因子 14.0053，11 月 2 日因子 1.064；当前源在两个日期都给 1.064。两日参考昨收均未发生除权变化，旧库却产生约 −92.4% 的因子倍率变化。</p>
<p>其他同步变化日不全部是跨 Run 接缝。例如 2021-01-06 / 07、2022-05-27 / 30、2024-06-24 / 25 的当前已发布版本分别来自同一个 Run；可能涉及供应商历史时间片的版本差异，仍需逐案区分。官方 11 月 23 日精度升级不能单独证明每个旧异常的成因或修订发生日期。证据见 <a href="publication_boundaries.csv">Publication 边界</a>、<a href="revision_examples.csv">重查示例</a>。</p>
<h2>6. 覆盖、历史代码和事件表质量</h2>
{coverage}
<p>库内 Tushare 的 1,739 条缺因子日线全部位于北交所股票已知上市日期之前。本轮银河原始事件没有覆盖 76,307 条北交所上市前挂牌期日线；在已知上市日之后没有额外缺口。挂牌期是否进入研究样本应由消费语义决定，不能为了覆盖率填 1。</p>
<p>银河还无法直接覆盖三个旧代码的 5,640 条日线：<code>000022 → 001872</code>（1,171 条）、<code>000043 → 001914</code>（1,610 条）、<code>300114 → 302132</code>（2,859 条）。当前 Tushare 单代码查询也不再返回这三个旧标识的因子，新标识则返回历史。项目当前股票快照不能直接给旧标识匹配上市日期，所以这些缺口列为身份未匹配，不能因 SQL 的 NULL 比较而报告成零缺口。</p>
<p>北交所 248 个旧标识请求也均为空，但对应新标识可有上市以来的历史因子，不能将 248 次空响应当作 248 只证券丢失。另有三个旧源 B 股标识仅在库内因子存在 2018 年八个日期的记录，没有对应项目日线；它们不影响本轮日线覆盖。代码变更事实可见<a href="https://www.szse.cn/disclosure/notice/general/t20191211_572534.html">招商积余交易所公告</a>及<a href="https://static.cninfo.com.cn/finalpage/2018-12-26/1205690369.PDF#page=4">招商港口披露材料</a>；本轮没有据此落地共享证券身份模型。</p>
<p>银河 66,195 条事件未发现非正／非有限因子、同代码同生效日重复键或返回标识不匹配。但发现 <strong>41 只股票各有一个重复的单次因子记录，累计因子并未再次增加</strong>。例如某除权日后一交易日再次出现相同 <code>ex_factor</code>。因此不能将所有事件行的单次因子直接连乘；<code>cum_factor</code> 的研究投影未发生这一重复计入。详见 <a href="galaxy_event_factor_inconsistencies.csv">41 条记录</a>。</p>
<h2>7. 是否切换及建议顺序</h2>
{table(['维度','本轮结论','对切换的含义'],[
['普通现金分红与送转','当前倍率高度一致；银河累计精度更细','没有发现足以支撑整体迁移的普遍质量提升'],
['特殊股改权益','中毅达追送 10%：银河计入，Tushare 未计入','对完整股份权益回报研究，银河更值得进一步验证'],
['历史覆盖','上市后可匹配证券两侧良好；旧代码需身份映射','换源不能自动修复共享身份问题'],
['修订稳定性','Tushare 历史修订已实证；银河仅有单轮主抓及少量同日重复','不能据此宣称银河永不修订或有 PIT 保证'],
['接入契约','项目为原始全市场日集合，银河底层为证券事件表','直接替换会改变源集合、缺失及展开语义，需先评审'],
['时效与运行','本轮未连续观测盘前完成时点；TUN 影响银河连接','不能给出银河长期可用率或盘前速度优胜结论']])}
<ol><li><strong>先确认历史证券身份处理。</strong> 冻结旧代码事实并列清新旧标识关系，明确是否以及在哪一层映射。当前接口整日重抓会改变源集合，直接全量覆盖可能让旧代码日线失去因子；不能静默拼接或沿用旧值冒充新源交付。</li>
<li><strong>再提出一次性历史因子重抓与全历史验收方案。</strong> 优先消除 10 月 30 日 / 11 月 2 日的不同抓取版本及其他已验证历史差异，按完整交易日发布并审计全历史衔接。涉及生产写入须另行明确执行范围；备份遵守 AGENTS 指定的 D 盘目录。本轮未执行重抓发布。</li>
<li><strong>保留银河作为核查来源。</strong> 如项目明确要求计入股改追送等持有人权益，补齐该类事件样本、确认收益定义后，再评估采用银河累计因子或独立权益处理。不能仅因告警数更少就选源，也不能把某一供应商因子永久视为不可修订真值。</li></ol>
<h2>8. 限制、附件与复现</h2>
<p>当前 Tushare 全历史尚未对所有股票逐日重拉；当前倍率对照是有代表性且包含全部已知上市后严重异常的样本。事件投影未在 2013 年之前的全量日线上验收；没有长期修订追踪、盘前时效连续观测、许可/费用比较或 PIT 重建。银河连接在用户关闭 TUN 后恢复，本次故障不能外推为供应商长期服务失败。</p>
<p>没有修改 <code>src/</code>、<code>dbt/</code>、冻结契约或生产数据；新增可丢弃探查脚本和本报告附件。研究使用的事件生效投影、上市前分类和告警阈值都已显式披露，没有升级为生产 invariant。</p>
<ul><li><a href="summary.json">机器统计摘要</a> · <a href="evidence_manifest.json">原始证据 SHA-256 清单</a> · <a href="../../../scripts/compare_adj_factor_galaxy_tushare.py">探查脚本</a></li>
<li><a href="continuity_flags.csv">库内完整告警</a> · <a href="current_continuity_flags.csv">当前 Tushare 剩余告警</a> · <a href="galaxy_continuity_flags.csv">银河告警</a></li>
<li><a href="galaxy_vs_current_ratio_differences.csv">当前源实质倍率差异</a> · <a href="galaxy_vs_current_scale_by_code.csv">各代码累计基点与倍率统计</a></li>
<li><a href="current_key_changes.csv">35 个全市场日期的源集合变化</a> · <a href="current_vs_stored_by_day.csv">按日数值修订</a> · <a href="galaxy_missing_by_code.csv">银河缺失按代码汇总</a></li>
<li><a href="galaxy_response_status.csv">6,103 次银河响应状态</a> · <a href="galaxy_bse_alias_coverage.csv">北交所新旧代码</a> · <a href="event_checks.csv">五个除权样本复算</a></li>
<li>大型逐行对账位于忽略版本管理的 <a href="../../probes/adj_factor_comparison_20261203/current_revisions.csv">current_revisions.csv</a>、<a href="../../probes/adj_factor_comparison_20261203/galaxy_vs_stored_ratio_differences.csv">galaxy_vs_stored_ratio_differences.csv</a>；真实供应商 JSON 位于同一 probes 目录。</li></ul>
<pre>.venv/bin/python scripts/compare_adj_factor_galaxy_tushare.py self-check
.venv/bin/python scripts/compare_adj_factor_galaxy_tushare.py analyze</pre>
<p class="small">收集阶段为 collect-tushare / collect-galaxy，会读取实际供应商接口并消耗查询额度；已有响应复用本次证据，不代表未来时点重抓。analysis 保持生产只读，校验原始响应重叠键一致性、统计 1:1 粒度，并输出 CSV/JSON。原始证据清单固定本次抓取的哈希。报告中的公司事实来源与本轮实测数据分别标明。</p>
<footer>统计时点：{esc(s['as_of'])} · 这是数据质量研究结论，不是已批准的来源切换或生产修复。</footer></html>'''
(out / 'report.html').write_text(body)
print('report.html written', len(body), 'characters')
