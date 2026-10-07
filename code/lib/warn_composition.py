"""Diagnose WARN layoff composition using matched worker/employment exposure.

Python extends the existing WARN/CES pipeline. Inputs: saved monthly state-sector
rates and fixed endpoint windows. Outputs: annual/period shares, exact symmetric
employment-versus-intensity accounting, and fixed-geography sensitivities. No
files, network, API keys or paid calls. Worker shares are descriptive; missing
observations are never zero-filled and these identities do not identify causes.
"""
import numpy as np
import pandas as pd
import warn_signals as signals

SECTORS = list(signals.CES_CODES)
TRADABLE = set(signals.TRADABLE)
WINDOWS = {'long': ((2006, 2010), (2022, 2025)),
           'modern': ((2015, 2019), (2022, 2025))}


def matched_cells(rates):
    """Require the same complete observed state-month mask for all ten sectors."""
    x=rates[rates.sector.isin(SECTORS)].copy()
    x['date']=pd.to_datetime(x.date)
    if x.duplicated(['state','date','sector']).any(): raise ValueError('Duplicate composition cells')
    w=x.pivot(index=['state','date'],columns='sector',values='workers').reindex(columns=SECTORS)
    e=x.pivot(index=['state','date'],columns='sector',values='employment_thousands').reindex(columns=SECTORS)
    counts=x.groupby(['state','date']).sector.nunique()
    if not counts.eq(len(SECTORS)).all(): raise ValueError('Incomplete sector partition')
    if ((w.notna().sum(axis=1)!=0)&(w.notna().sum(axis=1)!=len(SECTORS))).any():
        raise ValueError('Sectors have inconsistent observation masks')
    if np.isinf(w.to_numpy()).any() or (w.fillna(0)<0).any().any(): raise ValueError('Invalid workers')
    valid=w.notna().all(axis=1)&e.notna().all(axis=1)&e.gt(0).all(axis=1)
    keys=valid[valid].index
    x=x.set_index(['state','date']).loc[keys].reset_index()
    if not np.isfinite(x.employment_thousands).all(): raise ValueError('Invalid employment exposure')
    x['year']=x.date.dt.year
    return x


def sector_totals(cells):
    out=cells.groupby('sector').agg(workers=('workers','sum'),
        exposure=('employment_thousands','sum')).reindex(SECTORS)
    if out.isna().any().any() or not out.exposure.gt(0).all(): raise ValueError('Missing sector exposure')
    out['employment_weight']=out.exposure/out.exposure.sum()
    out['intensity']=out.workers/out.exposure
    out['worker_share']=out.workers/out.workers.sum() if out.workers.sum()>0 else np.nan
    out['tradable']=[s in TRADABLE for s in out.index]
    return out


def share(weights, intensities):
    """Tradable worker share implied by sector employment weights and rates."""
    if list(weights.index)!=SECTORS or list(intensities.index)!=SECTORS:
        raise ValueError('Sector ordering mismatch')
    values=weights.to_numpy()*intensities.to_numpy()
    if not np.isfinite(values).all() or (values<0).any(): raise ValueError('Invalid share components')
    total=values.sum()
    return float(values[[s in TRADABLE for s in SECTORS]].sum()/total) if total>0 else np.nan


def decompose(first, last):
    """Exact two-block symmetric Shapley identity, in share percentage points."""
    w0,w1=first.employment_weight,last.employment_weight
    r0,r1=first.intensity,last.intensity
    f00,f10,f01,f11=share(w0,r0),share(w1,r0),share(w0,r1),share(w1,r1)
    employment=.5*((f10-f00)+(f11-f01))
    intensity=.5*((f01-f00)+(f11-f10))
    if not np.isfinite([f00,f10,f01,f11]).all(): raise ValueError('Undefined endpoint worker shares')
    if not np.isclose(employment+intensity,f11-f00,atol=1e-12): raise ValueError('Decomposition failed')
    return dict(first_share=f00,last_share=f11,change_pp=100*(f11-f00),
        employment_mix_pp=100*employment,within_sector_intensity_pp=100*intensity,
        first_rates_last_weights_share=f10,last_rates_first_weights_share=f01)


def period_tables(cells, panel, windows=None):
    frames=[];summaries=[]
    for label,(start,end) in zip(('early','late'),windows or WINDOWS[panel]):
        x=cells[cells.year.between(start,end)]
        t=sector_totals(x);t['period']=label;t['first_year']=start;t['last_year']=end
        t['state_months']=len(x[['state','date']].drop_duplicates())
        frames.append(t.reset_index())
        summaries.append(t)
    result=decompose(*summaries)
    sectors=pd.concat(frames,ignore_index=True)
    delta=summaries[1].worker_share-summaries[0].worker_share
    drivers=pd.DataFrame(dict(sector=SECTORS,tradable=[s in TRADABLE for s in SECTORS],
        early_worker_share=summaries[0].worker_share.to_numpy(),
        late_worker_share=summaries[1].worker_share.to_numpy(),
        worker_share_change_pp=100*delta.to_numpy()))
    return sectors,result,drivers


def annual_tables(cells, baseline):
    annual=[];sectors=[]
    for year,x in cells.groupby('year'):
        t=sector_totals(x);t['year']=year;sectors.append(t.reset_index())
        wt=t.loc[t.tradable,'workers'].sum();wn=t.loc[~t.tradable,'workers'].sum()
        et=t.loc[t.tradable,'exposure'].sum();en=t.loc[~t.tradable,'exposure'].sum()
        layoff_share=wt/(wt+wn) if wt+wn>0 else np.nan
        employment_share=et/(et+en)
        relative=(wt/et)/(wn/en) if wn>0 else np.nan
        if wt>0 and wn>0:
            odds=layoff_share/(1-layoff_share)/(employment_share/(1-employment_share))
            if not np.isclose(relative,odds,rtol=1e-10): raise ValueError('Group odds identity failed')
        annual.append(dict(year=int(year),tradable_layoff_share=layoff_share,
            tradable_employment_share=employment_share,relative_tradable_layoff_intensity=relative,
            fixed_sector_mix_share=share(baseline.employment_weight,t.intensity),
            workers=wt+wn,state_months=len(x[['state','date']].drop_duplicates()),
            states=x.state.nunique(),observed_months=x.date.nunique(),partial_year=x.date.nunique()<12))
    return pd.DataFrame(annual),pd.concat(sectors,ignore_index=True)


def fixed_geography(rates, cells, window):
    """Fix baseline state weights; unavailable annual states make the year missing.

    Full CES state-sector structure comes from all calendar months, while worker
    rates use only observed notice months. Joint fixed weights also freeze each
    state's sector structure. Different observed-month mixes remain a limitation.
    """
    full=rates[rates.sector.isin(SECTORS)].copy();full['date']=pd.to_datetime(full.date)
    full['year']=full.date.dt.year
    mean=full.groupby(['state','year','sector']).employment_thousands.mean().unstack('sector').reindex(columns=SECTORS)
    base=full[full.year.between(*window)].groupby(['state','sector']).employment_thousands.mean().unstack('sector').reindex(columns=SECTORS)
    if not np.isfinite(base.to_numpy()).all() or not base.gt(0).all().all(): raise ValueError('Missing baseline CES structure')
    state_weight=base.sum(axis=1)/base.to_numpy().sum()
    joint_base=base/base.to_numpy().sum()
    observed=cells.groupby(['state','year','sector']).agg(workers=('workers','sum'),exposure=('employment_thousands','sum'))
    observed['intensity']=observed.workers/observed.exposure
    annual=[];state_year=[]
    for year in sorted(full.year.unique()):
        r=observed[observed.index.get_level_values('year')==year].droplevel('year').intensity.unstack('sector').reindex(index=base.index,columns=SECTORS)
        e=mean[mean.index.get_level_values('year')==year].droplevel('year').reindex(index=base.index,columns=SECTORS)
        unavailable=r.isna().any(axis=1)|e.isna().any(axis=1)
        missing=unavailable[unavailable].index.tolist()
        record=dict(year=int(year),unavailable_states='|'.join(missing),fixed_geography_share=np.nan,fixed_joint_mix_share=np.nan)
        if not missing:
            current=state_weight.to_numpy()[:,None]*(e.div(e.sum(axis=1),axis=0)).to_numpy()
            for key,weights in [('fixed_geography_share',current),('fixed_joint_mix_share',joint_base.to_numpy())]:
                implied=weights*r.to_numpy();total=implied.sum()
                record[key]=float(implied[:,[s in TRADABLE for s in SECTORS]].sum()/total) if total>0 else np.nan
        annual.append(record)
        for state in base.index:
            vals=r.loc[state];emp=e.loc[state]
            wt=vals[[s in TRADABLE for s in SECTORS]].to_numpy()*emp[[s in TRADABLE for s in SECTORS]].to_numpy()
            allw=vals.to_numpy()*emp.to_numpy()
            state_year.append(dict(state=state,year=int(year),baseline_geography_weight=float(state_weight[state]),
                estimated_share=float(wt.sum()/allw.sum()) if np.isfinite(allw).all() and allw.sum()>0 else np.nan))
    return pd.DataFrame(annual),pd.DataFrame(state_year)


def leave_one_state(cells,panel):
    rows=[]
    for state in sorted(cells.state.unique()):
        _,result,_=period_tables(cells[cells.state!=state],panel)
        rows.append(dict(omitted_state=state,**result))
    return pd.DataFrame(rows)


def fixed_period_shares(rates,cells,panel):
    """Endpoint counterfactuals with fixed baseline geography and joint structure."""
    full=rates[rates.sector.isin(SECTORS)].copy();full['year']=pd.to_datetime(full.date).dt.year
    base=full[full.year.between(*WINDOWS[panel][0])].groupby(['state','sector']).employment_thousands.mean().unstack().reindex(columns=SECTORS)
    geo=base.sum(axis=1)/base.to_numpy().sum();joint=base/base.to_numpy().sum()
    rows=[]
    for label,window in zip(('early','late'),WINDOWS[panel]):
        x=cells[cells.year.between(*window)]
        q=x.groupby(['state','sector']).agg(w=('workers','sum'),e=('employment_thousands','sum'))
        r=(q.w/q.e).unstack().reindex(index=base.index,columns=SECTORS)
        e=full[full.year.between(*window)].groupby(['state','sector']).employment_thousands.mean().unstack().reindex(index=base.index,columns=SECTORS)
        if not np.isfinite(r.to_numpy()).all() or not np.isfinite(e.to_numpy()).all():
            raise ValueError('Endpoint fixed geography requires every baseline state')
        current=e.div(e.sum(axis=1),axis=0).mul(geo,axis=0)
        out=dict(period=label)
        for key,weights in [('fixed_geography_share',current),('fixed_joint_mix_share',joint)]:
            z=weights.to_numpy()*r.to_numpy()
            out[key]=float(z[:,[s in TRADABLE for s in SECTORS]].sum()/z.sum())
        rows.append(out)
    return pd.DataFrame(rows)
