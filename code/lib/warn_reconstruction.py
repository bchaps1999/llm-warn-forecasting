"""Reconstruct count-scale WARN common components from origin-fitted log counts.

Python extends existing masked AR1 factors and K&L-style backtransformation.
Inputs: nonnegative matched state worker counts and prior-only sign anchor.
Outputs: log-count factor, nonlinear common-component total, reconstruction
parameters and convergence diagnostics. No network, API keys or paid calls.
The hat is sum exp(mean + std*loading*factor), not a conditional expectation;
missing state histories are model reconstructions with fixed origin membership.
"""
import numpy as np
import pandas as pd
import warn_factors


def common_total(factor,loadings):
    """Invert standardization/log over a FIXED fitted state universe, without noise."""
    if not {'observed_mean','observed_std','loading'}<=set(loadings) or loadings.empty or loadings.index.has_duplicates:
        raise ValueError('Unique nonempty fitted state parameters required')
    p=loadings[['observed_mean','observed_std','loading']].to_numpy(dtype=float)
    if not np.isfinite(p).all() or (p[:,1]<=0).any():raise ValueError('Invalid reconstruction parameters')
    with np.errstate(over='ignore',invalid='ignore'):
        state=np.exp(p[:,0][None,:]+factor.to_numpy()[:,None]*(p[:,1]*p[:,2])[None,:])
        total=state.sum(axis=1)
    known=factor.notna().to_numpy()
    if np.isinf(factor).any() or not np.isfinite(total[known]).all() or (total[known]<=0).any():
        raise ValueError('Nonfinite or nonpositive common total')
    return pd.Series(total,index=factor.index,name='CountHat')


def fit_count_index(workers,anchor):
    """Origin-only calendar adjustment in log counts; zeros missing, never log1p."""
    if np.isinf(workers.to_numpy()).any() or (workers<0).any().any():raise ValueError('Invalid worker counts')
    logged=np.log(workers.where(workers>0))
    monthly=logged.groupby(logged.index.month).mean()
    effects=monthly-monthly.mean()
    adjusted=logged-pd.DataFrame(effects.reindex(logged.index.month).to_numpy(),index=logged.index,columns=logged.columns)
    fit=warn_factors.fit_factor(adjusted,anchor,transform=False)
    hat=common_total(fit['factor'],fit['loadings'])
    parameters=fit['loadings'][['observed_mean','observed_std','loading']]
    diagnostics={**fit['diagnostics'],'transform':'positive_log_counts_then_centered_log_calendar_effects_then_observed_standardization',
        'reconstruction':dict(definition='sum_s exp(observed_mean_s + observed_std_s*loading_s*factor_t)',
        states=parameters.to_dict('index'),state_membership='fixed informative origin universe, including model-imputed missing histories',
        zero_policy='Zero counts missing in log fit; positive fractional expected workers retained',
        interpretation='Seasonally adjusted common-component index; no seasonal restoration or Jensen/noise correction; not expected layoffs',
        positive_cells=int(workers.gt(0).sum().sum()),zero_cells=int(workers.eq(0).sum().sum()))}
    return fit['factor'],hat,diagnostics
