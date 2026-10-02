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

Inputs/outputs: none (pure functions). First used in EXP-005 (DEC-004).
"""

import numpy as np
from scipy import stats


def _autocov(x, lag):
    x = x - x.mean()
    return np.mean(x[lag:] * x[:len(x) - lag]) if lag else np.mean(x * x)


def dm_hln(e_bench, e_model, h):
    """Return (statistic, one-sided p) for H1: model MSPE < benchmark MSPE."""
    e_bench, e_model = np.asarray(e_bench, float), np.asarray(e_model, float)
    d = e_bench ** 2 - e_model ** 2
    d = d[~np.isnan(d)]
    T = len(d)
    if T < 10:
        return np.nan, np.nan
    lrv = _autocov(d, 0) + 2 * sum(_autocov(d, j) for j in range(1, h + 1) if j < T)
    if lrv <= 0:  # rectangular kernel can go negative in small samples
        lrv = _autocov(d, 0) + 2 * sum((1 - j / (h + 1)) * _autocov(d, j)
                                       for j in range(1, h + 1) if j < T)
    if lrv <= 0:
        return np.nan, np.nan
    steps = h + 1
    stat = d.mean() / np.sqrt(lrv / T)
    stat *= np.sqrt((T + 1 - 2 * steps + steps * (steps - 1) / T) / T)
    return stat, 1 - stats.t.cdf(stat, df=T - 1)


def clark_west(e_bench, e_model, f_bench, f_model, h):
    """Return (statistic, one-sided p) for the Clark-West nested-model test.

    The benchmark must be nested in the model. f = e_b^2 - (e_m^2 - (fc_b - fc_m)^2).
    """
    e_bench, e_model = np.asarray(e_bench, float), np.asarray(e_model, float)
    f_bench, f_model = np.asarray(f_bench, float), np.asarray(f_model, float)
    f = e_bench ** 2 - (e_model ** 2 - (f_bench - f_model) ** 2)
    f = f[~np.isnan(f)]
    T = len(f)
    if T < 10:
        return np.nan, np.nan
    lrv = _autocov(f, 0) + 2 * sum((1 - j / (h + 1)) * _autocov(f, j)
                                   for j in range(1, h + 1) if j < T)
    if lrv <= 0:
        return np.nan, np.nan
    stat = f.mean() / np.sqrt(lrv / T)
    return stat, 1 - stats.norm.cdf(stat)
