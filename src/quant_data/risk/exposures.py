"""估计池定标尺、覆盖池输出的截面暴露流水线。"""

import numpy as np
import polars as pl

from .contracts import INDUSTRIES, STYLES


def _clip(values, est, context):
    observed = values[est & np.isfinite(values)]
    if observed.size==0:
        raise ValueError(f'{context}: all descriptor values missing')
    median = np.median(observed)
    scale = 1.4826*np.median(np.abs(observed-median))
    if scale==0:
        scale = np.std(observed,ddof=1) if observed.size>1 else 0
    return np.clip(values,median-3*scale,median+3*scale)


def _scale(values, est, cap, context):
    sigma = np.std(values[est],ddof=1) if est.sum()>1 else 0
    if not np.isfinite(sigma) or sigma<=1e-15:
        raise ValueError(f'{context}: zero descriptor variance')
    return (values-np.average(values[est],weights=cap[est]))/sigma


def _standardize(values, est, cap, labels, context):
    values = _clip(values.copy(),est,context)
    valid = est & np.isfinite(values)
    overall = np.average(values[valid],weights=cap[valid])
    # 填充只读取截断后估计池的原始非空样本，不能让前一行业的填充值进入下一行业标尺。
    for label in np.unique(labels):
        observed = valid & (labels==label)
        mean = np.average(values[observed],weights=cap[observed]) if observed.sum()>=5 else overall
        values[(labels==label)&~np.isfinite(values)] = mean
    return _scale(values,est,cap,context)


def _orthogonal(values, controls, est, cap, context):
    values = _clip(values,est,context)
    x = np.column_stack((np.ones(len(values)),controls))
    w = np.sqrt(cap[est])
    a = x[est]*np.sqrt(w)[:,None]
    singular = np.linalg.svd(a,compute_uv=False)
    if singular[-1]<=1e-10*singular[0]:
        raise ValueError(f'{context}: rank deficient orthogonal controls')
    q,r = np.linalg.qr(a,mode='reduced')
    coef = np.linalg.solve(r,q.T@(np.sqrt(w)*values[est]))
    # 正交后仅做仿射定标；再次非线性截断会破坏最终加权相关正交性。
    return _scale(values-x@coef,est,cap,context)


def daily_exposures(frame, day):
    """输入含完整时序特征的当日行情，返回非空暴露及互斥排除计数。"""
    traded = frame.filter(pl.col('vol')>0)
    known = traded.filter(pl.col('sw_l1_code').is_not_null())
    cov = known.filter(pl.col('raw_return').is_not_null() & (pl.col('circ_mv')>0) & (pl.col('total_mv')>0))
    cov = cov.with_columns((pl.col('normal_trade') & ~pl.col('is_st') & pl.col('old_enough') &
                           (pl.col('traded_252d')>=63)).alias('in_est_universe')).sort('ts_code')
    if cov.is_empty() or not cov['in_est_universe'].any():
        raise ValueError(f'{day}: empty estimation universe')
    labels,cap,est = cov['sw_l1_code'].to_numpy(),cov['circ_mv'].to_numpy(),cov['in_est_universe'].to_numpy()
    if set(labels)-set(INDUSTRIES):
        raise ValueError(f'{day}: industry outside fixed SW2021 enumeration')
    z = lambda values,name: _standardize(values,est,cap,labels,f'{day} {name}')
    result = {'size':z(np.log(cov['total_mv'].to_numpy()),'size')}
    for name in ('beta','momentum'):
        result[name] = z(cov[name].to_numpy(),name)
    result['nl_size'] = _orthogonal(result['size']**3,result['size'][:,None],est,cap,f'{day} nl_size')
    res = sum(weight*z(cov[name].to_numpy(),name) for name,weight in [('dastd',.74),('cmra',.16),('hsigma',.10)])
    result['res_vol'] = _orthogonal(res,np.column_stack((result['beta'],result['size'])),est,cap,f'{day} res_vol')
    liquid = sum(weight*z(cov[name].to_numpy(),name) for name,weight in [('stom',.35),('stoq',.35),('stoa',.30)])
    result['liquidity'] = z(liquid,'liquidity')
    for source,target in [('pb','btop'),('pe_ttm','ep_ttm')]:
        raw = cov[source].to_numpy()
        # 估值 NULL 与非正值仅在模型描述符层截到零；不更改源事实。
        result[target] = z(np.divide(1,raw,out=np.zeros_like(raw),where=np.isfinite(raw)&(raw>0)),target)
    result['div_yield'] = z(cov['dv_ttm'].fill_null(0).to_numpy()/100,'div_yield')
    out = cov.select('ts_code','sw_l1_code','in_est_universe','circ_mv').with_columns(
        pl.col('circ_mv').sqrt().alias('wls_weight'),*[pl.Series(name,result[name]) for name in STYLES])
    return out,dict(sse_szse_traded_rows=traded.height,cov_count=cov.height,
        est_count=int(est.sum()),excluded_no_industry=traded.height-known.height,
        excluded_invalid_mv_or_price=known.height-cov.height)
