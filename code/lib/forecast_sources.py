"""Reconstruct historical forecast support from source rows visible by each origin.

Python extends the existing WARN probability/CES build. Inputs: frozen notices,
probabilities, employment and coverage assertions. Outputs: origin-specific rates,
four worker-share cells and admission/support audit. No network or paid calls.
"""
import json
import numpy as np
import pandas as pd
import warn_signals as signals
from warn_history import prepare_notices
from vacancies import GROUPS


def prepare_sources(paths):
    notices=prepare_notices(pd.read_csv(paths['notices'],low_memory=False,dtype={'dedupe_key':str}))
    predictions=pd.read_csv(paths['predictions'],dtype=str,keep_default_na=False)
    frame,_=signals.classify_workers(notices,predictions)
    probabilities=frame.probabilities.map(json.loads)
    for group,codes in GROUPS.items():
        frame[group]=[w*sum(p[c] for c in codes) for w,p in zip(frame.workers,probabilities)]
    history=pd.concat([pd.read_csv(paths[k]) for k in ('ces_early','ces_history')],ignore_index=True)
    recent=pd.concat([pd.read_csv(paths[k]) for k in ('ces_refresh','ces_supplement')],ignore_index=True)
    employment,_,_=signals.employment_snapshot(history,recent)
    return notices,frame,employment,json.loads(paths['coverage_limits'].read_text())


def rebuild_origin(sources,origin,start='1996-07-01',minimum_activity_months=24):
    """Recompute admission/quiet zeros without future activity or employment."""
    notices,frame,employment,limits=sources
    end=pd.Timestamp(origin)-pd.offsets.MonthBegin(1)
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
        latest_source_month=str(available.date.max().date()),cutoff=str(end.date()),groups_conserved=True)
    return rates,cells,audit
