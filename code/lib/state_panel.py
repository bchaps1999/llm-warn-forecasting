"""Two-way fixed-effects OLS with Driscoll-Kraay and two-way clustered SEs (EXP-038).

Python extends existing forecasting/panel analytics. Inputs: pandas DataFrame with
outcome, regressors, two FE grouping columns (e.g., state and year-month), and time
index. Outputs: exact alternating-projection FE coefficients, Driscoll-Kraay SEs
(Bartlett kernel), two-way (state, time) clustered SEs, and one-way state-clustered SEs.
No files, network, API keys, or paid calls.
"""

import numpy as np
import pandas as pd
from scipy import stats


def twoway_demean(matrix, g1, g2, *, max_iter=200, tol=1e-11):
    """Exact alternating-projection demeaning over two categorical FE groups."""
    arr = np.asarray(matrix, dtype=float).copy()
    c1, n1 = pd.factorize(g1, sort=False)
    c2, n2 = pd.factorize(g2, sort=False)
    k1, k2 = len(n1), len(n2)
    cnt1 = np.bincount(c1, minlength=k1).astype(float)[:, None]
    cnt2 = np.bincount(c2, minlength=k2).astype(float)[:, None]
    for _ in range(max_iter):
        max_chg = 0.0
        for codes, k, cnt in ((c1, k1, cnt1), (c2, k2, cnt2)):
            sums = np.zeros((k, arr.shape[1]), dtype=float)
            np.add.at(sums, codes, arr)
            means = sums / cnt
            chg = float(np.max(np.abs(means)))
            if chg > max_chg:
                max_chg = chg
            arr -= means[codes]
        if max_chg < tol:
            break
    return arr


def _cluster_meat(X, resid, codes, n_groups):
    scores = np.zeros((n_groups, X.shape[1]), dtype=float)
    np.add.at(scores, codes, X * resid[:, None])
    return scores.T @ scores


def driscoll_kraay_meat(X, resid, time_index, max_lag):
    """Driscoll-Kraay Bartlett-kernel HAC meat over ordered calendar months."""
    times = pd.DatetimeIndex(pd.to_datetime(time_index))
    months = times.to_period('M').astype(int).to_numpy()
    uniq = np.sort(np.unique(months))
    pos = np.searchsorted(uniq, months)
    T = len(uniq)
    h_t = np.zeros((T, X.shape[1]), dtype=float)
    np.add.at(h_t, pos, X * resid[:, None])
    meat = h_t.T @ h_t
    # Calendar-month-aware lag matching (never span COVID or missing-month gaps)
    month_to_idx = {int(m): i for i, m in enumerate(uniq)}
    for lag in range(1, max_lag + 1):
        weight = 1.0 - lag / (max_lag + 1.0)
        gamma = np.zeros((X.shape[1], X.shape[1]), dtype=float)
        for m, i in month_to_idx.items():
            j = month_to_idx.get(m - lag)
            if j is not None:
                gamma += np.outer(h_t[i], h_t[j])
        meat += weight * (gamma + gamma.T)
    return meat, T


def fit_twoway_fe(frame, outcome, regressors, fe1, fe2, time_col, *, dk_lag=6):
    """Estimate two-way FE OLS with Driscoll-Kraay, two-way clustered, and state-clustered SEs.

    fe1 is treated as the cross-sectional cluster (state); fe2 as the time FE (year-month).
    Returns dict of coefficients, SEs, t-stats, two-sided p-values, and sample counts.
    """
    cols = [outcome, *regressors]
    sub = frame[[*cols, fe1, fe2, time_col]].dropna().copy()
    if len(sub) <= len(regressors) + 2:
        raise ValueError('Too few observations for two-way FE OLS')
    mat = sub[cols].to_numpy(dtype=float)
    dm = twoway_demean(mat, sub[fe1].to_numpy(), sub[fe2].to_numpy())
    y = dm[:, 0]
    X = dm[:, 1:]
    n, k = X.shape
    XtX = X.T @ X
    XtX_inv = np.linalg.inv(XtX)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta

    c1, u1 = pd.factorize(sub[fe1].to_numpy(), sort=False)
    c2, u2 = pd.factorize(sub[fe2].to_numpy(), sort=False)
    g1, g2 = len(u1), len(u2)
    # Degrees-of-freedom adjustment for absorbed FEs (approx connected component = 1)
    df_fe = max(g1 + g2 - 1, 1)
    dof = max(n - k - df_fe, 1)

    # 1. Driscoll-Kraay (primary)
    dk_meat, T = driscoll_kraay_meat(X, resid, sub[time_col], max_lag=dk_lag)
    # Standard small-sample correction (n-1)/(n-k) * T/(T-1) or simple T/(T-1)
    dk_scale = T / max(T - 1, 1)
    V_dk = dk_scale * (XtX_inv @ dk_meat @ XtX_inv)
    se_dk = np.sqrt(np.maximum(np.diag(V_dk), 0.0))

    # 2. One-way state-clustered
    m1 = _cluster_meat(X, resid, c1, g1)
    scale1 = (g1 / max(g1 - 1, 1)) * ((n - 1) / dof)
    V_s = scale1 * (XtX_inv @ m1 @ XtX_inv)
    se_s = np.sqrt(np.maximum(np.diag(V_s), 0.0))

    # 3. Two-way clustered (Cameron-Gelbach-Miller: V1 + V2 - V12)
    m2 = _cluster_meat(X, resid, c2, g2)
    scale2 = (g2 / max(g2 - 1, 1)) * ((n - 1) / dof)
    pair = pd.Series(list(zip(c1, c2)))
    c12, u12 = pd.factorize(pair, sort=False)
    g12 = len(u12)
    m12 = _cluster_meat(X, resid, c12, g12)
    scale12 = (g12 / max(g12 - 1, 1)) * ((n - 1) / dof)
    V_tw = XtX_inv @ (scale1 * m1 + scale2 * m2 - scale12 * m12) @ XtX_inv
    # Ensure PSD diagonal if finite-sample CGM subtraction is slightly negative
    eigvals, eigvecs = np.linalg.eigh(V_tw)
    if (eigvals < 0).any():
        V_tw_psd = eigvecs @ np.diag(np.maximum(eigvals, 0.0)) @ eigvecs.T
        se_tw = np.sqrt(np.maximum(np.diag(V_tw_psd), 0.0))
    else:
        se_tw = np.sqrt(np.maximum(np.diag(V_tw), 0.0))

    # Two-sided p-values: t-dist with T-1 df for DK, min(g1,g2)-1 for two-way, g1-1 for state
    rows = []
    for j, name in enumerate(regressors):
        b = float(beta[j])
        t_dk = b / se_dk[j] if se_dk[j] > 0 else np.nan
        t_tw = b / se_tw[j] if se_tw[j] > 0 else np.nan
        t_s = b / se_s[j] if se_s[j] > 0 else np.nan
        p_dk = float(2 * stats.t.sf(abs(t_dk), df=max(T - 1, 1))) if np.isfinite(t_dk) else np.nan
        p_tw = float(2 * stats.t.sf(abs(t_tw), df=max(min(g1, g2) - 1, 1))) if np.isfinite(t_tw) else np.nan
        p_s = float(2 * stats.t.sf(abs(t_s), df=max(g1 - 1, 1))) if np.isfinite(t_s) else np.nan
        rows.append(dict(
            term=name, coef=b,
            se_dk=float(se_dk[j]), t_dk=float(t_dk), p_dk=p_dk,
            se_tw=float(se_tw[j]), t_tw=float(t_tw), p_tw=p_tw,
            se_state=float(se_s[j]), t_state=float(t_s), p_state=p_s,
            n=int(n), states=int(g1), months=int(T),
        ))
    return pd.DataFrame(rows)
