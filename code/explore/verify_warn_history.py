"""Independently verify saved historical WARN rates against source notice rows.

Python independently recomputes probability worker sums, archive masks, CES
partitions and rates from frozen raw CSVs, without importing build helpers.
Inputs: saved signal folder and optional frozen balanced signal folder. Outputs:
NEW JSON verification report with hashes, coverage, factor comparison and default
balanced-panel regression checks. Network/API keys/paid calls: none. No fitting.
Usage: .venv/bin/python code/explore/verify_warn_history.py --signals DIR --balanced-signals DIR --output NEW_JSON
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
import project

SECTOR_CODES = {
    'Mining and Logging':['21'], 'Construction':['23'], 'Manufacturing':['31-33'],
    'Trade, Transportation, and Utilities':['22','42','44-45','48-49'],
    'Information':['51'], 'Financial Activities':['52','53'],
    'Professional and Business Services':['54','55','56'],
    'Private Education and Health Services':['61','62'],
    'Leisure and Hospitality':['71','72'], 'Other Services':['81']}
TRADE = ['Mining and Logging','Manufacturing','Information','Financial Activities']


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(folder, balanced=None):
    summary=json.loads((folder/'summary.json').read_text())
    assert summary['failed_fits']==[], 'Failed factor models'
    sources={key:project.path(value['path']) for key,value in summary['sources'].items()}
    for key,path in sources.items():
        assert sha(path)==summary['sources'][key]['sha256'], f'Source hash {key}'
    for name,value in summary['files'].items():
        assert sha(folder/name)==value, f'Output hash {name}'
    for name,value in summary['figures']['files'].items():
        assert sha(project.path(summary['figures']['directory'])/name)==value, f'Figure hash {name}'
    rates=pd.read_csv(folder/'monthly_rates.csv',parse_dates=['date'])
    assert not rates.duplicated(['panel','state','date','sector']).any()
    bounds=summary['panels']['ragged'];states=bounds['states']
    start,end=pd.Timestamp(bounds['start']),pd.Timestamp(bounds['end'])
    calendar=pd.date_range(start,end,freq='MS')
    grid=pd.MultiIndex.from_product([states,calendar],names=['state','date'])
    raw=pd.read_csv(sources['notices'],low_memory=False,dtype={'dedupe_key':str})
    prediction=pd.read_csv(sources['predictions'],dtype=str,keep_default_na=False)
    assert len(raw)==len(prediction) and not raw.dedupe_key.duplicated().any() and not prediction.id.duplicated().any()
    assert set(raw.dedupe_key)==set(prediction.id)
    notices=raw.merge(prediction[['id','status','probabilities']],left_on='dedupe_key',right_on='id',validate='one_to_one')
    reference=pd.to_datetime(notices.notification_reference_date,errors='coerce',format='mixed').dt.to_period('M').dt.to_timestamp()
    coarse=notices.notification_reference_date_basis.eq('notice_date') & notices.notice_date_precision.isin(['year','range','unknown'])
    notices['date']=reference.mask(coarse)
    notices['workers']=pd.to_numeric(notices.employees_affected,errors='coerce')
    assert np.isfinite(notices.workers.dropna()).all() and notices.workers.dropna().ge(0).all()
    notices['excluded']=pd.to_numeric(notices.is_amendment,errors='coerce').fillna(0).eq(1) | notices.worker_count_scope.isin(['workforce_region','multi_site'])
    notices['bad']=notices.workers.isna() | ~notices.status.eq('completed')
    probability=pd.DataFrame([json.loads(p) for p in notices.probabilities],index=notices.index)
    assert np.isfinite(probability.to_numpy()).all() and probability.ge(0).all().all()
    assert np.allclose(probability.sum(axis=1),1,rtol=0,atol=1e-8)
    for sector,codes in SECTOR_CODES.items(): notices[sector]=notices.workers*probability[codes].sum(axis=1)
    notices['Aggregate']=notices[list(SECTOR_CODES)].sum(axis=1,min_count=10)
    notices['TotalWARN']=notices.workers
    notices['excluded_mass']=notices.workers*probability[['11','92']].sum(axis=1)
    notices['Tradable']=notices[TRADE].sum(axis=1,min_count=4)
    notices['Nontradable']=notices[[s for s in SECTOR_CODES if s not in TRADE]].sum(axis=1,min_count=6)
    window=notices[notices.state.isin(states)&notices.date.between(start,end)]
    eligible=window[~window.excluded]
    sectors=['TotalWARN','Aggregate',*SECTOR_CODES,'Tradable','Nontradable','excluded_mass']
    numerator=eligible.groupby(['state','date'])[sectors].sum(min_count=1).reindex(grid)
    rows=eligible.groupby(['state','date']).size().reindex(grid,fill_value=0)
    numerator.loc[rows.eq(0)]=0
    issues=window.groupby(['state','date']).excluded.sum().reindex(grid,fill_value=0).gt(0)
    issues |= eligible.groupby(['state','date']).bad.sum().reindex(grid,fill_value=0).gt(0)
    history=notices[notices.state.isin(states)&notices.date.le(end)]
    available=pd.Series(False,index=grid)
    for state,group in history.groupby('state'):
        dates=grid.get_level_values('date')
        mask=(grid.get_level_values('state')==state)&(dates>=group.date.min())&(dates<=group.date.max())&dates.year.isin(group.date.dt.year.unique())
        available.loc[mask]=True
    for rule in json.loads(sources['coverage_limits'].read_text())['assertions']:
        available.loc[(grid.get_level_values('state')==rule['state'])&(grid.get_level_values('date').year>=rule['start_year'])&(grid.get_level_values('date').year<=rule['end_year'])]=False
    history_ces=pd.read_csv(sources['ces_history'],parse_dates=['date'])
    if 'ces_early' in sources: history_ces=pd.concat([pd.read_csv(sources['ces_early'],parse_dates=['date']),history_ces])
    recent=pd.read_csv(sources['ces_refresh'],parse_dates=['date'])
    if 'ces_supplement' in sources: recent=pd.concat([recent,pd.read_csv(sources['ces_supplement'],parse_dates=['date'])])
    ces=pd.concat([history_ces[history_ces.date<recent.date.min()],recent])
    assert not ces.duplicated(['state','date','sector']).any()
    partition=ces[ces.sector.isin(SECTOR_CODES)].pivot(index=['state','date'],columns='sector',values='employment_thousands').reindex(index=grid,columns=list(SECTOR_CODES))
    complete=partition.notna().all(axis=1)&partition.gt(0).all(axis=1)
    denominator=partition.copy()
    private=partition.sum(axis=1,min_count=10)
    direct=ces[ces.sector=='Total Private'].set_index(['state','date']).employment_thousands.reindex(grid)
    assert (private[direct.notna()]-direct[direct.notna()]).dropna().abs().le(.11).all()
    for sector in ['Aggregate','TotalWARN','excluded_mass']: denominator[sector]=direct.combine_first(private).where(private.notna())
    denominator['Tradable']=partition[TRADE].sum(axis=1,min_count=4)
    denominator['Nontradable']=partition[[s for s in SECTOR_CODES if s not in TRADE]].sum(axis=1,min_count=6)
    numerator.loc[~available|issues|~complete]=np.nan
    observed=rates[rates.panel=='ragged'].pivot(index=['state','date'],columns='sector',values='workers').reindex(index=grid,columns=sectors)
    observed_rate=rates[rates.panel=='ragged'].pivot(index=['state','date'],columns='sector',values='rate_per_10000').reindex(index=grid,columns=sectors)
    assert np.allclose(observed,numerator,equal_nan=True,rtol=1e-10,atol=1e-6), 'Independent source worker allocation'
    calculated_rate=10*numerator/denominator[sectors]
    assert np.allclose(observed_rate,calculated_rate,equal_nan=True,rtol=1e-10,atol=1e-8), 'Independent matched denominators/rates'
    assert np.allclose(observed.Aggregate+observed.excluded_mass,observed.TotalWARN,equal_nan=True,atol=1e-6)
    assert np.allclose(observed.Tradable+observed.Nontradable,observed.Aggregate,equal_nan=True,atol=1e-6)
    factor=pd.read_csv(folder/'factors.csv',parse_dates=['date'])
    assert not factor.duplicated(['panel','signal','date']).any()
    assert factor.groupby('signal').size().eq(len(calendar)).all() and factor.signal.nunique()==15
    assert np.isfinite(factor[['factor','standard_error']]).all().all() and factor.standard_error.between(0,1.00001).all()
    for value in bounds['fits'].values():
        assert value['converged'] and value['stationary_factor_variance']==1
        history_ll=np.array(value['log_likelihood'])
        assert np.all(np.diff(history_ll)>=-value['likelihood_decrease_tolerance']*np.maximum(1,np.abs(history_ll[:-1])))
    support=observed_rate.Aggregate.notna().groupby('date').sum()
    output=dict(verified=True,verification_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),
        estimation_commit=summary['code_commit'],source_rows=len(raw),selected_states=len(states),months=len(calendar),signals=int(factor.signal.nunique()),
        independent_workers_and_rates=True,worker_mass_conserved=True,hashes_checked=True,
        maximum_worker_difference=float(np.nanmax(np.abs(observed-numerator))),maximum_rate_difference=float(np.nanmax(np.abs(observed_rate-calculated_rate))),
        monthly_support=dict(first=int(support.iloc[0]),last=int(support.iloc[-1]),minimum=int(support.min()),maximum=int(support.max())),
        first_month_states=observed.Aggregate.xs(calendar[0],level='date').dropna().to_dict(),
        limitations=['Conditional archive-span/year zeros are not certified completeness','Full-sample retrospective selection and smoothing','Model intervals omit source/classification/parameter uncertainty'])
    if 'kl_factor' in sources:
        published=pd.read_csv(sources['kl_factor']);published['date']=pd.to_datetime(published.month)
        pair=factor[factor.signal=='Aggregate'].merge(published[['date','WARN Factor']],on='date',validate='one_to_one')
        corr=float(pair.factor.corr(pair['WARN Factor']))
        assert abs(corr-summary['published_factor_comparison']['ragged']['included_sector_aggregate_comparison']['correlation'])<1e-12
        output['published_aggregate_correlation']=corr;output['published_common_months']=len(pair)
    if balanced:
        # A separate default-path regression check, not the independent raw-row check above.
        import warn_signals
        old_summary=json.loads((balanced/'summary.json').read_text())
        old_rates=pd.read_csv(balanced/'monthly_rates.csv',parse_dates=['date'])
        for key in ('notices','predictions'):
            assert sha(sources[key])==old_summary['sources'][key]['sha256']
        old_emp,_,_=warn_signals.employment_snapshot(pd.read_csv(project.path(old_summary['sources']['ces_history']['path'])),pd.read_csv(project.path(old_summary['sources']['ces_refresh']['path'])))
        old_frame,_=warn_signals.classify_workers(raw,prediction)
        for label in ('modern','long'):
            config=old_summary['panels'][label]
            rebuilt,_=warn_signals.monthly_panel(old_frame,old_emp,config['states'],json.loads(sources['coverage_limits'].read_text()),config['start'],config['end'])
            keys=['state','date','sector'];expected=old_rates[old_rates.panel==label].set_index(keys).sort_index()
            rebuilt=rebuilt.set_index(keys).sort_index()
            assert rebuilt.index.equals(expected.index)
            for metric in ('workers','rate_per_10000','employment_thousands'):
                assert np.allclose(rebuilt[metric],expected[metric],equal_nan=True,rtol=1e-10,atol=1e-8), f'Balanced {label} {metric}'
        output['balanced_default_outputs_unchanged']=True
    return output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--signals',required=True);parser.add_argument('--balanced-signals');parser.add_argument('--output',required=True)
    args=parser.parse_args();output=project.path(args.output)
    if output.exists(): raise FileExistsError('Verification output must be new')
    result=verify(project.path(args.signals),project.path(args.balanced_signals) if args.balanced_signals else None)
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
