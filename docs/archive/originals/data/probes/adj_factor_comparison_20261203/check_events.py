"""五个除权样本复算：股利要素与日线只作交叉核查，不能冒充独立交易所全量真值。"""
import csv,json,duckdb
from pathlib import Path
p=Path('data/probes/adj_factor_comparison_20261203')
current={}
for f in p.glob('tushare_*.json'):
 for page in json.loads(f.read_text()):
  d=page['response']['data']
  for row in d['items']:
   r=dict(zip(d['fields'],row));current[(r['ts_code'],r['trade_date'])]=r['adj_factor']
c=duckdb.connect('data/warehouse.duckdb',read_only=True)
result=[]
for code,day in [('600519.SH','2026-06-26'),('000596.SZ','2026-07-17'),('688256.SH','2026-05-08'),('001298.SZ','2026-04-17'),('920037.BJ','2026-05-08')]:
 rows=c.execute('''select trade_date,close,pre_close from canonical.stock_daily where ts_code=? and trade_date<=? order by trade_date desc limit 2''',[code,day]).fetchall()
 t,prev=rows
 b=json.loads((p/f'dividend_{code}.json').read_text())['data']
 div=[dict(zip(b['fields'],r)) for r in b['items'] if dict(zip(b['fields'],r))['ex_date']==day.replace('-','')]
 # 同一实施方案可能重复报告；只在经济要素完全一致时用于这项研究复算。
 assert div and len({(r['stk_div'],r['cash_div_tax']) for r in div})==1
 div=div[0]
 # 业务转换：现金为每股税前金额，送转为每股比例；本五个样本无配股。
 cash,stock=div['cash_div_tax'],div['stk_div']
 ref=(prev[1]-cash)/(1+stock)
 g=json.loads((p/f'galaxy_{code}.json').read_text())['rows']
 def factor(d):return max((r for r in g if str(r['ex_date'])<=str(d).replace('-','')),key=lambda r:r['ex_date'])['cum_factor']
 gp,gt=factor(prev[0]),factor(t[0])
 tp,tt=current[(code,str(prev[0]).replace('-',''))],current[(code,day.replace('-',''))]
 result.append(dict(ts_code=code,trade_date=day,prev_close=prev[1],pre_close=t[2],cash_per_share=cash,stock_ratio=stock,dividend_implied_reference=ref,galaxy_implied_reference=prev[1]*gp/gt,tushare_current_implied_reference=prev[1]*tp/tt,galaxy_factor_ratio=gt/gp,tushare_current_factor_ratio=tt/tp,ratio_difference_bp=(gt/gp/(tt/tp)-1)*10000))
f=Path('data/reports/adj_factor_comparison_20261203/event_checks.csv')
with f.open('w') as h:
 w=csv.DictWriter(h,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
print(json.dumps(result,ensure_ascii=False,indent=2))
