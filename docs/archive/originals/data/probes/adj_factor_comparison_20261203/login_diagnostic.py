import os,sys,json
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path.cwd()/'src'))
from quant_data.sources.galaxy.worker import _credentials,PROXY_NAMES
for n in PROXY_NAMES:os.environ.pop(n,None)
import tgw
from AmazingData.login.tgw_login import set_cfg
u,p,h,port=_credentials()
logs=[]
class Log(tgw.ILogSpi):
 def OnLog(self,*args):
  s=' '.join(map(str,args)).replace(u,'<redacted>').replace(p,'<redacted>')
  logs.append(s)
logger=Log()
cfg,mode,_=set_cfg(u,p,h,port,force_logout=False)
tgw.SetLogSpi(logger)
r=tgw.IGMDApi_Init(tgw.Login.__globals__['g_spi'],cfg,mode,'')
print('init result',r,tgw.GetErrorMsg(r),flush=True)
Path('data/probes/adj_factor_comparison_20261203/login_diagnostic.json').write_text(json.dumps({'result':r,'message':tgw.GetErrorMsg(r),'logs':logs},ensure_ascii=False,indent=2))
tgw.Close()
