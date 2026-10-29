"""Evaluate EXP-036 component WARN-hat contrasts with placebo-rank inference (DEC-030).

For the tradable contrast (CountHat_Change_T vs CountHat_Change) and the closure
contrast (CountHat_Change_Sub_C vs CountHat_Change_Sub), by outcome, horizon and
period: RMSPE ratio, asymptotic one-sided Clark-West, and placebo ranks of the
Clark-West statistic and of the RMSPE ratio among complete placebo draws scored
on exactly the real contrast's target dates. Primary contrasts (historical period,
ur_ssur and d_uspriv, h = 3 and 6) receive Holm-adjusted placebo p-values and the
prespecified decision rules. Also reports Baseline, own-hat and persistence RMSPE.
Inputs: output/tables/forecasts/<run_label>/forecast_errors.csv, placebo_forecast_errors.csv.gz, configuration.json,
placebo_accounting.csv (failing draws excluded) and the frozen FRED snapshot. Outputs (same folder): component_evaluation.csv,
component_primary.csv, absolute_rmspe.csv, component_summary.json.
No network access, API keys or paid calls.
Usage: .venv/bin/python code/run/evaluate_component_forecasts.py --run_label LABEL
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import numpy as np
import pandas as pd
import project
from forecast_tests import clark_west

OUTCOMES = {'ur_ssur': ('pred_ur', 'act_ur'), 'ur_var': ('pred_ur_var', 'act_ur'), 'd_uspriv': ('pred_d_uspriv', 'act_d_uspriv')}
PERIODS = {'historical': (None, '2017-12-01'), '2009-2010': ('2009-01-01', '2010-12-01'),
           '2011-2017': ('2011-01-01', '2017-12-01'), '2022+': ('2022-01-01', None)}
CONTRASTS = {'T': ('CountHat_Change', 'CountHat_Change_T', 'CountHat_Change_PT'),
             'C': ('CountHat_Change_Sub', 'CountHat_Change_Sub_C', 'CountHat_Change_Sub_PC')}
PRIMARY = dict(period='historical', outcomes=('ur_ssur', 'd_uspriv'), horizons=(3, 6))


def period_rows(df, period):
    lo, hi = PERIODS[period]
    if lo:
        df = df[df.origin_date >= lo]
    if hi:
        df = df[df.origin_date <= hi]
    return df


def pair_stats(pred_b, pred_m, actual, h, dates):
    """Ratio and Clark-West statistic for aligned arrays on the given target dates."""
    e_b, e_m = actual - pred_b, actual - pred_m
    cw, p = clark_west(e_b, e_m, pred_b, pred_m, h, dates=dates)
    return float(np.sqrt(np.mean(e_m ** 2) / np.mean(e_b ** 2))), cw, p


def holm(pvalues):
    """Holm step-down adjusted p-values."""
    p = np.asarray(pvalues, float); order = np.argsort(p); adjusted = np.empty_like(p); running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (len(p) - rank) * p[i]); adjusted[i] = min(1.0, running)
    return adjusted


def evaluate(df, accounting=None):
    """Placebo draws failing per-draw accounting (placebo_accounting.csv) are excluded.

    Each (period, horizon, outcome) is pivoted once to target dates x models; the
    real contrast's complete dates define the set every placebo draw is scored on.
    """
    rows = []
    passing = {'T': None, 'C': None} if accounting is None else {
        'T': set(accounting.draw[accounting.t_pass]), 'C': set(accounting.draw[accounting.c_pass])}
    placebo_models = {key: sorted(m for m in df.model.unique() if m.startswith(prefix) and m[len(prefix):].isdigit()
                                  and (passing[key] is None or int(m[len(prefix):]) in passing[key]))
                      for key, (_, _, prefix) in CONTRASTS.items()}
    for period in PERIODS:
        d = period_rows(df, period)
        for h, dh in d.groupby('horizon'):
            for outcome, (pred, act) in OUTCOMES.items():
                wide = dh.pivot_table(index='target_date', columns='model', values=pred, aggfunc='first')
                actual = dh.groupby('target_date')[act].first().reindex(wide.index)
                for component, (bench_name, model_name, _) in CONTRASTS.items():
                    if bench_name not in wide or model_name not in wide:
                        continue
                    base = pd.concat([wide[[bench_name, model_name]], actual.rename('actual')], axis=1).dropna().sort_index()
                    if len(base) < 10:
                        continue
                    dates = base.index; a = base.actual.to_numpy(); b = base[bench_name].to_numpy()
                    ratio, cw, p = pair_stats(b, base[model_name].to_numpy(), a, int(h), dates)
                    draws = [m for m in placebo_models[component] if m in wide]
                    block = wide.reindex(index=dates, columns=draws)
                    complete = [m for m in draws if block[m].notna().all()]
                    scored = [pair_stats(b, block[m].to_numpy(), a, int(h), dates) for m in complete]
                    scored = [s for s in scored if np.isfinite(s[1])]
                    cw_draws = np.array([s[1] for s in scored]); ratio_draws = np.array([s[0] for s in scored])
                    rows.append(dict(component=component, benchmark=bench_name, model=model_name, period=period, horizon=int(h),
                                     outcome=outcome, n=len(base), ratio=ratio, cw_stat=cw, cw_p=p,
                                     placebo_draws=len(placebo_models[component]), placebo_complete=len(scored),
                                     placebo_p_cw=(1 + np.sum(cw_draws >= cw)) / (len(scored) + 1) if len(scored) else np.nan,
                                     placebo_p_ratio=(1 + np.sum(ratio_draws <= ratio)) / (len(scored) + 1) if len(scored) else np.nan,
                                     placebo_ratio_p05=float(np.quantile(ratio_draws, .05)) if len(scored) else np.nan,
                                     placebo_ratio_median=float(np.median(ratio_draws)) if len(scored) else np.nan))
    return pd.DataFrame(rows)


def primary_table(table):
    p = table[(table.period == PRIMARY['period']) & table.outcome.isin(PRIMARY['outcomes']) & table.horizon.isin(PRIMARY['horizons'])].copy()
    if len(p) != 8:
        raise ValueError(f'Expected 8 primary contrasts, found {len(p)}')
    p['holm_placebo_p_cw'] = holm(p.placebo_p_cw)
    look = table.set_index(['component', 'period', 'horizon', 'outcome']).ratio
    p['ratio_2011_2017'] = [look.get((c, '2011-2017', h, o), np.nan) for c, h, o in zip(p.component, p.horizon, p.outcome)]
    p['ratio_recent'] = [look.get((c, '2022+', h, o), np.nan) for c, h, o in zip(p.component, p.horizon, p.outcome)]
    p['complete_share'] = p.placebo_complete / p.placebo_draws
    rules = (p.ratio < 1) & (p.ratio_2011_2017 < 1) & ~(p.ratio_recent > 1.05)
    p['informative'] = rules & (p.holm_placebo_p_cw < .05) & (p.complete_share >= .9)
    p['suggestive'] = rules & (p.placebo_p_cw < .05) & ~p.informative & (p.complete_share >= .9)
    return p


def absolute_rmspe(df, macro):
    """Baseline, own-hat and persistence RMSPE by outcome, horizon and period on the own-hat target set."""
    rows = []
    for period in PERIODS:
        d = period_rows(df, period)
        for h, dh in d.groupby('horizon'):
            own = dh[dh.model == 'CountHat_Change']
            last = own.origin_date - pd.offsets.MonthBegin(1)
            persistence = dict(ur_ssur=macro.UNRATE.reindex(last).to_numpy(), ur_var=macro.UNRATE.reindex(last).to_numpy(),
                               d_uspriv=macro.USPRIV.diff().reindex(last).to_numpy())
            for outcome, (pred, act) in OUTCOMES.items():
                row = dict(period=period, horizon=int(h), outcome=outcome, n=len(own))
                for model in ('Baseline', 'CountHat_Change'):
                    m = dh[dh.model == model]
                    row['rmspe_' + model] = float(np.sqrt(np.nanmean((m[act] - m[pred]) ** 2)))
                row['rmspe_persistence'] = float(np.sqrt(np.nanmean((own[act].to_numpy() - persistence[outcome]) ** 2)))
                rows.append(row)
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--run_label', required=True)
    args = parser.parse_args()
    run = project.output('tables', 'forecasts', args.run_label)
    config = json.loads((run / 'configuration.json').read_text())
    df = pd.read_csv(run / 'forecast_errors.csv', parse_dates=['origin_date', 'target_date'])
    if (run / 'placebo_forecast_errors.csv.gz').exists():
        df = pd.concat([df, pd.read_csv(run / 'placebo_forecast_errors.csv.gz', parse_dates=['origin_date', 'target_date'])], ignore_index=True)
    macro = pd.read_csv(project.path(config['sources']['macro']['path']), index_col=0, parse_dates=True)
    accounting = pd.read_csv(run / 'placebo_accounting.csv') if (run / 'placebo_accounting.csv').exists() else None
    table = evaluate(df, accounting)
    table.to_csv(run / 'component_evaluation.csv', index=False)
    absolute_rmspe(df, macro).to_csv(run / 'absolute_rmspe.csv', index=False)
    summary = dict(run_label=args.run_label, rows=len(table), placebo_draws=config.get('placebo_draws'),
                   primary=PRIMARY, contrasts={k: v[:2] for k, v in CONTRASTS.items()})
    if len(table) and set(PRIMARY['horizons']) <= set(table.horizon) and PRIMARY['period'] in set(table.period):
        primary = primary_table(table)
        primary.to_csv(run / 'component_primary.csv', index=False)
        summary['informative'] = primary.loc[primary.informative, ['component', 'outcome', 'horizon']].to_dict('records')
        summary['suggestive'] = primary.loc[primary.suggestive, ['component', 'outcome', 'horizon']].to_dict('records')
    (run / 'component_summary.json').write_text(json.dumps(summary, indent=2, default=str) + '\n')
    print(f'{len(table)} component comparisons -> {run / "component_evaluation.csv"}')


if __name__ == '__main__':
    main()
