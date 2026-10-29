"""
Evaluate saved forecast errors: RMSPE ratios and one-sided forecast-comparison tests.

For each outcome (SSUR unemployment rate, VAR unemployment rate, change in
private payrolls), period (all origins, 2008-17, 2022+), horizon and
benchmark/model pair, compares the model's forecasts with its nested benchmark
on their common target dates: RMSPE ratio (model / benchmark), one-sided
Clark-West test (primary; DEC-004) and one-sided DM/HLN test (secondary), both
with h autocovariance lags for horizon h. Positive statistics mean the model is
more accurate. Pairs: every WARN model vs Baseline; models containing the K&L
WARN_hat vs KL_WARN_hat; K&L plus split aggregates vs KL_Agg (K&L plus the total
aggregate, which each split sums to).

Inputs:  output/tables/forecasts/<run_label>/forecast_errors.csv
Outputs: output/tables/forecasts/<run_label>/evaluation.csv
Rebuilt comparisons: Aggregate_TNT/Four vs Aggregate are nested; rebuilt
Aggregate vs archived K&L is nonnested and has DM only. Panels evaluated
separately; hat sector augmentations and combined-aggregate additions are nested
against their matching single/combined benchmarks. Single aggregate alternatives
are nonnested. HAC uses actual monthly calendar gaps. No network access. EXP-025.
EXP-036 component hats are nested in their own-hat benchmarks; placebo-split
models are left to evaluate_component_forecasts.py.

Usage: .venv/bin/python code/run/evaluate_forecasts.py --run_label <run_label>
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse

import numpy as np
import pandas as pd

import project
from forecast_tests import clark_west, dm_hln

OUTCOMES = {
    'ur_ssur': ('pred_ur', 'act_ur'),
    'ur_var': ('pred_ur_var', 'act_ur'),
    'd_uspriv': ('pred_d_uspriv', 'act_d_uspriv'),
}

PERIODS = {
    'all': (None, None),
    '2008-2017': (None, '2017-12-01'),
    '2022+': ('2022-01-01', None),
}

KL_SPLIT_MODELS = ['KL_Agg_Tradable_NonTradable', 'KL_Agg_Goods_Services',
                   'All_Three_Agg_TN', 'All_Three_Agg_GS']


def model_pairs(models):
    """Return prespecified nested and archived-K&L nonnested comparison pairs."""
    pairs = [('Baseline', m) for m in models if m != 'Baseline']
    if 'Aggregate' in models:
        pairs += [('Aggregate',m) for m in ('Aggregate_TNT','Aggregate_Four') if m in models]
        pairs += [(k,'Aggregate') for k in ('KL_ArchivedWARN','KL_ArchivedFactor') if k in models]
        counts=[m for m in ('CountFactor_Level','CountFactor_Change','CountHat_Level','CountHat_Change') if m in models]
        pairs += [('Aggregate',m) for m in counts]
        pairs += [(b,m) for b,m in [('CountFactor_Level','CountHat_Level'),('CountFactor_Change','CountHat_Change'),
            ('CountFactor_Level','CountFactor_Change'),('CountHat_Level','CountHat_Change')] if b in models and m in models]
        pairs += [(b,b+'_'+suffix) for b in ('CountHat_Level','CountHat_Change')
                  for suffix in ('TNT','Four') if b in models and b+'_'+suffix in models]
        pairs += component_pairs(models)
        for mode in ('Change','Level'):
            own='CountHat_'+mode;combined=own+'_KL'
            if combined in models:
                pairs += [('KL_ArchivedWARN',own),('KL_ArchivedWARN',combined),(own,combined)]
                if combined+'_Four' in models:pairs += [(combined,combined+'_Four'),('KL_ArchivedWARN',combined+'_Four')]
        return pairs
    kl_models = [m for m in models if (m.startswith('KL_') or m.startswith('All_Three'))
                 and m not in ('KL_WARN_hat', 'KL_Factor')]
    pairs += [('KL_WARN_hat', m) for m in kl_models]
    if 'KL_Agg' in models:
        pairs += [('KL_Agg', m) for m in KL_SPLIT_MODELS if m in models]
    return pairs


def component_pairs(models):
    """EXP-036 nested pairs among own-hat component models (placebos excluded)."""
    pairs=[]
    for mode in ('Change','Level'):
        b='CountHat_'+mode
        pairs += [(b,b+s) for s in ('_T','_NT','_Sub') if b+s in models]
        pairs += [(x,y) for x,y in ((b+'_Sub',b+'_Sub_C'),(b+'_T',b+'_T_Sub_C'),(b+'_Sub_C',b+'_T_Sub_C')) if x in models and y in models]
    pairs += [(x,y) for x,y in (('CountHat_Change','CountHat_Change_SubLog'),('CountHat_Change_SubLog','CountHat_Change_SubLog_CLog')) if x in models and y in models]
    return pairs


def compare(df_h, bench, model, pred_col, act_col, h):
    """Statistics for one benchmark/model pair at one horizon."""
    b = df_h[df_h['model'] == bench].set_index('target_date')[[pred_col, act_col]]
    m = df_h[df_h['model'] == model].set_index('target_date')[[pred_col]]
    j = b.join(m, rsuffix='_m', how='inner').dropna().sort_index()
    if j.empty:
        return None
    e_b = (j[act_col] - j[pred_col]).to_numpy()
    e_m = (j[act_col] - j[pred_col + '_m']).to_numpy()
    rmspe_b, rmspe_m = np.sqrt(np.mean(e_b ** 2)), np.sqrt(np.mean(e_m ** 2))
    nested=(bench=='Baseline' or (bench=='Aggregate' and model in ('Aggregate_TNT','Aggregate_Four'))) if bench in ('Baseline','Aggregate') or bench.startswith(('KL_Archived','Count')) else True
    if bench in ('CountHat_Level','CountHat_Change') and model in (bench+'_TNT',bench+'_Four'):nested=True
    if model in ('CountHat_Change_KL','CountHat_Level_KL') and bench in ('KL_ArchivedWARN',model[:-3]):nested=True
    if bench in ('CountHat_Change_KL','CountHat_Level_KL') and model==bench+'_Four':nested=True
    if bench=='KL_ArchivedWARN' and model in ('CountHat_Change_KL_Four','CountHat_Level_KL_Four'):nested=True
    if (bench,model) in component_pairs([bench,model]):nested=True
    cw_s,cw_p=(clark_west(e_b,e_m,j[pred_col].to_numpy(),j[pred_col+'_m'].to_numpy(),h,dates=j.index) if nested else (np.nan,np.nan))
    dm_s, dm_p = dm_hln(e_b, e_m, h, dates=j.index)
    return dict(n=len(j),nested=nested, rmspe_bench=rmspe_b, rmspe_model=rmspe_m, ratio=rmspe_m / rmspe_b,
                cw_stat=cw_s, cw_p=cw_p, dm_stat=dm_s, dm_p=dm_p)


def evaluate(df):
    """Return the evaluation table for a forecast_errors DataFrame (placebo-split models excluded)."""
    df = df[~df['model'].str.contains('_PT|_PC')]
    if 'panel' in df.columns:
        parts=[]
        for panel,x in df.groupby('panel'):
            z=evaluate(x.drop(columns='panel'));z['panel']=panel;parts.append(z)
        out=pd.concat(parts,ignore_index=True);out.attrs['n_models']=df.model.nunique();return out
    models = sorted(df['model'].unique())
    pairs = model_pairs(models)
    rows = []
    for period, (lo, hi) in PERIODS.items():
        d = df
        if lo:
            d = d[d['origin_date'] >= lo]
        if hi:
            d = d[d['origin_date'] <= hi]
        for h, df_h in d.groupby('horizon'):
            for outcome, (pred_col, act_col) in OUTCOMES.items():
                for bench, model in pairs:
                    r = compare(df_h, bench, model, pred_col, act_col, int(h))
                    if r:
                        rows.append(dict(outcome=outcome, period=period, horizon=int(h),
                                         benchmark=bench, model=model, **r))
    out = pd.DataFrame(rows)
    out.attrs['n_models'] = len(models)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--run_label", required=True, help="Folder under output/tables/forecasts/")
    args = parser.parse_args()

    run_dir = project.output("tables", "forecasts", args.run_label)
    df = pd.read_csv(run_dir / "forecast_errors.csv", parse_dates=['origin_date', 'target_date'])
    out = evaluate(df)
    out.to_csv(run_dir / "evaluation.csv", index=False)
    print(f"{out.attrs['n_models']} models, {len(out)} comparisons -> {run_dir / 'evaluation.csv'}")

    key = out[(out.outcome == 'ur_ssur') & (out.period == 'all')]
    for bench, model in [('Baseline', 'Aggregate'), ('Aggregate', 'Aggregate_TNT'),
                         ('Aggregate', 'Aggregate_Four'), ('KL_ArchivedWARN', 'Aggregate'), ('KL_ArchivedFactor', 'Aggregate')]:
        k = key[(key.benchmark == bench) & (key.model == model)]
        if len(k):
            print(f"\n{model} vs {bench} (SSUR, all origins)")
            print(k[['horizon', 'n', 'ratio', 'cw_p', 'dm_p']].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
