"""固定约束消元与 QR WLS；不读取数据库或文件。"""

import numpy as np
import polars as pl

from .contracts import FACTORS, INDUSTRIES, STYLES


def category_design(labels, categories, shares, controls):
    """返回修正矩阵与完整系数还原阵；并列最大类别按传入固定顺序消元。"""
    k, n = len(categories), len(labels)
    if k <= 1:
        x = np.column_stack((np.ones(n), controls))
        return x, np.eye(x.shape[1])
    # 分类约束是系数加权和为零；非空类别不能以零列静默通过。
    if np.any(np.asarray(shares) <= 0):
        raise ValueError('empty category in regression')
    pivot = int(np.argmax(shares))
    kept = [j for j in range(k) if j != pivot]
    dummy = np.column_stack([labels == value for value in categories]).astype(float)
    adjusted = dummy[:, kept] - dummy[:, [pivot]] * (shares[kept] / shares[pivot])
    x = np.column_stack((np.ones(n), adjusted, controls))
    transform = np.zeros((1 + k + controls.shape[1], x.shape[1]))
    transform[0, 0] = 1
    for col, j in enumerate(kept, 1):
        transform[1 + j, col] = 1
        transform[1 + pivot, col] = -shares[j] / shares[pivot]
    transform[1 + k:, k:] = np.eye(controls.shape[1])
    return x, transform


def fit_wls(y, x, weights, *, context):
    """经典 WLS 协方差采用 n-p 自由度；完全拟合由调用方选择输出或阻断。"""
    n, p = x.shape
    if n <= p or not all(np.isfinite(v).all() for v in (y, x, weights)) or np.any(weights <= 0):
        raise ValueError(f'{context}: invalid WLS inputs or insufficient samples n={n}, p={p}')
    w = weights / weights.sum()
    centered = y - np.dot(w, y)
    sst = np.dot(w, centered**2)
    if sst <= 1e-18:
        raise ValueError(f'{context}: zero response variance')
    a = np.sqrt(w)[:, None] * x
    singular = np.linalg.svd(a, compute_uv=False)
    if singular[-1] <= 1e-10 * singular[0]:
        raise ValueError(f'{context}: rank deficient design')
    q, r = np.linalg.qr(a, mode='reduced')
    coef = np.linalg.solve(r, q.T @ (np.sqrt(w) * y))
    residual = y - x @ coef
    sse = np.dot(w, residual**2)
    # 由三角阵求逆形成协方差，避免先形成 X'WX 后放大条件数。
    r_inv = np.linalg.solve(r, np.eye(p))
    cov = sse / (n-p) * (r_inv @ r_inv.T)
    return dict(coef=coef, cov=cov, residual=residual, sse=sse, sst=sst,
                r2=1-sse/sst, adj_r2=1-(sse/sst)*(n-1)/(n-p), rmse=np.sqrt(sse))


def daily_returns(previous, current, day):
    """用昨日暴露解释今日有效收益，边缘覆盖股仅参与特质收益输出。"""
    aligned = previous.join(current.select('ts_code', 'raw_return').drop_nulls(), on='ts_code', how='inner').sort('ts_code')
    sample = aligned.filter(pl.col('in_est_universe'))
    # 当日收益可用性可能缩小昨日估计池；退化必须携带业务日期，不能先除以空市值和。
    if sample.height<=40:
        raise ValueError(f'{day}: insufficient regression samples n={sample.height}')
    labels = sample['sw_l1_code'].to_numpy()
    cap = sample['circ_mv'].to_numpy()
    shares = np.array([cap[labels == code].sum() / cap.sum() for code in INDUSTRIES])
    if np.any(shares<=0):
        raise ValueError(f'{day}: empty regression industry')
    controls = sample.select(STYLES).to_numpy()
    x, transform = category_design(labels, INDUSTRIES, shares, controls)
    fit = fit_wls(sample['raw_return'].to_numpy(), x, np.sqrt(cap), context=str(day))
    if fit['sse'] == 0:
        raise ValueError(f'{day}: zero residual variance')
    coef = transform @ fit['coef']
    cov = transform @ fit['cov'] @ transform.T
    if np.any(np.diag(cov) <= 0):
        raise ValueError(f'{day}: nonpositive factor coefficient variance')
    # VIF 是九列风格之间的加权相关逆对角，不包含分类哑变量。
    w = np.sqrt(cap) / np.sqrt(cap).sum()
    centered = controls - w @ controls
    style_cov = centered.T @ (w[:, None] * centered)
    scale = np.sqrt(np.diag(style_cov))
    vif = np.diag(np.linalg.inv(style_cov / np.outer(scale, scale)))
    factor = pl.DataFrame(dict(factor_name=FACTORS,
        factor_group=['market'] + ['industry']*31 + ['style']*9,
        factor_return=coef, t_stat=coef/np.sqrt(np.diag(cov)),
        vif=[None]*32 + list(vif), industry_cap_share=[None] + list(shares) + [None]*9))
    # 对全部昨日覆盖股预测，禁止用今日行业或今日标准化参数替换昨日 X。
    full_x = np.column_stack((np.ones(aligned.height),
        *[(aligned['sw_l1_code'].to_numpy() == code).astype(float) for code in INDUSTRIES],
        aligned.select(STYLES).to_numpy()))
    predicted = full_x @ coef
    specific = aligned.select('ts_code', pl.col('in_est_universe').alias('in_est_universe_prev'), 'raw_return').with_columns(
        pl.Series('factor_predicted_return', predicted),
        pl.Series('specific_return', aligned['raw_return'].to_numpy()-predicted))
    return factor, specific, dict(reg_sample_count=sample.height, specific_count=aligned.height,
        r2_wls=fit['r2'], adj_r2_wls=fit['adj_r2'], rmse_wls=fit['rmse'], max_style_vif=float(max(vif)))
