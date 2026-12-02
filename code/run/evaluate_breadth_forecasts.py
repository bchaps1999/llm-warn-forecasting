"""Evaluate EXP-039 national breadth-vs-scale forecasts (Family A, Family B, encompassing, flows).

Inputs: forecast_errors.csv under output/tables/forecasts/<run_label>/.
Outputs: breadth_primary.csv, breadth_all_models.csv, breadth_flows.csv, and
breadth_loyo.csv in the same run folder. Computes two-sided DM/HLN for non-nested
Family A (Firm vs Agg), one-sided asymptotic and moving-block-bootstrap Clark-West
for nested Family B (Agg+Firm vs Agg) and encompassing (Agg+Firm vs Firm), Holm
adjustments across 4 primary cells per family, and subperiod ratios. No network or paid calls.
Usage: .venv/bin/python code/run/evaluate_breadth_forecasts.py --run_label LABEL [--boot-draws 2000]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))

import argparse
import numpy as np
import pandas as pd
from scipy import stats
import forecast_tests
import project

OUTCOMES = [
    ('ur_ssur', 'error_ur', 'pred_ur'),
    ('ur_var', 'error_ur_var', 'pred_ur_var'),
    ('d_uspriv', 'error_d_uspriv', 'pred_d_uspriv'),
    ('ln_find', 'error_ln_find', 'pred_ln_find'),
    ('ln_sep', 'error_ln_sep', 'pred_ln_sep'),
]


def holm_adjust(pvals):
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


def bootstrap_cw_pvalue(e_bench, e_model, f_bench, f_model, h, *, draws=2000, seed=39):
    """Centered moving-block bootstrap p-value for one-sided Clark-West statistic."""
    e_b = np.asarray(e_bench, dtype=float)
    e_m = np.asarray(e_model, dtype=float)
    f_b = np.asarray(f_bench, dtype=float)
    f_m = np.asarray(f_model, dtype=float)
    cw_vec = e_b ** 2 - (e_m ** 2 - (f_b - f_m) ** 2)
    valid = np.isfinite(cw_vec)
    cw_vec = cw_vec[valid]
    n = len(cw_vec)
    if n < 15:
        return np.nan
    stat_obs, _ = forecast_tests.clark_west(e_b[valid], e_m[valid], f_b[valid], f_m[valid], h)
    if not np.isfinite(stat_obs):
        return np.nan
    centered = cw_vec - cw_vec.mean()
    blk = max(h + 1, 6)
    n_blk = int(np.ceil(n / blk))
    rng = np.random.default_rng(seed + h)
    starts = rng.integers(0, n - blk + 1, size=(draws, n_blk))
    idx = (starts[:, :, None] + np.arange(blk)[None, None, :]).reshape(draws, -1)[:, :n]
    samples = centered[idx]
    means = samples.mean(axis=1)
    # Studentize each bootstrap draw by its own Bartlett HAC SE
    x = samples - means[:, None]
    lrv = np.mean(x * x, axis=1)
    for lag in range(1, h + 1):
        if lag < n:
            w = 1.0 - lag / (h + 1.0)
            lrv += 2.0 * w * np.mean(x[:, lag:] * x[:, :-lag], axis=1)
    good = lrv > 0
    if good.sum() < 50:
        return np.nan
    t_boot = means[good] / np.sqrt(lrv[good] / n)
    return float((1 + np.sum(t_boot >= stat_obs)) / (good.sum() + 1))


def pair_stats(df, bench, model, outcome, e_col, p_col, h, *, nested=False, boot_draws=2000):
    sub = df[df['horizon'] == h]
    b = sub[sub['model'] == bench].set_index('origin_date')[[e_col, p_col]]
    m = sub[sub['model'] == model].set_index('origin_date')[[e_col, p_col]]
    joined = b.join(m, lsuffix='_b', rsuffix='_m', how='inner').dropna()
    n = len(joined)
    if n < 10:
        return dict(n=n, rmspe_b=np.nan, rmspe_m=np.nan, ratio=np.nan,
                    stat=np.nan, p_asym=np.nan, p_boot=np.nan)
    eb, em = joined[e_col + '_b'].to_numpy(), joined[e_col + '_m'].to_numpy()
    fb, fm = joined[p_col + '_b'].to_numpy(), joined[p_col + '_m'].to_numpy()
    dates = pd.DatetimeIndex(joined.index)
    rb = float(np.sqrt(np.mean(eb ** 2)))
    rm = float(np.sqrt(np.mean(em ** 2)))
    ratio = rm / rb if rb > 0 else np.nan
    if nested:
        stat, p_one = forecast_tests.clark_west(eb, em, fb, fm, h, dates=dates)
        p_boot = bootstrap_cw_pvalue(eb, em, fb, fm, h, draws=boot_draws)
        return dict(n=n, rmspe_b=rb, rmspe_m=rm, ratio=ratio,
                    stat=float(stat), p_asym=float(p_one), p_boot=p_boot)
    stat, p_one = forecast_tests.dm_hln(eb, em, h, dates=dates)
    p_two = float(2.0 * stats.t.sf(abs(stat), df=n - 1)) if np.isfinite(stat) else np.nan
    return dict(n=n, rmspe_b=rb, rmspe_m=rm, ratio=ratio,
                stat=float(stat), p_asym=p_two, p_boot=np.nan)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--run_label', required=True)
    parser.add_argument('--boot-draws', type=int, default=2000)
    args = parser.parse_args()

    folder = project.output('tables', 'forecasts', args.run_label)
    df = pd.read_csv(folder / 'forecast_errors.csv', parse_dates=['origin_date', 'target_date'])
    df['year'] = df['origin_date'].dt.year
    hist = df[df['origin_date'] <= pd.Timestamp('2017-12-01')].copy()
    early = hist[hist['year'] <= 2010]
    late = hist[hist['year'] >= 2011]
    recent = df[df['origin_date'] >= pd.Timestamp('2022-04-01')].copy()

    # 1. Primary Family A (Firm vs Agg, non-nested), Family B (Agg+Firm vs Agg, nested), Encompassing (Agg+Firm vs Firm)
    primary_rows = []
    contrasts = [
        ('FamilyA_Firm_vs_Agg', 'CountHat_Change', 'FirmHat_Change', False),
        ('FamilyB_AggFirm_vs_Agg', 'CountHat_Change', 'CountHat_Change_Firm', True),
        ('Encompassing_AggFirm_vs_Firm', 'FirmHat_Change', 'CountHat_Change_Firm', True),
        ('Firm_vs_Baseline', 'Baseline', 'FirmHat_Change', True),
        ('Agg_vs_Baseline', 'Baseline', 'CountHat_Change', True),
        ('Firm_vs_KL', 'KL_ArchivedWARN', 'FirmHat_Change', False),
    ]
    for family, bench, model, nested in contrasts:
        for outcome, e_col, p_col in [('ur_ssur', 'error_ur', 'pred_ur'), ('d_uspriv', 'error_d_uspriv', 'pred_d_uspriv')]:
            for h in (3, 6, 12):
                st = pair_stats(hist, bench, model, outcome, e_col, p_col, h, nested=nested, boot_draws=args.boot_draws)
                st_e = pair_stats(early, bench, model, outcome, e_col, p_col, h, nested=nested, boot_draws=200)
                st_l = pair_stats(late, bench, model, outcome, e_col, p_col, h, nested=nested, boot_draws=200)
                st_r = pair_stats(recent, bench, model, outcome, e_col, p_col, h, nested=nested, boot_draws=200)
                primary_rows.append(dict(
                    family=family, benchmark=bench, model=model, test='CW' if nested else 'DM_2sided',
                    outcome=outcome, horizon=h, n_hist=st['n'],
                    rmspe_bench=st['rmspe_b'], rmspe_model=st['rmspe_m'], ratio_hist=st['ratio'],
                    stat=st['stat'], p_asym=st['p_asym'], p_boot=st['p_boot'],
                    ratio_2009_10=st_e['ratio'], ratio_2011_17=st_l['ratio'], ratio_2022plus=st_r['ratio'],
                ))
    primary = pd.DataFrame(primary_rows)
    # Apply Holm across the 4 primary cells (ur_ssur, d_uspriv x h=3,6) within Family A and Family B
    primary['p_holm_4'] = np.nan
    for fam, pcol in [('FamilyA_Firm_vs_Agg', 'p_asym'), ('FamilyB_AggFirm_vs_Agg', 'p_boot')]:
        mask = (primary['family'] == fam) & (primary['horizon'].isin([3, 6]))
        if mask.sum() == 4 and primary.loc[mask, pcol].notna().all():
            primary.loc[mask, 'p_holm_4'] = holm_adjust(primary.loc[mask, pcol].to_numpy())
    primary.to_csv(folder / 'breadth_primary.csv', index=False)

    # 2. All single-predictor breadth models vs Baseline and vs Agg (historical & recent)
    models_all = [m for m in [
        'KL_ArchivedWARN', 'CountHat_Change', 'FirmHat_Change', 'CountHat_Change_Firm',
        'EffFirmHat_Change', 'CountyHat_Change', 'SectorBreadthHat_Change', 'AvgSizeHat_Change',
    ] if m in set(df['model'])]
    all_rows = []
    for plabel, sub_df in [('historical', hist), ('2011-2017', late), ('recent', recent)]:
        for outcome, e_col, p_col in OUTCOMES:
            if e_col not in sub_df.columns:
                continue
            for h in (3, 6, 12):
                for m in models_all:
                    vs_b = pair_stats(sub_df, 'Baseline', m, outcome, e_col, p_col, h, nested=False, boot_draws=100)
                    vs_a = pair_stats(sub_df, 'CountHat_Change', m, outcome, e_col, p_col, h, nested=False, boot_draws=100)
                    all_rows.append(dict(
                        period=plabel, outcome=outcome, horizon=h, model=m, n=vs_b['n'],
                        rmspe=vs_b['rmspe_m'], ratio_vs_baseline=vs_b['ratio'], ratio_vs_agg=vs_a['ratio'],
                        dm_stat_vs_agg=vs_a['stat'], dm_p2_vs_agg=vs_a['p_asym'],
                    ))
    all_df = pd.DataFrame(all_rows)
    all_df.to_csv(folder / 'breadth_all_models.csv', index=False)

    # 3. Direct labor-flow mechanism table (ln_find, ln_sep)
    flows = all_df[all_df['outcome'].isin(['ln_find', 'ln_sep'])].copy()
    flows.to_csv(folder / 'breadth_flows.csv', index=False)

    # 4. Leave-one-year-out (LOYO) stability for Firm vs Agg on historical ur_ssur & d_uspriv
    loyo_rows = []
    for drop_yr in sorted(hist['year'].unique()):
        sub = hist[hist['year'] != drop_yr]
        for outcome, e_col, p_col in [('ur_ssur', 'error_ur', 'pred_ur'), ('d_uspriv', 'error_d_uspriv', 'pred_d_uspriv')]:
            for h in (3, 6):
                st = pair_stats(sub, 'CountHat_Change', 'FirmHat_Change', outcome, e_col, p_col, h, nested=False)
                loyo_rows.append(dict(dropped_year=int(drop_yr), outcome=outcome, horizon=h,
                                      n=st['n'], ratio_firm_vs_agg=st['ratio'], dm_p2=st['p_asym']))
    pd.DataFrame(loyo_rows).to_csv(folder / 'breadth_loyo.csv', index=False)
    print(f'Wrote EXP-039 evaluation tables to {folder}')


if __name__ == '__main__':
    main()
