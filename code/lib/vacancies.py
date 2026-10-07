"""Frozen FRED retrieval and conserved four-group WARN/vacancy comparisons.

Python extends WARN/CES analysis. Inputs: verified source notices, probabilities,
matched state-sector rates and FRED metadata/observations. Outputs: group monthly
rows, state support, source mappings and accounting checks. fetch_series uses
FRED_API_KEY from .env and network access; no paid calls. Other helpers offline.
"""
import datetime
import json
import os
import time
import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv
import project
import warn_signals as signals

GROUPS = {
    'Production and distribution':['21','22','23','31-33','42','48-49'],
    'Information and business services':['51','52','53','54','55','56'],
    'Consumer services':['44-45','71','72','81'],
    'Education and health':['61','62'],
}
COMPONENTS = {
    'Mining and Logging':('110099','100000'),
    'Construction':('2300','200000'),
    'Manufacturing':('3000','300000'),
    'Trade, Transportation, and Utilities':('4000','400000'),
    'Retail Trade':('4400','420000'),
    'Information':('5100','500000'),
    'Financial Activities':('510099','550000'),
    'Professional and Business Services':('540099','600000'),
    'Private Education and Health Services':('6000','650000'),
    'Leisure and Hospitality':('7000','700000'),
    'Other Services':('8100','800000'),
}
LONG_RETAIL = {'AL':('01','Alabama'),'FL':('12','Florida'),'IA':('19','Iowa'),
    'IL':('17','Illinois'),'KS':('20','Kansas'),'KY':('21','Kentucky'),
    'NY':('36','New York'),'OH':('39','Ohio'),'OR':('41','Oregon'),
    'TX':('48','Texas'),'WA':('53','Washington'),'WI':('55','Wisconsin')}


def fetch_series(snapshot,series_ids, *, minimum_interval=0):
    """Retrieve immutable FRED metadata/observations without logging credentials."""
    if minimum_interval < 0: raise ValueError('Nonnegative request interval required')
    if snapshot.exists():raise FileExistsError('Use a new snapshot directory')
    load_dotenv(project.path('.env'));key=os.environ.get('FRED_API_KEY')
    if not key:raise ValueError('FRED_API_KEY required')
    snapshot.mkdir(parents=True)
    for series in series_ids:
        for endpoint in ('series','series/observations'):
            if minimum_interval: time.sleep(minimum_interval)
            response=requests.get('https://api.stlouisfed.org/fred/'+endpoint,
                params=dict(series_id=series,api_key=key,file_type='json'),timeout=60)
            if response.status_code!=200:raise RuntimeError(f'FRED failed: {series}, {endpoint}, HTTP {response.status_code}')
            name=series+('_metadata.json' if endpoint=='series' else '_observations.json')
            (snapshot/name).write_text(json.dumps(response.json(),indent=2)+'\n')
    (snapshot/'retrieved_at.txt').write_text(datetime.datetime.now(datetime.timezone.utc).isoformat()+'\n')


def group_series_ids():
    ids=[]
    for jolts,ces in COMPONENTS.values():ids.extend(['JTU'+jolts+'JOL','CEU'+ces+'0001'])
    ids.extend('SMU'+fips+'000004200000001' for fips,_ in LONG_RETAIL.values())
    return ids


def read_series(snapshot,series,title,units):
    meta=json.loads((snapshot/(series+'_metadata.json')).read_text())['seriess'][0]
    if meta['title']!=title or meta['units']!=units or meta['frequency']!='Monthly' or meta['seasonal_adjustment_short']!='NSA':
        raise ValueError(f'Unexpected metadata: {series}: {meta["title"]}, {meta["units"]}')
    observations=json.loads((snapshot/(series+'_observations.json')).read_text())['observations']
    frame=pd.DataFrame(observations);dates=pd.to_datetime(frame.date)
    if dates.duplicated().any():raise ValueError('Duplicate source dates')
    values=pd.Series(pd.to_numeric(frame.value,errors='coerce').to_numpy(),index=dates)
    if (values.dropna()<0).any():raise ValueError('Negative source levels')
    return values


def grouped_totals(table,retail):
    """Conserve a ten-supersector partition while moving retail between groups."""
    other_distribution=table['Trade, Transportation, and Utilities']-retail
    result=pd.DataFrame(index=table.index)
    result['Production and distribution']=table[['Mining and Logging','Construction','Manufacturing']].sum(axis=1,min_count=3)+other_distribution
    result['Information and business services']=table[['Information','Financial Activities','Professional and Business Services']].sum(axis=1,min_count=3)
    result['Consumer services']=table[['Leisure and Hospitality','Other Services']].sum(axis=1,min_count=2)+retail
    result['Education and health']=table['Private Education and Health Services']
    return result


def four_group_data(folder,snapshot,summary):
    """Build exact fixed groups on common long-panel cells; return audit tables."""
    rates=pd.read_csv(folder/'monthly_rates.csv',parse_dates=['date']);rates=rates[rates.panel=='long']
    bounds=summary['panels']['long'];states=bounds['states']
    if set(states)!=set(LONG_RETAIL):raise ValueError('Retail series mapping must cover exact long panel')
    paths={k:project.path(v['path']) for k,v in summary['sources'].items() if k in ('notices','predictions')}
    for k,path in paths.items():
        if signals.digest(path)!=summary['sources'][k]['sha256']:raise ValueError('Frozen classification/source mismatch')
    notices=pd.read_csv(paths['notices'],low_memory=False,dtype={'dedupe_key':str})
    predictions=pd.read_csv(paths['predictions'],dtype=str,keep_default_na=False)
    frame,_=signals.classify_workers(notices,predictions)
    _,events=signals.exclusion_waterfall(frame,rates,states,bounds['start'],bounds['end'])
    events=events[events.exclusion=='eligible'].copy()
    probability=events.probabilities.map(json.loads)
    events['retail_workers']=[w*p['44-45'] for w,p in zip(events.workers,probability)]
    sector=list(signals.CES_CODES)
    w=rates[rates.sector.isin(sector)].pivot(index=['state','date'],columns='sector',values='workers')[sector]
    e=rates[rates.sector.isin(sector)].pivot(index=['state','date'],columns='sector',values='employment_thousands')[sector]
    baseline=w.notna().all(axis=1)&e.notna().all(axis=1)&e.gt(0).all(axis=1)
    w=w.loc[baseline];e=e.loc[baseline]
    retail_workers=events.groupby(['state','date']).retail_workers.sum().reindex(w.index,fill_value=0)
    retail_employment=pd.concat([read_series(snapshot,'SMU'+fips+'000004200000001','All Employees: Retail Trade in '+name,'Thousands of Persons').rename(state)
        for state,(fips,name) in LONG_RETAIL.items()],axis=1)
    retail_employment=retail_employment.rename_axis('date').stack().rename('retail').rename_axis(['date','state']).reorder_levels(['state','date']).reindex(e.index)
    if (retail_workers>w['Trade, Transportation, and Utilities']+1e-8).any():raise ValueError('Retail worker mass exceeds TTU')
    if ((e['Trade, Transportation, and Utilities']-retail_employment).dropna()<=0).any():raise ValueError('Retail employment exceeds frozen TTU')
    valid=retail_employment.notna()&retail_employment.gt(0)
    W=grouped_totals(w,retail_workers);E=grouped_totals(e,retail_employment)
    if not np.allclose(W.sum(axis=1),w.sum(axis=1),atol=1e-6):raise ValueError('Worker partition failed')
    if not np.allclose(E.loc[valid].sum(axis=1),e.loc[valid].sum(axis=1),atol=1e-6):raise ValueError('Employment partition failed')
    if not np.allclose(events.groupby(['state','date']).Aggregate.sum().reindex(w.index,fill_value=0),w.sum(axis=1),atol=1e-6):raise ValueError('Eligible notice accounting differs from saved cells')
    W=W.loc[valid];E=E.loc[valid]
    state_rows=[]
    for group in GROUPS:
        a=pd.DataFrame({'workers':W[group],'employment_thousands':E[group]}).reset_index();a['group']=group;state_rows.append(a)
    state_rows=pd.concat(state_rows,ignore_index=True)
    national_e={};national_j={};mapping=[]
    for name,(jolts,ces) in COMPONENTS.items():
        jid='JTU'+jolts+'JOL';eid='CEU'+ces+'0001'
        national_j[name]=read_series(snapshot,jid,'Job Openings: '+name,'Level in Thousands')
        national_e[name]=read_series(snapshot,eid,'All Employees, '+name,'Thousands of Persons')
        mapping.append(dict(component=name,jolts=jid,employment=eid))
    national_e=pd.DataFrame(national_e);national_j=pd.DataFrame(national_j)
    EJ=grouped_totals(national_e,national_e['Retail Trade']);JJ=grouped_totals(national_j,national_j['Retail Trade'])
    if (JJ.dropna()<0).any().any() or (EJ.dropna()<=0).any().any():raise ValueError('Invalid national group levels')
    grid=pd.date_range(bounds['start'],bounds['end'],freq='MS');rows=[];standard=[]
    for group in GROUPS:
        a=state_rows[state_rows.group==group].groupby('date').agg(workers=('workers','sum'),employment_thousands=('employment_thousands','sum'),active_states=('state','nunique')).reindex(grid)
        a['warn_rate_per_10000']=10*a.workers/a.employment_thousands
        a['national_openings_thousands']=JJ[group].reindex(grid);a['national_employment_thousands']=EJ[group].reindex(grid)
        a['national_vacancy_rate_percent']=100*a.national_openings_thousands/(a.national_employment_thousands+a.national_openings_thousands)
        for raw,smooth in [('warn_rate_per_10000','warn_12m'),('national_vacancy_rate_percent','vacancy_12m')]:a[smooth]=a[raw].rolling(12,min_periods=12).mean()
        common=a.warn_12m.notna()&a.vacancy_12m.notna()
        for col in ('warn_12m','vacancy_12m'):
            mean=float(a.loc[common,col].mean());sd=float(a.loc[common,col].std(ddof=0))
            if not np.isfinite(sd) or sd<=0:raise ValueError('Invalid common overlap')
            a[col+'_z']=(a[col]-mean)/sd;a.loc[~common,col+'_z']=np.nan
            standard.append(dict(group=group,measure=col,mean=mean,sd=sd,months=int(common.sum())))
        a['group']=group;rows.append(a.rename_axis('date').reset_index())
    audit=dict(baseline_state_months=len(w),matched_state_months=int(valid.sum()),retail_missing_state_months=int((~valid).sum()),
        workers_conserved=True,employment_conserved=True,notice_totals_reconciled=True,retail_vintage='Current FRED retail nested within frozen EXP-020 TTU; residual employment, not independently estimated wholesale/transport')
    return pd.concat(rows,ignore_index=True),state_rows,pd.DataFrame(standard),pd.DataFrame(mapping),audit,list(paths.values())
