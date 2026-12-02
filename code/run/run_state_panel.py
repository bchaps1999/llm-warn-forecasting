"""Run EXP-038 state-panel mechanism regressions: layoff breadth versus layoff scale.

Python extends existing WARN signal and panel libraries (DEC-032). Inputs: frozen
EXP-036 source manifest (notices, classifications, coverage limits) and dated SA
state CES Total Private + SA state LAUS unemployment CSV. Outputs: NEW folder under
output/tables/state_panel/<label>/ with results.csv, sample_audit.json, and
configuration.json. No network, API keys, or paid calls.
Usage: .venv/bin/python code/run/run_state_panel.py --source-manifest JSON --state-macro CSV --output NEW_DIR
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))

import argparse
import json
import subprocess
import numpy as np
import pandas as pd
import project
import state_panel
import warn_breadth
import warn_components
import warn_history
import warn_signals

COVID_START = pd.Timestamp('2020-01-01')
COVID_END = pd.Timestamp('2021-12-01')


def build_admissible_panel(notices, classified, limits, macro_sa, *, firm_col='firm_id_clean', include_sectors=False):
    """Build full admissible state-month panel (retaining zero-WARN months) merged with SA state macro."""
    months = pd.date_range('2006-01-01', '2026-09-01', freq='MS')
    states = sorted(set(notices['state'].dropna().unique()) & set(macro_sa['state'].unique()))
    grid = pd.MultiIndex.from_product([states, months], names=['state', 'date'])

    # Admissibility: inside state's reference span & active calendar year, outside asserted gaps,
    # and no unmasked amendment / unresolved scope / missing workers / invalid classification in the cell.
    src = classified[classified.state.isin(states) & classified.date.between(months[0], months[-1])].copy()
    use = src[~src.amendment & ~src.unresolved_scope].copy()
    bad_rows = use.assign(bad=use.workers.isna() | ~use.valid_class).groupby(['state', 'date']).bad.sum().reindex(grid, fill_value=0)
    unres = src.assign(u=src.amendment | src.unresolved_scope).groupby(['state', 'date']).u.sum().reindex(grid, fill_value=0)
    unavail_date = classified[classified.state.isin(states) & classified.date_role_missing & classified.reference_date.between(months[0], months[-1])].groupby(['state', 'reference_date']).size()
    unavail_date.index = unavail_date.index.set_names(['state', 'date'])
    unavail_date = unavail_date.reindex(grid, fill_value=0)

    available = pd.Series(True, index=grid)
    for a in limits['assertions']:
        mask = ((grid.get_level_values('state') == a['state'])
                & (grid.get_level_values('date').year >= a['start_year'])
                & (grid.get_level_values('date').year <= a['end_year']))
        available.loc[mask] = False

    inside_span = pd.Series(False, index=grid)
    active_year = pd.Series(False, index=grid)
    hist = classified[classified.state.isin(states) & classified.date.notna()]
    g_dates = grid.get_level_values('date')
    for st, grp in hist.groupby('state'):
        sm = grid.get_level_values('state') == st
        inside_span.loc[sm & (g_dates >= grp.date.min()) & (g_dates <= grp.date.max())] = True
        active_year.loc[sm & g_dates.year.isin(grp.date.dt.year.unique())] = True

    admissible = available & inside_span & active_year & bad_rows.eq(0) & unres.eq(0) & unavail_date.eq(0)

    # Aggregate breadth/scale on clean rows
    breadth = warn_breadth.state_month_breadth(
        use[use.workers.notna() & use.valid_class],
        firm_col=firm_col, worker_col='Aggregate', date_col='date', include_sectors=include_sectors,
    ).set_index(['state', 'date'])

    panel = pd.DataFrame(index=grid)
    panel['admissible'] = admissible
    for col in breadth.columns:
        panel[col] = breadth[col].reindex(grid)
    # Admissible months with no filings are genuine zero-WARN observations
    zero_mask = panel['admissible'] & panel['firms'].isna()
    for col in ('workers', 'firms', 'counties', 'notice_rows'):
        if col in panel.columns:
            panel.loc[zero_mask, col] = 0.0
    panel = panel[panel['admissible']].reset_index()
    panel['any_warn'] = (panel['firms'] > 0).astype(float)

    # Pivot SA state macro and compute monthly/forward changes cleanly on complete calendar per state
    piv = macro_sa.pivot(index=['state', 'date'], columns='series', values='value').reset_index()
    piv['date'] = pd.to_datetime(piv['date'])
    piv = piv.sort_values(['state', 'date'])
    macro_frames = []
    for st, grp in piv.groupby('state', sort=False):
        g = grp.set_index('date').reindex(pd.date_range('2000-01-01', '2026-10-01', freq='MS'))
        g['state'] = st
        g['ln_emp'] = np.log(g['ces_priv_sa'])
        g['d1_emp'] = 100.0 * g['ln_emp'].diff(1)
        g['d1_emp_l1'] = g['d1_emp'].shift(1)
        g['d1_ur'] = g['laus_ur_sa'].diff(1)
        g['d1_ur_l1'] = g['d1_ur'].shift(1)
        for h in (1, 3, 6, 12):
            g[f'y_emp_h{h}'] = 100.0 * (g['ln_emp'].shift(-h) - g['ln_emp'])
            g[f'y_ur_h{h}'] = g['laus_ur_sa'].shift(-h) - g['laus_ur_sa']
            g[f'target_date_h{h}'] = g.index + pd.DateOffset(months=h)
        macro_frames.append(g.reset_index(names='date'))
    macro_full = pd.concat(macro_frames, ignore_index=True)

    merged = panel.merge(macro_full, on=['state', 'date'], how='inner', validate='one_to_one')
    merged['ym'] = merged['date'].dt.strftime('%Y-%m')
    return merged


def _prepare_centered(df, cols):
    """Return copy with I * centered(col) and 1-SD standardized versions on positive-WARN rows."""
    out = df.copy()
    pos = out['any_warn'] == 1.0
    stds = {}
    for col in cols:
        valid = pos & out[col].notna()
        mu = float(out.loc[valid, col].mean())
        sd = float(out.loc[valid, col].std(ddof=1))
        stds[col] = sd
        out[col + '_c'] = np.where(pos, out[col] - mu, 0.0)
        # Keep missing when positive WARN lacks the measure (e.g., counties == 0)
        out.loc[pos & out[col].isna(), col + '_c'] = np.nan
    return out, stds


def run_specs(panel, *, period_label, lo, hi, firm_def='firm_id_clean', horizons=(3, 6), include_extras=False):
    rows = []
    sub = panel[panel['date'].between(pd.Timestamp(lo), pd.Timestamp(hi))].copy()
    sub = sub[~sub['date'].between(COVID_START, COVID_END)]
    pos = sub['any_warn'] == 1.0
    sub['ln_firms_e'] = np.where(pos & (sub['firms'] > 0), np.log(sub['firms'] / sub['ces_priv_sa']), np.nan)
    sub['ln_avgsize'] = np.where(pos & (sub['avg_size'] > 0), np.log(sub['avg_size']), np.nan)
    sub['ln_work_e'] = np.where(pos & (sub['workers'] > 0), np.log(sub['workers'] / sub['ces_priv_sa']), np.nan)
    sub['ln_inv_hhi'] = np.where(pos & (sub['eff_firms'] > 0), np.log(sub['eff_firms']), np.nan)
    sub['ln_counties'] = np.where(pos & (sub['counties'] > 0), np.log(sub['counties']), np.nan)
    if 'sector_breadth' in sub.columns:
        sub['ln_sec_b'] = np.where(pos & (sub['sector_breadth'] > 0), np.log(sub['sector_breadth']), np.nan)
    sub['asinh_firms_e'] = np.arcsinh(1000.0 * sub['firms'] / sub['ces_priv_sa'])
    sub['asinh_work_e'] = np.arcsinh(10.0 * sub['workers'] / sub['ces_priv_sa'])

    for outcome_name, y_prefix, lags in [
        ('ces_priv_sa', 'y_emp_h', ['d1_emp', 'd1_emp_l1']),
        ('laus_ur_sa', 'y_ur_h', ['d1_ur', 'd1_ur_l1']),
    ]:
        for h in horizons:
            y_col = f'{y_prefix}{h}'
            t_col = f'target_date_h{h}'
            # Exclude targets landing inside COVID window
            h_df = sub[~sub[t_col].between(COVID_START, COVID_END)].copy()
            h_df, stds = _prepare_centered(
                h_df,
                [c for c in ('ln_firms_e', 'ln_avgsize', 'ln_work_e', 'ln_inv_hhi', 'ln_counties', 'ln_sec_b') if c in h_df.columns],
            )
            dk_lag = max(h, 6)
            specs = [
                ('A_split', ['any_warn', 'ln_firms_e_c', 'ln_avgsize_c', *lags]),
                ('B_hhi', ['any_warn', 'ln_work_e_c', 'ln_inv_hhi_c', *lags]),
                ('C_counties', ['any_warn', 'ln_work_e_c', 'ln_counties_c', *lags]),
            ]
            if include_extras:
                if 'ln_sec_b_c' in h_df.columns:
                    specs.append(('D_sector_breadth', ['any_warn', 'ln_work_e_c', 'ln_sec_b_c', *lags]))
                specs.append(('E_asinh', ['asinh_firms_e', 'asinh_work_e', *lags]))
            for spec_name, regs in specs:
                res = state_panel.fit_twoway_fe(h_df, y_col, regs, 'state', 'ym', 'date', dk_lag=dk_lag)
                res['period'] = period_label
                res['firm_def'] = firm_def
                res['outcome'] = outcome_name
                res['horizon'] = h
                res['spec'] = spec_name
                res['sd_x'] = res['term'].map(lambda t: stds.get(t[:-2], np.nan) if t.endswith('_c') else (
                    float(h_df[t].std(ddof=1)) if t in h_df.columns else np.nan
                ))
                res['coef_1sd'] = res['coef'] * res['sd_x']
                rows.append(res)
    return pd.concat(rows, ignore_index=True)


def run_post2022_interaction(panel, horizons=(3, 6)):
    """Formal pooled 2006-2019 + 2022-2026 interaction test for post-2022 regime shift."""
    sub = panel[~panel['date'].between(COVID_START, COVID_END)].copy()
    pos = sub['any_warn'] == 1.0
    sub['post2022'] = (sub['date'] >= pd.Timestamp('2022-01-01')).astype(float)
    sub['ln_firms_e'] = np.where(pos & (sub['firms'] > 0), np.log(sub['firms'] / sub['ces_priv_sa']), np.nan)
    sub['ln_avgsize'] = np.where(pos & (sub['avg_size'] > 0), np.log(sub['avg_size']), np.nan)
    rows = []
    for outcome_name, y_prefix, lags in [
        ('ces_priv_sa', 'y_emp_h', ['d1_emp', 'd1_emp_l1']),
        ('laus_ur_sa', 'y_ur_h', ['d1_ur', 'd1_ur_l1']),
    ]:
        for h in horizons:
            y_col = f'{y_prefix}{h}'
            t_col = f'target_date_h{h}'
            h_df = sub[~sub[t_col].between(COVID_START, COVID_END)].copy()
            h_df, _ = _prepare_centered(h_df, ['ln_firms_e', 'ln_avgsize'])
            h_df['any_warn_x_post'] = h_df['any_warn'] * h_df['post2022']
            h_df['ln_firms_e_x_post'] = h_df['ln_firms_e_c'] * h_df['post2022']
            h_df['ln_avgsize_x_post'] = h_df['ln_avgsize_c'] * h_df['post2022']
            regs = ['any_warn', 'ln_firms_e_c', 'ln_avgsize_c',
                    'any_warn_x_post', 'ln_firms_e_x_post', 'ln_avgsize_x_post', *lags]
            res = state_panel.fit_twoway_fe(h_df, y_col, regs, 'state', 'ym', 'date', dk_lag=max(h, 6))
            res['period'] = 'pooled_interaction'
            res['firm_def'] = 'firm_id_clean'
            res['outcome'] = outcome_name
            res['horizon'] = h
            res['spec'] = 'A_split_x_post2022'
            res['sd_x'] = np.nan
            res['coef_1sd'] = np.nan
            rows.append(res)
    return pd.concat(rows, ignore_index=True)


def run_quarterly_check(panel):
    """Zero-minimal quarterly state panel sensitivity (2006Q1-2019Q4 & 2022Q1-2026Q2)."""
    df = panel[~panel['date'].between(COVID_START, COVID_END)].copy()
    df['qtr'] = df['date'].dt.to_period('Q')
    # Require all 3 admissible months in quarter
    q_cnt = df.groupby(['state', 'qtr']).size()
    full_q = q_cnt[q_cnt == 3].index
    df = df.set_index(['state', 'qtr']).loc[full_q].reset_index()
    q = df.groupby(['state', 'qtr'], sort=False).agg(
        workers=('workers', 'sum'),
        firms=('firms', 'sum'),
        ces_priv_sa=('ces_priv_sa', 'last'),
        laus_ur_sa=('laus_ur_sa', 'last'),
        date=('date', 'max'),
    ).reset_index().sort_values(['state', 'qtr'])
    q['q_str'] = q['qtr'].astype(str)
    # Build 1-quarter and 2-quarter forward changes
    out_frames = []
    for st, grp in q.groupby('state', sort=False):
        g = grp.set_index('qtr').reindex(pd.period_range('2006Q1', '2026Q3', freq='Q'))
        g['state'] = st
        g['ln_emp'] = np.log(g['ces_priv_sa'])
        g['d1_emp'] = 100.0 * g['ln_emp'].diff(1)
        g['d1_ur'] = g['laus_ur_sa'].diff(1)
        for hq in (1, 2):
            g[f'y_emp_hq{hq}'] = 100.0 * (g['ln_emp'].shift(-hq) - g['ln_emp'])
            g[f'y_ur_hq{hq}'] = g['laus_ur_sa'].shift(-hq) - g['laus_ur_sa']
        out_frames.append(g.reset_index(names='qtr'))
    qf = pd.concat(out_frames, ignore_index=True)
    qf = qf[qf['workers'].notna() & qf['ces_priv_sa'].notna()].copy()
    qf['any_warn'] = (qf['firms'] > 0).astype(float)
    pos = qf['any_warn'] == 1.0
    qf['ln_firms_e'] = np.where(pos, np.log(qf['firms'] / qf['ces_priv_sa']), np.nan)
    qf['ln_avgsize'] = np.where(pos & (qf['workers'] > 0), np.log(qf['workers'] / qf['firms']), np.nan)
    rows = []
    for plabel, qlo, qhi in [('2006-2019_quarterly', '2006Q1', '2019Q2'), ('2022-2026_quarterly', '2022Q1', '2026Q1')]:
        sub = qf[(qf['qtr'] >= pd.Period(qlo, 'Q')) & (qf['qtr'] <= pd.Period(qhi, 'Q'))].copy()
        sub, stds = _prepare_centered(sub, ['ln_firms_e', 'ln_avgsize'])
        for outcome_name, y_prefix, lag_col in [('ces_priv_sa', 'y_emp_hq', 'd1_emp'), ('laus_ur_sa', 'y_ur_hq', 'd1_ur')]:
            for hq in (1, 2):
                res = state_panel.fit_twoway_fe(
                    sub, f'{y_prefix}{hq}', ['any_warn', 'ln_firms_e_c', 'ln_avgsize_c', lag_col],
                    'state', 'q_str', 'date', dk_lag=max(hq * 3, 6),
                )
                res['period'] = plabel
                res['firm_def'] = 'firm_id_clean'
                res['outcome'] = outcome_name
                res['horizon'] = hq * 3
                res['spec'] = 'A_split_quarterly'
                res['sd_x'] = res['term'].map(lambda t: stds.get(t[:-2], np.nan) if t.endswith('_c') else np.nan)
                res['coef_1sd'] = res['coef'] * res['sd_x']
                rows.append(res)
    return pd.concat(rows, ignore_index=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--source-manifest', required=True)
    parser.add_argument('--state-macro', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()

    out = project.path(args.output)
    if out.exists():
        raise FileExistsError('Output directory must be new')

    manifest_path = project.path(args.source_manifest)
    manifest = json.loads(manifest_path.read_text())
    macro_path = project.path(args.state_macro)
    paths = {k: project.path(manifest['sources'][k]['path']) for k in ('notices', 'predictions', 'coverage_limits')}
    for k, p in paths.items():
        if warn_signals.digest(p) != manifest['sources'][k]['sha256']:
            raise ValueError(f'Source hash mismatch: {k}')

    raw = pd.read_csv(paths['notices'], low_memory=False, dtype={'dedupe_key': str})
    keep = warn_components.universe_mask(raw, 'non_warn')
    notices = warn_history.prepare_notices(raw[keep])
    predictions = pd.read_csv(paths['predictions'], dtype=str, keep_default_na=False)
    predictions = predictions[predictions.id.isin(set(notices.dedupe_key))]
    classified, _ = warn_signals.classify_workers(notices, predictions)
    classified['firm_id_clean'] = classified['employer_name'].map(warn_breadth.firm_id_clean)
    limits = json.loads(paths['coverage_limits'].read_text())
    macro_sa = pd.read_csv(macro_path)

    primary_panel = build_admissible_panel(notices, classified, limits, macro_sa,
                                           firm_col='firm_id_clean', include_sectors=True)
    audit = {}
    for plabel, lo, hi in [('2006-2019', '2006-01-01', '2019-12-01'), ('2022-2026', '2022-01-01', '2026-09-01')]:
        s = primary_panel[primary_panel['date'].between(pd.Timestamp(lo), pd.Timestamp(hi))]
        audit[plabel] = dict(
            admissible_cells=int(len(s)),
            states=int(s['state'].nunique()),
            zero_warn_cells=int((s['any_warn'] == 0).sum()),
            zero_warn_share=float((s['any_warn'] == 0).mean()),
            positive_warn_cells=int((s['any_warn'] == 1).sum()),
        )

    all_results = [
        run_specs(primary_panel, period_label='2006-2019', lo='2006-01-01', hi='2019-12-01',
                  firm_def='firm_id_clean', horizons=(1, 3, 6, 12), include_extras=True),
        run_specs(primary_panel, period_label='2022-2026', lo='2022-01-01', hi='2026-09-01',
                  firm_def='firm_id_clean', horizons=(1, 3, 6, 12), include_extras=True),
        run_post2022_interaction(primary_panel, horizons=(3, 6)),
        run_quarterly_check(primary_panel),
    ]

    # Entity-definition sensitivities (employer_key and normalized_name)
    for alt_col in ('employer_key', 'normalized_name'):
        alt_panel = build_admissible_panel(notices, classified, limits, macro_sa,
                                           firm_col=alt_col, include_sectors=False)
        for plabel, lo, hi in [('2006-2019', '2006-01-01', '2019-12-01'), ('2022-2026', '2022-01-01', '2026-09-01')]:
            all_results.append(run_specs(alt_panel, period_label=plabel, lo=lo, hi=hi,
                                         firm_def=alt_col, horizons=(3, 6), include_extras=False))

    results = pd.concat(all_results, ignore_index=True)
    out.mkdir(parents=True)
    results.to_csv(out / 'results.csv', index=False)
    (out / 'sample_audit.json').write_text(json.dumps(audit, indent=2) + '\n')
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=project.root(), text=True).strip()
    config = dict(
        code_commit=commit,
        source_manifest=dict(path=str(manifest_path.relative_to(project.root())), sha256=warn_signals.digest(manifest_path)),
        state_macro=dict(path=str(macro_path.relative_to(project.root())), sha256=warn_signals.digest(macro_path)),
        universe='non_warn',
        covid_mask='2020-01..2021-12 excluded from predictors and targets',
        rows_saved=int(len(results)),
    )
    (out / 'configuration.json').write_text(json.dumps(config, indent=2) + '\n')
    print(json.dumps(dict(audit=audit, rows_saved=len(results)), indent=2))


if __name__ == '__main__':
    main()
