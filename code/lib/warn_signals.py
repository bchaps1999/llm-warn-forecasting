"""Build comparable WARN intensity panels from frozen notice probabilities.

Python extends the existing classification/CES pipeline. Inputs: immutable notice
export, classification CSV, CES snapshots and source coverage limits. Outputs:
state decisions, monthly accounting/rates and source diagnostics. No network or
paid calls. Archive support is a working assumption, not certified completeness.
"""

import hashlib
import json
import numpy as np
import pandas as pd
from geography import KL_STATE_ABBREVS

CES_CODES = {
    'Mining and Logging': ['21'], 'Construction': ['23'], 'Manufacturing': ['31-33'],
    'Trade, Transportation, and Utilities': ['22','42','44-45','48-49'],
    'Information': ['51'], 'Financial Activities': ['52','53'],
    'Professional and Business Services': ['54','55','56'],
    'Private Education and Health Services': ['61','62'],
    'Leisure and Hospitality': ['71','72'], 'Other Services': ['81']}
TRADABLE = ['Mining and Logging','Manufacturing','Information','Financial Activities']
CODES = ['11','21','22','23','31-33','42','44-45','48-49','51','52','53','54','55','56','61','62','71','72','81','92']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_states(notices, limits, start_year, end_year):
    """Select by annual date support and usable source worker-field availability."""
    frame = notices.copy()
    frame['year'] = pd.to_datetime(frame.notification_reference_date, errors='coerce').dt.year
    records = []
    for state, group in frame.groupby('state'):
        observed = set(group.year.dropna().astype(int))
        missing = sorted(set(range(start_year,end_year+1)) - observed)
        workers=pd.to_numeric(group.employees_affected,errors='coerce')
        usable=(group.year.between(start_year,end_year)&np.isfinite(workers)&workers.ge(0))
        usable_count=int(usable.sum())
        selected = not missing and usable_count > 0
        reason='absent_reference_years' if missing else 'no_usable_dated_worker_counts' if not usable_count else ''
        records.append(dict(state=state, start_year=start_year, selected=selected,
            kl_original=state in KL_STATE_ABBREVS, absent_reference_years=json.dumps(missing),
            usable_dated_worker_records=usable_count, selection_exclusion=reason,
            rows=len(group), reference_dates=int(group.year.notna().sum()),
            known_workers=int(pd.to_numeric(group.employees_affected,errors='coerce').notna().sum()),
            coverage_status='working archive availability; statewide completeness unknown',
            masked_years=json.dumps(sorted({y for a in limits['assertions'] if a['state']==state
                for y in range(a['start_year'],a['end_year']+1)}))))
    return pd.DataFrame(records).sort_values('state')



def select_ragged_states(notices, limits, start, end, minimum_activity_months=24):
    """Retrospective source-only admission; absent years do not exclude a state.

    Require24 distinct months with nonnegative known workers and no amendment
    or unresolved multi-site scope. This guards tiny archives, not completeness.
    Classification predictions and forecast outcomes never determine admission.
    """
    if minimum_activity_months < 1:
        raise ValueError('Positive minimum activity-month count required')
    from warn_history import prepare_notices
    frame = prepare_notices(notices)
    rows = []
    for state, group in frame.groupby('state'):
        eligible = group.notification_reference_date.between(pd.Timestamp(start), pd.Timestamp(end)) & group.workers.notna() & ~group.amendment & ~group.scope_issue
        for assertion in limits['assertions']:
            if assertion['state'] == state:
                eligible &= ~group.notification_reference_date.dt.year.between(assertion['start_year'], assertion['end_year'])
        dates = group.loc[eligible, 'notification_reference_date']
        count = dates.nunique()
        rows.append(dict(state=state, selected=count >= minimum_activity_months,
            eligible_activity_months=int(count), minimum_activity_months=minimum_activity_months,
            first_eligible_month=dates.min(), last_eligible_month=dates.max(),
            kl_original=state in KL_STATE_ABBREVS,
            selection_exclusion='' if count >= minimum_activity_months else 'insufficient_source_activity_months',
            coverage_status='retrospective ragged archive support; completeness unknown'))
    return pd.DataFrame(rows).sort_values('state')


def employment_snapshot(history, recent):
    """Splice explicit vintages, preserving overlap revisions and full partitions."""
    keys=['state','sector','date']
    for data in (history,recent):
        data['date']=pd.to_datetime(data.date)
        if data.duplicated(keys).any(): raise ValueError('Duplicate CES observations')
    overlap=history.merge(recent,on=keys,suffixes=('_history','_refresh'))
    overlap['revision_thousands']=overlap.employment_thousands_refresh-overlap.employment_thousands_history
    if recent.empty: raise ValueError('CES refresh cannot be empty')
    boundary=recent.date.min()
    data=pd.concat([history[history.date < boundary],recent],ignore_index=True)
    partition=data[data.sector.isin(CES_CODES)].pivot(index=['state','date'],columns='sector',values='employment_thousands').reindex(columns=list(CES_CODES))
    total=partition.sum(axis=1,min_count=len(CES_CODES)).rename('partition_total')
    direct=data[data.sector=='Total Private'].set_index(['state','date']).employment_thousands.rename('direct_total')
    check=pd.concat([total,direct],axis=1)
    check['difference_thousands']=check.partition_total-check.direct_total
    comparable=check.direct_total.notna() & check.partition_total.notna()
    if (check.loc[comparable,'difference_thousands'].abs()>0.11).any():
        raise ValueError('CES private partition differs from direct total by more than rounding tolerance0.11thousand')
    check['employment_thousands']=check.direct_total.combine_first(check.partition_total)
    # Direct totals cannot cure missing sector denominators in a sector comparison.
    check.loc[check.partition_total.isna(),'employment_thousands']=np.nan
    totals=check.reset_index()[['state','date','employment_thousands']].assign(sector='Aggregate')
    selected=pd.concat([data[data.sector.isin(CES_CODES)][['state','date','sector','employment_thousands']],totals,totals.assign(sector='TotalWARN'),totals.assign(sector='excluded_mass')])
    groups=[]
    for name,sectors in [('Tradable',TRADABLE),('Nontradable',[s for s in CES_CODES if s not in TRADABLE])]:
        part=partition[sectors].sum(axis=1,min_count=len(sectors)).rename('employment_thousands').reset_index().assign(sector=name)
        groups.append(part)
    selected=pd.concat([selected,*groups],ignore_index=True)
    return selected,overlap,check.reset_index()


def classify_workers(notices, predictions, date_field='notification_reference_date'):
    """Preserve unallocated mass and use one source record per dedupe key."""
    if notices.dedupe_key.duplicated().any() or predictions.id.duplicated().any():
        raise ValueError('Duplicate notice or prediction IDs')
    if set(predictions.id)-set(notices.dedupe_key): raise ValueError('Unknown prediction ID')
    frame=notices.merge(predictions[['id','status','choice','probabilities']],left_on='dedupe_key',right_on='id',how='left',validate='one_to_one')
    frame['date']=pd.to_datetime(frame[date_field],errors='coerce').dt.to_period('M').dt.to_timestamp()
    frame['reference_date']=pd.to_datetime(frame.notification_reference_date,errors='coerce').dt.to_period('M').dt.to_timestamp()
    frame['date_role_missing']=frame.date.isna()&frame.reference_date.notna()
    frame['workers']=pd.to_numeric(frame.employees_affected,errors='coerce')
    if (frame.workers.dropna()<0).any() or not np.isfinite(frame.workers.dropna()).all(): raise ValueError('Invalid workers')
    frame['amendment']=pd.to_numeric(frame.is_amendment,errors='coerce').fillna(0).eq(1)
    frame['valid_class']=frame.status.eq('completed')
    frame['unresolved_scope']=frame.worker_count_scope.isin(['workforce_region','multi_site']) if 'worker_count_scope' in frame else False
    vectors=np.full((len(frame),len(CODES)),np.nan)
    for i,row in enumerate(frame.itertuples()):
        if row.valid_class:
            p=json.loads(row.probabilities)
            if set(p)!=set(CODES): raise ValueError('Wrong probability taxonomy')
            values=np.array([p[c] for c in CODES],dtype=float)
            if not np.isfinite(values).all() or (values<0).any() or abs(values.sum()-1)>1e-8: raise ValueError('Invalid probability mass')
            vectors[i]=values
    for sector,codes in CES_CODES.items():
        frame[sector]=vectors[:,[CODES.index(c) for c in codes]].sum(axis=1)*frame.workers
        frame['hard_'+sector]=frame.workers*np.where(frame.valid_class,frame.choice.isin(codes).astype(float),np.nan)
    frame['excluded_mass']=vectors[:,[CODES.index('11'),CODES.index('92')]].sum(axis=1)*frame.workers
    frame['TotalWARN']=frame.workers
    frame['Aggregate']=frame[list(CES_CODES)].sum(axis=1,min_count=len(CES_CODES))
    frame['Tradable']=frame[TRADABLE].sum(axis=1,min_count=len(TRADABLE))
    frame['Nontradable']=frame[[s for s in CES_CODES if s not in TRADABLE]].sum(axis=1,min_count=6)
    valid=frame.valid_class & frame.workers.notna()
    if not np.allclose((frame.Aggregate+frame.excluded_mass)[valid],frame.workers[valid],atol=1e-6): raise ValueError('Worker mass not conserved')
    audit=dict(rows=len(frame), source_known_worker_mass=float(frame.workers.sum()), predictions=len(predictions), classified=int(frame.valid_class.sum()),
        missing_workers=int(frame.workers.isna().sum()), missing_date=int(frame.date.isna().sum()),
        amendments=int(frame.amendment.sum()), pending_or_failed=int((~frame.valid_class).sum()),
        classified_worker_mass=float(frame.workers[valid].sum()),
        included_worker_mass=float(frame.Aggregate[valid].sum()),excluded_sector_mass=float(frame.excluded_mass[valid].sum()),
        date_basis=frame.notification_reference_date_basis.fillna('absent').value_counts().to_dict(),
        worker_scope=frame.worker_count_scope.fillna('unknown').value_counts().to_dict() if 'worker_count_scope' in frame else {},
        unresolved_scope_rows=int(frame.unresolved_scope.sum()))
    return frame,audit


def monthly_panel(frame, employment, states, limits, start, end, *, ragged=False):
    """Zero only admitted archive months; gaps/incomplete worker cells stay missing."""
    months=pd.date_range(start,end,freq='MS')
    grid=pd.MultiIndex.from_product([states,months],names=['state','date'])
    source=frame[frame.state.isin(states)&frame.date.between(months[0],months[-1])].copy()
    use=source[~source.amendment & ~source.unresolved_scope].copy()
    columns=['TotalWARN','Aggregate',*CES_CODES,'Tradable','Nontradable','excluded_mass']
    workers=use.groupby(['state','date'])[columns].sum(min_count=1).reindex(grid)
    counts=use.groupby(['state','date']).size().reindex(grid,fill_value=0)
    bad=use.assign(bad=use.workers.isna()|~use.valid_class).groupby(['state','date']).bad.sum().reindex(grid,fill_value=0)
    # An admitted month with no rows is zero observed archive activity, not proof of no filings.
    workers.loc[counts.eq(0)]=0
    unresolved=source.assign(unresolved=source.amendment|source.unresolved_scope).groupby(['state','date']).unresolved.sum().reindex(grid,fill_value=0)
    unavailable_date=frame[frame.state.isin(states)&frame.date_role_missing&frame.reference_date.between(months[0],months[-1])].groupby(['state','reference_date']).size()
    unavailable_date.index=unavailable_date.index.set_names(['state','date'])
    unavailable_date=unavailable_date.reindex(grid,fill_value=0)
    workers.loc[bad.gt(0)|unresolved.gt(0)|unavailable_date.gt(0)]=np.nan
    available=pd.Series(True,index=grid)
    # Conservative notification-year proxy for report-year gaps, explicitly NOT an exact mapping.
    # Supplementary coverage is unresolved; keep flagged years masked rather than infer completeness.
    for a in limits['assertions']:
        mask=(grid.get_level_values('state')==a['state'])&(grid.get_level_values('date').year>=a['start_year'])&(grid.get_level_values('date').year<=a['end_year'])
        available.loc[mask]=False
    inside_span=pd.Series(True,index=grid)
    activity_year=pd.Series(True,index=grid)
    if ragged:
        inside_span[:]=False; activity_year[:]=False
        history=frame[frame.state.isin(states)&frame.date.le(months[-1])]
        dates=grid.get_level_values('date')
        for state, rows in history.groupby('state'):
            mask=grid.get_level_values('state')==state
            inside_span.loc[mask & (dates>=rows.date.min()) & (dates<=rows.date.max())]=True
            activity_year.loc[mask & dates.year.isin(rows.date.dt.year.unique())]=True
        available &= inside_span & activity_year
    emp=employment[employment.sector.isin(CES_CODES)].pivot(index=['state','date'],columns='sector',values='employment_thousands').reindex(index=grid,columns=list(CES_CODES))
    common_employment=emp.notna().all(axis=1)&emp.gt(0).all(axis=1)
    workers.loc[~available|~common_employment]=np.nan
    observed=workers.TotalWARN.notna()
    if not np.allclose(workers.TotalWARN[observed],(workers.Aggregate+workers.excluded_mass)[observed],atol=1e-6):
        raise ValueError('TotalWARN is not included plus excluded worker mass')
    long=workers.reset_index().melt(id_vars=['state','date'],var_name='sector',value_name='workers')
    long=long.merge(employment,on=['state','date','sector'],how='left',validate='many_to_one')
    long['rate_per_10000']=long.workers/(long.employment_thousands*1000)*10000
    long.loc[long.employment_thousands.le(0),'rate_per_10000']=np.nan
    count_frame=pd.DataFrame(dict(notices=counts,incomplete_notice_rows=bad,unresolved_revision_scope_rows=unresolved,archive_available=available,complete_positive_employment=common_employment,date_role_missing_rows=unavailable_date,inside_reference_span=inside_span,reference_activity_year=activity_year)).reset_index()
    long=long.merge(count_frame,on=['state','date'],validate='many_to_one')
    return long, use


def exclusion_waterfall(frame,panel,states,start,end):
    """Mutually exclusive record/known-worker losses, plus cell-level ambiguity masks."""
    cells=panel[panel.sector=='Aggregate'].set_index(['state','date'])
    records=frame.copy()
    lookup=pd.MultiIndex.from_frame(records[['state','date']])
    for column in ['archive_available','complete_positive_employment','incomplete_notice_rows','unresolved_revision_scope_rows','date_role_missing_rows']:
        records[column]=cells[column].reindex(lookup).to_numpy()
    category=pd.Series('eligible',index=records.index)
    checks=[('amendment',records.amendment),('unresolved_worker_scope',records.unresolved_scope),
        ('missing_reporting_date',records.date.isna()),('state_outside_panel',~records.state.isin(states)),
        ('outside_window',~records.date.between(pd.Timestamp(start),pd.Timestamp(end))),
        ('conservative_coverage_exclusion',records.archive_available.eq(False)),
        ('incomplete_employment_partition',records.complete_positive_employment.eq(False)),
        ('missing_workers',records.workers.isna()),('failed_or_pending_classification',~records.valid_class),
        ('incomplete_revision_scope_cell',records.unresolved_revision_scope_rows.gt(0)),
        ('incomplete_worker_classification_cell',records.incomplete_notice_rows.gt(0)),
        ('incomplete_date_role_cell',records.date_role_missing_rows.gt(0))]
    for name,mask in checks:
        category.loc[category.eq('eligible')&mask]=name
    records['exclusion']=category
    summary=records.groupby('exclusion').agg(rows=('dedupe_key','size'),known_workers=('workers','sum'),missing_worker_rows=('workers',lambda x:int(x.isna().sum()))).reset_index()
    return summary,records



def hard_allocation(frame):
    """Return argmax worker allocation on the same records, for sensitivity only."""
    result=frame.copy()
    for sector in CES_CODES:
        result[sector]=result['hard_'+sector]
    result['Aggregate']=result[list(CES_CODES)].sum(axis=1,min_count=len(CES_CODES))
    result['Tradable']=result[TRADABLE].sum(axis=1,min_count=len(TRADABLE))
    result['Nontradable']=result[[s for s in CES_CODES if s not in TRADABLE]].sum(axis=1,min_count=6)
    result['excluded_mass']=result.workers-result.Aggregate
    return result
