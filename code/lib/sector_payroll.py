"""Origin-truncated sector WARN-hats and sector-level CES payroll VAR forecasts.

Python extends the EXP-036 count-hat and rolling VAR(2) forecasting pipeline
(code/lib/forecast_pipeline.py, code/lib/warn_reconstruction.py).
Inputs: prepared notice frames with probability vectors, origin-rebuilt monthly
rates and used notice rows, frozen macro levels, and national SA sector CES
payroll levels. Outputs: conserved state-month sector worker panels (2-way
Goods/Services, 4-way EXP-024 groups, and 10-way BLS CES supersectors),
origin-fitted count-hats, sector-level VAR(2) forecasts in either log growth
(g_sector) or monthly job changes in thousands (d_emp), Gate 1 tables, and
bottom-up aggregate payroll comparison tables.
No files, network, API keys, or paid calls.
"""
import json
import numpy as np
import pandas as pd
import forecast_pipeline as pipeline
import forecast_tests
import warn_reconstruction
from vacancies import GROUPS
from var_model import excluded_row_mask, fit_bvar_minnesota, fit_var, forecast_var

PERSISTENT_PRIOR = {'ln_find': 1.0, 'ln_sep': 1.0, 'ln_uic': 1.0}

GOODS_CODES = ['21', '23', '31-33']
SERVICES_CODES = [
    '22', '42', '44-45', '48-49', '51', '52', '53', '54', '55', '56',
    '61', '62', '71', '72', '81',
]
TWO_WAY = {'Goods': GOODS_CODES, 'Services': SERVICES_CODES}
FOUR_GROUP = GROUPS
TEN_WAY = {
    'Mining and Logging': ['21'],
    'Construction': ['23'],
    'Manufacturing': ['31-33'],
    'Trade, Transportation, and Utilities': ['22', '42', '44-45', '48-49'],
    'Information': ['51'],
    'Financial Activities': ['52', '53'],
    'Professional and Business Services': ['54', '55', '56'],
    'Private Education and Health Services': ['61', '62'],
    'Leisure and Hospitality': ['71', '72'],
    'Other Services': ['81'],
}
TEN_WAY_CES_COL = {
    'Mining and Logging': 'USMINE',
    'Construction': 'USCONS',
    'Manufacturing': 'MANEMP',
    'Trade, Transportation, and Utilities': 'USTPU',
    'Information': 'USINFO',
    'Financial Activities': 'USFIRE',
    'Professional and Business Services': 'USPBS',
    'Private Education and Health Services': 'USEHS',
    'Leisure and Hospitality': 'USLAH',
    'Other Services': 'USSERV',
}
PARTITION_DEFS = {
    'two_way': TWO_WAY,
    'four_group': FOUR_GROUP,
    'ten_way': TEN_WAY,
}
PRIMARY_SECTORS = ('Goods', 'Services')
EXPLORATORY_SECTORS = tuple(FOUR_GROUP.keys())
ALL_SECTORS = PRIMARY_SECTORS + EXPLORATORY_SECTORS
BASE_MACRO = ['ln_find', 'ln_sep', 'd_ln_ur', 'ln_uic']
COVID_START = pipeline.COVID_START
COVID_END = pipeline.COVID_END


def partition_sectors(partitions=('two_way', 'four_group')):
    """Return ordered list of (partition, sector_name) pairs for the requested partitions."""
    pairs = []
    for part in partitions:
        if part not in PARTITION_DEFS:
            raise ValueError(f'Unknown partition: {part}')
        for name in PARTITION_DEFS[part]:
            pairs.append((part, name))
    return pairs


def ces_column(sector):
    """Map a sector name (or 'USPRIV') to its column in sector_ces_monthly.csv."""
    if sector == 'USPRIV':
        return 'USPRIV'
    return TEN_WAY_CES_COL.get(sector, sector)


def attach_sector_workers(frame, partitions=('two_way', 'four_group')):
    """Add expected worker columns for requested partitions and verify conservation vs Aggregate."""
    out = frame.copy()
    probs = out['probabilities'].map(json.loads)
    valid = out['workers'].notna() & out['valid_class']
    for part in partitions:
        mapping = PARTITION_DEFS[part]
        for name, codes in mapping.items():
            if name not in out.columns:
                out[name] = [w * sum(p[c] for c in codes) for w, p in zip(out['workers'], probs)]
        total = out.loc[valid, list(mapping)].sum(axis=1)
        np.testing.assert_allclose(total, out.loc[valid, 'Aggregate'], atol=1e-6, equal_nan=True)
    return out


def sector_worker_panels(rates, use, states, start, end, partitions=('two_way', 'four_group')):
    """Build conserved state-month worker panels for Aggregate and requested partition sectors."""
    aggregate = rates[rates['sector'] == 'Aggregate'].set_index(['state', 'date'])['workers']
    selected = use[use['workers'].notna() & use['valid_class']]
    unique_sectors = list(dict.fromkeys(name for _, name in partition_sectors(partitions)))
    sums = selected.groupby(['state', 'date'])[unique_sectors].sum().reindex(aggregate.index, fill_value=0.0)
    sums.loc[aggregate.isna()] = np.nan
    for part in partitions:
        cols = list(PARTITION_DEFS[part])
        np.testing.assert_allclose(
            sums[cols].sum(axis=1, min_count=len(cols)),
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
    for col in unique_sectors:
        grid = sums[col].unstack('state').reindex(index=months, columns=states)
        grid.loc[covid] = np.nan
        panels[col] = grid
    return panels


def fit_sector_hats(panels):
    """Fit origin-truncated count-hats for Aggregate and all sectors in panels."""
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


def _fit_target_var(frame, models, ok, horizons, e_prev, target_mode, partition, sector, origin, bvar_models=None, bvar_lam=0.2):
    """Fit OLS or Minnesota-BVAR(2) models for one target series and return forecast rows and diagnostics."""
    bvar_set = set(bvar_models or ())
    rows, failures, fit_rows, roots, conds = [], {}, {}, {}, {}
    for model, cols in models.items():
        if model == 'Trailing12m':
            valid_t = frame['target'][ok].dropna()
            if len(valid_t) < 12:
                failures[model] = 'Too few observations for Trailing12m'
                continue
            mean_val = float(valid_t.iloc[-12:].mean())
            d_emp = np.full(max(horizons) + 1, mean_val) if target_mode == 'd_emp' else None
            if target_mode == 'g_sector':
                g_hat = np.full(max(horizons) + 1, mean_val)
                levels = e_prev * np.exp(np.cumsum(g_hat) / 100.0)
                d_emp = np.diff(np.r_[e_prev, levels])
            else:
                levels = e_prev + np.cumsum(d_emp)
                prev_levels = np.r_[e_prev, levels[:-1]]
                g_hat = np.where((levels > 0) & (prev_levels > 0), 100.0 * np.log(levels / prev_levels), np.nan)
            fit_rows[model] = 12
            roots[model] = 0.0
            conds[model] = 1.0
            for h in horizons:
                rows.append(dict(
                    partition=partition, sector=sector,
                    origin_date=str(origin.date()),
                    target_date=str((origin + pd.DateOffset(months=h)).date()),
                    horizon=int(h), model=model, origin_emp_thousands=e_prev,
                    pred_g_sector=float(g_hat[h]), pred_d_emp=float(d_emp[h]),
                ))
            continue
        if not set(cols) <= set(frame.columns):
            failures[model] = 'Missing feature column'
            continue
        x = frame[cols]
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
            if model in bvar_set:
                coefs, _ = fit_bvar_minnesota(x, lags=2, row_ok=ok, lam=bvar_lam, prior_mean_lag1=PERSISTENT_PRIOR)
            else:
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
            if target_mode == 'g_sector':
                g_hat = z['target'].to_numpy()
                levels = e_prev * np.exp(np.cumsum(g_hat) / 100.0)
                d_emp = np.diff(np.r_[e_prev, levels])
            else:
                d_emp = z['target'].to_numpy()
                levels = e_prev + np.cumsum(d_emp)
                prev_levels = np.r_[e_prev, levels[:-1]]
                g_hat = np.where((levels > 0) & (prev_levels > 0), 100.0 * np.log(levels / prev_levels), np.nan)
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
    return rows, dict(
        var_rows=fit_rows,
        var_spectral_radius=roots,
        var_scaled_condition=conds,
        model_failures=failures,
    )


def run_sector_origin(
    panels,
    macro,
    sector_ces,
    origin,
    horizons,
    window_months=137,
    partitions=('two_way', 'four_group'),
    target_mode='g_sector',
    include_direct=False,
    include_agg_own=True,
    include_benchmarks=False,
    bvar_lam=0.2,
):
    """Fit sector hats and rolling VAR(2) forecasts strictly through origin - 1 month."""
    if target_mode not in ('g_sector', 'd_emp'):
        raise ValueError(f'Unknown target_mode: {target_mode}')
    origin = pd.Timestamp(origin)
    end = origin - pd.offsets.MonthBegin(1)
    if panels['Aggregate'].index.max() > end:
        raise ValueError('WARN panel contains observations at or after origin')
    if window_months < 24:
        raise ValueError('At least 24 training months required')

    hats, fit_diag = fit_sector_hats(panels)
    current_macro = macro.loc[:end]
    current_ces = sector_ces.loc[:end]
    base_macro = pipeline.macro_features(current_macro)[BASE_MACRO].reindex(hats.index)
    win_start = end - pd.DateOffset(months=window_months - 1)
    rows = []
    sector_diag = {}

    for part, sector in partition_sectors(partitions):
        ces_col = ces_column(sector)
        lvl = current_ces[ces_col]
        target_s = (100.0 * np.log(lvl).diff()) if target_mode == 'g_sector' else lvl.diff()
        frame = base_macro.copy()
        frame['target'] = target_s.reindex(hats.index)
        if 'AggregateHatChange' in hats.columns:
            frame['AggHatChange'] = hats['AggregateHatChange']
        own_col = f'{sector}HatChange'
        if own_col in hats.columns:
            frame['OwnHatChange'] = hats[own_col]
        data = frame.loc[win_start:end]
        if len(data) != window_months:
            raise ValueError(f'Insufficient calendar history for rolling window at {origin.date()}')
        ok = excluded_row_mask(data.index, COVID_START, COVID_END, 3)
        models = {
            'Macro': BASE_MACRO + ['target'],
            'Agg': BASE_MACRO + ['target', 'AggHatChange'],
            'Own': BASE_MACRO + ['target', 'OwnHatChange'],
        }
        bvar_models = []
        if include_agg_own:
            models['Agg+Own'] = BASE_MACRO + ['target', 'AggHatChange', 'OwnHatChange']
        if include_benchmarks:
            models['BVAR_Macro'] = BASE_MACRO + ['target']
            models['BVAR_Agg'] = BASE_MACRO + ['target', 'AggHatChange']
            models['BVAR_Own'] = BASE_MACRO + ['target', 'OwnHatChange']
            bvar_models = ['BVAR_Macro', 'BVAR_Agg', 'BVAR_Own']
            models['ARUIC_Macro'] = ['ln_uic', 'target']
            models['ARUIC_Agg'] = ['ln_uic', 'target', 'AggHatChange']
            models['ARUIC_Own'] = ['ln_uic', 'target', 'OwnHatChange']
            models['Trailing12m'] = ['target']
        e_prev = float(lvl.iloc[-1])
        s_rows, s_diag = _fit_target_var(
            data, models, ok, horizons, e_prev, target_mode, part, sector, origin,
            bvar_models=bvar_models, bvar_lam=bvar_lam,
        )
        rows.extend(s_rows)
        sector_diag[f'{part}:{sector}'] = s_diag

    if include_direct:
        lvl = current_ces['USPRIV']
        target_s = (100.0 * np.log(lvl).diff()) if target_mode == 'g_sector' else lvl.diff()
        frame = base_macro.copy()
        frame['target'] = target_s.reindex(hats.index)
        if 'AggregateHatChange' in hats.columns:
            frame['AggHatChange'] = hats['AggregateHatChange']
        data = frame.loc[win_start:end]
        ok = excluded_row_mask(data.index, COVID_START, COVID_END, 3)
        models = {
            'Macro': BASE_MACRO + ['target'],
            'Agg': BASE_MACRO + ['target', 'AggHatChange'],
        }
        bvar_models = []
        if include_benchmarks:
            models['BVAR_Macro'] = BASE_MACRO + ['target']
            models['BVAR_Agg'] = BASE_MACRO + ['target', 'AggHatChange']
            bvar_models = ['BVAR_Macro', 'BVAR_Agg']
            models['ARUIC_Macro'] = ['ln_uic', 'target']
            models['ARUIC_Agg'] = ['ln_uic', 'target', 'AggHatChange']
            models['Trailing12m'] = ['target']
        d_rows, d_diag = _fit_target_var(
            data, models, ok, horizons, float(lvl.iloc[-1]), target_mode, 'direct', 'USPRIV', origin,
            bvar_models=bvar_models, bvar_lam=bvar_lam,
        )
        rows.extend(d_rows)
        sector_diag['direct:USPRIV'] = d_diag

    diag = dict(
        origin_date=str(origin.date()),
        cutoff=str(end.date()),
        target_mode=target_mode,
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
    for sector in df['sector'].unique():
        s = sector_ces[ces_column(sector)]
        actuals.append(pd.DataFrame(dict(
            sector=sector,
            target_date=s.index,
            act_g_sector=(100.0 * np.log(s).diff()).to_numpy(),
            act_d_emp=s.diff().to_numpy(),
        )))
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


def _pair_metrics(df, bench, model, h, *, nested=True, err_col='error_g_sector', pred_col='pred_g_sector'):
    sub = df[df['horizon'] == h]
    b = sub[sub['model'] == bench].set_index('origin_date')[[err_col, pred_col]]
    m = sub[sub['model'] == model].set_index('origin_date')[[err_col, pred_col]]
    joined = b.join(m, lsuffix='_b', rsuffix='_m', how='inner').dropna()
    n = len(joined)
    if n < 5:
        return dict(n=n, rmspe_bench=np.nan, rmspe_model=np.nan, ratio=np.nan, stat=np.nan, p_value=np.nan)
    eb = joined[err_col + '_b'].to_numpy()
    em = joined[err_col + '_m'].to_numpy()
    fb = joined[pred_col + '_b'].to_numpy()
    fm = joined[pred_col + '_m'].to_numpy()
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
    df = errors_df[errors_df['partition'].isin(('two_way', 'four_group'))].copy()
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
        if s_df.empty:
            continue
        partition = 'two_way' if sector in PRIMARY_SECTORS else 'four_group'
        for cname, bench, model, nested in contrasts:
            if model not in s_df['model'].unique():
                continue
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
    prim_rows = []
    for sector in PRIMARY_SECTORS:
        for h in primary_horizons:
            sel = all_table[
                (all_table['sector'] == sector)
                & (all_table['contrast'] == 'AggOwn_vs_Agg')
                & (all_table['horizon'] == h)
            ]
            if sel.empty:
                continue
            hist = sel[sel['period'] == 'historical'].iloc[0]
            late = sel[sel['period'] == 'late_2011_17'].iloc[0]
            rec = sel[sel['period'] == 'recent_2022plus'].iloc[0]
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
    if not primary.empty:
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


def summarize_bottomup(errors_df):
    """Aggregate sector job-change forecasts by partition and compare against Direct_Agg."""
    df = errors_df.copy()
    df['origin_date'] = pd.to_datetime(df['origin_date'])
    df['target_date'] = pd.to_datetime(df['target_date'])
    expected_counts = {part: len(cols) for part, cols in PARTITION_DEFS.items()}
    expected_counts['direct'] = 1
    agg = df.groupby(['partition', 'model', 'origin_date', 'target_date', 'horizon'], as_index=False).agg(
        pred_d_uspriv=('pred_d_emp', 'sum'),
        act_d_uspriv=('act_d_emp', 'sum'),
        n_sectors=('sector', 'nunique'),
    )
    complete = agg['n_sectors'] == agg['partition'].map(expected_counts)
    agg = agg[complete].copy()
    agg['model_name'] = agg['partition'] + '_' + agg['model']
    agg['error'] = agg['act_d_uspriv'] - agg['pred_d_uspriv']

    periods = {
        'historical': (agg['origin_date'] >= '2009-01-01') & (agg['origin_date'] <= '2017-12-01'),
        'early_2009_10': (agg['origin_date'] >= '2009-01-01') & (agg['origin_date'] <= '2010-12-01'),
        'late_2011_17': (agg['origin_date'] >= '2011-01-01') & (agg['origin_date'] <= '2017-12-01'),
        'recent_2022plus': agg['origin_date'] >= '2022-04-01',
    }
    rows = []
    horizons = sorted(agg['horizon'].unique())
    bench_name = 'direct_Agg'
    for pname, pmask in periods.items():
        p_df = agg[pmask]
        for h in horizons:
            sh = p_df[p_df['horizon'] == h]
            b = sh[sh['model_name'] == bench_name].set_index('origin_date')['error']
            if b.empty:
                continue
            for mname in sorted(sh['model_name'].unique()):
                m = sh[sh['model_name'] == mname].set_index('origin_date')['error']
                joined = pd.concat([b.rename('b'), m.rename('m')], axis=1).dropna()
                n = len(joined)
                if n < 5:
                    continue
                eb, em = joined['b'].to_numpy(), joined['m'].to_numpy()
                rb = float(np.sqrt(np.mean(eb ** 2)))
                rm = float(np.sqrt(np.mean(em ** 2)))
                ratio = rm / rb if rb > 0 else np.nan
                if mname == bench_name:
                    stat, p2 = 0.0, 1.0
                else:
                    stat, p1 = forecast_tests.dm_hln(eb, em, int(h), dates=pd.DatetimeIndex(joined.index))
                    p2 = float(2.0 * min(p1, 1.0 - p1)) if np.isfinite(p1) else np.nan
                rows.append(dict(
                    period=pname,
                    horizon=int(h),
                    model=mname,
                    benchmark=bench_name,
                    n=n,
                    rmspe_bench=rb,
                    rmspe_model=rm,
                    ratio_vs_direct_agg=ratio,
                    dm_stat=float(stat),
                    dm_p_two_sided=p2,
                ))
    return pd.DataFrame(rows), agg
