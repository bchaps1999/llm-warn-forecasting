"""Plot sector WARN rates for selected states against national JOLTS vacancies.

Python extends the existing WARN/CES pipeline. Inputs: verified EXP-020 monthly
rates and dated FRED JOLTS metadata/observations. Outputs: monthly plot rows,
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
import requests
from dotenv import load_dotenv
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
    if snapshot.exists():raise FileExistsError('Use a new immutable snapshot directory')
    load_dotenv(project.path('.env'))
    key=os.environ.get('FRED_API_KEY')
    if not key:raise ValueError('FRED_API_KEY is required for fetch')
    snapshot.mkdir(parents=True)
    for sector,series in SERIES.items():
        for endpoint in ('series','series/observations'):
            response=requests.get('https://api.stlouisfed.org/fred/'+endpoint,
                params=dict(series_id=series,api_key=key,file_type='json'),timeout=60)
            if response.status_code!=200:raise RuntimeError(f'FRED failed: {series}, {endpoint}, HTTP {response.status_code}')
            payload=response.json()
            name=series+('_metadata.json' if endpoint=='series' else '_observations.json')
            (snapshot/name).write_text(json.dumps(payload,indent=2)+'\n')
    (snapshot/'retrieved_at.txt').write_text(datetime.datetime.now(datetime.timezone.utc).isoformat()+'\n')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('signals','snapshot','output','figures'):parser.add_argument('--'+name,required=True)
    parser.add_argument('--fetch',action='store_true');args=parser.parse_args()
    folder=project.path(args.signals);snapshot=project.path(args.snapshot)
    output=project.path(args.output);figures=project.path(args.figures)
    if output.exists() or figures.exists():raise FileExistsError('Use new result directories')
    if args.fetch:fetch(snapshot)
    summary=json.loads((folder/'summary.json').read_text());source=folder/'monthly_rates.csv'
    if digest(source)!=summary['files']['monthly_rates.csv']:raise ValueError('Saved WARN hash mismatch')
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
