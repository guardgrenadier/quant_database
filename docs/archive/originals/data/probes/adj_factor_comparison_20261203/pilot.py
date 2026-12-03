import sys,threading,json,time,os
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'src'))
from quant_data.sources.galaxy.worker import _credentials,PROXY_NAMES
for n in PROXY_NAMES: os.environ.pop(n,None)
import tgw
from AmazingData.login.tgw_login import set_cfg
u,p,h,port=_credentials()
cfg,mode,_=set_cfg(u,p,"140.206.44.235",port,force_logout=False)
if not tgw.Login(cfg,mode): raise RuntimeError('login failed')
try:
 for code in ['600519.SH','000001.SZ','920037.BJ','832566.BJ','300104.SZ']:
  state={};done=threading.Event()
  def cb(result,status):
   state.update(result=result,status=status);done.set()
  accepted=tgw.QueryExFactorTable(code.split('.')[0],query_spi=cb,return_df_format=False)
  if not done.wait(30): raise TimeoutError(code)
  f=Path('data/probes/adj_factor_comparison_20261203')/('pilot_'+code+'.json')
  f.write_text(json.dumps({'code':code,'accepted':accepted,**state},ensure_ascii=False,default=str))
  print(code,accepted,'status',state['status'],'rows',len(state['result'] or []),'head',(state['result'] or [])[:2], 'tail',(state['result'] or [])[-2:],flush=True)
finally:tgw.Close()
