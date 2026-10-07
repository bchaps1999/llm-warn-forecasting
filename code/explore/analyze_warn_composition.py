"""Investigate tradable WARN shares, employment structure and measurement support.

Python extends the existing WARN classification/CES analysis. Inputs: verified
saved signal tables and frozen source notices/predictions. Outputs: NEW annual
and endpoint tables, exact accounting decomposition, geography/date/classifier/
scope/large-event sensitivities, diagnostics and PNG/PDF figures. No network,
API keys, paid calls or model fits. Full-sample descriptive, not causal evidence.
Usage: .venv/bin/python code/explore/analyze_warn_composition.py --signals DIR --notices CSV --predictions CSV --output NEW_DIR --figure-output NEW_DIR
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import subprocess
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import project
import warn_signals as signals
import warn_composition as composition


def plot_results(annual,drivers,figures):
    plt.rcParams.update({'axes.spines.top':False,'axes.spines.right':False,'font.size':10})
    fig,axs=plt.subplots(3,2,figsize=(14,11),sharex='col',layout='constrained')
    for column,panel in enumerate(('long','modern')):
        x=annual[annual.panel==panel]
        axs[0,column].plot(x.year,100*x.tradable_layoff_share,label='WARN worker share',lw=2)
        axs[0,column].plot(x.year,100*x.tradable_employment_share,label='Matched employment share',color='gray')
        axs[0,column].set_title('12-state long history' if panel=='long' else '28-state modern panel',loc='left',weight='bold')
        axs[0,column].set_ylabel('Tradable share (%)')
        for key,label in [('tradable_layoff_share','Observed share'),('fixed_sector_mix_share','Fixed sector employment mix'),
                          ('fixed_geography_share','Fixed geography'),('fixed_joint_mix_share','Fixed geography + sector mix')]:
            axs[1,column].plot(x.year,100*x[key],label=label)
        axs[1,column].set_ylabel('Worker share / counterfactual (%)')
        axs[2,column].plot(x.year,x.relative_tradable_layoff_intensity,color='#8c3a74')
        axs[2,column].axhline(1,color='gray',lw=.8);axs[2,column].set_ylabel('Tradable / nontradable layoff rates')
    for ax in axs.flat:
        ax.grid(alpha=.15);ax.axvspan(2020,2021,color='gray',alpha=.10)
    for ax in axs[:2].flat:ax.legend(frameon=False,fontsize=8)
    fig.suptitle('Observed WARN composition and employment-adjusted diagnostics')
    fig.supxlabel('2026 is January–August. Matched observed cells only; counterfactuals do not repair missing notices.')
    for extension in ('png','pdf'):fig.savefig(figures/f'composition_diagnostics.{extension}',dpi=180)
    plt.close(fig)
    fig,axs=plt.subplots(1,2,figsize=(14,6),layout='constrained')
    for ax,panel in zip(axs,('long','modern')):
        x=drivers[drivers.panel==panel].sort_values('worker_share_change_pp')
        ax.barh(x.sector,x.worker_share_change_pp,color=['#8c3a74' if v else '#658b9c' for v in x.tradable])
        ax.axvline(0,color='gray',lw=.8);ax.set_title(panel,loc='left');ax.set_xlabel('Change in share of included WARN workers (percentage points)')
    fig.suptitle('Sector contributions: early window versus 2022–2025 · purple = tradable')
    for extension in ('png','pdf'):fig.savefig(figures/f'sector_contributions.{extension}',dpi=180)
    plt.close(fig)


def event_checks(frame,rates,states,start,end,panel):
    _,events=signals.exclusion_waterfall(frame,rates,states,start,end)
    events=events[events.exclusion=='eligible'].copy();events['year']=events.date.dt.year
    observed=rates[(rates.sector=='Aggregate')&rates.rate_per_10000.notna()]
    expected=observed.set_index(['state','date']).workers
    actual=events.groupby(['state','date']).Aggregate.sum().reindex(expected.index,fill_value=0)
    if not np.allclose(actual,expected,atol=1e-6):raise ValueError('Notice-level accounting differs from saved cells')
    rows=[];top=[]
    for year,x in events.groupby('year'):
        ranked=x.sort_values(['workers','dedupe_key'],ascending=[False,True])
        keep=ranked.iloc[5:]
        remaining=keep.Aggregate.sum();total=x.Aggregate.sum()
        rows.append(dict(panel=panel,year=int(year),eligible_notices=len(x),
            largest_five_known_worker_fraction=float(ranked.head(5).workers.sum()/x.workers.sum()),
            full_share=float(x.Tradable.sum()/total) if total>0 else np.nan,
            without_largest_five_share=float(keep.Tradable.sum()/remaining) if remaining>0 else np.nan))
        top.extend(dict(panel=panel,year=int(year),id=r.dedupe_key,state=r.state,workers=float(r.workers),
            included_workers=float(r.Aggregate),tradable_workers=float(r.Tradable),choice=r.choice) for r in ranked.head(5).itertuples())
    return pd.DataFrame(rows),pd.DataFrame(top)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('signals','notices','predictions','output','figure-output'):parser.add_argument('--'+name,required=True)
    args=parser.parse_args();folder=project.path(args.signals);out=project.path(args.output);figures=project.path(args.figure_output)
    if out.exists() or figures.exists():raise FileExistsError('Use new output/figure directories')
    summary=json.loads((folder/'summary.json').read_text())
    inputs={'signals_summary':folder/'summary.json','notices':project.path(args.notices),'predictions':project.path(args.predictions),
            'monthly_rates':folder/'monthly_rates.csv','factors':folder/'factors.csv'}
    for name in ('monthly_rates.csv','factors.csv'):
        if signals.digest(folder/name)!=summary['files'][name]:raise ValueError('Saved table hash mismatch')
    for key in ('notices','predictions'):
        if signals.digest(inputs[key])!=summary['sources'][key]['sha256']:raise ValueError('Frozen notice/classification mismatch')
    rates=pd.read_csv(inputs['monthly_rates'],parse_dates=['date'])
    notices=pd.read_csv(inputs['notices'],low_memory=False,dtype={'dedupe_key':str})
    predictions=pd.read_csv(inputs['predictions'],dtype=str,keep_default_na=False)
    frame,_=signals.classify_workers(notices,predictions)
    out.mkdir(parents=True);figures.mkdir(parents=True)
    report=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),
        windows=composition.WINDOWS,sources={},panels={},interpretation='Exploratory accounting, not causal attribution; source reporting and classifier errors remain possible')
    annual_all=[];drivers_all=[];sensitivity=[];largest=[];top=[]
    for panel in ('long','modern'):
        x=rates[rates.panel==panel].copy();cells=composition.matched_cells(x)
        periods,result,drivers=composition.period_tables(cells,panel)
        base=composition.sector_totals(cells[cells.year.between(*composition.WINDOWS[panel][0])])
        annual,sector_year=composition.annual_tables(cells,base)
        geo,state_year=composition.fixed_geography(x,cells,composition.WINDOWS[panel][0])
        annual=annual.merge(geo,on='year',validate='one_to_one');annual['panel']=panel;annual_all.append(annual)
        fixed=composition.fixed_period_shares(x,cells,panel)
        drivers['panel']=panel;drivers_all.append(drivers)
        leave=composition.leave_one_state(cells,panel)
        periods.to_csv(out/f'{panel}_period_sectors.csv',index=False)
        sector_year.to_csv(out/f'{panel}_annual_sectors.csv',index=False)
        state_year.to_csv(out/f'{panel}_state_year_shares.csv',index=False)
        fixed.to_csv(out/f'{panel}_fixed_geography_endpoints.csv',index=False)
        leave.to_csv(out/f'{panel}_leave_one_state_out.csv',index=False)
        report['panels'][panel]=dict(**result,state_months=len(cells[['state','date']].drop_duplicates()),
            states=sorted(cells.state.unique()),fixed_geography_endpoints=fixed.to_dict('records'),
            leave_one_state_change_pp_range=[float(leave.change_pp.min()),float(leave.change_pp.max())])
        for treatment,name in [('probabilities',None),('hard_argmax',f'{panel}_hard_allocation_rates.csv'),
            ('notice_date_only',f'{panel}_notice_date_rates.csv'),('source_state_all_scopes',f'{panel}_source_state_scope_rates.csv')]:
            source=folder/name if name else inputs['monthly_rates']
            if name:
                if signals.digest(source)!=summary['files'][name]:raise ValueError('Sensitivity input hash mismatch')
                inputs[f'{panel}_{treatment}']=source
                other=composition.matched_cells(pd.read_csv(source,parse_dates=['date']))
            else:other=cells
            _,diagnostic,_=composition.period_tables(other,panel)
            sensitivity.append(dict(panel=panel,treatment=treatment,**diagnostic,
                state_months=len(other[['state','date']].drop_duplicates())))
        checks,ranked=event_checks(frame,x,summary['panels'][panel]['states'],summary['panels'][panel]['start'],summary['panels'][panel]['end'],panel)
        largest.append(checks);top.append(ranked)
    annual=pd.concat(annual_all,ignore_index=True);drivers=pd.concat(drivers_all,ignore_index=True)
    annual.to_csv(out/'annual_composition.csv',index=False);drivers.to_csv(out/'sector_changes.csv',index=False)
    pd.DataFrame(sensitivity).to_csv(out/'sensitivity_endpoints.csv',index=False)
    pd.concat(largest).to_csv(out/'large_notice_sensitivity.csv',index=False)
    pd.concat(top).to_csv(out/'largest_notices.csv',index=False)
    report['sources']={key:dict(path=str(path),sha256=signals.digest(path)) for key,path in inputs.items()}
    plot_results(annual,drivers,figures)
    report['files']={p.name:signals.digest(p) for p in sorted(out.glob('*.csv'))}
    report['figures']={p.name:signals.digest(p) for p in sorted(figures.iterdir()) if p.is_file()}
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['panels'],indent=2))


if __name__=='__main__':main()
