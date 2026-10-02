"""Reduced-form VAR(p) with a constant, estimated by OLS on an explicit row mask.

``statsmodels.tsa.api.VAR`` needs contiguous rows, so it cannot skip an
excluded period (2020-21) without treating the months on either side as
adjacent. Here the lagged design matrix is built on the full monthly calendar
and only rows whose own values and all lags are valid enter the regression.
On contiguous data the coefficients and forecasts equal statsmodels' OLS VAR
(checked in code/tests/lib/test_var_model.py).

Functions
---------
excluded_row_mask(index, start, end, extra_lags)  rows to drop near an excluded window
fit_var(data, lags, row_ok)                       OLS coefficients
forecast_var(coefs, history, lags, steps)         iterated point forecasts

Inputs/outputs: none (pure functions; no file or network access).
First used in EXP-005.
"""

import numpy as np
import pandas as pd


def excluded_row_mask(index, start, end, extra_lags):
    """Return a boolean array: True where month t and the `extra_lags` months
    before it all fall outside [start, end].

    For a VAR(2) in first differences, a row at t uses levels back to t-3, so
    pass extra_lags=3 to exclude t in [start, end + 3 months].
    """
    index = pd.DatetimeIndex(index)
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    ok = np.ones(len(index), dtype=bool)
    for k in range(extra_lags + 1):
        shifted = index - pd.DateOffset(months=k)
        ok &= ~((shifted >= start) & (shifted <= end))
    return ok


def fit_var(data, lags=2, row_ok=None):
    """Estimate a VAR(lags) with constant by equation-wise OLS.

    data   : DataFrame on a complete monthly calendar (NaN allowed).
    row_ok : optional boolean array; rows with False are not used as
             left-hand-side observations. Rows with NaN in the value or any lag
             are dropped as well.
    Returns (coefs, columns): coefs has shape (1 + k*lags, k), rows ordered
    [const, y_{t-1}, ..., y_{t-lags}].
    """
    y = data.to_numpy(dtype=float)
    n, k = y.shape
    rows, X = [], []
    for t in range(lags, n):
        if row_ok is not None and not row_ok[t]:
            continue
        block = y[t - lags:t + 1]
        if np.isnan(block).any():
            continue
        rows.append(y[t])
        X.append(np.concatenate([[1.0]] + [y[t - j] for j in range(1, lags + 1)]))
    if len(rows) <= 1 + k * lags:
        raise ValueError(f"Too few usable rows for VAR({lags}): {len(rows)}")
    Y, X = np.asarray(rows), np.asarray(X)
    coefs, *_ = np.linalg.lstsq(X, Y, rcond=None)
    return coefs, list(data.columns)


def forecast_var(coefs, history, lags, steps):
    """Iterate point forecasts `steps` ahead from the last `lags` rows of history."""
    hist = [np.asarray(r, dtype=float) for r in np.asarray(history, dtype=float)[-lags:]]
    if np.isnan(np.asarray(hist)).any():
        raise ValueError("Forecast history contains NaN")
    out = []
    for _ in range(steps):
        x = np.concatenate([[1.0]] + [hist[-j] for j in range(1, lags + 1)])
        nxt = x @ coefs
        out.append(nxt)
        hist.append(nxt)
    return np.asarray(out)
