"""Extract full-sample aggregate, sector and composition WARN factors and plots.

Python extends the existing numerical/classification pipeline. Inputs: frozen
notices/probabilities, CES history/refresh and coverage-limit JSON. Outputs: NEW
state decisions, matched monthly rates, factors/loadings/diagnostics and PNG/PDF
plots. No network, keys or paid calls. These smoothed estimates use full-sample
information; they are descriptive and not pseudo-real-time forecasts.
Optional --saved-signals redraws verified saved factors into a NEW figure folder
without re-estimation.
Usage: .venv/bin/python code/build/build_warn_signals.py --notices CSV --predictions CSV --ces-history CSV --ces-refresh CSV --coverage-limits JSON --last-month YYYY-MM --output NEW_DIR --figure-output NEW_FIGURE_DIR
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
import warn_signals as signals
import warn_factors


def pooled(panel,sector,metric='rate_per_10000'):
    data=panel[panel.sector==sector]
    if metric=='rate_per_10000':
        valid=data.rate_per_10000.notna()
        out=data[valid].groupby('date')[['workers','employment_thousands']].sum()
        return out.workers/(out.employment_thousands*1000)*10000
    return data.groupby('date')[metric].mean()


def draw_composition(ax, factors):
    """Show each separately estimated panel's residual composition factor."""
    for panel,label,color in [('modern','Modern panel','#8c3a74'),
                              ('long','Long-history panel','#d17a22')]:
        x=factors[(factors.panel==panel)&(factors.signal=='Composition')].sort_values('date')
        if not x.empty:
            ax.plot(x.date,x.factor,label=label,color=color,lw=1.5)
    ax.set_ylabel('Composition factor (model SD)')
    ax.set_title('Tradable share after removing calendar effects and aggregate intensity',loc='left')
    ax.legend(frameon=False)


def plots(factors,output,main_states,last):
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    main=factors[factors.panel=='modern'].pivot(index='date',columns='signal',values='factor')
    fig,axs=plt.subplots(3,1,figsize=(12,10),sharex=False,layout='constrained')
    for name in ['TotalWARN','Aggregate','Tradable','Nontradable']:
        if name in main: axs[0].plot(main.index,main[name],label={'TotalWARN':'All WARN (matched support)','Aggregate':'Included-sector aggregate'}.get(name,name),lw=1.7)
    axs[0].set_title(f'WARN signals · {len(main_states)}-state working archive panel · {main.index.min():%B %Y}–{last:%B %Y}',loc='left',weight='bold')
    axs[0].legend(ncol=2,frameon=False);axs[0].set_ylabel('Intensity factor (model SD)')
    draw_composition(axs[1],factors)
    for panel,label in [('modern','Modern panel'),('long','Long-history panel')]:
        x=factors[(factors.panel==panel)&(factors.signal=='TotalWARN')]
        axs[2].plot(x.date,x.factor,label=label,lw=1.5)
    axs[2].legend(frameon=False);axs[2].set_ylabel('All-WARN factor (model SD)')
    for ax in axs:
        ax.axhline(0,color='gray',lw=.6);ax.grid(alpha=.15)
    fig.supxlabel('All-WARN totals and probability-weighted sectors; full-sample smoothing. Input gaps are masked; factors are model estimates.')
    fig.savefig(output/'warn_signals.png',dpi=180);fig.savefig(output/'warn_signals.pdf');plt.close(fig)
    history=factors[factors.panel=='long'].pivot(index='date',columns='signal',values='factor')
    fig,ax=plt.subplots(figsize=(12,5),layout='constrained')
    for name,color,style in [('Tradable','#009E73','-'),('Nontradable','#D55E00','--')]:
        ax.plot(history.index,history[name],label=name,color=color,ls=style,lw=1.7)
    ax.set_title(f'Historical WARN intensity · {history.index.min():%B %Y}–{history.index.max():%B %Y}',loc='left',weight='bold')
    ax.set_ylabel('Intensity factor (model SD)');ax.legend(frameon=False)
    ax.axhline(0,color='gray',lw=.6);ax.grid(alpha=.15)
    ax.set_xlabel('12-state panel. Full-sample smoothed factors; each series has its own model scale. Not worker shares.')
    fig.savefig(output/'historical_tradability.png',dpi=180)
    fig.savefig(output/'historical_tradability.pdf');plt.close(fig)
    fig,ax=plt.subplots(figsize=(12,5),layout='constrained')
    draw_composition(ax,factors)
    ax.axhline(0,color='gray',lw=.6);ax.grid(alpha=.15)
    ax.set_xlabel('Full-sample smoothed factors; each panel estimated separately. Units are not percentages.')
    fig.savefig(output/'composition_signals.png',dpi=180)
    fig.savefig(output/'composition_signals.pdf');plt.close(fig)
    fig,axs=plt.subplots(5,2,figsize=(13,13),sharex=True,layout='constrained')
    for ax,sector in zip(axs.flat,signals.CES_CODES):
        if sector in main: ax.plot(main.index,main[sector],lw=1.4)
        if 'Aggregate' in main: ax.plot(main.index,main.Aggregate,color='gray',alpha=.5,lw=.8)
        ax.set_title(sector,loc='left');ax.axhline(0,color='gray',lw=.5);ax.grid(alpha=.15)
    fig.suptitle('Sector WARN intensity factors (blue); included-sector aggregate (gray) · same state panel')
    fig.supxlabel('Full-sample smoothed factors, scaled to stationary model variance one. Sector scales are not worker levels.')
    fig.savefig(output/'sector_signals.png',dpi=180);fig.savefig(output/'sector_signals.pdf');plt.close(fig)



def plot_coverage(rates,output):
    fig,axs=plt.subplots(2,1,figsize=(12,6),sharex=True,layout='constrained')
    for panel,label in [('modern','Modern'),('long','Long history')]:
        x=rates[(rates.panel==panel)&(rates.sector=='Aggregate')].copy()
        support=x.groupby('date').rate_per_10000.count()
        axs[0].plot(support.index,support,label=label)
        composition=x.assign(positive=x.workers.gt(0)).groupby('date').positive.sum()
        axs[1].plot(composition.index,composition,label=label)
    axs[0].set_ylabel('Observed intensity states');axs[1].set_ylabel('Positive-total share states')
    axs[0].set_title('Actual monthly support · fixed state lists with explicit missing cells',loc='left')
    for ax in axs: ax.legend(frameon=False);ax.grid(alpha=.15)
    fig.savefig(output/'state_coverage.png',dpi=180);fig.savefig(output/'state_coverage.pdf');plt.close(fig)



def compare_published(factors,published,output,summary,figures):
    published['date']=pd.to_datetime(published['month'],format='%Y-%m')
    records=[];diagnostics={};fig,axs=plt.subplots(2,1,figsize=(12,7),layout='constrained')
    for ax,(panel,label) in zip(axs,[('modern','Modern panel'),('long','Long-history panel')]):
        merged=factors[(factors.panel==panel)&(factors.signal=='TotalWARN')].merge(published[['date','WARN Factor']],on='date',validate='one_to_one')
        if len(merged)<3: continue
        for key,name in [('factor','new_common_z'),('WARN Factor','kl_common_z')]:
            merged[name]=(merged[key]-merged[key].mean())/merged[key].std(ddof=0)
        merged['panel']=panel;records.append(merged)
        diagnostics[panel]=dict(months=len(merged),first=str(merged.date.min().date()),last=str(merged.date.max().date()),
            correlation=float(merged.factor.corr(merged['WARN Factor'])),interpretation='Descriptive correlation; different source/state/rate/vintage definitions; no replication or forecast claim')
        ax.plot(merged.date,merged.new_common_z,label=label,lw=1.5)
        ax.plot(merged.date,merged.kl_common_z,label='Published K&L factor',lw=1.1,alpha=.7)
        ax.set_ylabel('Common-period empirical SD');ax.legend(frameon=False);ax.grid(alpha=.15)
    if records: pd.concat(records).to_csv(output/'kl_factor_comparison.csv',index=False)
    summary['published_factor_comparison']=diagnostics
    included=[]
    for panel in ('modern','long'):
        matched=factors[(factors.panel==panel)&(factors.signal=='Aggregate')].merge(published[['date','WARN Factor']],on='date',validate='one_to_one')
        if len(matched)>=3:
            included.append(matched)
            diagnostics.setdefault(panel,{})['included_sector_aggregate_comparison']=dict(months=len(matched),first=str(matched.date.min().date()),last=str(matched.date.max().date()),correlation=float(matched.factor.corr(matched['WARN Factor'])))
    if included: pd.concat(included).to_csv(output/'kl_included_aggregate_comparison.csv',index=False)
    fig.suptitle('All-WARN aggregate signal comparison · each pair standardized over its common months')
    fig.supxlabel('Different data coverage, denominators and vintages; full-sample descriptive comparison.')
    fig.savefig(figures/'kl_comparison.png',dpi=180);fig.savefig(figures/'kl_comparison.pdf');plt.close(fig)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['notices','predictions','ces-history','ces-refresh','coverage-limits','output']:
        parser.add_argument('--'+name)
    parser.add_argument('--figure-output',required=True)
    parser.add_argument('--saved-signals',help='Redraw verified factors/summary from an existing signal folder; no fits')
    parser.add_argument('--kl-factor',help='Optional published aggregate factor for a descriptive comparison')
    parser.add_argument('--modern-start-year',type=int,default=2015)
    parser.add_argument('--long-start-year',type=int,default=2006)
    parser.add_argument('--selection-end-year',type=int,default=2025)
    parser.add_argument('--last-month',help='Last admitted complete notice calendar month, YYYY-MM')
    args=parser.parse_args();figures=project.path(args.figure_output)
    if args.saved_signals:
        saved=project.path(args.saved_signals)
        summary=json.loads((saved/'summary.json').read_text())
        source=saved/'factors.csv'
        if signals.digest(source)!=summary['files']['factors.csv']:
            raise ValueError('Saved factors hash mismatch')
        factors=pd.read_csv(source,parse_dates=['date'])
        if factors.duplicated(['panel','signal','date']).any(): raise ValueError('Duplicate saved factor rows')
        figures.mkdir(parents=True,exist_ok=False)
        plots(factors,figures,summary['panels']['modern']['states'],pd.Timestamp(summary['panels']['modern']['end']))
        metadata=dict(source_factors=str(source),source_sha256=signals.digest(source),
            estimation_commit=summary['code_commit'],plotting_commit=subprocess.check_output(
                ['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),reestimated=False,
            figures={p.name:signals.digest(p) for p in sorted(figures.iterdir()) if p.is_file()})
        (figures/'plot_provenance.json').write_text(json.dumps(metadata,indent=2)+'\n')
        print(json.dumps(metadata,indent=2));return
    required=['notices','predictions','ces_history','ces_refresh','coverage_limits','output','last_month']
    if any(getattr(args,k) is None for k in required): parser.error('Build mode requires all source/output arguments and --last-month')
    out=project.path(args.output)
    if out.exists() or figures.exists(): raise FileExistsError('Signal/figure outputs must be new')
    paths={k:project.path(getattr(args,k)) for k in ('notices','predictions','ces_history','ces_refresh','coverage_limits','kl_factor') if getattr(args,k) is not None}
    if not args.long_start_year <= args.modern_start_year <= args.selection_end_year: parser.error('Invalid panel selection years')
    last_month=pd.Timestamp(args.last_month).to_period('M').to_timestamp()
    notices=pd.read_csv(paths['notices'],low_memory=False,dtype={'dedupe_key':str})
    predictions=pd.read_csv(paths['predictions'],dtype=str,keep_default_na=False)
    if len(predictions)!=len(notices): raise ValueError('Full source classification must finish before signal extraction')
    limits=json.loads(paths['coverage_limits'].read_text())
    employment,overlap,totals=signals.employment_snapshot(pd.read_csv(paths['ces_history']),pd.read_csv(paths['ces_refresh']))
    out.mkdir(parents=True);figures.mkdir(parents=True)
    overlap.to_csv(out/'ces_overlap_revisions.csv',index=False);totals.to_csv(out/'ces_partition_check.csv',index=False)
    frame,audit=signals.classify_workers(notices,predictions)
    summary=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),
        sources={k:dict(path=str(v),sha256=signals.digest(v)) for k,v in paths.items()},
        definition='Full-sample descriptive intensity on matched eligible source records: TotalWARN contains all known source workers; Aggregate contains expected nonagricultural/non-public-administration mass in ten CES sectors. Total Private scales both aggregate numerators and does not establish private ownership. Unknown archive completeness; ownership unresolved',
        accounting=audit,configuration=dict(modern_start_year=args.modern_start_year,long_start_year=args.long_start_year,selection_end_year=args.selection_end_year,last_month=str(last_month.date())),panels={})
    results=[];loadings=[];all_rates=[];failures=[]
    state_lists={}
    for label,start in [('modern',args.modern_start_year),('long',args.long_start_year)]:
        decisions=signals.select_states(notices,limits,start,args.selection_end_year)
        decisions.to_csv(out/f'{label}_state_selection.csv',index=False)
        states=decisions.loc[decisions.selected,'state'].tolist();state_lists[label]=states
        if not states: raise ValueError('No source-supported states for '+label)
        supported=employment[(employment.state.isin(states))&(employment.sector=='Aggregate')&employment.employment_thousands.notna()]
        endpoints=supported.groupby('state').date.max()
        unsupported=sorted(set(states)-set(endpoints.index))
        if unsupported: raise ValueError('Selected states lack complete CES support: '+str(unsupported))
        end=min(endpoints.min(),last_month)
        if end < pd.Timestamp(f'{start}-01-01'): raise ValueError('Common CES endpoint precedes panel start')
        panel,use=signals.monthly_panel(frame,employment,states,limits,f'{start}-01-01',end)
        panel['panel']=label;all_rates.append(panel)
        waterfall,accounted=signals.exclusion_waterfall(frame,panel,states,f'{start}-01-01',end)
        waterfall.to_csv(out/f'{label}_exclusion_waterfall.csv',index=False)
        summary['panels'][label]=dict(states=states,start=f'{start}-01-01',end=str(end.date()),eligible_notice_rows=int(accounted.exclusion.eq('eligible').sum()),
            eligible_known_workers=float(accounted.loc[accounted.exclusion.eq('eligible'),'workers'].sum()),
            exclusion_waterfall=waterfall.to_dict('records'),conservative_gap_mask='notification-year proxy for flagged source-report-year partial captures; supplementary-source completeness unresolved',
            masked_state_months=int(panel[panel.sector=='Aggregate'].archive_available.eq(False).sum()),
            incomplete_state_months=int(panel[panel.sector=='Aggregate'].incomplete_notice_rows.gt(0).sum()))
        fitted={}
        for sector in ['TotalWARN','Aggregate',*signals.CES_CODES,'Tradable','Nontradable']:
            rates=panel[panel.sector==sector].pivot(index='date',columns='state',values='rate_per_10000')
            try:
                fit=warn_factors.fit_factor(rates,pooled(panel,sector).reindex(rates.index),transform=True)
                fitted[sector]=fit
                results.extend(dict(panel=label,signal=sector,date=date,factor=float(value)) for date,value in fit['factor'].items())
                loading=fit['loadings'].rename_axis('state').reset_index();loading['panel']=label;loading['signal']=sector;loadings.append(loading)
                fit['transformed'].to_csv(out/f'{label}_{list(signals.CES_CODES).index(sector) if sector in signals.CES_CODES else sector.lower()}_inputs.csv')
                summary['panels'][label].setdefault('fits',{})[sector]=fit['diagnostics']
                fit['calendar_effects'].to_csv(out/f'{label}_{list(signals.CES_CODES).index(sector) if sector in signals.CES_CODES else sector.lower()}_calendar_effects.csv')
            except (ValueError,RuntimeError,np.linalg.LinAlgError) as exc:
                failures.append(dict(panel=label,signal=sector,error=str(exc)))
        if 'Aggregate' in fitted:
            workers=panel[panel.sector.isin(['Aggregate','Tradable'])].pivot(index=['date','state'],columns='sector',values='workers')
            share=(workers.Tradable/workers.Aggregate.where(workers.Aggregate.gt(0))).unstack('state')
            try:
                residual=warn_factors.composition_residuals(share,fitted['Aggregate']['factor'])
                fit=warn_factors.fit_factor(residual,residual.mean(axis=1),transform=False)
                results.extend(dict(panel=label,signal='Composition',date=date,factor=float(value)) for date,value in fit['factor'].items())
                loading=fit['loadings'].rename_axis('state').reset_index();loading['panel']=label;loading['signal']='Composition';loadings.append(loading)
                residual.to_csv(out/f'{label}_composition_residuals.csv')
                summary['panels'][label]['fits']['Composition']=fit['diagnostics']
                summary['panels'][label]['composition_regressions']=residual.attrs.get('diagnostics',{})
            except (ValueError,RuntimeError,np.linalg.LinAlgError) as exc: failures.append(dict(panel=label,signal='Composition',error=str(exc)))
        # Same geography sensitivity: notice_date only, using the same masks/denominators.
        alternative,_=signals.classify_workers(notices,predictions,'notice_date')
        alt,_=signals.monthly_panel(alternative,employment,states,limits,f'{start}-01-01',end)
        alt['panel']=label;alt.to_csv(out/f'{label}_notice_date_rates.csv',index=False)
        hard,_=signals.monthly_panel(signals.hard_allocation(frame),employment,states,limits,f'{start}-01-01',end)
        hard['panel']=label;hard.to_csv(out/f'{label}_hard_allocation_rates.csv',index=False)
        source_state=frame.copy();source_state['unresolved_scope']=False
        scope_alt,_=signals.monthly_panel(source_state,employment,states,limits,f'{start}-01-01',end)
        scope_alt['panel']=label;scope_alt.to_csv(out/f'{label}_source_state_scope_rates.csv',index=False)
    factors=pd.DataFrame(results)
    factors.to_csv(out/'factors.csv',index=False)
    combined=pd.concat(all_rates)
    combined.to_csv(out/'monthly_rates.csv',index=False)
    valid=combined[combined.rate_per_10000.notna()]
    pooled_data=valid.groupby(['panel','date','sector']).agg(workers=('workers','sum'),employment_thousands=('employment_thousands','sum'),states=('state','nunique')).reset_index()
    pooled_data['rate_per_10000']=pooled_data.workers/(1000*pooled_data.employment_thousands)*10000
    pooled_data.to_csv(out/'pooled_counts_rates.csv',index=False)
    if loadings: pd.concat(loadings).to_csv(out/'loadings.csv',index=False)
    summary['failed_fits']=failures
    if 'kl_factor' in paths and not factors.empty:
        compare_published(factors,pd.read_csv(paths['kl_factor']),out,summary,figures)
    # All parameter/input/output hashes permit independent reconstruction of plots.
    summary['files']={str(p.relative_to(out)):signals.digest(p) for p in sorted(out.glob('*.csv'))}
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    if not factors.empty:
        plots(factors,figures,state_lists['modern'],pd.Timestamp(summary['panels']['modern']['end']))
        plot_coverage(pd.concat(all_rates),figures)
    summary['figures']=dict(directory=str(figures),files={p.name:signals.digest(p) for p in sorted(figures.iterdir()) if p.is_file()})
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(dict(output=str(out),panels={k:{a:b for a,b in v.items() if a!='fits'} for k,v in summary['panels'].items()},failed_fits=failures),indent=2))
    if failures: raise SystemExit(2)

if __name__=='__main__': main()
