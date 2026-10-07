"""Plot sector WARN rates for selected states against national JOLTS vacancies.

Python extends the existing WARN/CES pipeline. Inputs: verified EXP-020 monthly
rates and dated FRED JOLTS metadata/observations; --four-groups also reads frozen
notice probabilities and retail/national CES employment for exact grouping. Outputs: monthly plot rows,
support/standardization audit, PNG/PDF comparisons and source hashes. Optional
--fetch accesses FRED over the network using FRED_API_KEY from .env; no paid
calls. Current-vintage descriptive comparison, not a same-state vacancy measure.
Usage: .venv/bin/python code/explore/plot_sector_vacancies.py --signals DIR --snapshot NEW_DIR --output NEW_DIR --figures NEW_DIR [--fetch]
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import numpy as np
import pandas as pd
import vacancies
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import project

SERIES = {
    'Mining and Logging':'JTU110099JOR',
    'Construction':'JTU2300JOR',
    'Manufacturing':'JTU3000JOR',
    'Trade, Transportation, and Utilities':'JTU4000JOR',
    'Information':'JTU5100JOR',
    'Financial Activities':'JTU510099JOR',
    'Professional and Business Services':'JTU540099JOR',
    'Private Education and Health Services':'JTU6000JOR',
    'Leisure and Hospitality':'JTU7000JOR',
    'Other Services':'JTU8100JOR',
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(snapshot):
    vacancies.fetch_series(snapshot,list(SERIES.values()))


def plot_four_groups(folder,snapshot,output,figures,summary):
    data,cells,standard,mapping,audit,extra=vacancies.four_group_data(folder,snapshot,summary)
    output.mkdir(parents=True);figures.mkdir(parents=True)
    data.to_csv(output/'monthly_comparisons.csv',index=False);cells.to_csv(output/'state_group_cells.csv',index=False)
    standard.to_csv(output/'standardization.csv',index=False);mapping.to_csv(output/'national_components.csv',index=False)
    plt.rcParams.update({'axes.spines.top':False,'axes.spines.right':False,'font.size':11})
    fig,axs=plt.subplots(2,2,figsize=(14,8),sharex=True,sharey=True,layout='constrained')
    for ax,group in zip(axs.flat,vacancies.GROUPS):
        x=data[data.group==group]
        ax.plot(x.date,x.warn_12m_z,color='#0072B2',label='WARN: 12-state panel')
        ax.plot(x.date,x.vacancy_12m_z,color='#D55E00',ls='--',label='Vacancies: national JOLTS')
        ax.set_title(group,loc='left');ax.axhline(0,color='gray',lw=.6);ax.grid(alpha=.15)
        ax.axvspan(pd.Timestamp('2020-03-01'),pd.Timestamp('2021-01-01'),color='gray',alpha=.08)
    axs[0,0].legend(frameon=False,fontsize=10)
    fig.suptitle('Four industry groups: historical WARN and NATIONAL vacancies',fontsize=16)
    fig.supylabel('Standard deviations over common overlap')
    fig.supxlabel('12-month trailing averages; no log transformation. Geographic mismatch: state WARN vs national vacancies.')
    for ext in ('png','pdf'):fig.savefig(figures/f'four_group_overlays.{ext}',dpi=160)
    plt.close(fig)
    fig,axs=plt.subplots(4,2,figsize=(14,12),sharex=True,layout='constrained')
    for i,group in enumerate(vacancies.GROUPS):
        x=data[data.group==group]
        for ax,raw,smooth,color in [(axs[i,0],'warn_rate_per_10000','warn_12m','#0072B2'),(axs[i,1],'national_vacancy_rate_percent','vacancy_12m','#D55E00')]:
            ax.plot(x.date,x[raw],color=color,alpha=.2)
            ax.plot(x.date,x[smooth],color=color,ls='-' if color=='#0072B2' else '--')
            ax.set_title(group,loc='left',fontsize=11);ax.grid(alpha=.15)
        axs[i,0].set_ylabel('WARN workers / 10,000 employees')
        axs[i,1].set_ylabel('National openings / (employment + openings), %')
    fig.suptitle('Four groups in original units: 12-state WARN (left), NATIONAL vacancies (right)',fontsize=14)
    fig.supxlabel('Faint: monthly NSA. Bold: trailing 12-month mean. Current vintage; geographic mismatch.')
    for ext in ('png','pdf'):fig.savefig(figures/f'four_group_rates.{ext}',dpi=160)
    plt.close(fig)
    inputs=[folder/'monthly_rates.csv',folder/'summary.json',*extra,*snapshot.iterdir()]
    report=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),
        groups=vacancies.GROUPS,states=summary['panels']['long']['states'],audit=audit,rows=len(data),
        sources={str(p.relative_to(project.root())):digest(p) for p in inputs},
        outputs={str(p.relative_to(project.root())):digest(p) for p in [*output.glob('*.csv'),*figures.iterdir()]},
        interpretation='Descriptive current-vintage pooled rates, not fitted factors or reemployment effects; national/state geography differs')
    (output/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(audit,indent=2))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('signals','snapshot','output','figures'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--fetch',action='store_true')
    parser.add_argument('--four-groups',action='store_true',help='Exact proposed four groups, long panel only')
    args=parser.parse_args()
    folder=project.path(args.signals);snapshot=project.path(args.snapshot)
    output=project.path(args.output);figures=project.path(args.figures)
    if output.exists() or figures.exists():raise FileExistsError('Use new result directories')
    if args.fetch:
        if args.four_groups:vacancies.fetch_series(snapshot,vacancies.group_series_ids())
        else:fetch(snapshot)
    summary=json.loads((folder/'summary.json').read_text());source=folder/'monthly_rates.csv'
    if digest(source)!=summary['files']['monthly_rates.csv']:raise ValueError('Saved WARN hash mismatch')
    if args.four_groups:
        plot_four_groups(folder,snapshot,output,figures,summary)
        return
    rates=pd.read_csv(source,parse_dates=['date']);rows=[];audit=[];metadata={}
    for sector,series in SERIES.items():
        info=json.loads((snapshot/(series+'_metadata.json')).read_text())['seriess'][0]
        if info['frequency']!='Monthly' or info['seasonal_adjustment_short']!='NSA' or info['units']!='Rate':
            raise ValueError('Unexpected FRED series units/frequency/adjustment')
        if info['title']!='Job Openings: '+sector:raise ValueError('FRED industry title does not match WARN sector')
        metadata[sector]=dict(series=series,title=info['title'],units=info['units'],url='https://fred.stlouisfed.org/series/'+series)
        obs=json.loads((snapshot/(series+'_observations.json')).read_text())['observations']
        vacancy=pd.DataFrame(obs)[['date','value']];vacancy['date']=pd.to_datetime(vacancy.date)
        vacancy['national_vacancy_rate_percent']=pd.to_numeric(vacancy.pop('value'),errors='coerce')
        if vacancy.date.duplicated().any():raise ValueError('Duplicate vacancy months')
        for panel in ('long','modern'):
            x=rates[(rates.panel==panel)&(rates.sector==sector)].copy()
            x=x[x.workers.notna()&x.employment_thousands.notna()&x.employment_thousands.gt(0)]
            pooled=x.groupby('date').agg(workers=('workers','sum'),employment_thousands=('employment_thousands','sum'),active_states=('state','nunique'))
            bounds=summary['panels'][panel]
            grid=pd.date_range(bounds['start'],bounds['end'],freq='MS')
            pooled=pooled.reindex(grid).rename_axis('date').reset_index()
            pooled['warn_rate_per_10000']=10*pooled.workers/pooled.employment_thousands
            z=pooled.merge(vacancy,on='date',how='left',validate='one_to_one')
            # Full 12 consecutive months required; gaps are never interpolated.
            for raw,smoothed in [('warn_rate_per_10000','warn_12m'),('national_vacancy_rate_percent','vacancy_12m')]:
                z[smoothed]=z[raw].rolling(12,min_periods=12).mean()
            common=z.warn_12m.notna()&z.vacancy_12m.notna()
            for col in ('warn_12m','vacancy_12m'):
                mean=float(z.loc[common,col].mean());sd=float(z.loc[common,col].std(ddof=0))
                if not np.isfinite(sd) or sd<=0:raise ValueError('No standardization support')
                z[col+'_z']=(z[col]-mean)/sd;z.loc[~common,col+'_z']=np.nan
                audit.append(dict(panel=panel,sector=sector,measure=col,mean=mean,sd=sd,common_months=int(common.sum()),first=str(z.loc[common,'date'].min().date()),last=str(z.loc[common,'date'].max().date())))
            z['panel']=panel;z['sector']=sector;z['vacancy_series']=series;rows.append(z)
    output.mkdir(parents=True);figures.mkdir(parents=True)
    data=pd.concat(rows,ignore_index=True);data.to_csv(output/'monthly_comparisons.csv',index=False)
    pd.DataFrame(audit).to_csv(output/'standardization.csv',index=False)
    plt.rcParams.update({'axes.spines.top':False,'axes.spines.right':False,'font.size':10})
    for panel in ('long','modern'):
        fig,axs=plt.subplots(5,2,figsize=(14,15),sharex=True,sharey=True,layout='constrained')
        for ax,sector in zip(axs.flat,SERIES):
            z=data[(data.panel==panel)&(data.sector==sector)]
            ax.plot(z.date,z.warn_12m_z,color='#0072B2',label='WARN: selected states')
            ax.plot(z.date,z.vacancy_12m_z,color='#D55E00',ls='--',label='Vacancies: national JOLTS')
            ax.set_title(sector,fontsize=10,loc='left');ax.axhline(0,color='gray',lw=.6);ax.grid(alpha=.15)
            ax.axvspan(pd.Timestamp('2020-03-01'),pd.Timestamp('2021-01-01'),color='gray',alpha=.08)
        axs[0,0].legend(frameon=False,fontsize=9)
        fig.suptitle(f'{panel.capitalize()} WARN panel vs NATIONAL industry vacancies — geographic mismatch',fontsize=15)
        fig.supylabel('Standard deviations over common overlap (12-month trailing averages)')
        fig.supxlabel('Current vintage. No log transformation. State coverage varies; this is not a same-state vacancy measure.')
        for ext in ('png','pdf'):fig.savefig(figures/f'{panel}_sector_overlays.{ext}',dpi=150)
        plt.close(fig)
    fig,axs=plt.subplots(3,2,figsize=(14,10),sharex='col',layout='constrained')
    for j,panel in enumerate(('long','modern')):
        z=data[(data.panel==panel)&(data.sector=='Manufacturing')]
        axs[0,j].plot(z.date,z.warn_rate_per_10000,color='#0072B2',alpha=.25)
        axs[0,j].plot(z.date,z.warn_12m,color='#0072B2');axs[0,j].set_ylabel('WARN workers / 10,000 employees')
        axs[0,j].set_title(f'{panel.capitalize()} panel: manufacturing WARN vs NATIONAL manufacturing vacancies',fontsize=10)
        axs[1,j].plot(z.date,z.national_vacancy_rate_percent,color='#D55E00',alpha=.25)
        axs[1,j].plot(z.date,z.vacancy_12m,color='#D55E00',ls='--');axs[1,j].set_ylabel('JOLTS openings / (employment + openings), %')
        axs[2,j].plot(z.date,z.active_states,color='gray');axs[2,j].set_ylabel('Observed WARN states')
    for ax in axs.flat:ax.grid(alpha=.15)
    fig.suptitle('Manufacturing displacement and hiring demand: geographic mismatch',fontsize=15)
    fig.supxlabel('Faint: monthly NSA. Bold: trailing 12-month mean. Vacancies national; WARN selected states. Current vintage.')
    for ext in ('png','pdf'):fig.savefig(figures/f'manufacturing_rates.{ext}',dpi=150)
    plt.close(fig)
    inputs=[source,folder/'summary.json',*sorted(snapshot.iterdir())]
    report=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),
        sources={str(p.relative_to(project.root())):digest(p) for p in inputs},series=metadata,
        panels={p:summary['panels'][p]['states'] for p in ('long','modern')},
        rows=len(data),limitations=['National vacancy geography differs from WARN state panels','Openings stock rate vs notification-based displacement flow','12-month smoothing blurs turning points','Current vintage and full-overlap standardization are not real-time','WARN private-sector labels do not prove establishment private ownership'],
        outputs={str(p.relative_to(project.root())):digest(p) for p in [*output.glob('*.csv'),*figures.iterdir()]})
    (output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(rows=len(data),series=metadata),indent=2))


if __name__=='__main__':main()
