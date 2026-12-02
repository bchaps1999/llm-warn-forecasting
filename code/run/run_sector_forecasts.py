"""Run origin-truncated sector WARN-hat and sector/bottom-up CES payroll forecasts.

Python extends the EXP-036 historical forecast pipeline (code/run/run_forecasts.py).
Inputs: frozen EXP-036 source manifest (warn-live snapshot, classifications,
state CES, coverage limits), frozen FRED macro snapshot, and dated national SA
sector CES payroll snapshot. Supports 2-way (Goods/Services), 4-way (EXP-024
groups), and 10-way (BLS CES supersectors) partitions, log-growth (g_sector) or
level-change (d_emp, thousands) targets, uniform WARN publication lags (--warn-lag),
and in-run direct USPRIV + tough payroll benchmarks (Minnesota BVAR, AR+ICSA,
Trailing12m).
Outputs: atomic per-origin checkpoints, forecast errors, diagnostics, Gate 1 and/or
bottom-up aggregate comparison tables, and hashed configuration under
output/tables/forecasts/<run_label>/.
No network, API keys, or paid calls. One numeric job at once.
Usage: .venv/bin/python code/run/run_sector_forecasts.py --run_label LABEL --source-manifest JSON --fred_snapshot LABEL --sector-ces-snapshot LABEL [--partitions two_way,four_group,ten_way] [--target g_sector|d_emp] [--include-direct] [--no-agg-own] [--benchmarks] [--warn-lag 0] [--universe non_warn] [--test_mode | --only_vintage YYYY-MM-DD] [--resume]
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import subprocess
import time
import pandas as pd
import alfred_vintages
import forecast_sources
import project
import sector_payroll
import warn_signals as signals


def _atomic_write_text(path, text):
    tmp = path.with_name(f'.{path.name}.tmp')
    tmp.write_text(text)
    tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run_label', required=True)
    parser.add_argument('--source-manifest', required=True)
    parser.add_argument('--fred_snapshot', default='2026-10-07-exp027')
    parser.add_argument('--sector-ces-snapshot', default='2026-12-01-sector-ces')
    parser.add_argument('--alfred-sector-ces-snapshot', help='Optional ALFRED vintage snapshot under data/raw/fred/ for origin-dated training CES (two_way + direct)')
    parser.add_argument('--partitions', default='two_way,four_group')
    parser.add_argument('--target', choices=['g_sector', 'd_emp'], default='g_sector')
    parser.add_argument('--include-direct', action='store_true')
    parser.add_argument('--no-agg-own', action='store_true')
    parser.add_argument('--benchmarks', action='store_true', help='Add Minnesota BVAR, AR(2)+ICSA, and Trailing12m benchmarks')
    parser.add_argument('--bvar-lam', type=float, default=0.2)
    parser.add_argument('--warn-lag', type=int, default=0, help='Publication lag in months for WARN cutoff (0=T-1, 1=T-2)')
    parser.add_argument('--universe', choices=['amendment', 'non_warn', 'headline'], default='non_warn')
    parser.add_argument('--window-months', type=int, default=137)
    parser.add_argument('--test_mode', action='store_true')
    parser.add_argument('--only_vintage')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if args.test_mode and args.only_vintage:
        parser.error('Choose at most one short-run mode')
    if args.warn_lag < 0:
        parser.error('--warn-lag must be nonnegative')
    partitions = tuple(p.strip() for p in args.partitions.split(',') if p.strip())

    manifest_path = project.path(args.source_manifest)
    summary = json.loads(manifest_path.read_text())
    paths = {
        'source_manifest': manifest_path,
        'macro': project.data_raw('fred', args.fred_snapshot, 'fred_monthly.csv'),
        'sector_ces': project.data_raw('fred', args.sector_ces_snapshot, 'sector_ces_monthly.csv'),
    }
    for key in ('notices', 'predictions', 'ces_early', 'ces_history', 'ces_refresh', 'ces_supplement', 'coverage_limits'):
        paths[key] = project.path(summary['sources'][key]['path'])
        if project.digest(paths[key]) != summary['sources'][key]['sha256']:
            raise ValueError('Source hash mismatch: ' + key)

    sources = forecast_sources.prepare_sources(paths, universe=args.universe)
    notices, frame, employment, limits = sources[:4]
    frame = sector_payroll.attach_sector_workers(frame, partitions=partitions)

    macro = pd.read_csv(paths['macro'], index_col=0, parse_dates=True)
    sector_ces = pd.read_csv(paths['sector_ces'], index_col=0, parse_dates=True)
    alfred_data = None
    if args.alfred_sector_ces_snapshot:
        if any(p != 'two_way' for p in partitions):
            parser.error('--alfred-sector-ces-snapshot currently supports --partitions two_way only')
        alfred_dir = project.data_raw('fred', args.alfred_sector_ces_snapshot, 'responses')
        alfred_data = {}
        for sid in ('USPRIV', 'USGOOD', 'CES0800000001'):
            jp = alfred_dir / f'{sid}_alfred_observations.json'
            paths[f'alfred_{sid}'] = jp
            alfred_data[sid] = alfred_vintages.parse_alfred_observations(jp)
    if macro.index.has_duplicates or not macro.index.equals(pd.date_range(macro.index.min(), macro.index.max(), freq='MS')):
        raise ValueError('Macro calendar invalid')
    if sector_ces.index.has_duplicates or not sector_ces.index.equals(pd.date_range(sector_ces.index.min(), sector_ces.index.max(), freq='MS')):
        raise ValueError('Sector CES calendar invalid')

    last_origin = min(macro.index.max(), sector_ces.index.max())
    origins = pd.date_range('2009-01-01', '2017-12-01', freq='MS').union(
        pd.date_range('2022-04-01', last_origin, freq='MS')
    )
    if args.test_mode:
        origins = pd.DatetimeIndex(['2009-01-01', '2017-12-01', '2022-04-01', '2026-09-01'])
    if args.only_vintage:
        origins = pd.DatetimeIndex([pd.Timestamp(args.only_vintage)])

    horizons = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12]
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=project.root(), text=True).strip()
    out = project.output('tables', 'forecasts', args.run_label)
    config = dict(
        code_commit=commit,
        sources={k: dict(path=str(p.relative_to(project.root())), sha256=project.digest(p)) for k, p in paths.items()},
        origins=[str(x.date()) for x in origins],
        horizons=horizons,
        partitions=list(partitions),
        target=args.target,
        include_direct=args.include_direct,
        include_agg_own=not args.no_agg_own,
        include_benchmarks=args.benchmarks,
        bvar_lam=args.bvar_lam,
        warn_lag=args.warn_lag,
        alfred_sector_ces_snapshot=args.alfred_sector_ces_snapshot,
        universe=args.universe,
        window_months=args.window_months,
    )
    cfg_path = out / 'configuration.json'
    if out.exists():
        if not args.resume:
            raise FileExistsError(f'Use a new run_label or --resume: {out}')
        if cfg_path.exists() and json.loads(cfg_path.read_text()) != config:
            raise ValueError('Resume config/hash/code mismatch')
    else:
        out.mkdir(parents=True)
    if not cfg_path.exists():
        _atomic_write_text(cfg_path, json.dumps(config, indent=2) + '\n')
    ckpt_dir = out / 'origins'
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    all_rows, diag_rows = [], []
    t0 = time.time()
    for i, origin in enumerate(origins, 1):
        label = str(origin.date())
        ckpt = ckpt_dir / f'{label}.json'
        if args.resume and ckpt.exists():
            saved = json.loads(ckpt.read_text())
            rows, diag = saved['rows'], saved['diagnostics']
        else:
            t_orig = time.time()
            warn_end = origin - pd.DateOffset(months=1 + args.warn_lag)
            visible = notices[notices['notification_reference_date'].le(warn_end)]
            admission = signals.select_ragged_states(visible, limits, '1996-07-01', warn_end, 24)
            states = admission.loc[admission['selected'], 'state'].tolist()
            if len(states) < 2:
                raise ValueError(f'Fewer than two admitted states at {label}')
            available = frame[frame['reference_date'].le(warn_end)].copy()
            rates, use = signals.monthly_panel(
                available, employment[employment['date'].le(warn_end)], states, limits, '1996-07-01', warn_end, ragged=True
            )
            panels = sector_payroll.sector_worker_panels(
                rates, use, states, '1996-07-01', warn_end, partitions=partitions
            )
            origin_ces = sector_ces
            alfred_as_of = None
            if alfred_data is not None:
                origin_ces, alfred_as_of = alfred_vintages.build_origin_ces_vintage(alfred_data, origin)
            rows, diag = sector_payroll.run_sector_origin(
                panels, macro, origin_ces, origin, horizons,
                window_months=args.window_months,
                partitions=partitions,
                target_mode=args.target,
                include_direct=args.include_direct,
                include_agg_own=not args.no_agg_own,
                include_benchmarks=args.benchmarks,
                bvar_lam=args.bvar_lam,
                warn_lag=args.warn_lag,
            )
            if alfred_as_of is not None:
                diag['alfred_as_of'] = str(alfred_as_of.date())
            diag['admitted_states'] = len(states)
            diag['elapsed_seconds'] = round(time.time() - t_orig, 3)
            _atomic_write_text(ckpt, json.dumps(dict(rows=rows, diagnostics=diag)) + '\n')
        all_rows.extend(rows)
        for key, sdiag in diag['sectors'].items():
            part_name, sec_name = key.split(':', 1)
            fdiag = diag['factor_fits'].get('Aggregate' if sec_name == 'USPRIV' else sec_name, {})
            diag_rows.append(dict(
                origin_date=label,
                partition=part_name,
                sector=sec_name,
                admitted_states=diag.get('admitted_states'),
                converged=fdiag.get('converged'),
                iterations=fdiag.get('iterations'),
                ar=fdiag.get('ar'),
                informative_states=fdiag.get('informative_states'),
                positive_cells=fdiag.get('positive_cells'),
                zero_cells=fdiag.get('zero_cells'),
                factor_failure=fdiag.get('failure'),
                max_var_root=max(sdiag['var_spectral_radius'].values()) if sdiag['var_spectral_radius'] else None,
                model_failures=json.dumps(sdiag['model_failures']) if sdiag['model_failures'] else '',
            ))
        if i % 10 == 0 or i == len(origins):
            print(f'[{i}/{len(origins)}] {label} elapsed={time.time() - t0:.1f}s rows={len(all_rows)}', flush=True)

    errors_df = sector_payroll.evaluate_sector_rows(all_rows, sector_ces)
    errors_df.to_csv(out / 'sector_forecast_errors.csv', index=False)
    pd.DataFrame(diag_rows).to_csv(out / 'run_diagnostics.csv', index=False)

    if len(origins) >= 20:
        if not args.no_agg_own and 'two_way' in partitions:
            primary, all_table = sector_payroll.summarize_gate1(errors_df, target_mode=args.target)
            primary.to_csv(out / 'gate1_primary.csv', index=False)
            all_table.to_csv(out / 'gate1_all_contrasts.csv', index=False)
        if args.include_direct:
            extra_b = ['direct_BVAR_Agg', 'direct_ARUIC_Agg', 'two_way_Agg', 'two_way_Macro', 'four_group_Agg'] if args.benchmarks else ['two_way_Agg', 'two_way_Macro']
            bu_summary, bu_errors = sector_payroll.summarize_bottomup(errors_df)
            bu_contrasts, _ = sector_payroll.summarize_bottomup(errors_df, extra_benchmarks=extra_b)
            bu_summary.to_csv(out / 'bottomup_summary.csv', index=False)
            bu_contrasts.to_csv(out / 'bottomup_contrasts.csv', index=False)
            bu_errors.to_csv(out / 'bottomup_errors.csv', index=False)
            if alfred_data is not None:
                # Also score against 3-month-after-target ALFRED realizations (BLS 3rd print)
                rel3 = alfred_vintages.realized_vintage_changes(alfred_data['USPRIV'], bu_errors['target_date'].unique(), lag_months=3)
                err3 = errors_df.copy()
                # Replace direct actuals and compute bottom-up directly on 3rd-print USPRIV
                bu3 = bu_errors.copy()
                bu3['act_d_uspriv'] = pd.to_datetime(bu3['target_date']).map(rel3)
                bu3['error'] = bu3['act_d_uspriv'] - bu3['pred_d_uspriv']
                rows3 = []
                periods3 = {
                    'historical': (bu3['origin_date'] >= '2009-01-01') & (bu3['origin_date'] <= '2017-12-01'),
                    'late_2011_17': (bu3['origin_date'] >= '2011-01-01') & (bu3['origin_date'] <= '2017-12-01'),
                    'recent_2022plus': bu3['origin_date'] >= '2022-04-01',
                }
                import numpy as np
                import forecast_tests
                for bench_name in ['direct_Agg', 'direct_BVAR_Agg']:
                    for pname, pmask in periods3.items():
                        p_df = bu3[pmask]
                        for h in sorted(bu3['horizon'].unique()):
                            sh = p_df[p_df['horizon'] == h]
                            b = sh[sh['model_name'] == bench_name].set_index('origin_date')['error'].dropna()
                            if b.empty:
                                continue
                            for mname in sorted(sh['model_name'].unique()):
                                m = sh[sh['model_name'] == mname].set_index('origin_date')['error'].dropna()
                                joined = pd.concat([b.rename('b'), m.rename('m')], axis=1).dropna()
                                if len(joined) < 5:
                                    continue
                                eb, em = joined['b'].to_numpy(), joined['m'].to_numpy()
                                rb, rm = float(np.sqrt(np.mean(eb ** 2))), float(np.sqrt(np.mean(em ** 2)))
                                stat, p1 = (0.0, 0.5) if mname == bench_name else forecast_tests.dm_hln(eb, em, int(h), dates=pd.DatetimeIndex(joined.index))
                                p2 = 1.0 if mname == bench_name else (float(2.0 * min(p1, 1.0 - p1)) if np.isfinite(p1) else float('nan'))
                                rows3.append(dict(period=pname, horizon=int(h), model=mname, benchmark=bench_name, n=len(joined), rmspe_bench=rb, rmspe_model=rm, ratio=rm / rb, dm_stat=float(stat), dm_p_two_sided=p2))
                pd.DataFrame(rows3).to_csv(out / 'bottomup_summary_3rdprint.csv', index=False)
            print('Bottom-up summary written:', out / 'bottomup_summary.csv', flush=True)
    else:
        print(f'Short run ({len(origins)} origins): skipping evaluation tables.', flush=True)


if __name__ == '__main__':
    main()
