"""Extract full-sample aggregate, sector and composition WARN factors and plots.

Python extends the existing numerical/classification pipeline. Inputs: frozen
notices/probabilities, CES history/refresh and coverage-limit JSON. Outputs: NEW
state decisions, matched monthly rates, factors/loadings/diagnostics and PNG/PDF
plots. No network, keys or paid calls. These smoothed estimates use full-sample
information; they are descriptive and not pseudo-real-time forecasts.
Optional --ragged-start YYYY-MM adds a historical panel with explicit archive
entry/year gaps; --panels selects which panels to build. --ces-early appends a
nonoverlapping frozen early CES snapshot; --ces-supplement adds refresh states. Optional --saved-signals redraws verified saved factors into a NEW figure folder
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
                              ('long','Long-history panel','#d17a22'),('ragged','Historical ragged panel','#0072B2')]:
        x=factors[(factors.panel==panel)&(factors.signal=='Composition')].sort_values('date')
        if not x.empty:
            ax.plot(x.date,x.factor,label=label,color=color,lw=1.5)
    ax.set_ylabel('Composition factor (model SD)')
    ax.set_title('Tradable share after removing calendar effects and aggregate intensity',loc='left')
    ax.legend(frameon=False)


def plots(factors,output,main_states,last):
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    main_label=next(p for p in ('modern','ragged','long') if p in set(factors.panel))
    main=factors[factors.panel==main_label].pivot(index='date',columns='signal',values='factor')
    fig,axs=plt.subplots(3,1,figsize=(12,10),sharex=False,layout='constrained')
    for name in ['TotalWARN','Aggregate','Tradable','Nontradable']:
        if name in main: axs[0].plot(main.index,main[name],label={'TotalWARN':'All WARN (matched support)','Aggregate':'Included-sector aggregate'}.get(name,name),lw=1.7)
    axs[0].set_title(f'WARN signals · {len(main_states)}-state working archive panel · {main.index.min():%B %Y}–{last:%B %Y}',loc='left',weight='bold')
    axs[0].legend(ncol=2,frameon=False);axs[0].set_ylabel('Intensity factor (model SD)')
    draw_composition(axs[1],factors)
    for panel,label in [('modern','Modern panel'),('long','Long-history panel'),('ragged','Historical ragged panel')]:
        x=factors[(factors.panel==panel)&(factors.signal=='TotalWARN')]
        if x.empty: continue
        axs[2].plot(x.date,x.factor,label=label,lw=1.5)
    axs[2].legend(frameon=False);axs[2].set_ylabel('All-WARN factor (model SD)')
    for ax in axs:
        ax.axhline(0,color='gray',lw=.6);ax.grid(alpha=.15)
    fig.supxlabel('All-WARN totals and probability-weighted sectors; full-sample smoothing. Input gaps are masked; factors are model estimates.')
    fig.savefig(output/'warn_signals.png',dpi=180);fig.savefig(output/'warn_signals.pdf');plt.close(fig)
    history_label='ragged' if 'ragged' in set(factors.panel) else 'long'
    history=factors[factors.panel==history_label].pivot(index='date',columns='signal',values='factor')
    fig,ax=plt.subplots(figsize=(12,5),layout='constrained')
    for name,color,style in [('Tradable','#009E73','-'),('Nontradable','#D55E00','--')]:
        ax.plot(history.index,history[name],label=name,color=color,ls=style,lw=1.7)
    ax.set_title(f'Historical WARN intensity · {history.index.min():%B %Y}–{history.index.max():%B %Y}',loc='left',weight='bold')
    ax.set_ylabel('Intensity factor (model SD)');ax.legend(frameon=False)
    ax.axhline(0,color='gray',lw=.6);ax.grid(alpha=.15)
    ax.set_xlabel('Full-sample smoothed factors; see coverage plot for observed states. Each series has its own model scale.')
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
    for panel,label in [('modern','Modern'),('long','Long history'),('ragged','Historical ragged')]:
        x=rates[(rates.panel==panel)&(rates.sector=='Aggregate')].copy()
        if x.empty: continue
        support=x.groupby('date').rate_per_10000.count()
        axs[0].plot(support.index,support,label=label)
        composition=x.assign(positive=x.workers.gt(0)).groupby('date').positive.sum()
        axs[1].plot(composition.index,composition,label=label)
    axs[0].set_ylabel('Observed intensity states');axs[1].set_ylabel('Positive-total share states')
    axs[0].set_title('Actual monthly support · explicit archive and employment gaps',loc='left')
    for ax in axs: ax.legend(frameon=False);ax.grid(alpha=.15)
    fig.savefig(output/'state_coverage.png',dpi=180);fig.savefig(output/'state_coverage.pdf');plt.close(fig)




def plot_ragged_history(factors, rates, output):
    """Historical signals with conditional model uncertainty and observed support."""
    data=factors[factors.panel=='ragged']
    if data.empty: return
    panel=rates[rates.panel=='ragged']
    fig,axs=plt.subplots(4,1,figsize=(12,11),sharex=True,layout='constrained')
    x=data[data.signal=='Aggregate'].sort_values('date')
    axs[0].plot(x.date,x.factor,color='#0072B2',label='Included-sector aggregate')
    axs[0].fill_between(x.date,x.factor-1.96*x.standard_error,x.factor+1.96*x.standard_error,color='#0072B2',alpha=.18,label='Conditional model 95% interval')
    axs[0].set_title('WARN-live historical extension · ragged state panel',loc='left',weight='bold')
    axs[0].set_ylabel('Aggregate factor');axs[0].legend(frameon=False)
    for sector,color in [('Tradable','#009E73'),('Nontradable','#D55E00')]:
        x=data[data.signal==sector].sort_values('date')
        axs[1].plot(x.date,x.factor,color=color,label=sector,lw=1.5)
    axs[1].set_ylabel('Sector factors');axs[1].legend(frameon=False)
    w=panel[panel.sector.isin(['Aggregate','Tradable'])].pivot(index=['date','state'],columns='sector',values='workers').dropna()
    totals=w.groupby('date').sum(min_count=1)
    share=100*totals.Tradable/totals.Aggregate.where(totals.Aggregate.gt(0))
    axs[2].plot(share.index,share,color='#8c3a74',alpha=.25,lw=.7)
    axs[2].plot(share.index,share.rolling(12,min_periods=12).mean(),color='#8c3a74',label='12-month average')
    axs[2].set_ylabel('Tradable worker share (%)');axs[2].legend(frameon=False)
    support=panel[panel.sector=='Aggregate'].groupby('date').rate_per_10000.count()
    axs[3].step(support.index,support,where='mid',color='#333333');axs[3].set_ylabel('Observed states')
    for ax in axs: ax.grid(alpha=.15)
    axs[0].axhline(0,color='gray',lw=.5);axs[1].axhline(0,color='gray',lw=.5)
    fig.supxlabel('Full-sample descriptive factors; state coverage changes. Model intervals exclude archive, classification and parameter uncertainty.')
    fig.savefig(output/'historical_extension.png',dpi=180);fig.savefig(output/'historical_extension.pdf');plt.close(fig)


def compare_published(factors,published,output,summary,figures):
    published['date']=pd.to_datetime(published['month'],format='%Y-%m')
    records=[];diagnostics={}
    available_panels=[p for p in ('modern','long','ragged') if p in set(factors.panel)]
    fig,axs=plt.subplots(len(available_panels),1,figsize=(12,3.5*len(available_panels)),squeeze=False,layout='constrained')
    for ax,panel in zip(axs.flat,available_panels):
        label=panel.title()+' panel'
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
    for panel in ('modern','long','ragged'):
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
    parser.add_argument('--panels',nargs='+',choices=['modern','long','ragged'],default=['modern','long'])
    parser.add_argument('--ragged-start',help='Historical ragged start YYYY-MM; no effective-date substitutions')
    parser.add_argument('--minimum-activity-months',type=int,default=24)
    parser.add_argument('--ces-supplement',help='Additional refresh states; duplicate state/sector/month rows rejected')
    parser.add_argument('--ces-early',help='Nonoverlapping early CES history, same CSV schema')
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
        display_panel=next(p for p in ('modern','ragged','long') if p in summary['panels'])
        plots(factors,figures,summary['panels'][display_panel]['states'],pd.Timestamp(summary['panels'][display_panel]['end']))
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
    paths={k:project.path(getattr(args,k)) for k in ('notices','predictions','ces_history','ces_refresh','coverage_limits','kl_factor','ces_early','ces_supplement') if getattr(args,k) is not None}
    if not args.long_start_year <= args.modern_start_year <= args.selection_end_year: parser.error('Invalid panel selection years')
    last_month=pd.Timestamp(args.last_month).to_period('M').to_timestamp()
    notices=pd.read_csv(paths['notices'],low_memory=False,dtype={'dedupe_key':str})
    predictions=pd.read_csv(paths['predictions'],dtype=str,keep_default_na=False)
    if len(predictions)!=len(notices): raise ValueError('Full source classification must finish before signal extraction')
    limits=json.loads(paths['coverage_limits'].read_text())
    history=pd.read_csv(paths['ces_history'])
    if 'ces_early' in paths:
        early=pd.read_csv(paths['ces_early'])
        if pd.to_datetime(early.date).max() >= pd.to_datetime(history.date).min(): raise ValueError('Early CES must precede existing history without overlap')
        history=pd.concat([early,history],ignore_index=True)
    recent=pd.read_csv(paths['ces_refresh'])
    if 'ces_supplement' in paths: recent=pd.concat([recent,pd.read_csv(paths['ces_supplement'])],ignore_index=True)
    employment,overlap,totals=signals.employment_snapshot(history,recent)
    out.mkdir(parents=True);figures.mkdir(parents=True)
    overlap.to_csv(out/'ces_overlap_revisions.csv',index=False);totals.to_csv(out/'ces_partition_check.csv',index=False)
    if 'ragged' in args.panels:
        if not args.ragged_start: parser.error('Ragged panel requires --ragged-start')
        from warn_history import prepare_notices
        notices=prepare_notices(notices)
    frame,audit=signals.classify_workers(notices,predictions)
    summary=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),
        sources={k:dict(path=str(v),sha256=signals.digest(v)) for k,v in paths.items()},
        definition='Full-sample descriptive intensity on matched eligible source records: TotalWARN contains all known source workers; Aggregate contains expected nonagricultural/non-public-administration mass in ten CES sectors. Total Private scales both aggregate numerators and does not establish private ownership. Unknown archive completeness; ownership unresolved',
        accounting=audit,configuration=dict(panels=args.panels,ragged_start=args.ragged_start,minimum_activity_months=args.minimum_activity_months,modern_start_year=args.modern_start_year,long_start_year=args.long_start_year,selection_end_year=args.selection_end_year,last_month=str(last_month.date())),panels={})
    results=[];loadings=[];all_rates=[];failures=[]
    state_lists={}
    definitions={'modern':f'{args.modern_start_year}-01-01','long':f'{args.long_start_year}-01-01','ragged':args.ragged_start}
    for label in args.panels:
        start=pd.Timestamp(definitions[label]).to_period('M').to_timestamp()
        ragged=label=='ragged'
        decisions=(signals.select_ragged_states(notices,limits,start,last_month,args.minimum_activity_months) if ragged
                   else signals.select_states(notices,limits,start.year,args.selection_end_year))
        if ragged:
            sector_employment=employment[employment.sector.isin(signals.CES_CODES)].pivot(index=['state','date'],columns='sector',values='employment_thousands').reindex(columns=list(signals.CES_CODES))
            complete=sector_employment.notna().all(axis=1)&sector_employment.gt(0).all(axis=1)
            in_window=sector_employment.index.get_level_values('date').to_series(index=sector_employment.index).between(start,last_month)
            supported_states=set(sector_employment.loc[complete & in_window].index.get_level_values('state'))
            no_denominator=decisions.selected & ~decisions.state.isin(supported_states)
            decisions.loc[no_denominator,'selected']=False
            decisions.loc[no_denominator,'selection_exclusion']='no_complete_positive_CES_partition'
        decisions.to_csv(out/f'{label}_state_selection.csv',index=False)
        states=decisions.loc[decisions.selected,'state'].tolist();state_lists[label]=states
        if not states: raise ValueError('No source-supported states for '+label)
        supported=employment[(employment.state.isin(states))&(employment.sector=='Aggregate')&employment.employment_thousands.notna()]
        endpoints=supported.groupby('state').date.max()
        unsupported=sorted(set(states)-set(endpoints.index))
        if unsupported: raise ValueError('Selected states lack complete CES support: '+str(unsupported))
        end=min(endpoints.max() if ragged else endpoints.min(),last_month)
        if end < start: raise ValueError('Common CES endpoint precedes panel start')
        panel,use=signals.monthly_panel(frame,employment,states,limits,start,end,ragged=ragged)
        panel['panel']=label;all_rates.append(panel)
        support=panel[panel.sector=='Aggregate'].groupby('date').agg(observed_states=('rate_per_10000','count'),archive_states=('archive_available','sum'),positive_total_states=('workers',lambda x:int(x.gt(0).sum())))
        support.to_csv(out/f'{label}_monthly_support.csv')
        waterfall,accounted=signals.exclusion_waterfall(frame,panel,states,start,end)
        waterfall.to_csv(out/f'{label}_exclusion_waterfall.csv',index=False)
        summary['panels'][label]=dict(states=states,start=str(start.date()),end=str(end.date()),selection_mode='ragged' if ragged else 'balanced',minimum_activity_months=args.minimum_activity_months if ragged else None,eligible_notice_rows=int(accounted.exclusion.eq('eligible').sum()),
            eligible_known_workers=float(accounted.loc[accounted.exclusion.eq('eligible'),'workers'].sum()),
            exclusion_waterfall=waterfall.to_dict('records'),conservative_gap_mask='notification-year proxy for flagged source-report-year partial captures; supplementary-source completeness unresolved',
            masked_state_months=int(panel[panel.sector=='Aggregate'].archive_available.eq(False).sum()),
            incomplete_state_months=int(panel[panel.sector=='Aggregate'].incomplete_notice_rows.gt(0).sum()))
        fitted={}
        for sector in ['TotalWARN','Aggregate',*signals.CES_CODES,'Tradable','Nontradable']:
            rates=panel[panel.sector==sector].pivot(index='date',columns='state',values='rate_per_10000')
            try:
                fit=warn_factors.fit_factor(rates,pooled(panel,sector).reindex(rates.index),transform=True)
                print(f'{label}: {sector} converged in {fit["diagnostics"]["iterations"]} iterations',flush=True)
                fitted[sector]=fit
                results.extend(dict(panel=label,signal=sector,date=date,factor=float(value),standard_error=float(fit['standard_error'].loc[date])) for date,value in fit['factor'].items())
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
                residual=warn_factors.composition_residuals(share,fitted['Aggregate']['factor'],exclude_unidentified=ragged)
                fit=warn_factors.fit_factor(residual,residual.mean(axis=1),transform=False)
                results.extend(dict(panel=label,signal='Composition',date=date,factor=float(value),standard_error=float(fit['standard_error'].loc[date])) for date,value in fit['factor'].items())
                loading=fit['loadings'].rename_axis('state').reset_index();loading['panel']=label;loading['signal']='Composition';loadings.append(loading)
                residual.to_csv(out/f'{label}_composition_residuals.csv')
                summary['panels'][label]['fits']['Composition']=fit['diagnostics']
                summary['panels'][label]['composition_regressions']=residual.attrs.get('diagnostics',{})
            except (ValueError,RuntimeError,np.linalg.LinAlgError) as exc: failures.append(dict(panel=label,signal='Composition',error=str(exc)))
        # Same geography sensitivity: notice_date only, using the same masks/denominators.
        alternative,_=signals.classify_workers(notices,predictions,'notice_date')
        alt,_=signals.monthly_panel(alternative,employment,states,limits,start,end,ragged=ragged)
        alt['panel']=label;alt.to_csv(out/f'{label}_notice_date_rates.csv',index=False)
        hard,_=signals.monthly_panel(signals.hard_allocation(frame),employment,states,limits,start,end,ragged=ragged)
        hard['panel']=label;hard.to_csv(out/f'{label}_hard_allocation_rates.csv',index=False)
        source_state=frame.copy();source_state['unresolved_scope']=False
        scope_alt,_=signals.monthly_panel(source_state,employment,states,limits,start,end,ragged=ragged)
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
        display_panel=next(p for p in ('modern','ragged','long') if p in state_lists)
        plots(factors,figures,state_lists[display_panel],pd.Timestamp(summary['panels'][display_panel]['end']))
        plot_coverage(pd.concat(all_rates),figures)
        plot_ragged_history(factors,combined,figures)
    summary['figures']=dict(directory=str(figures),files={p.name:signals.digest(p) for p in sorted(figures.iterdir()) if p.is_file()})
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(dict(output=str(out),panels={k:{a:b for a,b in v.items() if a!='fits'} for k,v in summary['panels'].items()},failed_fits=failures),indent=2))
    if failures: raise SystemExit(2)

if __name__=='__main__': main()
