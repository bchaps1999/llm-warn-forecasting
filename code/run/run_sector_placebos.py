"""Run EXP-041 Stage 2B employer-block random-split placebos for bottom-up payrolls.

Python extends the EXP-036 OSCAR shard/assemble workflow (code/run/run_forecasts.py)
for bottom-up two-way Goods/Services payroll forecasting (code/lib/sector_placebo.py).
Inputs: frozen EXP-036 source manifest, frozen FRED macro snapshot, dated national
SA sector CES snapshot, and placebo draw count/seed. Supports --origin-shard i/N
for Slurm array jobs and --resume for assembly without refitting.
Outputs: per-origin checkpoints (origins/<date>.json + <date>.npz), real forecast
rows (real_forecasts.csv), placebo evaluation summary (placebo_summary.csv),
placebo accounting (placebo_accounting.json), run diagnostics (run_diagnostics.csv),
and configuration.json under output/tables/forecasts/<run_label>/.
No network, API keys, or paid calls.
Usage: .venv/bin/python code/run/run_sector_placebos.py --run_label LABEL --source-manifest JSON --fred_snapshot LABEL --sector-ces-snapshot LABEL --placebo-draws 499 [--placebo-seed 41] [--origin-shard i/N] [--test_mode] [--resume]
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import hashlib
import json
import subprocess
import time
import numpy as np
import pandas as pd
import forecast_sources
import project
import sector_payroll
import sector_placebo
import warn_signals as signals


def _parse_shard(spec):
    part, total = spec.split('/')
    idx, n = int(part), int(total)
    if idx < 1 or idx > n:
        raise ValueError(f'Invalid shard spec: {spec}')
    return idx, n


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run_label', required=True)
    parser.add_argument('--source-manifest', required=True)
    parser.add_argument('--fred_snapshot', default='2026-10-07-exp027')
    parser.add_argument('--sector-ces-snapshot', default='2026-12-01-sector-ces')
    parser.add_argument('--universe', choices=['amendment', 'non_warn', 'headline'], default='non_warn')
    parser.add_argument('--window-months', type=int, default=137)
    parser.add_argument('--bvar-lam', type=float, default=0.2)
    parser.add_argument('--placebo-draws', type=int, default=499)
    parser.add_argument('--placebo-seed', type=int, default=41)
    parser.add_argument('--origin-shard', help='i/N: compute every N-th origin starting at i (1-based); skip assembly')
    parser.add_argument('--test_mode', action='store_true')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()

    manifest_path = project.path(args.source_manifest)
    summary = json.loads(manifest_path.read_text())
    paths = {
        'source_manifest': manifest_path,
        'macro': project.data_raw('fred', args.fred_snapshot, 'fred_monthly.csv'),
        'sector_ces': project.data_raw('fred', args.sector_ces_snapshot, 'sector_ces_monthly.csv'),
    }
    for key in ('notices', 'predictions', 'ces_early', 'ces_history', 'ces_refresh', 'ces_supplement', 'coverage_limits'):
        paths[key] = project.path(summary['sources'][key]['path'])
        if signals.digest(paths[key]) != summary['sources'][key]['sha256']:
            raise ValueError('Source hash mismatch: ' + key)

    sources = forecast_sources.prepare_sources(paths, universe=args.universe)
    notices, frame, employment, limits = sources[:4]
    frame = sector_payroll.attach_sector_workers(frame, partitions=('two_way',))

    pseudo_g, pseudo_s = sector_placebo.placebo_goods_assignments(frame, args.placebo_draws, args.placebo_seed)
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(pseudo_g).tobytes())
    placebo_hash = h.hexdigest()

    real_g_total = float(frame['Goods'].fillna(0.0).sum())
    pg_totals = pseudo_g.sum(axis=0)
    accounting = dict(
        draws=int(args.placebo_draws),
        seed=int(args.placebo_seed),
        placebo_assignment_sha256=placebo_hash,
        real_goods_total=real_g_total,
        pseudo_goods_ratio_min=float(pg_totals.min() / real_g_total),
        pseudo_goods_ratio_max=float(pg_totals.max() / real_g_total),
    )

    macro = pd.read_csv(paths['macro'], index_col=0, parse_dates=True)
    sector_ces = pd.read_csv(paths['sector_ces'], index_col=0, parse_dates=True)
    last_origin = min(macro.index.max(), sector_ces.index.max())
    origins = pd.date_range('2009-01-01', '2017-12-01', freq='MS').union(
        pd.date_range('2022-04-01', last_origin, freq='MS')
    )
    if args.test_mode:
        origins = pd.DatetimeIndex(['2009-01-01', '2017-12-01', '2022-04-01', '2026-09-01'])

    horizons = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12]
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=project.root(), text=True).strip()
    out = project.output('tables', 'forecasts', args.run_label)
    ckpt_dir = out / 'origins'
    ckpt_dir.mkdir(parents=True, exist_ok=True)

    config = dict(
        code_commit=commit,
        sources={k: dict(path=str(p.relative_to(project.root())), sha256=signals.digest(p)) for k, p in paths.items()},
        origins=[str(x.date()) for x in origins],
        horizons=horizons,
        universe=args.universe,
        window_months=args.window_months,
        bvar_lam=args.bvar_lam,
        placebo_draws=args.placebo_draws,
        placebo_seed=args.placebo_seed,
        placebo_assignment_sha256=placebo_hash,
    )
    cfg_path = out / 'configuration.json'
    if not cfg_path.exists():
        cfg_path.write_text(json.dumps(config, indent=2) + '\n')

    if args.origin_shard:
        shard_i, shard_n = _parse_shard(args.origin_shard)
        work_indices = list(range(shard_i - 1, len(origins), shard_n))
    else:
        work_indices = list(range(len(origins)))

    t0 = time.time()
    for step, idx in enumerate(work_indices, 1):
        origin = origins[idx]
        label = str(origin.date())
        j_path = ckpt_dir / f'{label}.json'
        n_path = ckpt_dir / f'{label}.npz'
        if (args.resume or args.origin_shard) and j_path.exists() and n_path.exists():
            continue
        t_orig = time.time()
        end = origin - pd.offsets.MonthBegin(1)
        visible = notices[notices['notification_reference_date'].le(end)]
        admission = signals.select_ragged_states(visible, limits, '1996-07-01', end, 24)
        states = admission.loc[admission['selected'], 'state'].tolist()
        available = frame[frame['reference_date'].le(end)].copy()
        rates, use = signals.monthly_panel(
            available, employment[employment['date'].le(end)], states, limits, '1996-07-01', end, ragged=True
        )
        real_rows, p_preds, diag = sector_placebo.run_placebo_origin(
            rates, use, frame, pseudo_g, pseudo_s, states, macro, sector_ces, origin, horizons,
            window_months=args.window_months, bvar_lam=args.bvar_lam,
        )
        diag['elapsed_seconds'] = round(time.time() - t_orig, 3)
        np.savez_compressed(n_path, preds=p_preds)
        j_path.write_text(json.dumps(dict(rows=real_rows, diagnostics=diag)) + '\n')
        print(f'[{step}/{len(work_indices)}] {label} elapsed={diag["elapsed_seconds"]}s total={time.time()-t0:.1f}s fail={diag["placebo_factor_failures"]}', flush=True)

    if args.origin_shard:
        print(f'Shard {args.origin_shard} complete.', flush=True)
        return

    # Assemble all origins
    all_real, diag_rows = [], []
    p_all = np.full((len(origins), args.placebo_draws, 2, len(horizons)), np.nan, dtype=float)
    for idx, origin in enumerate(origins):
        label = str(origin.date())
        saved = json.loads((ckpt_dir / f'{label}.json').read_text())
        all_real.extend(saved['rows'])
        diag_rows.append(saved['diagnostics'])
        p_all[idx] = np.load(ckpt_dir / f'{label}.npz')['preds']

    real_df = pd.DataFrame(all_real)
    real_df.to_csv(out / 'real_forecasts.csv', index=False)
    pd.DataFrame(diag_rows).to_csv(out / 'run_diagnostics.csv', index=False)
    (out / 'placebo_accounting.json').write_text(json.dumps(accounting, indent=2) + '\n')
    np.savez_compressed(out / 'placebo_preds.npz', preds=p_all, origins=np.array([str(x.date()) for x in origins]), horizons=np.array(horizons))

    if len(origins) >= 20:
        summary_df = sector_placebo.summarize_placebos(real_df, p_all, origins, horizons, sector_ces)
        summary_df.to_csv(out / 'placebo_summary.csv', index=False)
        print('Placebo summary written:', out / 'placebo_summary.csv', flush=True)
    else:
        print(f'Short run ({len(origins)} origins): skipping placebo summary table.', flush=True)


if __name__ == '__main__':
    main()
