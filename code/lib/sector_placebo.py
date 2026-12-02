"""Employer-block random-split placebos for bottom-up sector payroll forecasts.

Python extends the EXP-036 permutation design (code/lib/warn_components.py) and
the EXP-041 bottom-up payroll pipeline (code/lib/sector_payroll.py).
Inputs: prepared notice frame with partition sector expected workers,
origin-rebuilt monthly rates and used notice rows, frozen macro levels, and
national SA sector CES payroll levels. Outputs: fixed notice-level sector
placebo mass matrices (strictly nonnegative and conserving Aggregate on every
notice), per-origin bottom-up placebo predictions (OLS and Minnesota BVAR),
placebo accounting, failure diagnostics, and placebo-rank p-values comparing
real Own-only bottom-up forecasts against random splits of the same notices.
Supports both two_way (Goods/Services) and four_group (EXP-024 groups).
No files, network, API keys, or paid calls.
"""
from collections import Counter
import numpy as np
import pandas as pd
import forecast_pipeline as pipeline
import forecast_tests
import sector_payroll as sp
import warn_components as wc
import warn_reconstruction
from var_model import excluded_row_mask, fit_bvar_minnesota, fit_var, forecast_var


def placebo_partition_assignments(frame, draws, seed=41, partition='two_way'):
    """Permute employer-unit sector share vectors within state x calendar year.

    Returns dict {sector_name: ndarray(len(frame), draws)} with every entry >= 0
    and summing identically to frame['Aggregate'] on every notice row.
    """
    if partition not in ('two_way', 'four_group'):
        raise ValueError(f'Unsupported placebo partition: {partition}')
    sector_names = list(sp.PARTITION_DEFS[partition].keys())
    dated = frame['date'].notna()
    agg = frame['Aggregate'].fillna(0.0)
    pos_agg = agg.where(agg > 0)
    shares = pd.DataFrame(
        {name: (frame[name].fillna(0.0) / pos_agg).clip(0.0, 1.0) for name in sector_names},
        index=frame.index,
    )
    units = wc.employer_units(frame)
    valid_rows = dated & pos_agg.notna()
    blocks = units[valid_rows]
    pos = pd.Series(np.arange(len(frame)), index=frame.index)
    out = {name: np.zeros((len(frame), draws), dtype=float) for name in sector_names}
    agg_arr = agg.to_numpy()

    for r in range(draws):
        rng = np.random.default_rng([seed, r + 1])
        if partition == 'two_way':
            perm_g = wc.permute_within_blocks(shares['Goods'].loc[blocks.index], agg.loc[blocks.index], blocks, rng)
            perm_g = perm_g.clip(0.0, 1.0)
            idx = pos.loc[perm_g.index].to_numpy()
            g_mass = np.minimum(agg_arr[idx], np.maximum(0.0, agg.loc[perm_g.index].to_numpy() * perm_g.to_numpy()))
            out['Goods'][idx, r] = g_mass
            out['Services'][idx, r] = np.maximum(0.0, agg_arr[idx] - g_mass)
        else:
            perm_df = wc.permute_vectors_within_blocks(shares.loc[blocks.index], agg.loc[blocks.index], blocks, rng)
            perm_vals = np.clip(perm_df.to_numpy(), 0.0, 1.0)
            row_sums = perm_vals.sum(axis=1, keepdims=True)
            perm_vals = np.where(row_sums > 0, perm_vals / row_sums, 0.0)
            idx = pos.loc[perm_df.index].to_numpy()
            running = np.zeros(len(idx), dtype=float)
            for k, name in enumerate(sector_names[:-1]):
                rem = np.maximum(0.0, agg_arr[idx] - running)
                mass = np.minimum(rem, np.maximum(0.0, agg_arr[idx] * perm_vals[:, k]))
                out[name][idx, r] = mass
                running += mass
            out[sector_names[-1]][idx, r] = np.maximum(0.0, agg_arr[idx] - running)

    undated = ~frame.index.isin(blocks.index)
    if undated.any():
        u_idx = np.asarray(undated).nonzero()[0]
        running = np.zeros(len(u_idx), dtype=float)
        for name in sector_names[:-1]:
            rem = np.maximum(0.0, agg_arr[u_idx] - running)
            vals = np.minimum(rem, np.maximum(0.0, frame[name].fillna(0.0).to_numpy()[u_idx]))
            out[name][u_idx, :] = vals[:, None]
            running += vals
        out[sector_names[-1]][u_idx, :] = np.maximum(0.0, agg_arr[u_idx] - running)[:, None]

    total = sum(out[name] for name in sector_names)
    np.testing.assert_allclose(total, np.broadcast_to(agg_arr[:, None], total.shape), atol=1e-9)
    for name in sector_names:
        if (out[name] < 0).any():
            raise RuntimeError(f'Negative placebo worker mass in {name}')
    return out


def placebo_goods_assignments(frame, draws, seed=41):
    """Permute employer-unit Goods share of Aggregate within state x calendar year.

    Returns (pseudo_goods, pseudo_services) arrays of shape (len(frame), draws)
    that are strictly nonnegative and sum identically to frame['Aggregate'] on every row.
    """
    assigned = placebo_partition_assignments(frame, draws, seed=seed, partition='two_way')
    return assigned['Goods'], assigned['Services']


def _fit_partition_d_emp(base_macro, targets, hat_diffs, win_start, end, horizons, bvar_lam=0.2):
    """Fit sector d_emp VAR(2) (OLS and BVAR) for all sectors in a partition and return summed bottom-up forecasts."""
    out = {}
    for kind, use_bvar in (('OLS', False), ('BVAR', True)):
        total = np.zeros(max(horizons) + 1, dtype=float)
        ok_all = True
        for target_s, hat_s in zip(targets, hat_diffs):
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
                ok_all = False
                break
            try:
                if use_bvar:
                    coefs, _ = fit_bvar_minnesota(x, lags=2, row_ok=ok, lam=bvar_lam, prior_mean_lag1=sp.PERSISTENT_PRIOR)
                else:
                    coefs, _ = fit_var(x, lags=2, row_ok=ok)
                fc = forecast_var(coefs, y[-2:], 2, max(horizons) + 1)
                if not np.isfinite(fc).all():
                    ok_all = False
                    break
                total += fc[:, cols.index('target')]
            except (ValueError, np.linalg.LinAlgError):
                ok_all = False
                break
        out[kind] = total if ok_all else None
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
    partition='two_way',
    pseudo_dict=None,
):
    """Fit real and R placebo bottom-up forecasts strictly through origin - 1.

    Backward-compatible: accepts either (pseudo_g, pseudo_s) for two_way or
    pseudo_dict={sector_name: (N, draws)} for two_way or four_group.
    """
    sector_names = list(sp.PARTITION_DEFS[partition].keys())
    if pseudo_dict is None:
        if partition != 'two_way':
            raise ValueError('pseudo_dict required for non-two_way partitions')
        pseudo_dict = {'Goods': pseudo_g, 'Services': pseudo_s}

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
    draws = pseudo_dict[sector_names[0]].shape[1]

    codes = grid.get_indexer(pd.MultiIndex.from_arrays([selected['state'], selected['date']]))
    if (codes < 0).any():
        raise ValueError('Selected rows outside origin grid')

    agg_missing = aggregate.isna().to_numpy()

    def _sum_matrix(mat):
        arr = np.zeros((len(grid), mat.shape[1]), dtype=float)
        np.add.at(arr, codes, np.nan_to_num(mat))
        arr[agg_missing, :] = np.nan
        return arr

    real_a_mat = _sum_matrix(frame['Aggregate'].to_numpy()[row_pos][:, None])
    real_s_mats = {name: _sum_matrix(frame[name].to_numpy()[row_pos][:, None]) for name in sector_names}
    p_mats = {name: _sum_matrix(pseudo_dict[name][row_pos, :]) for name in sector_names}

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

    targets = [current_ces[sp.ces_column(name)].diff().reindex(months) for name in sector_names]
    uspriv_target = current_ces['USPRIV'].diff().reindex(months)

    agg_diff = _fit_hat_diff(_to_panel(real_a_mat[:, 0]))
    real_diffs = [_fit_hat_diff(_to_panel(real_s_mats[name][:, 0])) for name in sector_names]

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

    # Real partition_Agg and partition_Own (OLS and BVAR)
    for label, hat_list in ((f'{partition}_Agg', [agg_diff] * len(sector_names)), (f'{partition}_Own', real_diffs)):
        res = _fit_partition_d_emp(base_macro, targets, hat_list, win_start, end, horizons, bvar_lam=bvar_lam)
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

    h_idx = np.asarray(horizons, dtype=int)
    placebo_preds = np.full((draws, 2, len(horizons)), np.nan, dtype=float)
    failures = 0
    failure_reasons = Counter()
    for r in range(draws):
        p_diffs = []
        failed = False
        for name in sector_names:
            try:
                p_diffs.append(_fit_hat_diff(_to_panel(p_mats[name][:, r])))
            except (ValueError, RuntimeError) as err:
                failures += 1
                failure_reasons[f'{name}:{type(err).__name__}:{err}'] += 1
                failed = True
                break
        if failed:
            continue
        res = _fit_partition_d_emp(base_macro, targets, p_diffs, win_start, end, horizons, bvar_lam=bvar_lam)
        if res['OLS'] is not None:
            placebo_preds[r, 0, :] = res['OLS'][h_idx]
        if res['BVAR'] is not None:
            placebo_preds[r, 1, :] = res['BVAR'][h_idx]

    diag = dict(
        origin_date=str(origin.date()),
        cutoff=str(end.date()),
        partition=partition,
        admitted_states=len(states),
        draws=int(draws),
        placebo_factor_failures=int(failures),
        failure_reasons=dict(failure_reasons),
        ols_complete_draws=int(np.isfinite(placebo_preds[:, 0, :]).all(axis=1).sum()),
        bvar_complete_draws=int(np.isfinite(placebo_preds[:, 1, :]).all(axis=1).sum()),
    )
    return real_rows, placebo_preds, diag


def summarize_placebos(real_df, placebo_preds, origins, horizons, sector_ces, primary_horizons=(3, 6), partition='two_way'):
    """Compute placebo-rank p-values of real <partition>_Own vs direct_Agg and <partition>_Agg."""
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
        own_name = f'{partition}_Own_{kind}'
        for bench_label, bench_name in (('direct_Agg', f'direct_{kind}_Agg'), (f'{partition}_Agg', f'{partition}_Agg_{kind}')):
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

                    p_mat = placebo_preds[pos_in_orig, :, kind_i, h_i]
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
                    p_rank_ratio = float((1 + np.sum(p_ratios <= real_ratio)) / (r_good + 1))
                    valid_dm = np.isfinite(p_dms)
                    p_rank_dm = float((1 + np.sum(p_dms[valid_dm] >= real_dm)) / (int(valid_dm.sum()) + 1)) if valid_dm.any() else np.nan
                    rows.append(dict(
                        partition=partition,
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
