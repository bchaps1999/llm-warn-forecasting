"""Tests of equal forecast accuracy for a benchmark and a competing model.

Conventions: errors are actual minus forecast, ordered by target date, and a
horizon-h forecast is (h+1) steps ahead (h=0 forecasts the origin month from
data through the month before), so its errors are MA(h) under the null and the
long-run variance uses h autocovariance lags. Every statistic is signed so that
a positive value means the model beats the benchmark, and every p-value is
one-sided against that alternative.

Functions
---------
dm_hln(e_bench, e_model, h)                       Diebold-Mariano with the Harvey-Leybourne-Newbold
                                                  small-sample correction; rectangular HAC, falling back
                                                  to Newey-West (Bartlett) when that is not positive; t(T-1)
clark_west(e_bench, e_model, f_bench, f_model, h) Clark-West (2007) adjusted MSPE test for nested
                                                  models; Newey-West (Bartlett) HAC, N(0,1)

Optional dates preserve actual calendar HAC distances across excluded origins.
Inputs/outputs: none (pure functions). First used in EXP-005 (DEC-004).
"""

import numpy as np
import pandas as pd
from scipy import stats


def _autocov(x, lag, dates=None):
    x = x - x.mean()
    if dates is not None:
        calendar=pd.PeriodIndex(dates,freq='M')
        if calendar.has_duplicates:raise ValueError('Duplicate HAC months')
        values=pd.Series(x,index=calendar)
        previous=values.reindex(calendar-lag).to_numpy()
        return float(np.nansum(x*previous)/len(x))
    return np.mean(x[lag:] * x[:len(x) - lag]) if lag else np.mean(x * x)


def dm_hln(e_bench, e_model, h, dates=None):
    """Return (statistic, one-sided p) for H1: model MSPE < benchmark MSPE."""
    e_bench, e_model = np.asarray(e_bench, float), np.asarray(e_model, float)
    d = e_bench ** 2 - e_model ** 2
    valid=np.isfinite(d)
    if dates is not None:dates=pd.DatetimeIndex(dates)[valid]
    d = d[valid]
    T = len(d)
    if T < 10:
        return np.nan, np.nan
    lrv = _autocov(d, 0, dates) + 2 * sum(_autocov(d, j, dates) for j in range(1, h + 1) if j < T)
    if lrv <= 0:  # rectangular kernel can go negative in small samples
        lrv = _autocov(d, 0, dates) + 2 * sum((1 - j / (h + 1)) * _autocov(d, j, dates)
                                       for j in range(1, h + 1) if j < T)
    if lrv <= 0:
        return np.nan, np.nan
    steps = h + 1
    if T <= steps:return np.nan,np.nan
    stat = d.mean() / np.sqrt(lrv / T)
    stat *= np.sqrt((T + 1 - 2 * steps + steps * (steps - 1) / T) / T)
    return stat, 1 - stats.t.cdf(stat, df=T - 1)


def clark_west(e_bench, e_model, f_bench, f_model, h, dates=None):
    """Return (statistic, one-sided p) for the Clark-West nested-model test.

    The benchmark must be nested in the model. f = e_b^2 - (e_m^2 - (fc_b - fc_m)^2).
    """
    e_bench, e_model = np.asarray(e_bench, float), np.asarray(e_model, float)
    f_bench, f_model = np.asarray(f_bench, float), np.asarray(f_model, float)
    f = e_bench ** 2 - (e_model ** 2 - (f_bench - f_model) ** 2)
    valid=np.isfinite(f)
    if dates is not None:dates=pd.DatetimeIndex(dates)[valid]
    f = f[valid]
    T = len(f)
    if T < 10:
        return np.nan, np.nan
    lrv = _autocov(f, 0, dates) + 2 * sum((1 - j / (h + 1)) * _autocov(f, j, dates)
                                   for j in range(1, h + 1) if j < T)
    if lrv <= 0:
        return np.nan, np.nan
    stat = f.mean() / np.sqrt(lrv / T)
    return stat, 1 - stats.norm.cdf(stat)


def holm_adjust(pvalues):
    """Holm step-down familywise error-rate adjusted p-values."""
    p = np.asarray(pvalues, dtype=float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * p[idx])
        adj[idx] = min(1.0, running)
    return adj
