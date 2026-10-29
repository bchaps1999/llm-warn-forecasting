"""Build and plot descriptive WARN-hat series for headline, T/NT and closure/layoff components.

Python extends the existing classification allocation (warn_signals) and the
count-scale hat (warn_reconstruction). Inputs: frozen warn-live export, complete
notice predictions, the EXP-033 state-year coverage table and register comparison,
and K&L's published factor file. Each component gets its own full-sample hat on a
fixed state panel (DEC-029): sum_s exp(mean_s + sd_s*loading_s*F_t) from logged
positive state-month worker counts. These are descriptive, use future data, and
are never forecast inputs. Outputs (new folders, never overwritten): panels.csv,
series.csv, parameters.csv, diagnostics.json in --table-output; PNG/PDF charts in
--figure-output. No network access, API keys or paid model calls.
Usage: .venv/bin/python code/explore/plot_hat_components.py --notices CSV.gz --predictions CSV --coverage DIR --kl-factor CSV --start 2006-01 --end 2026-09 --table-output NEW --figure-output NEW
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import subprocess
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import project
import warn_reconstruction
import warn_signals as signals

SCOPES = ('workforce_region', 'multi_site')
LONG = ('TotalWARN', 'Aggregate', 'Tradable', 'Nontradable', 'Tradable_hard', 'Nontradable_hard')
LABELLED = ('TotalWARN', 'Closure', 'MassLayoff')
SECTORAL = {'Aggregate', 'Tradable', 'Nontradable', 'Tradable_hard', 'Nontradable_hard'}


def select_panels(coverage, start_year, end_year, threshold):
    """Fixed panels: every-year headline presence, no known gap; labelled subset (DEC-029)."""
    cells = pd.read_csv(coverage / 'state_year_coverage.csv')
    cells = cells[(cells.date_axis == 'notification_reference') & cells.year.between(start_year, end_year)]
    register = pd.read_csv(coverage / 'register_comparison.csv')
    gap = register[register.known_source_gap.astype(str).eq('True') & register.year.between(start_year, end_year)]
    present = cells[cells.headline_notices > 0].groupby('state')
    years = end_year - start_year + 1
    long = sorted(s for s, g in present if g.year.nunique() == years and s not in set(gap.state))
    share = cells[cells.state.isin(long)].groupby('state').typed_share.min()
    labelled = sorted(s for s in long if share[s] >= threshold)
    return long, labelled


def notice_frame(notices, predictions):
    """Allocate expected/hard sector workers and keep headline notices with resolved scope."""
    frame, audit = signals.classify_workers(notices, predictions)
    for name, members in (('Tradable_hard', signals.TRADABLE),
                          ('Nontradable_hard', [s for s in signals.CES_CODES if s not in signals.TRADABLE])):
        frame[name] = frame[['hard_' + s for s in members]].sum(axis=1, min_count=len(members))
    frame['Closure'] = frame.workers.where(frame.layoff_type.eq('closure'), 0.0)
    frame['MassLayoff'] = frame.workers.where(frame.layoff_type.eq('mass_layoff'), 0.0)
    headline = frame.headline_excluded.fillna('').eq('')
    keep = headline & ~frame.unresolved_scope & frame.date.notna()
    audit.update(headline_rows=int(headline.sum()), kept_rows=int(keep.sum()),
                 dropped_unresolved_scope=int((headline & frame.unresolved_scope).sum()),
                 dropped_undated=int((headline & ~frame.unresolved_scope & frame.date.isna()).sum()))
    return frame[keep].copy(), audit


def state_month_panel(frame, component, states, months):
    """Sum workers by state-month; cells with missing workers, failed classes or unknown type are missing."""
    x = frame[frame.state.isin(states) & frame.date.isin(months)].copy()
    bad = x.workers.isna()
    if component in SECTORAL:
        bad |= ~x.valid_class
    if component in ('Closure', 'MassLayoff'):
        bad |= ~x.layoff_type.isin(['closure', 'mass_layoff'])
    x['bad'] = bad
    grouped = x.groupby(['date', 'state'])
    total = grouped[component].sum().unstack('state')
    flagged = grouped.bad.any().unstack('state')
    grid = pd.DataFrame(0.0, index=pd.Index(months, name='month'), columns=pd.Index(states, name='state'))
    grid.update(total.reindex(index=months, columns=states))
    return grid.mask(flagged.reindex(index=months, columns=states).fillna(False).astype(bool)), int(bad.sum())


def fit_component(panel):
    """Fit the EXP-028 count index with the raw panel total as sign anchor."""
    anchor = panel.sum(axis=1, min_count=1)
    factor, hat, diagnostics = warn_reconstruction.fit_count_index(panel, anchor)
    return factor, hat, anchor, diagnostics


def additivity(parts, whole):
    """Summarise the ratio of summed component hats to their reference hat."""
    ratio = (sum(parts) / whole).dropna()
    return dict(median=float(ratio.median()), p05=float(ratio.quantile(.05)), p95=float(ratio.quantile(.95)))


def change_correlation(a, b):
    """Correlation of first differences over common months."""
    joined = pd.concat([a.diff(), b.diff()], axis=1).dropna()
    return float(joined.corr().iloc[0, 1])


def load_kl(path, months):
    kl = pd.read_csv(path)
    kl.index = pd.to_datetime(kl.month, format='%Y-%m')
    return kl.WARN_hat.reindex(months)


def plot(series, kl, panels, figure_dir, label):
    """Three log-scale panels: headline, tradable split, closure split; titles list informative states."""
    get = lambda panel, comp, col='hat': series[(series.panel == panel) & (series.component == comp)].set_index('month')[col]
    fig, axes = plt.subplots(3, 1, figsize=(11, 12), sharex=True)
    ax = axes[0]
    ax.plot(get('long', 'TotalWARN', 'raw_total'), color='0.75', lw=0.8, label='Raw panel total (NSA)')
    ax.plot(get('long', 'TotalWARN'), color='black', lw=1.6, label='Headline WARN-hat (this panel)')
    ax.plot(kl, color='tab:red', lw=1.1, ls='--', label="K&L published WARN_hat (28 states, 2025-11 vintage)")
    ax.set_title(f"Headline WARN layoffs: {len(panels['long'])}-state panel ({', '.join(panels['long'])})"
                 + panels['long_note'], fontsize=10)
    ax = axes[1]
    ax.plot(get('long', 'Aggregate'), color='black', lw=1.4, label='CES-sector aggregate hat')
    ax.plot(get('long', 'Tradable'), color='tab:blue', lw=1.4, label='Tradable hat')
    ax.plot(get('long', 'Nontradable'), color='tab:orange', lw=1.4, label='Nontradable hat')
    ax.plot(get('long', 'Tradable') + get('long', 'Nontradable'), color='0.5', lw=0.8, ls=':', label='Tradable + Nontradable hats')
    ax.set_title('Tradable / nontradable split (expected workers from classifier probabilities)', fontsize=10)
    ax = axes[2]
    ax.plot(get('labelled', 'TotalWARN'), color='black', lw=1.4, label='Headline hat, labelled panel')
    ax.plot(get('labelled', 'Closure'), color='tab:purple', lw=1.4, label='Closure hat')
    ax.plot(get('labelled', 'MassLayoff'), color='tab:green', lw=1.4, label='Mass-layoff hat')
    ax.set_title(f"Closure / mass-layoff split: {len(panels['labelled'])}-state labelled panel ({', '.join(panels['labelled'])})"
                 + panels['labelled_note'], fontsize=10)
    for ax in axes:
        ax.set_yscale('log'); ax.set_ylabel('workers per month (log scale)', fontsize=8)
        ax.axvspan(pd.Timestamp('2007-12-01'), pd.Timestamp('2009-06-01'), color='0.9', zorder=0)
        ax.axvspan(pd.Timestamp('2020-02-01'), pd.Timestamp('2020-04-01'), color='0.9', zorder=0)
        ax.legend(fontsize=7, loc='upper right'); ax.grid(alpha=0.3, lw=0.5)
        ax.set_xlim(series.month.min(), series.month.max())
    fig.text(0.01, 0.005, 'WARN-hat: seasonally adjusted common component, sum over panel states of exp(mean + sd x loading x factor); '
             'full-sample fit, descriptive only. Shading: NBER recessions. ' + label, fontsize=7)
    fig.tight_layout(rect=(0, 0.015, 1, 1))
    for ext in ('png', 'pdf'):
        fig.savefig(figure_dir / f'hat_components.{ext}', dpi=200)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ('--notices', '--predictions', '--coverage', '--kl-factor', '--table-output', '--figure-output'):
        parser.add_argument(name, required=True)
    parser.add_argument('--start', default='2006-01')
    parser.add_argument('--end', default='2026-09')
    parser.add_argument('--label-threshold', type=float, default=0.9)
    args = parser.parse_args()
    table_dir, figure_dir = project.path(args.table_output), project.path(args.figure_output)
    if table_dir.exists() or figure_dir.exists():
        raise SystemExit('Refusing to overwrite existing output folders')
    months = pd.date_range(args.start, args.end, freq='MS')
    long, labelled = select_panels(project.path(args.coverage), months[0].year, months[-1].year, args.label_threshold)
    panels = dict(long=long, labelled=labelled)
    notices = pd.read_csv(project.path(args.notices), low_memory=False, dtype={'dedupe_key': str})
    predictions = pd.read_csv(project.path(args.predictions), dtype=str, keep_default_na=False)
    if len(predictions) != len(notices):
        raise ValueError('Complete predictions required')
    frame, audit = notice_frame(notices, predictions)
    rows, params, diags, cell_panels = [], [], {}, []
    for panel_name, components in (('long', LONG), ('labelled', LABELLED)):
        for component in components:
            panel, bad_notices = state_month_panel(frame, component, panels[panel_name], months)
            factor, hat, anchor, d = fit_component(panel)
            key = f'{panel_name}:{component}'
            diags[key] = dict(states=panels[panel_name], bad_notices=bad_notices,
                              positive_cells=int(panel.gt(0).sum().sum()), zero_cells=int(panel.eq(0).sum().sum()),
                              missing_cells=int(panel.isna().sum().sum()), converged=d['converged'],
                              iterations=d['iterations'], ar=d['ar'], informative_states=d['informative_state_count'],
                              anchor_correlation=d['anchor_correlation'], hat_change_vs_raw_change=change_correlation(hat, anchor))
            rows.append(pd.DataFrame(dict(month=months, panel=panel_name, component=component, factor=factor.to_numpy(),
                                          hat=hat.to_numpy(), raw_total=anchor.to_numpy(),
                                          states_observed=panel.notna().sum(axis=1).to_numpy())))
            p = pd.DataFrame(d['reconstruction']['states']).T.rename_axis('state').reset_index()
            params.append(p.assign(panel=panel_name, component=component))
            cell_panels.append(panel.stack(future_stack=True).rename('workers').reset_index()
                               .assign(panel=panel_name, component=component))
    series = pd.concat(rows, ignore_index=True)
    cells = pd.concat(cell_panels, ignore_index=True).pivot_table(
        index=['panel', 'month', 'state'], columns='component', values='workers', dropna=False)
    accounting = {}
    for name, panel_name, parts, whole in (('tnt_expected', 'long', ['Tradable', 'Nontradable'], 'Aggregate'),
                                           ('tnt_hard', 'long', ['Tradable_hard', 'Nontradable_hard'], 'Aggregate'),
                                           ('closure_layoff', 'labelled', ['Closure', 'MassLayoff'], 'TotalWARN')):
        c = cells.loc[panel_name, parts + [whole]].dropna()
        accounting[name] = dict(cells=len(c), max_abs_gap=float((c[parts].sum(axis=1) - c[whole]).abs().max()))
    get = lambda panel, comp: series[(series.panel == panel) & (series.component == comp)].set_index('month').hat
    kl = load_kl(project.path(args.kl_factor), months)
    head = get('long', 'TotalWARN')
    overlap = pd.concat([head, kl], axis=1).dropna()
    checks = dict(
        accounting=accounting,
        additivity_tnt_expected=additivity([get('long', 'Tradable'), get('long', 'Nontradable')], get('long', 'Aggregate')),
        additivity_tnt_hard=additivity([get('long', 'Tradable_hard'), get('long', 'Nontradable_hard')], get('long', 'Aggregate')),
        additivity_closure=additivity([get('labelled', 'Closure'), get('labelled', 'MassLayoff')], get('labelled', 'TotalWARN')),
        tradable_expected_vs_hard_change_corr=change_correlation(get('long', 'Tradable'), get('long', 'Tradable_hard')),
        kl_overlap_months=len(overlap), kl_level_corr=float(overlap.corr().iloc[0, 1]),
        kl_change_corr=change_correlation(head.loc[overlap.index], kl.loc[overlap.index]))
    table_dir.mkdir(parents=True); figure_dir.mkdir(parents=True)
    series.to_csv(table_dir / 'series.csv', index=False)
    params_frame = pd.concat(params, ignore_index=True)
    params_frame.to_csv(table_dir / 'parameters.csv', index=False)
    pd.concat(cell_panels, ignore_index=True).to_csv(table_dir / 'panels.csv', index=False)
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=project.root(), text=True).strip()
    out = dict(code_commit=commit, args=vars(args), panels=panels, audit=audit, fits=diags, checks=checks)
    (table_dir / 'diagnostics.json').write_text(json.dumps(out, indent=2, default=float) + '\n')
    titles = {}
    for name in ('long', 'labelled'):
        used = set(params_frame.state[(params_frame.panel == name) & (params_frame.component == 'TotalWARN')])
        dropped = [s for s in panels[name] if s not in used]
        titles[name] = [s for s in panels[name] if s in used]
        titles[name + '_note'] = f"\n{', '.join(dropped)} also selected but uninformative (no worker counts reported)" if dropped else ''
    plot(series, kl, titles, figure_dir, f'Window {args.start} to {args.end}.')
    print(json.dumps(dict(panels=panels, checks=checks,
                          fits={k: {f: v[f] for f in ('converged', 'iterations', 'ar', 'missing_cells', 'bad_notices')}
                                for k, v in diags.items()}), indent=2, default=float))


if __name__ == '__main__':
    main()
