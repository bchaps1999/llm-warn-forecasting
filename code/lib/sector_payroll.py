"""Origin-truncated sector WARN-hats and sector-level CES payroll VAR forecasts.

Python extends the EXP-036 count-hat and rolling VAR(2) forecasting pipeline
(code/lib/forecast_pipeline.py, code/lib/warn_reconstruction.py).
Inputs: prepared notice frames with probability vectors, origin-rebuilt monthly
rates and used notice rows, frozen macro levels, and national SA sector CES
payroll levels. Outputs: conserved state-month sector worker panels,
origin-fitted count-hats, sector-level VAR(2) forecasts of monthly log payroll
growth (100 * d_ln_emp) and implied job changes, and Gate 1 evaluation tables.
No files, network, API keys, or paid calls.
"""
import json
import numpy as np
import pandas as pd
import forecast_pipeline as pipeline
import forecast_tests
import warn_reconstruction
from vacancies import GROUPS
from var_model import excluded_row_mask, fit_var, forecast_var

GOODS_CODES = ['21', '23', '31-33']
SERVICES_CODES = [
    '22', '42', '44-45', '48-49', '51', '52', '53', '54', '55', '56',
    '61', '62', '71', '72', '81',
]
TWO_WAY = {'Goods': GOODS_CODES, 'Services': SERVICES_CODES}
FOUR_GROUP = GROUPS
PRIMARY_SECTORS = ('Goods', 'Services')
EXPLORATORY_SECTORS = tuple(FOUR_GROUP.keys())
ALL_SECTORS = PRIMARY_SECTORS + EXPLORATORY_SECTORS
BASE_MACRO = ['ln_find', 'ln_sep', 'd_ln_ur', 'ln_uic']
COVID_START = pipeline.COVID_START
COVID_END = pipeline.COVID_END


def attach_sector_workers(frame):
    """Add Goods and Services expected worker columns and verify conservation against Aggregate."""
    out = frame.copy()
    probs = out['probabilities'].map(json.loads)
    for name, codes in TWO_WAY.items():
        out[name] = [w * sum(p[c] for c in codes) for w, p in zip(out['workers'], probs)]
    valid = out['workers'].notna() & out['valid_class']
    np.testing.assert_allclose(
        out.loc[valid, 'Goods'] + out.loc[valid, 'Services'],
        out.loc[valid, 'Aggregate'],
        atol=1e-6,
        equal_nan=True,
    )
    return out


def sector_worker_panels(rates, use, states, start, end):
    """Build conserved state-month worker panels for Aggregate and all 6 sectors through end.

    Uses the exact Aggregate cell mask from signals.monthly_panel and masks COVID 2020-21.
    """
    aggregate = rates[rates['sector'] == 'Aggregate'].set_index(['state', 'date'])['workers']
    selected = use[use['workers'].notna() & use['valid_class']]
    cols = list(ALL_SECTORS)
    sums = selected.groupby(['state', 'date'])[cols].sum().reindex(aggregate.index, fill_value=0.0)
    sums.loc[aggregate.isna()] = np.nan
    np.testing.assert_allclose(
        sums['Goods'] + sums['Services'], aggregate, atol=1e-6, equal_nan=True
    )
    np.testing.assert_allclose(
        sums[list(EXPLORATORY_SECTORS)].sum(axis=1, min_count=len(EXPLORATORY_SECTORS)),
        aggregate,
        atol=1e-6,
        equal_nan=True,
    )
    months = pd.date_range(start, end, freq='MS')
    covid = (months >= COVID_START) & (months <= COVID_END)
    panels = {}
    agg_grid = aggregate.unstack('state').reindex(index=months, columns=states)
    agg_grid.loc[covid] = np.nan
    panels['Aggregate'] = agg_grid
    for col in cols:
        grid = sums[col].unstack('state').reindex(index=months, columns=states)
        grid.loc[covid] = np.nan
        panels[col] = grid
    return panels


def fit_sector_hats(panels):
    """Fit origin-truncated count-hats for Aggregate and all 6 sectors; return (features, diagnostics)."""
    index = panels['Aggregate'].index
    covid_mask = index.to_series().between(COVID_START, COVID_END).to_numpy()
    features = pd.DataFrame(index=index)
    diagnostics = {}
    for name, panel in panels.items():
        pos_cells = int((panel > 0).sum().sum())
        zero_cells = int((panel == 0).sum().sum())
        try:
            _, hat, details = warn_reconstruction.fit_count_index(
                panel, panel.sum(axis=1, min_count=1)
            )
            hat = hat.mask(covid_mask)
            features[f'{name}Hat'] = hat
            features[f'{name}HatChange'] = hat.diff()
            diagnostics[name] = dict(
                converged=bool(details['converged']),
                iterations=int(details['iterations']),
                ar=float(details['ar']),
                informative_states=int(details['informative_state_count']),
                positive_cells=pos_cells,
                zero_cells=zero_cells,
            )
        except (ValueError, RuntimeError) as error:
            diagnostics[name] = dict(
                failure=str(error),
                positive_cells=pos_cells,
                zero_cells=zero_cells,
            )
    return features, diagnostics


def run_sector_origin(panels, macro, sector_ces, origin, horizons, window_months=137):
    """Fit sector hats and rolling VAR(2) forecasts strictly through origin - 1 month."""
    origin = pd.Timestamp(origin)
    end = origin - pd.offsets.MonthBegin(1)
    if panels['Aggregate'].index.max() > end:
        raise ValueError('WARN panel contains observations at or after origin')
    hats, fit_diag = fit_sector_hats(panels)
    current_macro = macro.loc[:end]
    current_ces = sector_ces.loc[:end]
    base_macro = pipeline.macro_features(current_macro)[BASE_MACRO].reindex(hats.index)
    rows = []
    sector_diag = {}
    for sector in ALL_SECTORS:
        partition = 'two_way' if sector in PRIMARY_SECTORS else 'four_group'
        g_series = (100.0 * np.log(current_ces[sector]).diff()).reindex(hats.index)
        frame = base_macro.copy()
        frame['g_sector'] = g_series
        if 'AggregateHatChange' in hats.columns:
            frame['AggHatChange'] = hats['AggregateHatChange']
        own_col = f'{sector}HatChange'
        if own_col in hats.columns:
            frame['OwnHatChange'] = hats[own_col]
        if window_months < 24:
            raise ValueError('At least 24 training months required')
        data = frame.loc[end - pd.DateOffset(months=window_months - 1):end]
        if len(data) != window_months:
            raise ValueError(f'Insufficient calendar history for rolling window at {origin.date()}')
        ok = excluded_row_mask(data.index, COVID_START, COVID_END, 3)
        models = {
            'Macro': BASE_MACRO + ['g_sector'],
            'Agg': BASE_MACRO + ['g_sector', 'AggHatChange'],
            'Own': BASE_MACRO + ['g_sector', 'OwnHatChange'],
            'Agg+Own': BASE_MACRO + ['g_sector', 'AggHatChange', 'OwnHatChange'],
        }
        e_prev = float(current_ces[sector].iloc[-1])
        failures, fit_rows, roots, conds = {}, {}, {}, {}
        for model, cols in models.items():
            if not set(cols) <= set(data.columns):
                failures[model] = 'Missing feature column'
                continue
            x = data[cols]
            y = x.to_numpy()
            usable, design = [], []
            for t in range(2, len(y)):
                if ok[t] and np.isfinite(y[t - 2:t + 1]).all():
                    usable.append(t)
                    design.append(np.r_[1.0, y[t - 1], y[t - 2]])
            fit_rows[model] = len(usable)
            try:
                if len(usable) <= 1 + 2 * len(cols):
                    raise ValueError('Too few complete regression rows')
                arr = np.asarray(design, dtype=float)
                scale = arr[:, 1:].std(axis=0)
                scale[scale == 0] = 1.0
                scaled = arr.copy()
                scaled[:, 1:] /= scale
                if np.linalg.matrix_rank(scaled) < scaled.shape[1]:
                    raise ValueError('Rank-deficient VAR design')
                conds[model] = float(np.linalg.cond(scaled))
                coefs, _ = fit_var(x, lags=2, row_ok=ok)
                k = len(cols)
                comp = np.zeros((2 * k, 2 * k))
                comp[:k] = coefs[1:].T
                comp[k:, :k] = np.eye(k)
                roots[model] = float(np.max(np.abs(np.linalg.eigvals(comp))))
                fc = forecast_var(coefs, y[-2:], 2, max(horizons) + 1)
                if not np.isfinite(fc).all():
                    raise ValueError('Nonfinite VAR forecasts')
                z = pd.DataFrame(fc, columns=cols)
                g_hat = z['g_sector'].to_numpy()
                levels = e_prev * np.exp(np.cumsum(g_hat) / 100.0)
                d_emp = np.diff(np.r_[e_prev, levels])
                for h in horizons:
                    rows.append(dict(
                        partition=partition,
                        sector=sector,
                        origin_date=str(origin.date()),
                        target_date=str((origin + pd.DateOffset(months=h)).date()),
                        horizon=int(h),
                        model=model,
                        origin_emp_thousands=e_prev,
                        pred_g_sector=float(g_hat[h]),
                        pred_d_emp=float(d_emp[h]),
                    ))
            except (ValueError, np.linalg.LinAlgError) as error:
                failures[model] = str(error)
        sector_diag[sector] = dict(
            var_rows=fit_rows,
            var_spectral_radius=roots,
            var_scaled_condition=conds,
            model_failures=failures,
        )
    diag = dict(
        origin_date=str(origin.date()),
        cutoff=str(end.date()),
        factor_fits=fit_diag,
        sectors=sector_diag,
    )
    return rows, diag


def evaluate_sector_rows(rows, sector_ces):
    """Attach realized sector log payroll growth and job changes, and compute forecast errors."""
    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError('No sector forecast rows')
    df['origin_date'] = pd.to_datetime(df['origin_date'])
    df['target_date'] = pd.to_datetime(df['target_date'])
    actuals = []
    for sector in ALL_SECTORS:
        s = sector_ces[sector]
        part = pd.DataFrame(dict(
            sector=sector,
            target_date=s.index,
            act_g_sector=(100.0 * np.log(s).diff()).to_numpy(),
            act_d_emp=s.diff().to_numpy(),
        ))
        actuals.append(part)
    actual_df = pd.concat(actuals, ignore_index=True)
    df = df.merge(actual_df, on=['sector', 'target_date'], how='left', validate='many_to_one')
    df['error_g_sector'] = df['act_g_sector'] - df['pred_g_sector']
    df['error_d_emp'] = df['act_d_emp'] - df['pred_d_emp']
    return df


def holm_adjust(pvals):
    """Holm step-down familywise error-rate adjustment."""
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p[idx]
        running = max(running, val)
        adj[idx] = min(running, 1.0)
    return adj


def _pair_metrics(df, bench, model, h, *, nested=True):
    sub = df[df['horizon'] == h]
    b = sub[sub['model'] == bench].set_index('origin_date')[['error_g_sector', 'pred_g_sector']]
    m = sub[sub['model'] == model].set_index('origin_date')[['error_g_sector', 'pred_g_sector']]
    joined = b.join(m, lsuffix='_b', rsuffix='_m', how='inner').dropna()
    n = len(joined)
    if n < 5:
        return dict(n=n, rmspe_bench=np.nan, rmspe_model=np.nan, ratio=np.nan, stat=np.nan, p_value=np.nan)
    eb = joined['error_g_sector_b'].to_numpy()
    em = joined['error_g_sector_m'].to_numpy()
    fb = joined['pred_g_sector_b'].to_numpy()
    fm = joined['pred_g_sector_m'].to_numpy()
    dates = pd.DatetimeIndex(joined.index)
    rb = float(np.sqrt(np.mean(eb ** 2)))
    rm = float(np.sqrt(np.mean(em ** 2)))
    ratio = rm / rb if rb > 0 else np.nan
    if nested:
        stat, pval = forecast_tests.clark_west(eb, em, fb, fm, h, dates=dates)
    else:
        stat, p_one = forecast_tests.dm_hln(eb, em, h, dates=dates)
        pval = float(2.0 * min(p_one, 1.0 - p_one)) if np.isfinite(p_one) else np.nan
    return dict(n=n, rmspe_bench=rb, rmspe_model=rm, ratio=ratio, stat=float(stat), p_value=float(pval))


def summarize_gate1(errors_df, primary_horizons=(3, 6)):
    """Compute Gate 1 primary contrast table and full contrast summary across subperiods."""
    df = errors_df.copy()
    df['origin_date'] = pd.to_datetime(df['origin_date'])
    periods = {
        'historical': (df['origin_date'] >= '2009-01-01') & (df['origin_date'] <= '2017-12-01'),
        'early_2009_10': (df['origin_date'] >= '2009-01-01') & (df['origin_date'] <= '2010-12-01'),
        'late_2011_17': (df['origin_date'] >= '2011-01-01') & (df['origin_date'] <= '2017-12-01'),
        'recent_2022plus': df['origin_date'] >= '2022-04-01',
    }
    contrasts = [
        ('Agg_vs_Macro', 'Macro', 'Agg', True),
        ('Own_vs_Macro', 'Macro', 'Own', True),
        ('Own_vs_Agg', 'Agg', 'Own', False),
        ('AggOwn_vs_Agg', 'Agg', 'Agg+Own', True),
    ]
    all_rows = []
    horizons = sorted(df['horizon'].unique())
    for sector in ALL_SECTORS:
        s_df = df[df['sector'] == sector]
        partition = 'two_way' if sector in PRIMARY_SECTORS else 'four_group'
        for cname, bench, model, nested in contrasts:
            for pname, pmask in periods.items():
                p_df = s_df[pmask.loc[s_df.index]]
                for h in horizons:
                    m = _pair_metrics(p_df, bench, model, int(h), nested=nested)
                    all_rows.append(dict(
                        partition=partition, sector=sector, contrast=cname,
                        benchmark=bench, model=model, test='CW_one_sided' if nested else 'DM_two_sided',
                        period=pname, horizon=int(h), **m,
                    ))
    all_table = pd.DataFrame(all_rows)
    # Build primary 4-cell Gate 1 decision table: Goods/Services x h in {3, 6} for Agg+Own vs Agg
    prim_rows = []
    for sector in PRIMARY_SECTORS:
        for h in primary_horizons:
            hist = all_table[
                (all_table['sector'] == sector)
                & (all_table['contrast'] == 'AggOwn_vs_Agg')
                & (all_table['period'] == 'historical')
                & (all_table['horizon'] == h)
            ].iloc[0]
            late = all_table[
                (all_table['sector'] == sector)
                & (all_table['contrast'] == 'AggOwn_vs_Agg')
                & (all_table['period'] == 'late_2011_17')
                & (all_table['horizon'] == h)
            ].iloc[0]
            rec = all_table[
                (all_table['sector'] == sector)
                & (all_table['contrast'] == 'AggOwn_vs_Agg')
                & (all_table['period'] == 'recent_2022plus')
                & (all_table['horizon'] == h)
            ].iloc[0]
            prim_rows.append(dict(
                sector=sector,
                horizon=int(h),
                n_hist=int(hist['n']),
                rmspe_agg=float(hist['rmspe_bench']),
                rmspe_agg_own=float(hist['rmspe_model']),
                ratio_hist=float(hist['ratio']),
                cw_stat=float(hist['stat']),
                cw_p=float(hist['p_value']),
                ratio_2011_17=float(late['ratio']),
                ratio_2022plus=float(rec['ratio']),
            ))
    primary = pd.DataFrame(prim_rows)
    primary['holm_p'] = holm_adjust(primary['cw_p'].to_numpy())
    verdicts = []
    for _, row in primary.iterrows():
        base_ok = (row['ratio_hist'] < 1.0) and (row['ratio_2011_17'] < 1.0) and (row['ratio_2022plus'] <= 1.05)
        if base_ok and row['holm_p'] < 0.05:
            verdicts.append('pass')
        elif base_ok and row['cw_p'] < 0.05:
            verdicts.append('suggestive')
        else:
            verdicts.append('null')
    primary['verdict'] = verdicts
    return primary, all_table
