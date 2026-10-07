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
import classification_data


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
    for column,panel in enumerate(('long','modern')):
        for ax in axs[:,column]:ax.set_xticks([2006,2010,2014,2018,2022,2026] if panel=='long' else [2015,2018,2021,2024,2026])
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
        ax.axvline(0,color='gray',lw=.8);ax.set_title(panel,loc='left');ax.set_xlabel('Change in included WARN worker share\n(percentage points)')
    fig.suptitle('Sector contributions: early window versus 2022–2025 · purple = tradable')
    for extension in ('png','pdf'):fig.savefig(figures/f'sector_contributions.{extension}',dpi=180)
    plt.close(fig)


def event_checks(frame,rates,states,start,end,panel,context=None):
    _,events=signals.exclusion_waterfall(frame,rates,states,start,end)
    events=events[events.exclusion=='eligible'].copy();events['year']=events.date.dt.year
    observed=rates[(rates.sector=='Aggregate')&rates.rate_per_10000.notna()]
    expected=observed.set_index(['state','date']).workers
    actual=events.groupby(['state','date']).Aggregate.sum().reindex(expected.index,fill_value=0)
    if not np.allclose(actual,expected,atol=1e-6):raise ValueError('Notice-level accounting differs from saved cells')
    rows=[];top=[];period_rows=[];availability=[]
    if context is not None:events=events.merge(context,on='dedupe_key',validate='one_to_one')
    for year,x in events.groupby('year'):
        ranked=x.sort_values(['workers','dedupe_key'],ascending=[False,True])
        keep=ranked.iloc[5:]
        remaining=keep.Aggregate.sum();total=x.Aggregate.sum()
        rows.append(dict(panel=panel,year=int(year),eligible_notices=len(x),
            largest_five_known_worker_fraction=float(ranked.head(5).workers.sum()/x.workers.sum()),
            full_share=float(x.Tradable.sum()/total) if total>0 else np.nan,
            without_largest_five_share=float(keep.Tradable.sum()/remaining) if remaining>0 else np.nan))
        if context is not None:
            weight=x.workers/x.workers.sum()
            availability.append(dict(panel=panel,year=int(year),notices=len(x),workers=float(x.workers.sum()),
                activity_text_notice_fraction=float(x.activity_text.mean()),activity_text_worker_fraction=float((weight*x.activity_text).sum()),
                address_notice_fraction=float(x.address_text.mean()),max_probability_worker_mean=float((weight*x.max_probability).sum()),
                entropy_worker_mean=float((weight*x.entropy).sum())))
        top.extend(dict(panel=panel,year=int(year),id=r.dedupe_key,state=r.state,workers=float(r.workers),
            included_workers=float(r.Aggregate),tradable_workers=float(r.Tradable),choice=r.choice) for r in ranked.head(5).itertuples())
    for label,window in zip(('early','late'),composition.WINDOWS[panel]):
        chosen=events[events.year.between(*window)]
        filtered=chosen.sort_values(['year','workers','dedupe_key'],ascending=[True,False,True]).groupby('year',group_keys=False).apply(lambda z:z.iloc[5:],include_groups=False)
        variants=[('all_eligible',chosen),('without_five_per_year',filtered)]
        if context is not None:variants.extend([('without_activity_text',chosen[~chosen.activity_text]),('with_activity_text',chosen[chosen.activity_text])])
        for treatment,z in variants:
            total=z.Aggregate.sum()
            period_rows.append(dict(panel=panel,period=label,treatment=treatment,notices=len(z),workers=float(z.workers.sum()),
                included_workers=float(total),tradable_share=float(z.Tradable.sum()/total) if total>0 else np.nan))
    return pd.DataFrame(rows),pd.DataFrame(top),pd.DataFrame(period_rows),pd.DataFrame(availability)


def packet_context(bundle,predictions,source_ids):
    packets,_,_,metadata=classification_data.load_bundle(bundle,include_references=False)
    if {p['id'] for p in packets}!=set(source_ids):raise ValueError('Context packet source IDs mismatch')
    rows=[];probabilities=predictions.set_index('id').probabilities
    for packet in packets:
        facts=packet['evidence']['notice'];fields=facts.get('source_fields',{})
        names=[classification_data.notice_evidence.key_name(k.split(':')[-1]) for k in fields]
        activity=any(k.startswith(('industry','businessdescription','businesstype')) for k in names)
        address=bool(facts.get('location')) and any(str(v).strip() for k,v in facts.get('location',{}).items() if 'address' in k.casefold())
        p=np.array(list(json.loads(probabilities.loc[packet['id']]).values()),dtype=float)
        rows.append(dict(dedupe_key=packet['id'],activity_text=activity,address_text=address,
            max_probability=float(p.max()),entropy=float(-(p[p>0]*np.log(p[p>0])).sum())))
    return pd.DataFrame(rows),metadata



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('signals','notices','predictions','output','figure-output'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--bundle',help='Optional frozen classifier packets for source-context diagnostics')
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
    context=None
    if args.bundle:
        context,_=packet_context(project.path(args.bundle),predictions,notices.dedupe_key)
        inputs['packet_metadata']=project.path(args.bundle)/'metadata.json'
        inputs['packets']=project.path(args.bundle)/'packets.jsonl'
    out.mkdir(parents=True);figures.mkdir(parents=True)
    report=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),
        windows=composition.WINDOWS,sources={},panels={},interpretation='Exploratory accounting, not causal attribution; source reporting and classifier errors remain possible')
    annual_all=[];drivers_all=[];sensitivity=[];largest=[];top=[];event_periods=[];context_years=[];windows=[]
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
        for window in (((2006,2007),(2011,2014),(2015,2019)) if panel=='long' else ((2015,2016),(2017,2019))):
            _,check,_=composition.period_tables(cells,panel,windows=(window,(2022,2025)))
            windows.append(dict(panel=panel,early_first_year=window[0],early_last_year=window[1],**check))
        checks,ranked,period_events,context_checks=event_checks(frame,x,summary['panels'][panel]['states'],summary['panels'][panel]['start'],summary['panels'][panel]['end'],panel,context=context)
        largest.append(checks);top.append(ranked);event_periods.append(period_events);context_years.append(context_checks)
    annual=pd.concat(annual_all,ignore_index=True);drivers=pd.concat(drivers_all,ignore_index=True)
    annual.to_csv(out/'annual_composition.csv',index=False);drivers.to_csv(out/'sector_changes.csv',index=False)
    pd.DataFrame(sensitivity).to_csv(out/'sensitivity_endpoints.csv',index=False)
    pd.concat(largest).to_csv(out/'large_notice_sensitivity.csv',index=False)
    pd.concat(top).to_csv(out/'largest_notices.csv',index=False)
    pd.concat(event_periods).to_csv(out/'notice_subgroup_endpoints.csv',index=False)
    if context is not None:pd.concat(context_years).to_csv(out/'source_context_by_year.csv',index=False)
    pd.DataFrame(windows).to_csv(out/'alternative_windows.csv',index=False)
    report['sources']={key:dict(path=str(path),sha256=signals.digest(path)) for key,path in inputs.items()}
    plot_results(annual,drivers,figures)
    report['files']={p.name:signals.digest(p) for p in sorted(out.glob('*.csv'))}
    report['figures']={p.name:signals.digest(p) for p in sorted(figures.iterdir()) if p.is_file()}
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['panels'],indent=2))


if __name__=='__main__':main()
