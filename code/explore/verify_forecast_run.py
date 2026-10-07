"""Independently recompute forecast evaluation and check saved-run provenance.

Python compares saved CSVs to the existing Python forecasting outputs. Inputs:
a completed run folder and its source snapshot/checkpoints. Outputs: a NEW JSON
verification report; failures raise exceptions. Does not import forecast-fitting
or evaluation functions. No network, API keys or paid calls.
Usage: .venv/bin/python code/explore/verify_forecast_run.py --run_label LABEL --output FILE
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import hashlib
import json
import numpy as np
import pandas as pd
from scipy import stats
import project


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run_label',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();folder=project.output('tables','forecasts',args.run_label)
    destination=project.path(args.output)
    if destination.exists():raise FileExistsError(destination)
    config=json.loads((folder/'configuration.json').read_text())
    for source in config['sources'].values():
        assert hashlib.sha256(project.path(source['path']).read_bytes()).hexdigest()==source['sha256'],source
    df=pd.read_csv(folder/'forecast_errors.csv',parse_dates=['origin_date','target_date'])
    assert not df.duplicated(['panel','origin_date','model','horizon']).any()
    macro=pd.read_csv(project.path(config['sources']['macro']['path']),index_col=0,parse_dates=True)
    np.testing.assert_allclose(df.act_ur,macro.UNRATE.reindex(df.target_date),equal_nan=True)
    np.testing.assert_allclose(df.act_d_uspriv,macro.USPRIV.diff().reindex(df.target_date),equal_nan=True)
    columns={'ur_ssur':('pred_ur','act_ur','error_ur'),'ur_var':('pred_ur_var','act_ur','error_ur_var'),
             'd_uspriv':('pred_d_uspriv','act_d_uspriv','error_d_uspriv')}
    for pred,actual,error in columns.values():
        assert np.isfinite(df[pred]).all()
        np.testing.assert_allclose(df[error],df[actual]-df[pred],rtol=1e-10,atol=1e-10,equal_nan=True)
    evaluation=pd.read_csv(folder/'evaluation.csv');maximum=dict(ratio=0.,cw_stat=0.,cw_p=0.,dm_stat=0.,dm_p=0.)
    for row in evaluation.itertuples(index=False):
        x=df[(df.panel==row.panel)&(df.horizon==row.horizon)]
        if row.period=='2008-2017':x=x[x.origin_date<='2017-12-01']
        if row.period=='2022+':x=x[x.origin_date>='2022-01-01']
        pred,actual,_=columns[row.outcome]
        b=x[x.model==row.benchmark].set_index('target_date')[[pred,actual]]
        m=x[x.model==row.model].set_index('target_date')[[pred]]
        j=b.join(m,rsuffix='_m',how='inner').dropna().sort_index();n=len(j)
        assert n==row.n
        eb=(j[actual]-j[pred]).to_numpy();em=(j[actual]-j[pred+'_m']).to_numpy()
        if config.get('with_hat'):
            expected_nested=row.benchmark=='Baseline' or (row.benchmark=='Aggregate' and row.model in ('Aggregate_TNT','Aggregate_Four'))
            if row.benchmark in ('CountHat_Level','CountHat_Change') and row.model in (row.benchmark+'_TNT',row.benchmark+'_Four'):expected_nested=True
            if row.model in ('CountHat_Change_KL','CountHat_Level_KL') and row.benchmark in ('KL_ArchivedWARN',row.model[:-3]):expected_nested=True
            if row.benchmark in ('CountHat_Change_KL','CountHat_Level_KL') and row.model==row.benchmark+'_Four':expected_nested=True
            if row.benchmark=='KL_ArchivedWARN' and row.model in ('CountHat_Change_KL_Four','CountHat_Level_KL_Four'):expected_nested=True
            assert bool(row.nested)==expected_nested
        calculated={'ratio':float(np.sqrt(np.dot(em,em)/np.dot(eb,eb)))}
        months=j.index.year.to_numpy()*12+j.index.month.to_numpy()
        def covariance(values,lag):
            centered=values-values.mean();pairs=months[:,None]-months[None,:]==lag
            return float(np.sum((centered[:,None]*centered[None,:])[pairs])/n)
        for kind in ['cw','dm']:
            stat=pvalue=np.nan
            if n>=10 and (kind=='cw' and bool(row.nested) or kind=='dm' and n>row.horizon+1):
                difference=eb**2-em**2
                if kind=='cw':difference+=(j[pred]-j[pred+'_m']).to_numpy()**2
                cov=[covariance(difference,k) for k in range(row.horizon+1)]
                weights=1-np.arange(1,row.horizon+1)/(row.horizon+1)
                lrv=cov[0]+2*np.dot(weights if kind=='cw' else np.ones(row.horizon),cov[1:])
                if kind=='dm' and lrv<=0:lrv=cov[0]+2*np.dot(weights,cov[1:])
                if lrv>0:
                    stat=difference.mean()/np.sqrt(lrv/n)
                    if kind=='dm':
                        step=row.horizon+1;stat*=np.sqrt((n+1-2*step+step*(step-1)/n)/n)
                        pvalue=stats.t.sf(stat,n-1)
                    else:pvalue=stats.norm.sf(stat)
            calculated[kind+'_stat']=stat;calculated[kind+'_p']=pvalue
        for key,value in calculated.items():
            saved=getattr(row,key)
            np.testing.assert_allclose(value,saved,rtol=1e-8,atol=1e-9,equal_nan=True,err_msg=str(row))
            if np.isfinite(value):maximum[key]=max(maximum[key],abs(value-saved))
    fits=0;excluded={};bounds=0;iterations=[]
    for path in sorted((folder/'origins').glob('*.json')):
        record=json.loads(path.read_text());d=record['diagnostics'];origin=pd.Timestamp(d['origin_date'])
        if 'factor_failure' in d:
            assert not record['rows'];continue
        assert pd.Timestamp(d['cutoff'])<origin
        if config.get('historical'):
            assert d['training_calendar_months']==config['window_months']
            assert pd.Timestamp(d['source_support']['latest_source_month'])<origin
            assert d['source_support']['groups_conserved']
        f=pd.read_csv(path.with_name(path.stem+'_features.csv'),parse_dates=['date'])
        assert f.date.max()<origin
        if config.get('with_hat'):
            parameters=d['factor_fits']['CountFactor']['reconstruction']['states']
            common=np.zeros(len(f))
            for params in parameters.values():
                common+=np.exp(params['observed_mean']+params['observed_std']*params['loading']*f.CountFactor.to_numpy())
            np.testing.assert_allclose(common,f.CountHat,rtol=1e-10,atol=1e-8,equal_nan=True)
            np.testing.assert_allclose(f.CountHat.diff(),f.CountHatChange,rtol=1e-10,atol=1e-8,equal_nan=True)
            np.testing.assert_allclose(f.CountFactor.diff(),f.CountFactorChange,rtol=1e-10,atol=1e-10,equal_nan=True)
        for name,fit in d['factor_fits'].items():
            fits+=1;assert fit['converged'];assert fit['stationary_factor_variance']==1
            bounds+=fit['ar_boundary_estimate'];iterations.append(fit['iterations'])
            assert not np.any(np.diff(fit['log_likelihood']) < -fit['likelihood_decrease_tolerance']*np.maximum(1,np.abs(fit['log_likelihood'][:-1])))
            for state,details in fit.get('partialling',{}).get('states',{}).items():
                if 'excluded' in details:excluded[state]=excluded.get(state,0)+1
    result=dict(passed=True,run=args.run_label,code_commit=config['code_commit'],forecast_rows=len(df),
                comparisons_recomputed=len(evaluation),max_absolute_discrepancy=maximum,converged_factor_fits=fits,
                boundary_fits=bounds,max_iterations=max(iterations),unidentified_composition_state_fit_counts=excluded,
                checks=['source SHA256','unique forecast keys','actuals directly from source macro','saved error identities',
                        'every paired RMSPE/CW/DM via independent calendar pair products','all checkpoint cutoffs/convergence/likelihood monotonicity',
                        *(['independent count-hat backtransform from saved state parameters','hat/factor calendar differences','nested versus nonnested contrast labels'] if config.get('with_hat') else [])],
                review_limit='Direct independent arithmetic/provenance checks; separate agent unavailable at session thread limit')
    destination.parent.mkdir(parents=True,exist_ok=True);destination.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))


if __name__=='__main__':main()
