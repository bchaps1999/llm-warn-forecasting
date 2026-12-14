"""Build the revised paper's figures, LaTeX tables and cited numbers from saved outputs.

Reads only saved results: no forecasts, factor fits, model calls or network access.
Python because it reads the Python forecasting outputs and reuses two notice-universe
helpers (`warn_components.universe_mask`, `warn_history.prepare_notices`) for the
sample counts.

Inputs (repository-relative paths):
  output/tables/forecasts/<forecast-run>/{evaluation,absolute_rmspe,component_evaluation,
      component_primary,forecast_errors}.csv, configuration.json, origins/ragged_*.json
  --supplementary (own hat vs K&L comparisons CSV, DM), --scores (classification benchmark scores JSON), --hat-series (descriptive hat series CSV,
      with parameters.csv and diagnostics.json in the same folder)
  the run configuration's macro snapshot and notice export (persistence and sample checks)
Outputs (NEW folders; refuses to overwrite):
  output/figures/paper/<label>/*.{pdf,png}
  output/tables/paper/<label>/*.csv, *.tex (booktabs tabular fragments), paper_numbers.json
paper_numbers.json lists every cited number with value, source, selector and rounding; after
writing, each value is re-resolved from its source file and must match (self-check).

Usage: .venv/bin/python code/run/make_paper_figures.py --forecast-run RUN --scores PATH --hat-series PATH --supplementary PATH --label LABEL
"""
# hygiene: long-file one entry point builds every paper figure, table and the self-checked number file from the same loaded sources
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))

import argparse
import hashlib
import json
import math
import time
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # batch figures; never initialize a GUI backend
import matplotlib.pyplot as plt

import project
import paper_bottomup as bu

# Okabe-Ito colours, fixed per model across all figures.
COLORS = {'Baseline': '#7F7F7F', 'persistence': '#4D4D4D', 'KL_ArchivedWARN': '#CC79A7',
          'CountHat_Change': '#0072B2', 'CountHat_Change_T': '#E69F00', 'Nontradable': '#009E73'}
LABELS = {'Baseline': 'Macro-only VAR', 'persistence': 'Persistence (no change)',
          'KL_ArchivedWARN': 'K&L archived WARN-hat', 'CountHat_Change': 'Our WARN-hat',
          'CountHat_Change_T': 'Our WARN-hat + tradable hat'}
OUTCOMES = {'ur_ssur': 'Unemployment rate', 'd_uspriv': 'Private payroll change'}
# Period names differ between files: evaluation.csv uses '2008-2017' for the historical origins.
PERIODS = {'historical': dict(evaluation='2008-2017', label='2009-2017 origins', origins=(None, '2017-12-01')),
           '2022+': dict(evaluation='2022+', label='2022-2026 origins', origins=('2022-01-01', None))}
TABLE_HORIZONS = (1, 3, 6, 12)
KL_HORIZONS = (3, 6, 12)
FORECAST_MODELS = ('KL_ArchivedWARN', 'CountHat_Change', 'CountHat_Change_T')
LEVELS = {'NAICS': 'NAICS sector', 'CES': 'CES sector', 'TNT': 'Tradable / nontradable'}
HAT_COMPONENTS = ('Aggregate', 'Tradable', 'Nontradable')
RECESSIONS = (('2001-03-01', '2001-11-01'), ('2007-12-01', '2009-06-01'), ('2020-02-01', '2020-04-01'))
PLACEBO_LABEL = '999 random employer-level tradable reassignments'
BENCHMARK_LABEL = '1,152 K&L-labelled notices matched to warn-live (exposed benchmark, not a clean holdout)'
RATIO, PVAL, ACC, SHARE, COUNT = dict(digits=3), dict(digits=3), dict(digits=3), dict(digits=3), dict(digits=0)
WIDTH = 6.5


# ---------------------------------------------------------------- number registry and self-check

def rel(path):
    """Repository-relative string for a path (absolute string outside the repository)."""
    path = pathlib.Path(path)
    try:
        return path.resolve().relative_to(project.root()).as_posix()
    except ValueError:
        return str(path)


def scalar(value):
    """Plain JSON scalar from numpy/pandas values."""
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError('Cited value is not finite')
        return value
    return value


class Numbers:
    """Every cited number with its source file, selector and display rounding."""

    def __init__(self):
        self.entries = {}

    def cite(self, key, value, source, selector, rounding):
        if key in self.entries:
            raise KeyError(f'Duplicate cited number {key}')
        value = scalar(value)
        self.entries[key] = dict(value=value, source=rel(source), selector=selector, rounding=rounding)
        return value


def csv_sel(where, column):
    return dict(kind='csv', where={k: scalar(v) for k, v in where.items()}, column=column)


def agg_sel(where, column, agg):
    return dict(kind='csv_agg', where={k: scalar(v) for k, v in where.items()}, column=column, agg=agg)


def json_sel(*path):
    return dict(kind='json', path=list(path))


def ratio_sel(num_source, num, den_source, den):
    return dict(kind='ratio', num=dict(source=rel(num_source), selector=num), den=dict(source=rel(den_source), selector=den))


def filter_rows(frame, where):
    mask = pd.Series(True, index=frame.index)
    for column, value in where.items():
        mask &= frame[column] == value
    return frame[mask]


def select_row(frame, where):
    """The unique row matching every column = value condition."""
    rows = filter_rows(frame, where)
    if len(rows) != 1:
        raise LookupError(f'{where}: {len(rows)} matching rows, expected 1')
    return rows.iloc[0]


def json_walk(obj, path):
    """Follow keys, list indices and {'match': {...}} steps (unique list element)."""
    for step in path:
        if isinstance(step, dict):
            hits = [item for item in obj if all(item.get(k) == v for k, v in step['match'].items())]
            if len(hits) != 1:
                raise LookupError(f'{step}: {len(hits)} matching elements, expected 1')
            obj = hits[0]
        else:
            obj = obj[step]
    return obj


def load_source(source, cache):
    if source not in cache:
        path = project.path(source) if not pathlib.Path(source).is_absolute() else pathlib.Path(source)
        cache[source] = json.loads(path.read_text()) if path.suffix == '.json' else pd.read_csv(path)
    return cache[source]


def resolve(source, selector, cache):
    """Re-read a cited value from its source file."""
    kind = selector['kind']
    if kind == 'ratio':
        return (resolve(selector['num']['source'], selector['num']['selector'], cache)
                / resolve(selector['den']['source'], selector['den']['selector'], cache))
    data = load_source(source, cache)
    if kind == 'json':
        return scalar(json_walk(data, selector['path']))
    if kind == 'json_len':
        return len(json_walk(data, selector['path']))
    if kind == 'csv':
        return scalar(select_row(data, selector['where'])[selector['column']])
    if kind == 'csv_agg':
        values = filter_rows(data, selector['where'])[selector['column']]
        return scalar(dict(min=values.min, median=values.median, max=values.max, count=values.count,
                           sum=values.sum, nunique=values.nunique)[selector['agg']]())
    raise ValueError(f'Unknown selector kind {kind}')


def same(a, b):
    if isinstance(a, (bool, str)) or isinstance(b, (bool, str)) or a is None or b is None:
        return a == b
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-15)


def check_numbers(entries, cache=None):
    """Problems where a cited value differs from its freshly resolved source value."""
    cache = {} if cache is None else cache
    problems = []
    for key, entry in entries.items():
        try:
            found = resolve(entry['source'], entry['selector'], cache)
        except (LookupError, KeyError, OSError) as error:
            problems.append(f'{key}: {error}')
            continue
        if not same(entry['value'], found):
            problems.append(f'{key}: cited {entry["value"]!r}, source {found!r}')
    return problems


def assert_close(a, b, what, tol=1e-9):
    if not math.isclose(float(a), float(b), rel_tol=tol, abs_tol=tol):
        raise AssertionError(f'Inconsistent saved outputs: {what}: {a!r} vs {b!r}')


# ---------------------------------------------------------------- LaTeX writer

def tex_escape(text):
    out = str(text)
    for a, b in (('\\', r'\textbackslash{}'), ('&', r'\&'), ('%', r'\%'), ('_', r'\_'), ('#', r'\#'), ('$', r'\$')):
        out = out.replace(a, b)
    return out


def fmt(value, digits):
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return '--'
    if isinstance(value, (bool, np.bool_)):
        return 'yes' if value else 'no'
    if isinstance(value, str):
        return value
    return f'{int(round(value)):,}' if digits == 0 else f'{value:.{digits}f}'


def latex_table(frame, digits, align=None, header=None):
    """Booktabs tabular fragment; `digits` maps numeric columns to decimals (text columns verbatim, escaped).

    `header`, if given, is raw LaTeX for the column-heading row (one entry per column).
    """
    align = align or ''.join('l' if c not in digits else 'r' for c in frame.columns)
    heads = header if header is not None else [tex_escape(c) for c in frame.columns]
    if len(heads) != len(frame.columns):
        raise ValueError('One header per column required')
    lines = [rf'\begin{{tabular}}{{{align}}}', r'\toprule', ' & '.join(heads) + r' \\', r'\midrule']
    for _, row in frame.iterrows():
        cells = [fmt(row[c], digits[c]) if c in digits else tex_escape(row[c]) for c in frame.columns]
        lines.append(' & '.join(cells) + r' \\')
    lines += [r'\bottomrule', r'\end{tabular}', '']
    return '\n'.join(lines)


# ---------------------------------------------------------------- classification (section 1)

def classification_tables(scores, source, nums):
    """Accuracy by level, T/NT confusion with row shares, recall/precision and class balance."""
    diag = ['benchmark_diagnostics', 'diagnostics']
    rows = []
    for level, label in LEVELS.items():
        m = ['metrics', dict(match=dict(level=level))]
        d = diag + [dict(match=dict(level=level))]
        boot = d + ['bootstrap', 'intervals']
        key = f'classification.{level}'
        if json_walk(scores, d + ['metrics', 'n']) != json_walk(scores, m + ['n']):
            raise AssertionError(f'{level}: metrics and diagnostics n differ')
        cell = lambda name, path, rounding: nums.cite(f'{key}.{name}', json_walk(scores, path), source, json_sel(*path), rounding)
        rows.append({'Level': label,
                     'Notices': cell('n', m + ['n'], COUNT),
                     'Accuracy': cell('notice_accuracy', m + ['accuracy'], ACC),
                     'Interval low': cell('notice_accuracy_lo', boot + ['notice_accuracy', 'lower'], ACC),
                     'Interval high': cell('notice_accuracy_hi', boot + ['notice_accuracy', 'upper'], ACC),
                     'Worker-weighted': cell('worker_accuracy', m + ['worker_accuracy'], ACC),
                     'Worker low': cell('worker_accuracy_lo', boot + ['worker_accuracy', 'lower'], ACC),
                     'Worker high': cell('worker_accuracy_hi', boot + ['worker_accuracy', 'upper'], ACC),
                     'Macro F1': cell('macro_f1', m + ['macro_f1'], ACC)})
        cell('workers', m + ['workers'], COUNT)
        cell('bootstrap_groups', boot[:-1] + ['groups'], COUNT)
        cell('bootstrap_replicates', boot[:-1] + ['replicates'], COUNT)
    accuracy = pd.DataFrame(rows)

    tnt = diag + [dict(match=dict(level='TNT'))]
    confusion = json_walk(scores, tnt + ['confusion'])
    balance = {b['category']: b for b in json_walk(scores, tnt + ['class_balance'])}
    classes = ('T', 'NT')
    conf_rows, class_rows = [], []
    for actual in classes:
        total_n = sum(c['n'] for c in confusion if c['actual'] == actual)
        total_w = sum(c['workers'] for c in confusion if c['actual'] == actual)
        if total_n != balance[actual]['actual_n'] or not math.isclose(total_w, balance[actual]['actual_workers']):
            raise AssertionError(f'T/NT confusion rows do not add to class balance for {actual}')
        row = {'Actual': actual}
        for predicted in classes:
            path = tnt + ['confusion', dict(match=dict(actual=actual, predicted=predicted))]
            den = tnt + ['class_balance', dict(match=dict(category=actual))]
            k = f'classification.TNT.confusion.{actual}_{predicted}'
            row[f'Predicted {predicted}'] = nums.cite(k + '.n', json_walk(scores, path + ['n']), source, json_sel(*path, 'n'), COUNT)
            row[f'Row % {predicted}'] = 100 * nums.cite(k + '.row_share', json_walk(scores, path + ['n']) / balance[actual]['actual_n'], source,
                                                         ratio_sel(source, json_sel(*path, 'n'), source, json_sel(*den, 'actual_n')), SHARE)
            nums.cite(k + '.workers', json_walk(scores, path + ['workers']), source, json_sel(*path, 'workers'), COUNT)
        conf_rows.append(row)
        diag_path = tnt + ['confusion', dict(match=dict(actual=actual, predicted=actual))]
        own = tnt + ['class_balance', dict(match=dict(category=actual))]
        b = balance[actual]
        hit = next(c for c in confusion if c['actual'] == actual and c['predicted'] == actual)
        k = f'classification.TNT.{actual}'
        cite = lambda name, value, path, rounding=SHARE: nums.cite(f'{k}.{name}', value, source, path, rounding)
        class_rows.append({
            'Class': actual,
            'Recall': cite('recall', hit['n'] / b['actual_n'], ratio_sel(source, json_sel(*diag_path, 'n'), source, json_sel(*own, 'actual_n'))),
            'Worker recall': cite('worker_recall', hit['workers'] / b['actual_workers'],
                                  ratio_sel(source, json_sel(*diag_path, 'workers'), source, json_sel(*own, 'actual_workers'))),
            'Precision': cite('precision', hit['n'] / b['predicted_n'], ratio_sel(source, json_sel(*diag_path, 'n'), source, json_sel(*own, 'predicted_n'))),
            'Actual share': cite('actual_share', b['actual_share'], json_sel(*own, 'actual_share')),
            'Predicted share': cite('predicted_share', b['predicted_share'], json_sel(*own, 'predicted_share')),
            'Actual worker share': cite('actual_worker_share', b['actual_worker_share'], json_sel(*own, 'actual_worker_share')),
            'Predicted worker share': cite('predicted_worker_share', b['predicted_worker_share'], json_sel(*own, 'predicted_worker_share'))})
    return accuracy, pd.DataFrame(conf_rows), pd.DataFrame(class_rows)


def figure_classification(accuracy, confusion):
    fig, (a, b) = plt.subplots(1, 2, figsize=(WIDTH, 2.5), gridspec_kw=dict(width_ratios=[1.5, 1]))
    y = np.arange(len(accuracy))[::-1]
    for offset, (col, lo, hi, marker, label) in zip((0.12, -0.12), (('Accuracy', 'Interval low', 'Interval high', 'o', 'Notice'),
                                                                    ('Worker-weighted', 'Worker low', 'Worker high', 's', 'Worker-weighted'))):
        a.errorbar(accuracy[col], y + offset, xerr=[accuracy[col] - accuracy[lo], accuracy[hi] - accuracy[col]], fmt=marker,
                   color='#0072B2' if marker == 'o' else '#E69F00', capsize=2, ms=4, lw=1, label=label)
    a.set_yticks(y, accuracy.Level)
    a.set_xlim(0.5, 1.0)
    a.set_xlabel('Accuracy (employer-group bootstrap interval)')
    a.legend(frameon=False, loc='upper right', fontsize=7)
    a.set_title('(a) Accuracy by level', loc='left')
    counts = confusion[['Predicted T', 'Predicted NT']].to_numpy(float)
    shares = confusion[['Row % T', 'Row % NT']].to_numpy(float)
    b.imshow(shares, cmap='Blues', vmin=0, vmax=100)
    for i in range(2):
        for j in range(2):
            b.text(j, i, f'{int(counts[i, j]):,}\n{shares[i, j]:.1f}%', ha='center', va='center', fontsize=8,
                   color='white' if shares[i, j] > 60 else 'black')
    b.set_xticks([0, 1], ['Tradable', 'Nontradable'])
    b.set_yticks([0, 1], ['Tradable', 'Nontradable'])
    b.set_xlabel('Predicted')
    b.set_ylabel('K&L label')
    b.set_title('(b) Tradable/nontradable', loc='left')
    for spine in b.spines.values():
        spine.set_visible(False)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- descriptive hat series (section 2)

def hat_series(series, parameters, diagnostics, sources, nums):
    long = series[(series.panel == 'long') & series.component.isin(HAT_COMPONENTS)].copy()
    long['month'] = pd.to_datetime(long.month)
    states = sorted(parameters[(parameters.panel == 'long') & (parameters.component == 'Aggregate')].state)
    for component in HAT_COMPONENTS:
        fitted = sorted(parameters[(parameters.panel == 'long') & (parameters.component == component)].state)
        if fitted != states:
            raise AssertionError(f'{component} hat uses different states from Aggregate')
    nums.cite('hat_series.fitted_states', len(states), sources['parameters'], agg_sel(dict(panel='long', component='Aggregate'), 'state', 'count'), COUNT)
    nums.cite('hat_series.selected_states', len(diagnostics['panels']['long']), sources['diagnostics'], dict(kind='json_len', path=['panels', 'long']), COUNT)
    agg = dict(panel='long', component='Aggregate')
    nums.cite('hat_series.states_observed_min', long[long.component == 'Aggregate'].states_observed.min(), sources['series'], agg_sel(agg, 'states_observed', 'min'), COUNT)
    nums.cite('hat_series.states_observed_max', long[long.component == 'Aggregate'].states_observed.max(), sources['series'], agg_sel(agg, 'states_observed', 'max'), COUNT)
    nums.cite('hat_series.first_month', long.month.min().strftime('%Y-%m-%d'), sources['series'], agg_sel(agg, 'month', 'min'), dict(text=True))
    nums.cite('hat_series.last_month', long.month.max().strftime('%Y-%m-%d'), sources['series'], agg_sel(agg, 'month', 'max'), dict(text=True))
    return long, states


def figure_hat_series(long, states, selected):
    fig, ax = plt.subplots(figsize=(WIDTH, 2.8))
    lo, hi = long.month.min(), long.month.max()
    for start, end in RECESSIONS:
        s, e = max(pd.Timestamp(start), lo), min(pd.Timestamp(end), hi)
        if s < e:
            ax.axvspan(s, e, color='#D9D9D9', lw=0, zorder=0)
    names = {'Aggregate': ('Aggregate (CES private sectors)', COLORS['CountHat_Change']),
             'Tradable': ('Tradable', COLORS['CountHat_Change_T']), 'Nontradable': ('Nontradable', COLORS['Nontradable'])}
    for component in HAT_COMPONENTS:
        d = long[long.component == component].sort_values('month')
        ax.plot(d.month, d.hat, color=names[component][1], lw=1.2, label=names[component][0])
    ax.set_yscale('log')
    ax.set_ylabel('WARN-hat (workers per month, log scale)')
    ax.set_xlim(lo, hi)
    ax.set_title(f'Full-sample descriptive fit, not forecast inputs; {len(states)} states with worker counts '
                 f'({selected} selected). Shading: NBER recessions.', loc='left', fontsize=6.5, color='#4D4D4D')
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=3, frameon=False, fontsize=7)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    return fig


# ---------------------------------------------------------------- forecasts (sections 3-5)

def persistence_check(errors, macro, evaluation, absolute):
    """Recompute persistence RMSPE and effective n on the own-hat target set; must match saved files."""
    rows = []
    last_ur = macro.UNRATE
    last_pay = macro.USPRIV.diff()
    for period, spec in PERIODS.items():
        lo, hi = spec['origins']
        d = errors
        if lo:
            d = d[d.origin_date >= lo]
        if hi:
            d = d[d.origin_date <= hi]
        for h, dh in d.groupby('horizon'):
            own = dh[dh.model == 'CountHat_Change']
            last = own.origin_date - pd.offsets.MonthBegin(1)
            for outcome, (series, act, pred) in dict(ur_ssur=(last_ur, 'act_ur', 'pred_ur'), d_uspriv=(last_pay, 'act_d_uspriv', 'pred_d_uspriv')).items():
                err = own[act].to_numpy() - series.reindex(last).to_numpy()
                n_eff = int(np.isfinite(err).sum())
                rmspe = float(np.sqrt(np.nanmean(err ** 2)))
                base = dh[dh.model == 'Baseline']
                n_base = int((base[act] - base[pred]).notna().sum())
                saved = select_row(absolute, dict(period=period, horizon=int(h), outcome=outcome))
                pair = select_row(evaluation, dict(period=spec['evaluation'], horizon=int(h), outcome=outcome, benchmark='Baseline', model='CountHat_Change'))
                assert_close(rmspe, saved.rmspe_persistence, f'persistence RMSPE {period} h{h} {outcome}')
                assert_close(saved.rmspe_Baseline, pair.rmspe_bench, f'Baseline RMSPE {period} h{h} {outcome}')
                if not (n_eff == n_base == int(pair.n)):
                    raise AssertionError(f'Persistence/Baseline target sets differ {period} h{h} {outcome}: {n_eff}, {n_base}, {pair.n}')
                rows.append(dict(period=period, horizon=int(h), outcome=outcome, n_effective=n_eff, n_saved_rows=int(saved.n),
                                 rmspe_persistence=rmspe, rmspe_Baseline=float(saved.rmspe_Baseline)))
    return pd.DataFrame(rows)


def baseline_relative(evaluation, absolute, sources, nums, period, horizons=TABLE_HORIZONS, cite=True):
    """Model / macro-only VAR ratios with one-sided Clark-West p, persistence ratio and n."""
    spec = PERIODS[period]
    rows = []
    for outcome in OUTCOMES:
        for h in horizons:
            key = f'forecast.vs_baseline.{period}.{outcome}.h{h}'
            pair = dict(period=spec['evaluation'], horizon=int(h), outcome=outcome, benchmark='Baseline')
            row = {'Period': period, 'Outcome': OUTCOMES[outcome], 'h': int(h)}
            ns = set()
            for model in FORECAST_MODELS:
                hit = filter_rows(evaluation, dict(pair, model=model))
                if hit.empty:
                    if model == 'KL_ArchivedWARN' and period == '2022+':
                        continue
                    raise LookupError(f'Missing evaluation row {pair} {model}')
                r = select_row(evaluation, dict(pair, model=model))
                ns.add(int(r.n))
                where = dict(pair, model=model)
                c = (lambda name, col, rd: nums.cite(f'{key}.{model}.{name}', r[col], sources['evaluation'], csv_sel(where, col), rd)) if cite else (lambda name, col, rd: r[col])
                row[f'{model} ratio'] = c('ratio', 'ratio', RATIO)
                row[f'{model} p'] = c('cw_p', 'cw_p', PVAL)
            if len(ns) != 1:
                raise AssertionError(f'Different n across models {key}: {ns}')
            a = select_row(absolute, dict(period=period, horizon=int(h), outcome=outcome))
            where_a = dict(period=period, horizon=int(h), outcome=outcome)
            value = a.rmspe_persistence / a.rmspe_Baseline
            row['Persistence ratio'] = nums.cite(f'{key}.persistence.ratio', value, sources['absolute'],
                                                 ratio_sel(sources['absolute'], csv_sel(where_a, 'rmspe_persistence'), sources['absolute'], csv_sel(where_a, 'rmspe_Baseline')), RATIO) if cite else value
            n = ns.pop()
            row['n'] = nums.cite(f'{key}.n', n, sources['evaluation'], csv_sel(dict(pair, model='CountHat_Change'), 'n'), COUNT) if cite else n
            rows.append(row)
    return pd.DataFrame(rows)


def own_hat_relative(component, evaluation, sources, nums, period, horizons=TABLE_HORIZONS):
    """Own hat + tradable vs own hat: ratio, naive Clark-West p and placebo-rank p; checked against evaluation.csv."""
    rows = []
    for outcome in OUTCOMES:
        for h in horizons:
            where = dict(component='T', period=period, horizon=int(h), outcome=outcome)
            r = select_row(component, where)
            e = select_row(evaluation, dict(period=PERIODS[period]['evaluation'], horizon=int(h), outcome=outcome,
                                            benchmark='CountHat_Change', model='CountHat_Change_T'))
            assert_close(r.ratio, e.ratio, f'own-hat ratio {period} h{h} {outcome}')
            assert_close(r.cw_p, e.cw_p, f'own-hat CW p {period} h{h} {outcome}')
            if int(r.n) != int(e.n) or int(r.placebo_complete) != int(r.placebo_draws):
                raise AssertionError(f'Own-hat n or placebo completeness mismatch {period} h{h} {outcome}')
            key = f'forecast.vs_own_hat.{period}.{outcome}.h{h}'
            c = lambda name, col, rd: nums.cite(f'{key}.{name}', r[col], sources['component'], csv_sel(where, col), rd)
            rows.append({'Period': period, 'Outcome': OUTCOMES[outcome], 'h': int(h), 'n': c('n', 'n', COUNT),
                         'Ratio': c('ratio', 'ratio', RATIO), 'CW p': c('cw_p', 'cw_p', PVAL),
                         'Placebo p': c('placebo_p_cw', 'placebo_p_cw', PVAL),
                         'Placebo 5th pct': c('placebo_ratio_p05', 'placebo_ratio_p05', RATIO),
                         'Placebo median': c('placebo_ratio_median', 'placebo_ratio_median', RATIO)})
    return pd.DataFrame(rows)


def primary_rows(primary, sources, nums):
    t = primary[primary.component == 'T']
    if len(t) != 4 or set(t.period) != {'historical'} or set(t.horizon) != {3, 6} or set(t.outcome) != set(OUTCOMES):
        raise AssertionError('Expected the 4 primary tradable rows (historical; h 3, 6; ur_ssur, d_uspriv)')
    rows = []
    cols = [('n', 'n', COUNT), ('ratio', 'Ratio', RATIO), ('cw_p', 'CW p', PVAL), ('placebo_p_cw', 'Placebo p', PVAL),
            ('holm_placebo_p_cw', 'Holm placebo p', PVAL), ('placebo_ratio_p05', 'Placebo 5th pct', RATIO),
            ('placebo_ratio_median', 'Placebo median', RATIO), ('informative', 'Informative', dict(boolean=True)),
            ('suggestive', 'Suggestive', dict(boolean=True))]
    for outcome in OUTCOMES:
        for h in (3, 6):
            where = dict(component='T', period='historical', horizon=h, outcome=outcome)
            r = select_row(primary, where)
            row = {'Outcome': OUTCOMES[outcome], 'h': h}
            for col, label, rd in cols:
                row[label] = nums.cite(f'forecast.primary.T.{outcome}.h{h}.{col}', r[col], sources['primary'], csv_sel(where, col), rd)
            rows.append(row)
    return pd.DataFrame(rows)


def own_vs_kl(supplementary, evaluation, sources, nums):
    rows = []
    for outcome in OUTCOMES:
        for h in KL_HORIZONS:
            where = dict(period='historical', horizon=h, outcome=outcome, benchmark='KL_ArchivedWARN', model='CountHat_Change')
            hit = filter_rows(supplementary, where)
            if hit.empty:
                continue
            r = select_row(supplementary, where)
            base = dict(period='2008-2017', horizon=h, outcome=outcome, benchmark='Baseline')
            assert_close(r.rmspe_bench, select_row(evaluation, dict(base, model='KL_ArchivedWARN')).rmspe_model, f'K&L RMSPE h{h} {outcome}')
            assert_close(r.rmspe_model, select_row(evaluation, dict(base, model='CountHat_Change')).rmspe_model, f'own RMSPE h{h} {outcome}')
            key = f'forecast.own_vs_kl.historical.{outcome}.h{h}'
            c = lambda name, col, rd: nums.cite(f'{key}.{name}', r[col], sources['supplementary'], csv_sel(where, col), rd)
            rows.append({'Outcome': OUTCOMES[outcome], 'h': h, 'n': c('n', 'n', COUNT), 'Ratio': c('ratio', 'ratio', RATIO),
                         'DM p': c('dm_p', 'dm_p', PVAL)})
    return pd.DataFrame(rows)


def absolute_numbers(absolute, sources, nums, horizons=(12,)):
    for period in PERIODS:
        for outcome in OUTCOMES:
            for h in horizons:
                where = dict(period=period, horizon=h, outcome=outcome)
                r = select_row(absolute, where)
                for col in ('rmspe_Baseline', 'rmspe_CountHat_Change', 'rmspe_persistence'):
                    nums.cite(f'forecast.absolute.{period}.{outcome}.h{h}.{col}', r[col], sources['absolute'], csv_sel(where, col), RATIO)


def style_axis(ax):
    ax.axhline(1, color=COLORS['Baseline'], lw=0.9, zorder=1)
    ax.set_xlabel('Forecast horizon (months)')
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)


def figure_baseline(curves, period):
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.7), sharex=True)
    for ax, outcome in zip(axes, OUTCOMES):
        d = curves[curves.Outcome == OUTCOMES[outcome]].sort_values('h')
        ax.plot(d.h, d['Persistence ratio'], ls='--', color=COLORS['persistence'], lw=1.1, label=LABELS['persistence'])
        for model in FORECAST_MODELS:
            if f'{model} ratio' in d and d[f'{model} ratio'].notna().any():
                ax.plot(d.h, d[f'{model} ratio'], marker='o', ms=2.5, lw=1.3, color=COLORS[model], label=LABELS[model])
        style_axis(ax)
        ax.set_title(f'{OUTCOMES[outcome]}, {PERIODS[period]["label"]}', loc='left')
    axes[0].set_ylabel('Relative RMSPE (model / macro-only VAR)')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=len(labels), frameon=False, fontsize=7)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    return fig


def figure_own_hat(component):
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.7), sharex=True)
    for ax, outcome in zip(axes, OUTCOMES):
        d = component[(component.component == 'T') & (component.period == 'historical') & (component.outcome == outcome)].sort_values('horizon')
        ax.fill_between(d.horizon, d.placebo_ratio_p05, d.placebo_ratio_median, color=COLORS['CountHat_Change_T'], alpha=0.18, lw=0,
                        label=f'{PLACEBO_LABEL}: 5th percentile to median')
        ax.plot(d.horizon, d.placebo_ratio_median, color=COLORS['CountHat_Change_T'], lw=0.9, ls=':', label='Placebo median')
        ax.plot(d.horizon, d.ratio, marker='o', ms=2.5, lw=1.3, color=COLORS['CountHat_Change_T'], label='Actual tradable hat')
        style_axis(ax)
        ax.set_title(f'{OUTCOMES[outcome]}, {PERIODS["historical"]["label"]}', loc='left')
    axes[0].set_ylabel('Relative RMSPE\n(our WARN-hat + tradable / our WARN-hat)')
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', ncol=3, frameon=False, fontsize=6.5)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    return fig


# ---------------------------------------------------------------- admitted states (section 6)

def origin_states(origin_dir, origins):
    """Admitted and informative states per origin from the saved per-origin diagnostics."""
    files = sorted(origin_dir.glob('ragged_*.json'))
    found = [pd.Timestamp(f.stem.split('_')[1] + '01') for f in files]
    if found != [pd.Timestamp(o) for o in origins]:
        raise AssertionError(f'Origin files ({len(found)}) differ from the run configuration ({len(origins)})')
    rows = []
    for f in files:
        d = json.loads(f.read_text())['diagnostics']
        fits = d['factor_fits']
        hat = fits['CountFactor']
        if not hat['converged'] or not fits['Components']['Trad']['converged']:
            raise AssertionError(f'{f.name}: unconverged hat fit')
        origin = pd.Timestamp(d['origin_date'])
        rows.append(dict(origin=origin.strftime('%Y-%m-%d'), period='historical' if origin <= pd.Timestamp('2017-12-01') else '2022+',
                         cutoff=d['cutoff'], admitted_states=len(d['source_support']['states']),
                         hat_informative_states=int(hat['informative_state_count']),
                         tradable_informative_states=int(fits['Components']['Trad']['informative_states']),
                         last_month_active_states=int(d['source_support']['last_month_active_states']),
                         observed_state_months=int(d['source_support']['observed_state_months']),
                         hat_excluded=';'.join(f'{k}:{v}' for k, v in sorted(hat['excluded_states'].items())),
                         admitted=';'.join(d['source_support']['states'])))
    return pd.DataFrame(rows)


def state_summary(states, source, nums):
    rows = []
    for period in PERIODS:
        row = {'Period': PERIODS[period]['label'],
               'Origins': nums.cite(f'states.{period}.origins', int((states.period == period).sum()), source, agg_sel(dict(period=period), 'origin', 'count'), COUNT)}
        for col, label in (('admitted_states', 'Admitted'), ('hat_informative_states', 'Informative (hat)'), ('tradable_informative_states', 'Informative (tradable)')):
            values = states[states.period == period][col]
            for agg in ('min', 'median', 'max'):
                row[f'{label} {agg}'] = nums.cite(f'states.{period}.{col}.{agg}', getattr(values, agg)(), source, agg_sel(dict(period=period), col, agg), COUNT)
        rows.append(row)
    return pd.DataFrame(rows)


def figure_states(states):
    fig, ax = plt.subplots(figsize=(WIDTH, 2.3))
    d = states.assign(origin=pd.to_datetime(states.origin))
    for period in PERIODS:
        p = d[d.period == period]
        ax.step(p.origin, p.admitted_states, where='post', color=COLORS['CountHat_Change'], lw=1.2, label='Admitted states' if period == 'historical' else None)
        ax.step(p.origin, p.hat_informative_states, where='post', color=COLORS['CountHat_Change'], lw=1, ls='--',
                label='Informative in WARN-hat fit' if period == 'historical' else None)
    ax.set_ylabel('States per forecast origin')
    ax.set_xlabel('Forecast origin')
    ax.set_ylim(0, None)
    ax.legend(frameon=False, fontsize=7, loc='upper left')
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------- sample counts (section 7)

def sample_counts(notices_path, universe, states, diagnostics):
    """Notice counts from the snapshot to the forecast panel; returns rows with definitions."""
    from warn_components import universe_mask
    from warn_history import prepare_notices
    raw = pd.read_csv(notices_path, low_memory=False, dtype={'dedupe_key': str})
    audit = diagnostics['audit']
    if len(raw) != audit['rows'] or audit['classified'] != audit['rows']:
        raise AssertionError('Snapshot rows differ from the descriptive-series audit')
    headline = raw.headline_excluded.fillna('').astype(str).eq('')
    keep = universe_mask(raw, universe)
    notices = prepare_notices(raw[keep])
    eligible = ~notices.amendment & ~notices.scope_issue
    dated = eligible & notices.notification_reference_date.notna()
    with_workers = dated & notices.workers.notna()
    final = states.iloc[-1]
    final_states = set(final.admitted.split(';'))
    any_states = set(';'.join(states.admitted).split(';'))
    window = notices.notification_reference_date.between(pd.Timestamp('1996-07-01'), pd.Timestamp(final.cutoff))
    first_hist = states.iloc[0]
    hist_window = notices.notification_reference_date.between(pd.Timestamp('1996-07-01'), pd.Timestamp(states[states.period == 'historical'].iloc[-1].cutoff))
    hist_states = set(';'.join(states[states.period == 'historical'].admitted).split(';'))
    rows = [('snapshot_rows', len(raw), 'All rows in the frozen notice export'),
            ('headline_rows', int(headline.sum()), 'Rows with blank headline_excluded (register headline notices)'),
            ('universe_rows', int(keep.sum()), f'Rows kept by the forecast universe rule "{universe}" (drops headline_excluded non_warn)'),
            ('universe_dropped_rows', int((~keep).sum()), f'Rows dropped by the universe rule "{universe}"'),
            ('universe_amendments', int(notices.amendment.sum()), 'Universe rows flagged is_amendment (kept as rows, masked from cells)'),
            ('universe_unresolved_scope', int((~notices.amendment & notices.scope_issue).sum()), 'Non-amendment universe rows with workforce_region/multi_site worker scope'),
            ('eligible_notices', int(eligible.sum()), 'Universe rows that are neither amendments nor unresolved scope'),
            ('eligible_dated', int(dated.sum()), 'Eligible notices with a usable notification-reference month'),
            ('eligible_dated_with_workers', int(with_workers.sum()), 'Eligible dated notices with a reported worker count'),
            ('panel_any_origin', int((dated & notices.state.isin(any_states) & window).sum()),
             'Eligible dated notices in a state admitted at any origin, dated 1996-07 to the final cutoff (upper bound: masked cells not removed)'),
            ('panel_final_origin', int((dated & notices.state.isin(final_states) & window).sum()),
             f'Eligible dated notices in the {len(final_states)} states admitted at the final origin {final.origin}, dated 1996-07 to its cutoff {final.cutoff}'),
            ('panel_historical_origins', int((dated & notices.state.isin(hist_states) & hist_window).sum()),
             'Eligible dated notices in a state admitted at any 2009-2017 origin, dated 1996-07 to the last historical cutoff'),
            ('admitted_states_any_origin', len(any_states), 'States admitted at one or more origins'),
            ('admitted_states_historical', len(hist_states), f'States admitted at one or more 2009-2017 origins (first origin {first_hist.origin})')]
    return pd.DataFrame(rows, columns=['count', 'value', 'definition'])


# ---------------------------------------------------------------- main

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def save_figure(fig, folder, name):
    for ext in ('pdf', 'png'):
        fig.savefig(folder / f'{name}.{ext}', dpi=300, bbox_inches='tight')
    plt.close(fig)


# Paper-facing LaTeX views: (columns kept, raw headings). CSVs keep every column under code names.
PERIOD_TEX = {'historical': '2009--17', '2022+': '2022--26'}
OUTCOME_TEX = {'Unemployment rate': 'Unemployment', 'Private payroll change': 'Payrolls'}
TEX_VIEWS = {
    'classification_accuracy': (['Level', 'Accuracy', 'Interval low', 'Interval high', 'Worker-weighted', 'Macro F1'],
                                ['Level', 'Accuracy', '95\\% low', '95\\% high', 'Worker-weighted', 'Macro $F_1$']),
    'tnt_confusion': (None, ['K\\&L label', 'Predicted T', 'Row \\%', 'Predicted NT', 'Row \\%']),
    'tnt_classes': (['Class', 'Recall', 'Precision', 'Actual share', 'Predicted share', 'Actual worker share', 'Predicted worker share'],
                    ['Class', 'Recall', 'Precision', 'Share (K\\&L)', 'Share (predicted)', 'Worker share (K\\&L)', 'Worker share (predicted)']),
    'forecast_vs_baseline': (['Period', 'Outcome', 'h', 'KL_ArchivedWARN ratio', 'KL_ArchivedWARN p', 'CountHat_Change ratio', 'CountHat_Change p',
                              'CountHat_Change_T ratio', 'CountHat_Change_T p', 'Persistence ratio', 'n'],
                             ['Origins', 'Outcome', '$h$', 'K\\&L', '$p$', 'Agg.', '$p$', 'Agg.+T', '$p$', 'Persist.', '$n$']),
    'forecast_vs_own_hat': (['Period', 'Outcome', 'h', 'n', 'Ratio', 'CW p', 'Placebo p', 'Placebo 5th pct', 'Placebo median'],
                            ['Origins', 'Outcome', '$h$', '$n$', 'Ratio', 'CW $p$', 'Placebo $p$', 'Placebo 5\\%', 'Placebo median']),
    'tradable_primary': (['Outcome', 'h', 'n', 'Ratio', 'CW p', 'Placebo p', 'Holm placebo p', 'Placebo 5th pct', 'Placebo median'],
                         ['Outcome', '$h$', '$n$', 'Ratio', 'CW $p$', 'Placebo $p$', 'Holm $p$', 'Placebo 5\\%', 'Placebo median']),
    'own_vs_kl': (None, ['Outcome', '$h$', '$n$', 'Ratio', 'DM $p$']),
    'admitted_states_summary': (['Period', 'Origins', 'Admitted min', 'Admitted median', 'Admitted max'],
                                ['Origins', 'Number', 'Min', 'Median', 'Max']),
    'classification_all_levels': (['Level', 'Notices', 'Accuracy', 'Interval low', 'Interval high', 'Worker-weighted', 'Brier'],
                                  ['Level', '$n$', 'Accuracy', '95\\% low', '95\\% high', 'Worker acc.', 'Brier']),
    'gs_confusion': (None, ['K\\&L label', 'Predicted Goods', 'Row \\%', 'Predicted Services', 'Row \\%']),
    'gs_classes': (['Class', 'Recall', 'Precision', 'Actual share', 'Predicted share', 'Actual worker share', 'Predicted worker share'],
                   ['Sector', 'Recall', 'Precision', 'Share (K\\&L)', 'Share (pred.)', 'Worker (K\\&L)', 'Worker (pred.)']),
    'bottomup_main': (['Period', 'h', 'n', 'two_way_Own', 'DM p (vs direct)', 'two_way_Agg', 'DM p (vs BU Agg)',
                       'two_way_Macro', 'four_group_Own', 'direct_BVAR_Agg', 'two_way_BVAR_Own',
                       'direct_ARUIC_Agg', 'direct_Trailing12m'],
                      ['Origins', '$h$', '$n$', 'BU Own', '$p_{\\mathrm{dir}}$', 'BU Agg', '$p_{\\mathrm{BU}}$',
                       'BU Mac.', '4-grp', 'BVAR dir.', 'BVAR Own', 'AR+IC', 'Tr.12m']),
    'bottomup_placebo_twoway': (['Estimator', 'Period', 'h', 'n', 'R', 'Real ratio', 'Placebo 5%', 'Placebo med.',
                                 'Placebo p (ratio)', 'Real DM', 'Placebo p (DM)'],
                                ['Est.', 'Origins', '$h$', '$n$', '$R$', 'Real', 'P05', 'Med.',
                                 '$p_{\\mathrm{ratio}}$', 'DM', '$p_{\\mathrm{DM}}$']),
    'fourgroup_placebo': (['Estimator', 'Period', 'h', 'n', 'R', 'Real ratio', 'Placebo 5%', 'Placebo med.',
                           'Placebo p (ratio)', 'Real DM', 'Placebo p (DM)'],
                          ['Est.', 'Origins', '$h$', '$n$', '$R$', 'Real', 'P05', 'Med.',
                           '$p_{\\mathrm{ratio}}$', 'DM', '$p_{\\mathrm{DM}}$']),
    'bottomup_robustness': (['Period', 'h', 'n (T-2)', 'T-2 vs direct', 'T-2 DM p', 'T-2 vs BU Agg',
                             'ALFRED Final', 'Final DM p', 'ALFRED 3rd-pr.', '3rd-pr. DM p'],
                            ['Origins', '$h$', '$n_{T-2}$', '$T{-}2$ vs dir.', '$p$', '$T{-}2$ vs BU',
                             'ALFRED fin.', '$p$', 'ALFRED 3rd', '$p$']),
    'granularity_comparison': (None, ['Origins', '$h$', '$n$', '2-way (Goods/Serv.)', '4-group', '10-supersector']),
}


def tex_view(frame, name):
    """Columns and headings for the paper; text labels shortened. Returns (frame, header or None)."""
    columns, header = TEX_VIEWS.get(name, (None, None))
    view = frame[columns].copy() if columns else frame.copy()
    for column, mapping in (('Period', PERIOD_TEX), ('Outcome', OUTCOME_TEX)):
        if column in view:
            view[column] = view[column].map(lambda v: mapping.get(v, v))
    return view, header


def write_table(frame, folder, name, digits):
    frame.to_csv(folder / f'{name}.csv', index=False)
    view, header = tex_view(frame, name)
    tex = latex_table(view, {c: d for c, d in digits.items() if c in view}, header=header)
    (folder / f'{name}.tex').write_text(tex)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--forecast-run', required=True, help='forecast run label under output/tables/forecasts/')
    parser.add_argument('--scores', required=True, help='classification benchmark scores JSON (repository-relative)')
    parser.add_argument('--hat-series', required=True, help='descriptive hat series.csv (repository-relative)')
    parser.add_argument('--supplementary', required=True, help='own hat vs K&L comparisons CSV (repository-relative)')
    parser.add_argument('--label', required=True, help='name of the NEW output folders')
    parser.add_argument('--gs-scores', default=None, help='optional EXP-042 Goods/Services & 4-group scores JSON')
    parser.add_argument('--bu-bench', default=None, help='optional EXP-041 Stage 2A benchmark forecast run label')
    parser.add_argument('--bu-stage1', default=None, help='optional EXP-041 Stage 1 granularity run label')
    parser.add_argument('--bu-twoway-placebo', default=None, help='optional EXP-042 999-draw two_way placebo run label')
    parser.add_argument('--bu-fourgroup-placebo', default=None, help='optional EXP-042 999-draw four_group placebo run label')
    parser.add_argument('--bu-warnlag', default=None, help='optional EXP-042 T-2 WARN publication lag run label')
    parser.add_argument('--bu-alfred', default=None, help='optional EXP-042 ALFRED real-time CES run label')
    parser.add_argument('--sector-ces-snapshot', default=None, help='optional FRED sector CES snapshot folder name')
    parser.add_argument('--admitted-states', default=None, help='optional pre-extracted admitted_states.csv when origins/ is absent')
    args = parser.parse_args()
    started = time.time()

    figures, tables = project.output('figures', 'paper', args.label), project.output('tables', 'paper', args.label)
    for folder in (figures, tables):
        if folder.exists():
            raise SystemExit(f'Refusing to overwrite existing {rel(folder)}')
    run = project.output('tables', 'forecasts', args.forecast_run)
    series_path = project.path(args.hat_series)
    sources = dict(evaluation=run / 'evaluation.csv', absolute=run / 'absolute_rmspe.csv', component=run / 'component_evaluation.csv',
                   primary=run / 'component_primary.csv', errors=run / 'forecast_errors.csv', configuration=run / 'configuration.json',
                   supplementary=project.path(args.supplementary),
                   scores=project.path(args.scores), series=series_path, parameters=series_path.parent / 'parameters.csv',
                   diagnostics=series_path.parent / 'diagnostics.json')
    config = json.loads(sources['configuration'].read_text())
    sources['macro'] = project.path(config['sources']['macro']['path'])
    sources['notices'] = project.path(config['sources']['notices']['path'])
    for name in ('macro', 'notices'):
        if sha256(sources[name]) != config['sources'][name]['sha256']:
            raise AssertionError(f'{name} source hash differs from the run configuration')
    nums = Numbers()
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans'], 'font.size': 8,
                         'axes.titlesize': 8, 'axes.labelsize': 8, 'xtick.labelsize': 7, 'ytick.labelsize': 7, 'pdf.fonttype': 42})

    evaluation = pd.read_csv(sources['evaluation'])
    absolute = pd.read_csv(sources['absolute'])
    component = pd.read_csv(sources['component'])
    primary = pd.read_csv(sources['primary'])
    supplementary = pd.read_csv(sources['supplementary'])
    scores = json.loads(sources['scores'].read_text())
    series = pd.read_csv(sources['series'])
    parameters = pd.read_csv(sources['parameters'])
    diagnostics = json.loads(sources['diagnostics'].read_text())
    errors = pd.read_csv(sources['errors'], parse_dates=['origin_date', 'target_date'], usecols=lambda c: c != 'panel')
    macro = pd.read_csv(sources['macro'], index_col=0, parse_dates=True)

    # Checks across saved files before anything is written.
    checks = persistence_check(errors, macro, evaluation, absolute)
    if args.admitted_states:
        states_path = project.path(args.admitted_states)
        states = pd.read_csv(states_path)
        if [pd.Timestamp(o) for o in states['origin']] != [pd.Timestamp(o) for o in config['origins']['ragged']]:
            raise AssertionError('admitted_states.csv origins differ from run configuration')
    else:
        states = origin_states(run / 'origins', config['origins']['ragged'])
    counts = sample_counts(sources['notices'], config['universe'], states, diagnostics)

    figures.mkdir(parents=True)
    tables.mkdir(parents=True)
    checks.to_csv(tables / 'persistence_check.csv', index=False)
    states.to_csv(tables / 'admitted_states.csv', index=False)
    counts.to_csv(tables / 'sample_counts.csv', index=False)

    # 1. Classification accuracy.
    accuracy, confusion, classes = classification_tables(scores, sources['scores'], nums)
    write_table(accuracy, tables, 'classification_accuracy', {c: 0 if c == 'Notices' else 3 for c in accuracy.columns if c != 'Level'})
    write_table(confusion, tables, 'tnt_confusion', {c: 0 if c.startswith('Predicted') else 1 for c in confusion.columns if c != 'Actual'})
    write_table(classes, tables, 'tnt_classes', {c: 3 for c in classes.columns if c != 'Class'})
    save_figure(figure_classification(accuracy, confusion), figures, 'classification_accuracy')

    # 2. Descriptive hat series.
    long, hat_states = hat_series(series, parameters, diagnostics, sources, nums)
    save_figure(figure_hat_series(long, hat_states, len(diagnostics['panels']['long'])), figures, 'hat_series')

    # 3-5. Forecast comparisons.
    digits_a = {c: 3 for c in ('KL_ArchivedWARN ratio', 'KL_ArchivedWARN p', 'CountHat_Change ratio', 'CountHat_Change p',
                                'CountHat_Change_T ratio', 'CountHat_Change_T p', 'Persistence ratio')} | {'h': 0, 'n': 0}
    bench = []
    for period in PERIODS:
        horizons = sorted(evaluation[evaluation.period == PERIODS[period]['evaluation']].horizon.unique())
        curves = baseline_relative(evaluation, absolute, sources, Numbers(), period, horizons=horizons, cite=False)
        name = 'forecast_vs_baseline_' + ('historical' if period == 'historical' else 'recent')
        curves.to_csv(tables / f'{name}_all_horizons.csv', index=False)
        save_figure(figure_baseline(curves, period), figures, name)
        bench.append(baseline_relative(evaluation, absolute, sources, nums, period))
    bench = pd.concat(bench, ignore_index=True)
    write_table(bench, tables, 'forecast_vs_baseline', {c: d for c, d in digits_a.items() if c in bench})
    save_figure(figure_own_hat(component), figures, 'forecast_vs_own_hat')
    own = pd.concat([own_hat_relative(component, evaluation, sources, nums, p) for p in PERIODS], ignore_index=True)
    write_table(own, tables, 'forecast_vs_own_hat', {'h': 0, 'n': 0, 'Ratio': 3, 'CW p': 3, 'Placebo p': 3, 'Placebo 5th pct': 3, 'Placebo median': 3})
    prim = primary_rows(primary, sources, nums)
    write_table(prim, tables, 'tradable_primary', {'h': 0, 'n': 0, 'Ratio': 3, 'CW p': 3, 'Placebo p': 3, 'Holm placebo p': 3,
                                                   'Placebo 5th pct': 3, 'Placebo median': 3, 'Informative': 0, 'Suggestive': 0})
    kl = own_vs_kl(supplementary, evaluation, sources, nums)
    write_table(kl, tables, 'own_vs_kl', {'h': 0, 'n': 0, 'Ratio': 3, 'DM p': 3})
    absolute_numbers(absolute, sources, nums)

    # 6. Admitted states.
    summary = state_summary(states, tables / 'admitted_states.csv', nums)
    write_table(summary, tables, 'admitted_states_summary', {c: 0 for c in summary.columns if c != 'Period'})
    save_figure(figure_states(states), figures, 'admitted_states')

    # 7. Sample counts.
    for row in counts.itertuples():
        nums.cite(f'sample.{row.count}', row.value, tables / 'sample_counts.csv', csv_sel(dict(count=row.count), 'value'), COUNT)
    for name in ('rows', 'headline_rows', 'missing_date', 'kept_rows'):
        nums.cite(f'sample.descriptive_audit.{name}', diagnostics['audit'][name], sources['diagnostics'], json_sel('audit', name), COUNT)

    # 8. Optional EXP-041 / EXP-042 bottom-up Goods/Services payroll tables & figures.
    bu_helpers = dict(select_row=select_row, csv_sel=csv_sel, json_walk=json_walk, json_sel=json_sel, ratio_sel=ratio_sel)
    if args.gs_scores:
        gs_path = project.path(args.gs_scores)
        sources['gs_scores'] = gs_path
        gs_scores = json.loads(gs_path.read_text())
        acc_all, gs_conf, gs_cls = bu.all_levels_classification(scores, sources['scores'], gs_scores, gs_path, nums, bu_helpers)
        write_table(acc_all, tables, 'classification_all_levels', {c: 0 if c == 'Notices' else 3 for c in acc_all.columns if c != 'Level'})
        write_table(gs_conf, tables, 'gs_confusion', {c: 0 if c.startswith('Predicted') else 1 for c in gs_conf.columns if c != 'Actual'})
        write_table(gs_cls, tables, 'gs_classes', {c: 3 for c in gs_cls.columns if c != 'Class'})
        save_figure(bu.figure_classification_all_levels(acc_all, gs_conf), figures, 'classification_all_levels')
    if args.bu_bench:
        bdir = project.output('tables', 'forecasts', args.bu_bench)
        bsumm_p = bdir / 'bottomup_summary_corrected.csv'
        bcontr_p = bdir / 'bottomup_contrasts_corrected.csv'
        sources['bu_bench_summary'] = bsumm_p
        sources['bu_bench_contrasts'] = bcontr_p
        bsumm = pd.read_csv(bsumm_p)
        bcontr = pd.read_csv(bcontr_p)
        bu_main = bu.bottomup_main_table(bsumm, bsumm_p, bcontr, bcontr_p, nums, bu_helpers)
        write_table(bu_main, tables, 'bottomup_main', {c: 0 if c in ('h', 'n') else 3 for c in bu_main.columns if c != 'Period'})
        save_figure(bu.figure_bottomup_benchmarks(bsumm), figures, 'bottomup_vs_benchmarks')
        save_figure(bu.figure_bottomup_vs_macro(bsumm), figures, 'bottomup_vs_macro')
    if args.bu_stage1:
        s1_p = project.output('tables', 'forecasts', args.bu_stage1) / 'bottomup_summary_corrected.csv'
        sources['bu_stage1_summary'] = s1_p
        gran = bu.granularity_table(pd.read_csv(s1_p), s1_p, nums, bu_helpers)
        write_table(gran, tables, 'granularity_comparison', {c: 0 if c in ('h', 'n') else 3 for c in gran.columns if c != 'Period'})
    if args.bu_twoway_placebo:
        pdir = project.output('tables', 'forecasts', args.bu_twoway_placebo)
        psumm_p = pdir / 'placebo_summary.csv'
        sources['bu_twoway_placebo'] = psumm_p
        psumm = pd.read_csv(psumm_p)
        ptab = bu.placebo_table(psumm, psumm_p, nums, bu_helpers, prefix='bu.placebo.two_way')
        pdig = {c: 0 if c in ('h', 'n', 'R') else (2 if c == 'Real DM' else 3) for c in ptab.columns if c not in ('Estimator', 'Period')}
        write_table(ptab, tables, 'bottomup_placebo_twoway', pdig)
        save_figure(bu.figure_placebo_bands(psumm, period='historical', title_suffix='2009–2017 origins'), figures, 'bottomup_placebo_twoway')
        save_figure(bu.figure_placebo_bands(psumm, period='recent_2022plus', title_suffix='2022–2026 origins'), figures, 'bottomup_recent_2022plus')
        if args.sector_ces_snapshot and (pdir / 'placebo_preds.npz').exists():
            ces_p = project.data_raw('fred', args.sector_ces_snapshot, 'sector_ces_monthly.csv')
            ces_df = pd.read_csv(ces_p, parse_dates=['date']).set_index('date')
            real_df = pd.read_csv(pdir / 'real_forecasts.csv')
            save_figure(bu.figure_placebo_histograms(real_df, pdir / 'placebo_preds.npz', ces_df), figures, 'bottomup_placebo_hist')
    if args.bu_fourgroup_placebo:
        fg_p = project.output('tables', 'forecasts', args.bu_fourgroup_placebo) / 'placebo_summary.csv'
        sources['bu_fourgroup_placebo'] = fg_p
        fg_tab = bu.placebo_table(pd.read_csv(fg_p), fg_p, nums, bu_helpers, prefix='bu.placebo.four_group')
        fg_dig = {c: 0 if c in ('h', 'n', 'R') else (2 if c == 'Real DM' else 3) for c in fg_tab.columns if c not in ('Estimator', 'Period')}
        write_table(fg_tab, tables, 'fourgroup_placebo', fg_dig)
    if args.bu_warnlag and args.bu_alfred:
        wdir = project.output('tables', 'forecasts', args.bu_warnlag)
        adir = project.output('tables', 'forecasts', args.bu_alfred)
        ws_p, wc_p = wdir / 'bottomup_summary.csv', wdir / 'bottomup_contrasts.csv'
        af_p, a3_p = adir / 'bottomup_summary.csv', adir / 'bottomup_summary_3rdprint.csv'
        sources.update(bu_warnlag_summary=ws_p, bu_warnlag_contrasts=wc_p, bu_alfred_final=af_p, bu_alfred_3rd=a3_p)
        ws, wc_df, af, a3 = pd.read_csv(ws_p), pd.read_csv(wc_p), pd.read_csv(af_p), pd.read_csv(a3_p)
        rtab = bu.robustness_table(ws, ws_p, wc_df, wc_p, af, af_p, a3, a3_p, nums, bu_helpers)
        write_table(rtab, tables, 'bottomup_robustness', {c: 0 if c in ('h', 'n (T-2)') else 3 for c in rtab.columns if c != 'Period'})
        save_figure(bu.figure_robustness(ws, af, a3), figures, 'bottomup_robustness')

    captions = {
        'classification_accuracy': f'Classifier accuracy on {BENCHMARK_LABEL}. Intervals: employer-group bootstrap '
                                   f'({nums.entries["classification.TNT.bootstrap_groups"]["value"]:,} groups, 2,000 replicates), descriptive sampling stability only.',
        'hat_series': 'Aggregate, tradable and nontradable WARN-hats on the long panel: full-sample descriptive fit, not forecast inputs.',
        'forecast_vs_baseline_historical': 'RMSPE relative to the macro-only VAR, 108 origins 2009-01 to 2017-12; no significance marks (p-values in tables).',
        'forecast_vs_baseline_recent': 'RMSPE relative to the macro-only VAR, 2022+ origins; K&L archive ends 2021-12; n falls with horizon.',
        'forecast_vs_own_hat': f'Own hat + tradable relative to own hat, historical origins; band: {PLACEBO_LABEL}.',
        'tradable_primary': 'Holm adjustment is over the 8 prespecified primary contrasts (tradable and closure); only the 4 tradable rows are shown.',
        'own_vs_kl': 'Non-nested Diebold-Mariano comparison of our hat with K&L archived WARN-hat (historical origins); partly a data-vintage effect.'}
    inputs = {rel(p): sha256(p) for k, p in sources.items() if k not in ('notices', 'macro')}
    inputs.update({rel(sources[k]): config['sources'][k]['sha256'] for k in ('notices', 'macro')})
    out = dict(label=args.label, forecast_run=args.forecast_run, forecast_code_commit=config['code_commit'], generated_by=rel(__file__),
               inputs=inputs, captions=captions, numbers=nums.entries)
    path = tables / 'paper_numbers.json'
    path.write_text(json.dumps(out, indent=1))
    problems = check_numbers(json.loads(path.read_text())['numbers'])
    if problems:
        raise AssertionError('paper_numbers.json self-check failed:\n' + '\n'.join(problems))
    print(f'{len(nums.entries)} numbers written and self-checked; figures in {rel(figures)}, tables in {rel(tables)}; {time.time() - started:.0f} s')


if __name__ == '__main__':
    main()
