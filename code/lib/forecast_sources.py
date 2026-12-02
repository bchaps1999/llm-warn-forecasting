"""Reconstruct historical forecast support from source rows visible by each origin.

Python extends the existing WARN probability/CES build. Inputs: frozen notices,
probabilities, employment and coverage assertions. Outputs: origin-specific rates,
four worker-share cells and admission/support audit; optionally (EXP-036) a
forecast-universe filter, fixed placebo draws and component worker panels for a
per-origin labelled subpanel. No network or paid calls.
"""
import json
import numpy as np
import pandas as pd
import warn_signals as signals
from warn_history import prepare_notices
from vacancies import GROUPS
import warn_components as components
import warn_breadth


def prepare_sources(paths,universe='amendment',placebo_draws=0,seed=36):
    """Return (notices, frame, employment, limits[, extras]); extras only for a non-default universe or placebos."""
    raw=pd.read_csv(paths['notices'],low_memory=False,dtype={'dedupe_key':str})
    keep=components.universe_mask(raw,universe)
    notices=prepare_notices(raw[keep])
    predictions=pd.read_csv(paths['predictions'],dtype=str,keep_default_na=False)
    predictions=predictions[predictions.id.isin(set(notices.dedupe_key))]
    frame,_=signals.classify_workers(notices,predictions)
    if 'employer_name' in frame.columns:
        frame['firm_id_clean']=frame['employer_name'].map(warn_breadth.firm_id_clean)
    probabilities=frame.probabilities.map(json.loads)
    for group,codes in GROUPS.items():
        frame[group]=[w*sum(p[c] for c in codes) for w,p in zip(frame.workers,probabilities)]
    history=pd.concat([pd.read_csv(paths[k]) for k in ('ces_early','ces_history')],ignore_index=True)
    recent=pd.concat([pd.read_csv(paths[k]) for k in ('ces_refresh','ces_supplement')],ignore_index=True)
    employment,_,_=signals.employment_snapshot(history,recent)
    limits=json.loads(paths['coverage_limits'].read_text())
    if universe=='amendment' and not placebo_draws:
        return notices,frame,employment,limits
    pseudo_t,pseudo_c=components.placebo_assignments(frame,placebo_draws,seed) if placebo_draws else (None,None)
    extras=dict(universe=universe,dropped_rows=int((~keep).sum()),placebo_draws=placebo_draws,seed=seed,pseudo_t=pseudo_t,pseudo_c=pseudo_c)
    return notices,frame,employment,limits,extras


def rebuild_origin(sources,origin,start='1996-07-01',minimum_activity_months=24,with_components=False,with_breadth=False,warn_lag=0,firm_col='firm_id_clean'):
    """Recompute admission/quiet zeros without future activity or employment."""
    notices,frame,employment,limits=sources[:4]
    extras=sources[4] if len(sources)>4 else {}
    if warn_lag<0:raise ValueError('warn_lag must be nonnegative')
    end=pd.Timestamp(origin)-pd.DateOffset(months=1+warn_lag)
    visible=notices[notices.notification_reference_date.le(end)]
    admission=signals.select_ragged_states(visible,limits,start,end,minimum_activity_months)
    states=admission.loc[admission.selected,'state'].tolist()
    if len(states)<2:raise ValueError('Fewer than two admitted origin states')
    available=frame[frame.reference_date.le(end)].copy()
    rates,use=signals.monthly_panel(available,employment[employment.date.le(end)],states,limits,start,end,ragged=True)
    rates['panel']='ragged'
    aggregate=rates[rates.sector=='Aggregate'].set_index(['state','date']).workers
    selected=use[use.workers.notna() & use.valid_class]
    sums=selected.groupby(['state','date'])[list(GROUPS)].sum().reindex(aggregate.index,fill_value=0)
    sums.loc[aggregate.isna()]=np.nan
    np.testing.assert_allclose(sums.sum(axis=1,min_count=4),aggregate,atol=1e-6,equal_nan=True)
    cells=sums.reset_index().melt(id_vars=['state','date'],var_name='group',value_name='workers')
    audit=dict(states=states,admission=admission.assign(first_eligible_month=admission.first_eligible_month.astype(str),
        last_eligible_month=admission.last_eligible_month.astype(str)).to_dict('records'),
        observed_state_months=int(aggregate.notna().sum()),last_month_active_states=int(aggregate.xs(end,level='date').notna().sum()),
        latest_source_month=str(available.date.max().date()),cutoff=str(end.date()),warn_lag=int(warn_lag),groups_conserved=True)
    if not with_components and not with_breadth:
        return rates,cells,audit
    extra_out={}
    if with_components:
        subpanel,labels=components.labelled_states(visible,states,end)
        panels,grid=components.component_cells(rates,use,frame,subpanel,extras.get('pseudo_t'),extras.get('pseudo_c'))
        audit['labelled_subpanel']=dict(states=subpanel,decisions=labels)
        extra_out.update(panels=panels,grid=grid,subpanel=subpanel)
    if with_breadth:
        # Strict cell-mask parity with AggHat: only cells where Aggregate workers > 0 are observed.
        breadth_df=warn_breadth.state_month_breadth(selected,firm_col=firm_col,worker_col='Aggregate',date_col='date',include_sectors=True).set_index(['state','date'])
        pos_mask=aggregate.notna() & aggregate.gt(0)
        months_grid=pd.date_range(start,end,freq='MS')
        b_panels={}
        for out_name,col in [('Firm','firms'),('EffFirm','eff_firms'),('County','counties'),('SectorBreadth','sector_breadth'),('AvgSize','avg_size')]:
            s=breadth_df[col].reindex(aggregate.index)
            s=s.where(pos_mask & s.gt(0))
            b_panels[out_name]=s.unstack('state').reindex(index=months_grid,columns=states)
        extra_out['breadth']=b_panels
        audit['firm_col']=firm_col
    return rates,cells,audit,extra_out
