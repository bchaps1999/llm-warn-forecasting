"""Origin-truncated rebuilt WARN factors and matched macro VAR forecasts.

Python extends masked AR1/VAR helpers. Inputs: frozen state rates/group cells,
macro levels and exact K&L vintage columns. Exact flows and optional rolling
VAR window extend the existing implementation. Optional hat-sector models reuse
origin-fitted share factors and retain exact benchmark columns. Optional combined
models add exact archived K&L WARN-hat differences to own hats. Outputs: features, fit diagnostics,
point forecasts and actuals. No network, paid calls or API keys. Current source
vintages and archive assumptions imply conditional pseudo-real-time. Source
admission/support are rebuilt by forecast_sources for historical inputs.
"""
import numpy as np
import pandas as pd
import warn_factors
import warn_reconstruction
from var_model import fit_var,forecast_var,excluded_row_mask

BASE=['ln_find','ln_sep','d_ln_ur','ln_uic','d_uspriv']
COVID_START=pd.Timestamp('2020-01-01');COVID_END=pd.Timestamp('2021-12-01')
FOUR=['Production and distribution','Information and business services','Consumer services']


def macro_features(macro):
    x=macro.copy();u=x.UNRATE/100*x.CLF16OV;short=x.UEMPLT5*1.1549
    probability=1-(u-short)/u.shift(1)
    # Invalid flow probabilities stay missing rather than log infinities.
    probability=probability.where(probability.between(0,1,inclusive='neither'))
    find=-np.log1p(-probability)
    # Original K&L flow identity uses prior-month labor force and unemployment.
    prior=u.shift(1).to_numpy();labor=x.CLF16OV.shift(1).to_numpy();f=find.to_numpy();target=u.to_numpy()
    lower=np.zeros(len(x));upper=np.full(len(x),1-1e-12)
    valid=np.isfinite(prior)&np.isfinite(labor)&np.isfinite(f)&np.isfinite(target)
    for _ in range(80):
        guess=(lower+upper)/2;srate=-np.log1p(-guess);decay=np.exp(-f-srate)
        implied=(1-decay)*srate*labor/(f+srate)+decay*prior
        lower=np.where(implied<target,guess,lower);upper=np.where(implied>=target,guess,upper)
    sep=pd.Series(-np.log1p(-(lower+upper)/2),index=x.index).where(valid)
    implied=(1-np.exp(-f-sep))*sep*labor/(f+sep)+np.exp(-f-sep)*prior
    sep=sep.where(np.abs(implied-target)<1e-7)
    return pd.DataFrame(dict(ln_find=np.log(find),ln_sep=np.log(sep),d_ln_ur=np.log(x.UNRATE).diff(),
        ln_uic=np.log(x.ICSA),d_uspriv=x.USPRIV.diff()),index=x.index).replace([np.inf,-np.inf],np.nan)


def origin_inputs(rates,cells,origin,panel):
    """Truncate all source rows BEFORE transforms; preserve full monthly calendar."""
    end=pd.Timestamp(origin)-pd.offsets.MonthBegin(1)
    r=rates[(rates.panel==panel)&(rates.date<=end)].copy()
    if r.empty:raise ValueError('No WARN history before origin')
    grid=pd.date_range(r.date.min(),end,freq='MS')
    inputs={}
    for sector in ('Aggregate','Tradable'):
        x=r[r.sector==sector].pivot(index='date',columns='state',values='workers').reindex(grid)
        e=r[r.sector==sector].pivot(index='date',columns='state',values='employment_thousands').reindex(grid)
        inputs[sector+'_workers']=x;inputs[sector+'_employment']=e
    inputs['aggregate_rate']=10*inputs['Aggregate_workers']/inputs['Aggregate_employment']
    a=r[(r.sector=='Aggregate')&r.workers.notna()&r.employment_thousands.gt(0)].groupby('date')[['workers','employment_thousands']].sum()
    inputs['anchor']=(10*a.workers/a.employment_thousands).reindex(grid)
    inputs['tradable_share']=inputs['Tradable_workers']/inputs['Aggregate_workers'].where(inputs['Aggregate_workers']>0)
    if panel in ('long','ragged'):
        g=cells[cells.date<=end].copy()
        total=g.groupby(['state','date']).workers.sum(min_count=4)
        for group in FOUR:
            part=g[g.group==group].set_index(['state','date']).workers
            inputs[group]=(part/total.where(total>0)).unstack('state').reindex(grid)
    excluded=(grid>=COVID_START)&(grid<=COVID_END)
    for key,value in inputs.items():value.loc[excluded]=np.nan
    return inputs


def fit_features(rates,cells,origin,panel,transform='rate',with_hat=False):
    inputs=origin_inputs(rates,cells,origin,panel);diagnostics={};features=pd.DataFrame(index=inputs['aggregate_rate'].index)
    if transform=='log1p':fit=warn_factors.fit_factor(inputs['aggregate_rate'],inputs['anchor'],transform=True)
    elif transform=='rate':
        raw=inputs['aggregate_rate'];centered=raw-raw.groupby(raw.index.month).transform('mean')
        fit=warn_factors.fit_factor(centered,inputs['anchor'],transform=False)
    else:raise ValueError('Unknown intensity transform')
    features['Aggregate']=fit['factor'];diagnostics['Aggregate']=fit['diagnostics']
    for name,key in [('Composition','tradable_share'),*[(f'Group_{i}',g) for i,g in enumerate(FOUR) if panel in ('long','ragged')]]:
        residuals=warn_factors.composition_residuals(inputs[key],features.Aggregate,exclude_unidentified=True)
        fit=warn_factors.fit_factor(residuals,transform=False)
        features[name]=fit['factor'];diagnostics[name]={**fit['diagnostics'],'partialling':residuals.attrs['diagnostics']}
    if with_hat:
        factor,hat,details=warn_reconstruction.fit_count_index(inputs['Aggregate_workers'],inputs['anchor'])
        excluded=(features.index>=COVID_START)&(features.index<=COVID_END)
        features['CountFactor']=factor.mask(excluded);features['CountHat']=hat.mask(excluded)
        features['CountFactorChange']=features.CountFactor.diff();features['CountHatChange']=features.CountHat.diff()
        diagnostics['CountFactor']=details
    return features,diagnostics


def kl_series(archive,origin,index):
    """Exact origin column, never a later/published vintage; require no future data."""
    origin=pd.Timestamp(origin)
    if origin not in archive.columns:return None
    values=archive[origin].dropna()
    if (values.index>=origin).any():raise ValueError('K&L vintage contains future observations')
    if values.empty or values.index.max()!=origin-pd.offsets.MonthBegin(1):raise ValueError('K&L vintage endpoint mismatch')
    return values.reindex(index)


def model_columns(panel,with_hat=False,hat_sectors=False,kl_combination=False):
    if hat_sectors and not with_hat:raise ValueError("Hat sectors require count-hat features")
    if kl_combination and not with_hat:raise ValueError("KL combination requires count-hat features")
    models={'Baseline':BASE,'Aggregate':BASE+['Aggregate'],'Aggregate_TNT':BASE+['Aggregate','Composition']}
    if panel in ('long','ragged'):models['Aggregate_Four']=BASE+['Aggregate','Group_0','Group_1','Group_2']
    models.update(KL_ArchivedWARN=BASE+['KL_ArchivedWARN'],KL_ArchivedFactor=BASE+['KL_ArchivedFactor'])
    if with_hat:
        models.update(CountFactor_Level=BASE+['CountFactor'],CountFactor_Change=BASE+['CountFactorChange'],
            CountHat_Level=BASE+['CountHat'],CountHat_Change=BASE+['CountHatChange'])
    if hat_sectors:
        for mode in ('Level','Change'):
            benchmark='CountHat_'+mode
            models[benchmark+'_TNT']=models[benchmark]+['Composition']
            if panel in ('long','ragged'):
                models[benchmark+'_Four']=models[benchmark]+['Group_0','Group_1','Group_2']
    if kl_combination:
        for mode in ('Change','Level'):
            benchmark='CountHat_'+mode
            models[benchmark+'_KL']=models[benchmark]+['KL_ArchivedWARN']
            if panel in ('long','ragged'):
                models[benchmark+'_KL_Four']=models[benchmark+'_KL']+['Group_0','Group_1','Group_2']
    return models


def run_origin(rates,cells,macro,archives,origin,panel,horizons,transform='rate',window_months=None,with_hat=False,hat_sectors=False,kl_combination=False):
    origin=pd.Timestamp(origin);end=origin-pd.offsets.MonthBegin(1)
    features,diagnostics=fit_features(rates,cells,origin,panel,transform,with_hat)
    current=macro.loc[:end];base=macro_features(current).reindex(features.index);data=base.join(features)
    for name,archive in archives.items():
        series=kl_series(archive,origin,data.index)
        if series is not None:data[name]=series.diff() # K&L benchmark follows original differenced input.
    if window_months is not None:
        if window_months<24:raise ValueError('At least24 training months required')
        data=data.loc[end-pd.DateOffset(months=window_months-1):end]
        if len(data)!=window_months:raise ValueError('Insufficient calendar history for rolling window')
    models=model_columns(panel,with_hat,hat_sectors,kl_combination);rows=[];failures={};fit_rows={};fit_condition={};roots={}
    ok=excluded_row_mask(data.index,COVID_START,COVID_END,3)
    for model,cols in models.items():
        if not set(cols)<=set(data):failures[model]='No archived K&L vintage';continue
        x=data[cols];y=x.to_numpy();usable=[];design=[]
        for t in range(2,len(y)):
            if ok[t] and np.isfinite(y[t-2:t+1]).all():
                usable.append(t);design.append(np.r_[1.,y[t-1],y[t-2]])
        fit_rows[model]=len(usable)
        try:
            if len(usable)<=1+2*len(cols):raise ValueError('Too few complete regression rows')
            design=np.array(design);scaled=design.copy();scale=scaled[:,1:].std(axis=0);scale[scale==0]=1;scaled[:,1:]/=scale
            if np.linalg.matrix_rank(scaled)<scaled.shape[1]:raise ValueError('Rank-deficient VAR design')
            fit_condition[model]=float(np.linalg.cond(scaled))
            coefs,_=fit_var(x,lags=2,row_ok=ok)
            k=len(cols);companion=np.zeros((2*k,2*k));companion[:k]=coefs[1:].T;companion[k:,:k]=np.eye(k)
            roots[model]=float(np.max(np.abs(np.linalg.eigvals(companion))))
            fc=forecast_var(coefs,y[-2:],2,max(horizons)+1)
            if not np.isfinite(fc).all():raise ValueError('Nonfinite VAR forecasts')
            z=pd.DataFrame(fc,columns=cols);ur_var=float(current.UNRATE.iloc[-1])*np.exp(z.d_ln_ur.cumsum().to_numpy())
            ur=[];previous=float(current.UNRATE.iloc[-1])/100
            for finding,separation in zip(z.ln_find,z.ln_sep):
                f,s=np.exp(finding),np.exp(separation)
                if not np.isfinite([f,s]).all() or f+s<=0:raise ValueError('Invalid predicted flows')
                previous=(1-np.exp(-(f+s)))*s/(f+s)+np.exp(-(f+s))*previous;ur.append(100*previous)
            if not np.isfinite(ur_var).all():raise ValueError('Nonfinite unemployment forecast')
            for h in horizons:rows.append(dict(panel=panel,origin_date=str(origin.date()),target_date=str((origin+pd.DateOffset(months=h)).date()),horizon=h,model=model,pred_ur=ur[h],pred_ur_var=ur_var[h],pred_d_uspriv=float(z.d_uspriv.iloc[h])))
        except (ValueError,np.linalg.LinAlgError) as error:failures[model]=str(error)
    features=features.reset_index(names='date')
    return rows,dict(panel=panel,origin_date=str(origin.date()),cutoff=str(end.date()),factor_fits=diagnostics,model_failures=failures,var_rows=fit_rows,var_scaled_condition=fit_condition,var_spectral_radius=roots,training_start=str(data.index.min().date()),training_end=str(data.index.max().date()),training_calendar_months=len(data)),features


def evaluate_rows(rows,macro):
    predictions=pd.DataFrame(rows)
    if predictions.empty:raise ValueError('No forecast rows')
    for col in ('origin_date','target_date'):predictions[col]=pd.to_datetime(predictions[col])
    actual=pd.DataFrame({'act_ur':macro.UNRATE,'act_d_uspriv':macro.USPRIV.diff()}).rename_axis('target_date').reset_index()
    predictions=predictions.merge(actual,on='target_date',how='left',validate='many_to_one')
    for error,prediction,observed in [('error_ur','pred_ur','act_ur'),('error_ur_var','pred_ur_var','act_ur'),('error_d_uspriv','pred_d_uspriv','act_d_uspriv')]:predictions[error]=predictions[observed]-predictions[prediction]
    return predictions
