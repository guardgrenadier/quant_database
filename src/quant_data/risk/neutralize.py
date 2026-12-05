"""任意截面因子的无数据库副作用中性化。"""

from dataclasses import dataclass
from typing import Literal, Sequence

import numpy as np
import polars as pl

from .contracts import STYLES
from .regression import category_design, fit_wls


@dataclass(frozen=True)
class NeutralizeResult:
    data: pl.DataFrame
    diagnostics: pl.DataFrame


def neutralize_factor(factor_df: pl.DataFrame, exposures_df: pl.DataFrame, *, factor_col: str,
                      output_col: str | None = None, continuous_cols: Sequence[str] | None = None,
                      category_col: str | None = 'sw_l1_code',
                      weighting: Literal['sqrt_cap', 'cap', 'equal'] | str = 'sqrt_cap',
                      est_only: bool = False, standardize_output: bool = True) -> NeutralizeResult:
    """保留 Alpha 的原始行序；只有有效对齐行参与当日回归及残差输出。"""
    keys = ['ts_code', 'trade_date']
    output = output_col if output_col is not None else f'{factor_col}_neutral'
    controls = list(STYLES if continuous_cols is None else continuous_cols)
    if output in factor_df.columns or not output or len(set(controls)) != len(controls):
        raise ValueError('output column collision or duplicate controls')
    for frame in (factor_df, exposures_df):
        if any(k not in frame.columns for k in keys):
            raise ValueError('missing ts_code/trade_date')
        if frame.select(pl.any_horizontal(pl.col(keys).is_null()).any()).item() or frame.select(keys).is_duplicated().any():
            raise ValueError('null or duplicate neutralization keys')
        if frame.schema['trade_date'] != pl.Date:
            raise ValueError('trade_date must be Date')
    if factor_col not in factor_df.columns or any(c not in exposures_df.columns for c in controls):
        raise ValueError('missing factor/control column')
    if category_col is not None and category_col not in exposures_df.columns:
        raise ValueError('missing category column')
    # 内部列名与调用方列完全隔离，避免因子恰好与控制变量同名时读错列。
    left = factor_df.select(*keys, pl.col(factor_col).alias('__y')).with_row_index('__row')
    right = exposures_df.select(*keys, *[pl.col(c).alias(f'__x{j}') for j, c in enumerate(controls)])
    if category_col is not None:
        right = right.with_columns(exposures_df[category_col].cast(pl.String).alias('__category'))
    if est_only:
        if 'in_est_universe' not in exposures_df.columns:
            raise ValueError('est_only requires in_est_universe')
        right = right.with_columns(exposures_df['in_est_universe'].alias('__est'))
    if weighting == 'equal':
        right = right.with_columns(pl.lit(1.0).alias('__w'))
    else:
        weight_col = ('wls_weight' if 'wls_weight' in exposures_df.columns else 'circ_mv') if weighting == 'sqrt_cap' else ('circ_mv' if weighting == 'cap' else weighting)
        if weight_col in exposures_df.columns:
            series = exposures_df[weight_col].cast(pl.Float64)
            if weighting == 'sqrt_cap' and weight_col == 'circ_mv':
                # 负市值在开方前报错，不能转为 NaN 后当成普通缺失。
                if (series < 0).any():
                    raise ValueError('negative market cap')
                series = series.sqrt()
            right = right.with_columns(series.alias('__w'))
        elif weight_col in factor_df.columns and weighting not in ('sqrt_cap', 'cap'):
            left = left.with_columns(factor_df[weight_col].cast(pl.Float64).alias('__w'))
        else:
            raise ValueError(f'missing weight column {weight_col}')
    # 外部输入禁止 NaN/Inf；合法 null 因子稍后排除，不能与 NaN 混同。
    for frame in (left, right):
        for col in frame.columns:
            if col in ('__y', '__w') or col.startswith('__x'):
                if not frame.schema[col].is_numeric():
                    raise ValueError(f'non numeric neutralization column {col}')
                if frame.select((pl.col(col).is_not_null() & ~pl.col(col).is_finite()).any()).item():
                    raise ValueError('nonfinite neutralization input')
    joined = left.join(right, on=keys, how='inner').filter(pl.col('__y').is_not_null())
    if est_only:
        joined = joined.filter(pl.col('__est') == True)  # noqa: E712
    needed = ['__w'] + [f'__x{j}' for j in range(len(controls))] + (['__category'] if category_col else [])
    if joined.select(pl.any_horizontal(pl.col(needed).is_null()).any()).item() or (joined['__w'] <= 0).any():
        raise ValueError('null control/category or nonpositive weight')
    residuals = [None] * factor_df.height
    diagnostics = []
    for (day,), group in joined.partition_by('trade_date', as_dict=True, maintain_order=True).items():
        weights = group['__w'].to_numpy().astype(float)
        weights /= weights.sum()
        labels = group['__category'].to_numpy() if category_col else np.array(['']*group.height)
        categories = sorted(set(labels)) if category_col else []
        shares = np.array([weights[labels == label].sum() for label in categories])
        x = group.select([f'__x{j}' for j in range(len(controls))]).to_numpy() if controls else np.empty((group.height, 0))
        design, transform = category_design(labels, categories, shares, x)
        fit = fit_wls(group['__y'].to_numpy(), design, weights, context=str(day))
        residual = fit['residual']
        sigma = np.sqrt(fit['sse'])
        if standardize_output:
            if sigma <= 1e-15:
                raise ValueError(f'{day}: zero residual variance')
            residual = residual / sigma
        for index, value in zip(group['__row'], residual):
            residuals[index] = float(value)
        coef = transform @ fit['coef']
        variance = np.diag(transform @ fit['cov'] @ transform.T)
        names = ['intercept'] + (categories if len(categories) >= 2 else []) + controls
        kinds = ['intercept'] + (['category']*len(categories) if len(categories) >= 2 else []) + ['continuous']*len(controls)
        for name, kind, value, var in zip(names, kinds, coef, variance):
            # 完全拟合可输出原始零残差，但不伪造有限 t-stat。
            t_stat = float(value/np.sqrt(var)) if sigma > 1e-15 and var > 1e-30 else None
            diagnostics.append((day, group.height, fit['r2'], name, kind, float(value), t_stat))
    schema = dict(trade_date=pl.Date, sample_count=pl.Int64, r2_wls=pl.Float64,
                  factor_name=pl.String, factor_group=pl.String, coef=pl.Float64, t_stat=pl.Float64)
    diag = pl.DataFrame(diagnostics, schema=schema, orient='row').sort('trade_date', 'factor_group', 'factor_name')
    return NeutralizeResult(factor_df.with_columns(pl.Series(output, residuals, dtype=pl.Float64)), diag)
