"""Compare complete warn-live historical count support with K&L's ragged inputs.

Python extends existing frozen notice and pandas/XLSX diagnostics; no R rewrite
of shared data machinery. Inputs: notice snapshot, K&L monthly workbook, frozen
coverage-limit JSON and original state CSVs. Outputs: NEW monthly/state/period
CSVs, source hashes/schema audit and support PNG/PDF. No network, API keys, paid
calls or model fits. Conditional quiet-month zeros are not certified coverage.
Usage: .venv/bin/python code/explore/audit_warn_history.py --output NEW_DIR --figure-output NEW_DIR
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
import geography
import warn_signals
import warn_history


def state_csv_inventory(folder, states, kl):
    """Check whether original notice exports can reproduce monthly target counts."""
    records = []; hashes = {}; discrepancies = []
    for state in states:
        path = folder/state/f'WARN_{state}_clean_NAICS.csv'
        if not path.exists():
            records.append(dict(state=state, source_available=False)); continue
        hashes[str(path.relative_to(project.root()))] = warn_signals.digest(path)
        x = pd.read_csv(path, low_memory=False)
        year = pd.to_numeric(x.year_notice, errors='coerce')
        month = pd.to_numeric(x.month_notice, errors='coerce')
        usable = year.notna() & month.between(1, 12)
        dates = pd.to_datetime(dict(year=year[usable].astype(int), month=month[usable].astype(int), day=1))
        workers = pd.to_numeric(x.num_affected, errors='coerce')
        sums = pd.DataFrame(dict(date=dates, workers=workers[usable])).groupby('date').workers.sum(min_count=1)
        target = kl[state].dropna(); same = target.index.intersection(sums.dropna().index)
        delta = sums.reindex(same)-target.reindex(same)
        records.append(dict(state=state, source_available=True, rows=len(x),
            labels=int(x.naics_2digit.notna().sum()), label_years=json.dumps(sorted(year[x.naics_2digit.notna()].dropna().astype(int).unique().tolist())),
            employer_fields=json.dumps([c for c in x if any(w in c.lower() for w in ['employer','company','business','name'])]),
            valid_notice_month_rows=int(usable.sum()), shared_months=len(same),
            exact_worker_months=int(np.isclose(delta, 0, rtol=0, atol=1e-8).sum()),
            absolute_difference_workers=float(delta.abs().sum()), columns=json.dumps(list(x.columns))))
        for date in same[~np.isclose(delta, 0, rtol=0, atol=1e-8)]:
            discrepancies.append(dict(state=state,date=date,csv_workers=float(sums.loc[date]),workbook_workers=float(target.loc[date])))
    return pd.DataFrame(records), hashes, pd.DataFrame(discrepancies,columns=['state','date','csv_workers','workbook_workers'])


def plots(monthly, panel, states, output):
    fig, axes = plt.subplots(3,1,figsize=(13,9),sharex=True,layout='constrained')
    axes[0].plot(monthly.date,monthly.kl_states.where(monthly.kl_total_workers.notna()),label='K&L monthly input states',color='#333333')
    axes[0].plot(monthly.date,monthly.live_states_reported,label='warn-live reported-count support',color='#0072B2')
    axes[0].plot(monthly.date,monthly.live_states_conditional,label='warn-live conservative complete cells',color='#D55E00')
    axes[0].plot(monthly.date,monthly.shared_states.where(monthly.kl_total_workers.notna()),label='Shared conditional state support',color='#D55E00')
    axes[0].set_ylabel('States');axes[0].legend(frameon=False,ncol=1)
    axes[1].plot(monthly.date,100*monthly.kl_input_mass_reported_fraction,color='#0072B2',label='Reported-count candidate')
    axes[1].plot(monthly.date,100*monthly.kl_input_mass_supported_fraction,color='#D55E00',label='Conservative complete cells')
    axes[1].legend(frameon=False)
    axes[1].set_ylabel('K&L input worker mass\nin supported cells (%)');axes[1].set_ylim(0,105)
    for column,label,color in [('kl_reported_shared_workers','K&L counts, shared reported support','#333333'),('live_reported_shared_workers','warn-live reported counts, same states','#0072B2')]:
        axes[2].plot(monthly.date,monthly[column]/1000,label=label,color=color,lw=1)
    axes[2].set_ylabel('Known workers (thousands)');axes[2].legend(frameon=False)
    for ax in axes:ax.grid(alpha=.2)
    fig.suptitle('Reconstructing historical K&L inputs from warn-live')
    axes[2].set_xlabel('Raw counts, not WARN-hat factors. Conditional support is not a completeness certificate. Different source vintages.')
    for ext in ['png','pdf']:fig.savefig(output/f'historical_support.{ext}',dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(1,2,figsize=(15,9),sharey=True,layout='constrained')
    for ax,column,title in zip(axes,['kl_workers','reported_workers_candidate'],['K&L observed input months','warn-live reported-count archive-span months']):
        data=panel.pivot(index='state',columns='date',values=column).reindex(states)
        ax.imshow(data.notna().to_numpy(),aspect='auto',interpolation='nearest',cmap='Blues',vmin=0,vmax=1)
        ticks=[i for i,d in enumerate(data.columns) if d.month==1 and d.year%5==0]
        ax.set_xticks(ticks,[str(data.columns[i].year) for i in ticks]);ax.set_title(title)
        ax.set_yticks(range(len(states)),states)
    fig.suptitle('K&L 28-state geography · absence of reconstructed support remains missing')
    for ext in ['png','pdf']:fig.savefig(output/f'state_history.{ext}',dpi=180)
    plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--notices',default=str(project.data_raw('warn_live','2026-10-06-bc03ef628e50.csv.gz')))
    parser.add_argument('--kl',default=str(project.data_raw('kl_replication','Sections4_5_62_Appdx','data_input','WARNData_NSA_20211230.xlsx')))
    parser.add_argument('--coverage-limits',default=str(project.data_raw('warn_live','2026-10-07-coverage','coverage_limits.json')))
    parser.add_argument('--last-month',default='2026-08-01')
    parser.add_argument('--output',required=True);parser.add_argument('--figure-output',required=True);args=parser.parse_args()
    output=project.path(args.output);figure_output=project.path(args.figure_output)
    if output.exists() or figure_output.exists():raise FileExistsError('Use NEW output folders')
    paths={'notices':project.path(args.notices),'kl':project.path(args.kl),'limits':project.path(args.coverage_limits)}
    raw=pd.read_csv(paths['notices'],low_memory=False);frame=warn_history.prepare_notices(raw)
    original=pd.read_excel(paths['kl'],index_col=0)
    original.index=pd.to_datetime(original.index)
    kl=original.drop(columns=warn_history.KL_EXCLUDED)
    if set(kl)!=set(geography.KL_STATE_ABBREVS):raise ValueError('Actual K&L universe disagrees with geography')
    if original.index.has_duplicates or not original.index.equals(pd.date_range(original.index.min(),original.index.max(),freq='MS')):raise ValueError('Invalid K&L calendar')
    if (original.stack()<0).any():raise ValueError('Negative K&L workers')
    states=sorted(kl.columns);limits=json.loads(paths['limits'].read_text())
    panel=warn_history.monthly_counts(frame,states,'1996-07-01',args.last_month,limits)
    target=kl.rename_axis('date').rename_axis('state',axis=1).stack(future_stack=True).rename('kl_workers').reset_index()
    panel=panel.merge(target,on=['state','date'],how='left',validate='one_to_one')
    inventory=warn_history.state_inventory(frame,kl,panel);periods=pd.concat([warn_history.overlap_summaries(panel).assign(scenario='conservative'),warn_history.overlap_summaries(panel,'reported_workers_candidate').assign(scenario='reported_counts')],ignore_index=True);monthly=warn_history.pooled_comparisons(panel)
    original_records,extra_hashes,differences=state_csv_inventory(project.data_raw('kl_replication','Sections2_3','data','data_input','2021m12update2','state_WARN'),states,kl)
    output.mkdir(parents=True);figure_output.mkdir(parents=True)
    for name,data in [('state_months',panel),('state_inventory',inventory),('period_overlap',periods),('monthly_support',monthly),('original_notice_schemas',original_records),('original_monthly_discrepancies',differences)]:data.to_csv(output/f'{name}.csv',index=False)
    plots(monthly,panel,states,figure_output)
    sources={str(path.relative_to(project.root())):warn_signals.digest(path) for path in paths.values()};sources.update(extra_hashes)
    summary=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True,cwd=project.root()).strip(),source_hashes=sources,
        notices=len(raw),unique_keys=raw.dedupe_key.nunique(),original_shape=list(original.shape),kl_states=states,
        start='1996-07-01',end=args.last_month,periods=periods[periods.state=='ALL'].to_dict('records'),
        checks=dict(unique_state_months=not panel.duplicated(['state','date']).any(),conditional_zero_outside_span=int((panel.conditional_zero&~panel.inside_reference_span).sum()),invalid_source_workers=int(frame.invalid_workers.sum()),kl_internal_missing_states=int(inventory.kl_internal_missing.gt(0).sum())),
        limitations=['Current snapshot, not historical availability vintages','Annual reference presence and quiet-month zeros conditional, not certified coverage','Source-report-year coverage limits applied conservatively to notification years','Revision/scope worker masks conservative; raw known activity retained','Effective dates are diagnostics only, not substituted into notification counts','Raw monthly input sums are not factor-implied WARN-hat'])
    summary['output_hashes']={str(p.relative_to(project.root())):warn_signals.digest(p) for p in [*output.glob('*.csv'),*figure_output.glob('*')]}
    (output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary['periods'],indent=2))


if __name__=='__main__':main()
