"""Run rebuilt masked WARN forecasting comparisons and archived K&L benchmarks.

Python extends existing AR1/VAR helpers. Inputs: verified monthly rates and optional
EXP-026 source lineage for per-origin ragged reconstruction,
EXP-024 four-group state cells, frozen macro snapshot and K&L real-time XLSX.
Outputs: durable per-origin checkpoints, fitted features/diagnostics, forecast
errors, matched origin audit and hash/config provenance under NEW run label.
No network/API keys/paid calls. Source vintages and state choices retrospective;
all numerical transforms/fits use rows through T-1 only;137-month VAR window. One numeric job at once.
EXP-036: --source-manifest replaces the signals folder for historical sources;
--universe filters notices (DEC-030); --component-hats adds tradable, nontradable,
labelled-subpanel and closure hats; --placebo-draws adds fixed seeded placebo splits
(assignments saved under origins/, hash in configuration.json). --origin-shard i/N
computes only checkpoints of every N-th origin (Slurm arrays) and skips assembly; a
final run without it (--resume) assembles the same outputs as a serial run.
Placebo-model forecast errors go to placebo_forecast_errors.csv.gz (Git-ignored).
Usage: .venv/bin/python code/run/run_forecasts.py --run_label LABEL [--test_mode | --subsample | --only_vintage YYYY-MM-DD] [--transform rate|log1p] [--resume] [--historical --signals FOLDER --fred_snapshot LABEL] [--with-hat] [--hat-sectors] [--kl-combination] [--source-manifest JSON --universe non_warn --component-hats --placebo-draws 100]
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
import project
import warn_signals
import forecast_pipeline as pipeline
import forecast_sources
import warn_components


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run_label',required=True)
    parser.add_argument('--signals',default=str(project.output('tables','signals','exp020_worker_complete')))
    parser.add_argument('--group-cells',default=str(project.output('tables','vacancies','exp024_checked','state_group_cells.csv')))
    parser.add_argument('--fred_snapshot',default='2026-10-02')
    parser.add_argument('--kl-archive',default=str(project.data_raw('kl_replication','Sections4_5_62_Appdx','section_6_2','warn_factors_rt.xlsx')))
    parser.add_argument('--test_mode',action='store_true');parser.add_argument('--subsample',action='store_true')
    parser.add_argument('--only_vintage');parser.add_argument('--transform',choices=['rate','log1p'],default='rate')
    parser.add_argument('--with-hat',action='store_true',help='Compare log-count factor and backtransformed hat levels/changes')
    parser.add_argument('--hat-sectors',action='store_true',help='Add fixed T/NT and four-group composition to hat level/change benchmarks')
    parser.add_argument('--kl-combination',action='store_true',help='Historical exact archived origins: combine K&L and own hat, then four-group composition')
    parser.add_argument('--historical',action='store_true',help='Reconstruct ragged source support at every origin')
    parser.add_argument('--window-months',type=int,default=137)
    parser.add_argument('--source-manifest',help='Historical sources JSON from build_forecast_sources.py (replaces --signals)')
    parser.add_argument('--universe',choices=['amendment','non_warn','headline'],default='amendment')
    parser.add_argument('--component-hats',action='store_true',help='EXP-036 tradable, nontradable, subpanel and closure count-hats')
    parser.add_argument('--breadth-hats',action='store_true',help='EXP-039 firm, effective-firm, county, sector-breadth and avg-size count-hats')
    parser.add_argument('--warn-lag',type=int,default=0,help='Publication lag in months for WARN cutoff (0=T-1 default, 1=T-2)')
    parser.add_argument('--firm-col',choices=['firm_id_clean','employer_key','normalized_name'],default='firm_id_clean')
    parser.add_argument('--placebo-draws',type=int,default=0);parser.add_argument('--placebo-seed',type=int,default=36)
    parser.add_argument('--origin-shard',help='i/N: compute checkpoints for origins i, i+N, ... only (1-based); no assembly')
    parser.add_argument('--resume',action='store_true');args=parser.parse_args()
    if sum([args.test_mode,args.subsample,bool(args.only_vintage)])>1:parser.error('Choose at most one short-run mode')
    if args.hat_sectors and not args.with_hat:parser.error('--hat-sectors requires --with-hat')
    if args.kl_combination and not (args.with_hat and args.historical):parser.error('--kl-combination requires --historical --with-hat')
    if (args.component_hats or args.breadth_hats or args.placebo_draws or args.universe!='amendment' or args.source_manifest) and not (args.historical and args.with_hat and args.source_manifest):
        parser.error('EXP-036/039 options require --historical --with-hat --source-manifest')
    if args.warn_lag<0:parser.error('--warn-lag must be nonnegative')
    if args.placebo_draws and not args.component_hats:parser.error('--placebo-draws requires --component-hats')
    if args.source_manifest:
        manifest_path=project.path(args.source_manifest);summary=json.loads(manifest_path.read_text())
        paths={'source_manifest':manifest_path,'macro':project.data_raw('fred',args.fred_snapshot,'fred_monthly.csv'),'kl':project.path(args.kl_archive)}
    else:
        folder=project.path(args.signals);summary=json.loads((folder/'summary.json').read_text())
        paths={'rates':folder/'monthly_rates.csv','signal_summary':folder/'summary.json','groups':project.path(args.group_cells),
            'macro':project.data_raw('fred',args.fred_snapshot,'fred_monthly.csv'),'kl':project.path(args.kl_archive)}
        if warn_signals.digest(paths['rates'])!=summary['files']['monthly_rates.csv']:raise ValueError('WARN snapshot hash mismatch')
    source_bundle=None;placebo_hash=None
    if args.source_manifest:
        for key in ('notices','predictions','ces_early','ces_history','ces_refresh','ces_supplement','coverage_limits'):
            paths[key]=project.path(summary['sources'][key]['path'])
            if warn_signals.digest(paths[key])!=summary['sources'][key]['sha256']:raise ValueError('Source hash mismatch: '+key)
        source_bundle=forecast_sources.prepare_sources(paths,args.universe,args.placebo_draws,args.placebo_seed)
        rates=None;cells=pd.DataFrame()
        if args.placebo_draws:
            extras=source_bundle[4];digest=hashlib.sha256()
            for key in ('pseudo_t','pseudo_c'):digest.update(np.ascontiguousarray(extras[key]).tobytes())
            placebo_hash=digest.hexdigest()
    elif args.historical:
        paths.pop('groups')
        for key in ('notices','predictions','ces_early','ces_history','ces_refresh','ces_supplement','coverage_limits'):
            paths[key]=project.path(summary['sources'][key]['path'])
            if warn_signals.digest(paths[key])!=summary['sources'][key]['sha256']:raise ValueError('Source hash mismatch: '+key)
        source_bundle=forecast_sources.prepare_sources(paths)
        rates=pd.read_csv(paths['rates'],parse_dates=['date']);cells=pd.DataFrame()
    else:
        group_summary=json.loads((paths['groups'].parent/'summary.json').read_text())
        if warn_signals.digest(paths['groups'])!=group_summary['outputs'][str(paths['groups'].relative_to(project.root()))]:raise ValueError('Group cell hash mismatch')
        rates=pd.read_csv(paths['rates'],parse_dates=['date']);cells=pd.read_csv(paths['groups'],parse_dates=['date'])
    macro=pd.read_csv(paths['macro'],index_col=0,parse_dates=True)
    if macro.index.has_duplicates or not macro.index.equals(pd.date_range(macro.index.min(),macro.index.max(),freq='MS')):raise ValueError('Macro calendar invalid')
    archives={name:pd.read_excel(paths['kl'],sheet_name=sheet,index_col=0) for name,sheet in [('KL_ArchivedWARN','warn_hat'),('KL_ArchivedFactor','factors')]}
    for archive in archives.values():
        archive.index=pd.to_datetime(archive.index);archive.columns=pd.to_datetime(archive.columns)
        if archive.index.has_duplicates or archive.columns.has_duplicates:raise ValueError('Duplicate K&L archive dates')
    last_origin=macro.index.max() if rates is None else min(rates.date.max()+pd.offsets.MonthBegin(1),macro.index.max())
    long_origins=pd.date_range('2009-01-01','2017-12-01',freq='MS').union(pd.date_range('2022-04-01',last_origin,freq='MS'))
    if args.test_mode:long_origins=pd.DatetimeIndex(['2009-01-01','2017-12-01','2022-04-01','2026-09-01'])
    if args.subsample:long_origins=long_origins[::6]
    if args.only_vintage:long_origins=pd.DatetimeIndex([pd.Timestamp(args.only_vintage)])
    if args.kl_combination:
        long_origins=long_origins[(long_origins<='2017-12-01')&long_origins.isin(archives['KL_ArchivedWARN'].columns)]
        if long_origins.empty:raise ValueError('No requested archived historical origins')
    origins={'ragged':long_origins} if args.historical else {'long':long_origins,'modern':long_origins[long_origins>=pd.Timestamp('2022-04-01')]}
    horizons=[0,1,2,3,4,5,6,7,8,9,12,18,24]
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip()
    config=dict(code_commit=commit,sources={k:dict(path=str(p.relative_to(project.root())),sha256=warn_signals.digest(p)) for k,p in paths.items()},
        origins={k:[str(x.date()) for x in v] for k,v in origins.items()},horizons=horizons,transform=args.transform,window_months=args.window_months,historical=args.historical,with_hat=args.with_hat,hat_sectors=args.hat_sectors,kl_combination=args.kl_combination,
        universe=args.universe,component_hats=args.component_hats,breadth_hats=args.breadth_hats,warn_lag=args.warn_lag,firm_col=args.firm_col,placebo_draws=args.placebo_draws,placebo_seed=args.placebo_seed,placebo_assignment_sha256=placebo_hash,
        factor_inputs='Stationary level aggregate + residual share factors; archived KL first differences',
        hat_design='Positive log worker counts; centered log calendar effects; fixed origin-state common-component sum exp(mean+std*loading*factor); factor/hat level and change controls' if args.with_hat else None,
        covid_mask='2020-01..2021-12 input NaNs, VAR current/3 prior calendar months excluded',
        limitations=['Origin-specific source admission/support' if args.historical else 'Fixed retrospective state selection','Current-vintage WARN/CES/macroeconomic reconstruction','No historical release lag replay','K&L archive ends2021Dec; no later vintage substitution','Four groups use aggregate common support; education/health reference'])
    out=project.output('tables','forecasts',args.run_label)
    shard=None
    if args.origin_shard:
        index,count=(int(x) for x in args.origin_shard.split('/'))
        if not 1<=index<=count:parser.error('--origin-shard needs 1 <= i <= N')
        shard=(index,count);out.mkdir(parents=True,exist_ok=True)
        temporary=out/f'.configuration.{index}.tmp';temporary.write_text(json.dumps(config,indent=2)+'\n')
        if not (out/'configuration.json').exists():temporary.replace(out/'configuration.json')
        else:temporary.unlink()
        if json.loads((out/'configuration.json').read_text())!=config:raise ValueError('Shard config/hash/code mismatch')
    elif out.exists():
        if not args.resume:raise FileExistsError('Use new run label or --resume')
        if json.loads((out/'configuration.json').read_text())!=config:raise ValueError('Resume config/hash/code mismatch')
    else:out.mkdir(parents=True);(out/'configuration.json').write_text(json.dumps(config,indent=2)+'\n')
    checkpoint=out/'origins';checkpoint.mkdir(exist_ok=True);all_rows=[];diagnostics=[]  # all_rows holds one DataFrame per origin
    if placebo_hash and shard is None and not (checkpoint/'placebo_assignments.npz').exists():
        np.savez_compressed(checkpoint/'placebo_assignments.npz',pseudo_t=source_bundle[4]['pseudo_t'],pseudo_c=source_bundle[4]['pseudo_c'])
    if placebo_hash and shard is None:
        warn_components.placebo_accounting(source_bundle[1],source_bundle[4]['pseudo_t'],source_bundle[4]['pseudo_c']).to_csv(out/'placebo_accounting.csv',index=False)
    for panel,dates in origins.items():
        if shard is not None:dates=dates[shard[0]-1::shard[1]]
        for origin in dates:
            name=f'{panel}_{origin:%Y%m}';record=checkpoint/(name+'.json')
            if record.exists():result=json.loads(record.read_text())
            else:
                start=time.time()
                try:
                    audit=None;origin_rates,origin_cells=rates,cells;extra=None
                    if source_bundle is not None and (args.component_hats or args.breadth_hats):origin_rates,origin_cells,audit,extra=forecast_sources.rebuild_origin(source_bundle,origin,with_components=args.component_hats,with_breadth=args.breadth_hats,warn_lag=args.warn_lag,firm_col=args.firm_col)
                    elif source_bundle is not None:origin_rates,origin_cells,audit=forecast_sources.rebuild_origin(source_bundle,origin,warn_lag=args.warn_lag)
                    rows,diag,features=pipeline.run_origin(origin_rates,origin_cells,macro,archives,origin,panel,horizons,args.transform,args.window_months,args.with_hat,args.hat_sectors,args.kl_combination,extra,warn_lag=args.warn_lag)
                    if audit is not None:diag['source_support']=audit
                    features.drop(columns=[c for c in features if c[:2] in ('PT','PC')]).to_csv(checkpoint/(name+'_features.csv'),index=False)
                    result=dict(rows=rows,diagnostics=diag)
                except (ValueError,RuntimeError) as error:result=dict(rows=[],diagnostics=dict(panel=panel,origin_date=str(origin.date()),factor_failure=str(error)))
                result['elapsed_seconds']=time.time()-start
                temporary=record.with_suffix('.tmp');temporary.write_text(json.dumps(result,indent=2)+'\n');temporary.replace(record)
            if result['rows']:all_rows.append(pd.DataFrame(result['rows']))
            diagnostics.append(dict(panel=panel,origin_date=str(origin.date()),elapsed_seconds=result['elapsed_seconds'],failure=json.dumps(result['diagnostics'].get('model_failures',{})),factor_failure=result['diagnostics'].get('factor_failure','')))
            print(f'{panel} {origin:%Y-%m}: {len(result["rows"])} forecasts, {result["elapsed_seconds"]:.1f}s, {diagnostics[-1]["factor_failure"]}',flush=True)
    if shard is not None:
        print(f'Shard {shard[0]}/{shard[1]} complete: {len(diagnostics)} origins',flush=True);return
    pd.DataFrame(diagnostics).to_csv(out/'run_diagnostics.csv',index=False)
    forecasts=pipeline.evaluate_rows(pd.concat(all_rows,ignore_index=True),macro)
    placebo_rows=forecasts.model.map(pipeline.is_placebo)
    forecasts[~placebo_rows].to_csv(out/'unmatched_forecasts.csv',index=False)
    kept=[];alignment=[]
    for panel,x in forecasts.groupby('panel'):
        draws=args.placebo_draws if args.component_hats else None
        core=[m for m in pipeline.model_columns(panel,args.with_hat,args.hat_sectors,args.kl_combination,draws,breadth_hats=args.breadth_hats) if not m.startswith('KL_') and not pipeline.is_placebo(m)]
        sets=[set(x[x.model==m].origin_date) for m in core];common=set.intersection(*sets)
        alignment.append(dict(panel=panel,requested=len(origins[panel]),common=len(common),core_models=core))
        placebo=x[x.model.map(pipeline.is_placebo)]
        alignment[-1]['placebo_models_with_rows']=int(placebo.model.nunique())
        kept.append(x[x.origin_date.isin(common)])
    forecasts=pd.concat(kept,ignore_index=True);placebo_rows=forecasts.model.map(pipeline.is_placebo)
    forecasts[~placebo_rows].to_csv(out/'forecast_errors.csv',index=False)
    if placebo_rows.any():  # large; Git-ignored, hash recorded by the experiment note
        forecasts[placebo_rows].to_csv(out/'placebo_forecast_errors.csv.gz',index=False)
    (out/'alignment.json').write_text(json.dumps(alignment,indent=2)+'\n')
    print(json.dumps(alignment,indent=2),flush=True)


if __name__=='__main__':main()
