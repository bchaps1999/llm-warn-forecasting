"""Employer-block random-split placebos for bottom-up Goods/Services payroll forecasts.

Python extends the EXP-036 permutation design (code/lib/warn_components.py) and
the EXP-041 bottom-up payroll pipeline (code/lib/sector_payroll.py).
Inputs: prepared notice frame with Goods/Services/Aggregate expected workers,
origin-rebuilt monthly rates and used notice rows, frozen macro levels, and
national SA sector CES payroll levels. Outputs: fixed notice-level Goods/Services
placebo mass matrices (conserving Aggregate on every notice), per-origin bottom-up
placebo predictions (OLS and Minnesota BVAR), placebo accounting, and placebo-rank
p-values comparing real two_way_Own against random 2-way splits of the same notices.
No files, network, API keys, or paid calls.
"""
import numpy as np
import pandas as pd
import forecast_pipeline as pipeline
import forecast_tests
import sector_payroll as sp
import warn_components as wc
import warn_reconstruction
from var_model import excluded_row_mask, fit_bvar_minnesota, fit_var, forecast_var


def placebo_goods_assignments(frame, draws, seed=41):
    """Permute employer-unit Goods share of Aggregate within state x calendar year.

    Returns (pseudo_goods, pseudo_services) arrays of shape (len(frame), draws)
    that sum identically to frame['Aggregate'] on every row.
    """
    dated = frame['date'].notna()
    agg = frame['Aggregate'].fillna(0.0)
    share_g = frame['Goods'] / agg.where(agg > 0)
    units = wc._units(frame)
    blocks = units[dated & share_g.notna()]
    pseudo_g = np.zeros((len(frame), draws), dtype=float)
    pos = pd.Series(np.arange(len(frame)), index=frame.index)
    for r in range(draws):
        rng = np.random.default_rng([seed, r + 1])
        perm = wc._permute(share_g.loc[blocks.index], agg.loc[blocks.index], blocks, rng)
        pseudo_g[pos.loc[perm.index], r] = (agg.loc[perm.index] * perm).to_numpy()
    undated = ~frame.index.isin(blocks.index)
    if undated.any():
        pseudo_g[np.asarray(undated).nonzero()[0], :] = frame['Goods'].fillna(0.0).to_numpy()[undated][:, None]
    pseudo_s = agg.to_numpy()[:, None] - pseudo_g
    np.testing.assert_allclose(pseudo_g + pseudo_s, np.broadcast_to(agg.to_numpy()[:, None], pseudo_g.shape), atol=1e-9)
    return pseudo_g, pseudo_s


def _fit_two_way_d_emp(base_macro, goods_target, serv_target, g_hat_diff, s_hat_diff, win_start, end, horizons, bvar_lam=0.2):
    """Fit Goods and Services d_emp VAR(2) (OLS and BVAR) and return summed bottom-up forecasts."""
    out = {}
    for kind, use_bvar in (('OLS', False), ('BVAR', True)):
        total = np.zeros(max(horizons) + 1, dtype=float)
        ok_both = True
        for target_s, hat_s in ((goods_target, g_hat_diff), (serv_target, s_hat_diff)):
            frame = base_macro.copy()
            frame['target'] = target_s
            frame['OwnHatChange'] = hat_s
            data = frame.loc[win_start:end]
            ok = excluded_row_mask(data.index, sp.COVID_START, sp.COVID_END, 3)
            cols = sp.BASE_MACRO + ['target', 'OwnHatChange']
            x = data[cols]
            y = x.to_numpy()
            usable = [t for t in range(2, len(y)) if ok[t] and np.isfinite(y[t - 2:t + 1]).all()]
            if len(usable) <= 1 + 2 * len(cols):
                ok_both = False
                break
            try:
                if use_bvar:
                    coefs, _ = fit_bvar_minnesota(x, lags=2, row_ok=ok, lam=bvar_lam, prior_mean_lag1=sp.PERSISTENT_PRIOR)
                else:
                    coefs, _ = fit_var(x, lags=2, row_ok=ok)
                fc = forecast_var(coefs, y[-2:], 2, max(horizons) + 1)
                if not np.isfinite(fc).all():
                    ok_both = False
                    break
                total += fc[:, cols.index('target')]
            except (ValueError, np.linalg.LinAlgError):
                ok_both = False
                break
        out[kind] = total if ok_both else None
    return out


def run_placebo_origin(
    rates,
    use,
    frame,
    pseudo_g,
    pseudo_s,
    states,
    macro,
    sector_ces,
    origin,
    horizons,
    start='1996-07-01',
    window_months=137,
    bvar_lam=0.2,
):
    """Fit real and R placebo two-way Goods/Services bottom-up forecasts strictly through origin - 1."""
    origin = pd.Timestamp(origin)
    end = origin - pd.offsets.MonthBegin(1)
    months = pd.date_range(start, end, freq='MS')
    covid = (months >= sp.COVID_START) & (months <= sp.COVID_END)

    aggregate = rates[rates['sector'] == 'Aggregate'].set_index(['state', 'date'])['workers']
    grid = aggregate.index
    selected = use[use['workers'].notna() & use['valid_class']]
    row_pos = frame.index.get_indexer(selected.index)
    if (row_pos < 0).any():
        raise ValueError('Used notice rows missing from prepared frame')
    draws = pseudo_g.shape[1]

    # Sum real and placebo worker mass into the exact Aggregate (state, date) grid
    codes = grid.get_indexer(pd.MultiIndex.from_arrays([selected['state'], selected['date']]))
    if (codes < 0).any():
        raise ValueError('Selected rows outside origin grid')

    def _sum_matrix(mat):
        arr = np.zeros((len(grid), mat.shape[1]), dtype=float)
        np.add.at(arr, codes, np.nan_to_num(mat))
        arr[aggregate.isna().to_numpy(), :] = np.nan
        return arr

    real_g_mat = _sum_matrix(frame['Goods'].to_numpy()[row_pos][:, None])
    real_s_mat = _sum_matrix(frame['Services'].to_numpy()[row_pos][:, None])
    real_a_mat = _sum_matrix(frame['Aggregate'].to_numpy()[row_pos][:, None])
    pg_mat = _sum_matrix(pseudo_g[row_pos, :])
    ps_mat = _sum_matrix(pseudo_s[row_pos, :])

    def _to_panel(vec):
        p = pd.Series(vec, index=grid).unstack('state').reindex(index=months, columns=states)
        p.loc[covid] = np.nan
        return p

    def _fit_hat_diff(panel):
        _, hat, _ = warn_reconstruction.fit_count_index(panel, panel.sum(axis=1, min_count=1))
        return hat.mask(covid).diff()

    current_macro = macro.loc[:end]
    current_ces = sector_ces.loc[:end]
    base_macro = pipeline.macro_features(current_macro)[sp.BASE_MACRO].reindex(months)
    win_start = end - pd.DateOffset(months=window_months - 1)
    if len(base_macro.loc[win_start:end]) != window_months:
        raise ValueError(f'Insufficient calendar history at {origin.date()}')

    goods_target = current_ces['Goods'].diff().reindex(months)
    serv_target = current_ces['Services'].diff().reindex(months)
    uspriv_target = current_ces['USPRIV'].diff().reindex(months)

    # Real hats: Aggregate, Goods, Services
    agg_diff = _fit_hat_diff(_to_panel(real_a_mat[:, 0]))
    g_diff = _fit_hat_diff(_to_panel(real_g_mat[:, 0]))
    s_diff = _fit_hat_diff(_to_panel(real_s_mat[:, 0]))

    real_rows = []
    # Direct Agg (OLS and BVAR)
    for kind, use_bvar in (('OLS', False), ('BVAR', True)):
        f = base_macro.copy()
        f['target'] = uspriv_target
        f['AggHatChange'] = agg_diff
        data = f.loc[win_start:end]
        ok = excluded_row_mask(data.index, sp.COVID_START, sp.COVID_END, 3)
        cols = sp.BASE_MACRO + ['target', 'AggHatChange']
        x = data[cols]
        y = x.to_numpy()
        usable = [t for t in range(2, len(y)) if ok[t] and np.isfinite(y[t - 2:t + 1]).all()]
        if len(usable) > 1 + 2 * len(cols):
            try:
                coefs, _ = (
                    fit_bvar_minnesota(x, lags=2, row_ok=ok, lam=bvar_lam, prior_mean_lag1=sp.PERSISTENT_PRIOR)
                    if use_bvar else fit_var(x, lags=2, row_ok=ok)
                )
                fc = forecast_var(coefs, y[-2:], 2, max(horizons) + 1)
                if np.isfinite(fc).all():
                    pred = fc[:, cols.index('target')]
                    for h in horizons:
                        real_rows.append(dict(
                            origin_date=str(origin.date()),
                            target_date=str((origin + pd.DateOffset(months=h)).date()),
                            horizon=int(h),
                            model=f'direct_{kind}_Agg',
                            pred_d_uspriv=float(pred[h]),
                        ))
            except (ValueError, np.linalg.LinAlgError):
                pass

    # Real two_way_Agg and two_way_Own (OLS and BVAR)
    for label, g_in, s_in in (('two_way_Agg', agg_diff, agg_diff), ('two_way_Own', g_diff, s_diff)):
        res = _fit_two_way_d_emp(base_macro, goods_target, serv_target, g_in, s_in, win_start, end, horizons, bvar_lam=bvar_lam)
        for kind, pred in res.items():
            if pred is None:
                continue
            for h in horizons:
                real_rows.append(dict(
                    origin_date=str(origin.date()),
                    target_date=str((origin + pd.DateOffset(months=h)).date()),
                    horizon=int(h),
                    model=f'{label}_{kind}',
                    pred_d_uspriv=float(pred[h]),
                ))

    # Placebo draws: compact matrix shape (draws, 2, len(horizons)) for [OLS, BVAR]
    h_idx = np.asarray(horizons, dtype=int)
    placebo_preds = np.full((draws, 2, len(horizons)), np.nan, dtype=float)
    failures = 0
    for r in range(draws):
        try:
            pg_diff = _fit_hat_diff(_to_panel(pg_mat[:, r]))
            ps_diff = _fit_hat_diff(_to_panel(ps_mat[:, r]))
        except (ValueError, RuntimeError):
            failures += 1
            continue
        res = _fit_two_way_d_emp(base_macro, goods_target, serv_target, pg_diff, ps_diff, win_start, end, horizons, bvar_lam=bvar_lam)
        if res['OLS'] is not None:
            placebo_preds[r, 0, :] = res['OLS'][h_idx]
        if res['BVAR'] is not None:
            placebo_preds[r, 1, :] = res['BVAR'][h_idx]

    diag = dict(
        origin_date=str(origin.date()),
        cutoff=str(end.date()),
        admitted_states=len(states),
        draws=int(draws),
        placebo_factor_failures=int(failures),
        ols_complete_draws=int(np.isfinite(placebo_preds[:, 0, :]).all(axis=1).sum()),
        bvar_complete_draws=int(np.isfinite(placebo_preds[:, 1, :]).all(axis=1).sum()),
    )
    return real_rows, placebo_preds, diag


def summarize_placebos(real_df, placebo_preds, origins, horizons, sector_ces, primary_horizons=(3, 6)):
    """Compute placebo-rank p-values of real two_way_Own vs direct_Agg and two_way_Agg."""
    uspriv_diff = sector_ces['USPRIV'].diff()
    real = real_df.copy()
    real['origin_date'] = pd.to_datetime(real['origin_date'])
    real['target_date'] = pd.to_datetime(real['target_date'])
    real['act_d_uspriv'] = real['target_date'].map(uspriv_diff)
    real['error'] = real['act_d_uspriv'] - real['pred_d_uspriv']

    orig_idx = pd.DatetimeIndex(origins)
    h_list = list(horizons)
    periods = {
        'historical': (orig_idx >= '2009-01-01') & (orig_idx <= '2017-12-01'),
        'late_2011_17': (orig_idx >= '2011-01-01') & (orig_idx <= '2017-12-01'),
        'recent_2022plus': orig_idx >= '2022-04-01',
    }
    rows = []
    for kind_i, kind in enumerate(('OLS', 'BVAR')):
        own_name = f'two_way_Own_{kind}'
        for bench_label, bench_name in (('direct_Agg', f'direct_{kind}_Agg'), ('two_way_Agg', f'two_way_Agg_{kind}')):
            for pname, pmask in periods.items():
                p_origins = orig_idx[pmask]
                for h_i, h in enumerate(h_list):
                    sub = real[(real['horizon'] == h) & (real['origin_date'].isin(p_origins))]
                    b = sub[sub['model'] == bench_name].set_index('origin_date')[['error', 'act_d_uspriv']]
                    m = sub[sub['model'] == own_name].set_index('origin_date')[['error']]
                    j = b.join(m, lsuffix='_b', rsuffix='_m', how='inner').dropna()
                    n = len(j)
                    if n < 10:
                        continue
                    pos_in_orig = orig_idx.get_indexer(j.index)
                    eb = j['error_b'].to_numpy()
                    em = j['error_m'].to_numpy()
                    act = j['act_d_uspriv'].to_numpy()
                    rb = float(np.sqrt(np.mean(eb ** 2)))
                    rm = float(np.sqrt(np.mean(em ** 2)))
                    real_ratio = rm / rb
                    real_dm, p1 = forecast_tests.dm_hln(eb, em, int(h), dates=j.index)
                    p2_asym = float(2.0 * min(p1, 1.0 - p1)) if np.isfinite(p1) else np.nan

                    # Placebo distribution on exact same origins
                    p_mat = placebo_preds[pos_in_orig, :, kind_i, h_i]  # (n, draws)
                    e_mat = act[:, None] - p_mat
                    good = np.isfinite(e_mat).all(axis=0)
                    r_good = int(good.sum())
                    if r_good == 0:
                        continue
                    e_good = e_mat[:, good]
                    p_ratios = np.sqrt(np.mean(e_good ** 2, axis=0)) / rb
                    p_dms = np.array([
                        forecast_tests.dm_hln(eb, e_good[:, k], int(h), dates=j.index)[0]
                        for k in range(r_good)
                    ], dtype=float)
                    # Lower ratio is better; higher DM stat is better
                    p_rank_ratio = float((1 + np.sum(p_ratios <= real_ratio)) / (r_good + 1))
                    valid_dm = np.isfinite(p_dms)
                    p_rank_dm = float((1 + np.sum(p_dms[valid_dm] >= real_dm)) / (int(valid_dm.sum()) + 1)) if valid_dm.any() else np.nan
                    rows.append(dict(
                        kind=kind,
                        benchmark=bench_label,
                        period=pname,
                        horizon=int(h),
                        n=n,
                        r_complete=r_good,
                        rmspe_bench=rb,
                        rmspe_real_own=rm,
                        real_ratio=real_ratio,
                        placebo_ratio_p05=float(np.quantile(p_ratios, 0.05)),
                        placebo_ratio_p50=float(np.quantile(p_ratios, 0.50)),
                        placebo_ratio_p95=float(np.quantile(p_ratios, 0.95)),
                        placebo_p_ratio=p_rank_ratio,
                        real_dm=float(real_dm),
                        asym_dm_p2=p2_asym,
                        placebo_p_dm=p_rank_dm,
                    ))
    return pd.DataFrame(rows)
