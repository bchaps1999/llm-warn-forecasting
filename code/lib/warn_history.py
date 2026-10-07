"""Audit historical WARN count support against K&L's state-month inputs.

Python extends existing frozen CSV/pandas workflows. Inputs: notice export,
coverage assertions and original monthly count DataFrame. Outputs: explicit
state-month masks/count diagnostics, state/period overlap summaries. No files,
network, API keys, paid calls, factor estimation or synthetic industry allocation.
Conditional archive-span zeros are a sensitivity, not certified no-filings months.
"""
import json
import numpy as np
import pandas as pd

KL_EXCLUDED = ['AK', 'ID', 'KY', 'ND', 'NM', 'OK', 'RI', 'UT', 'WV']
DATE_FIELDS = ['notification_reference_date', 'notice_date', 'effective_date']
PERIODS = [('1996-2005', '1996-07-01', '2005-12-01'),
           ('2006-2014', '2006-01-01', '2014-12-01'),
           ('2015-2021', '2015-01-01', '2021-11-01')]


def month_dates(values):
    """Keep explicit calendar months; invalid dates remain missing."""
    return pd.to_datetime(values, errors='coerce', format='mixed').dt.to_period('M').dt.to_timestamp()


def prepare_notices(notices):
    """One current export entry per key; retain incomplete/excluded rows in audit."""
    required = {'state', 'dedupe_key', 'employees_affected', *DATE_FIELDS}
    if not required <= set(notices):
        raise ValueError(f'Missing fields: {sorted(required-set(notices))}')
    if notices.dedupe_key.isna().any() or notices.dedupe_key.duplicated().any():
        raise ValueError('Unique nonmissing notice keys required')
    frame = notices.copy()
    for name in DATE_FIELDS:
        frame[name] = month_dates(frame[name])
    worker = pd.to_numeric(frame.employees_affected, errors='coerce')
    frame['workers'] = worker.where(np.isfinite(worker) & worker.ge(0))
    frame['invalid_workers'] = worker.notna() & (~np.isfinite(worker) | worker.lt(0))
    frame['amendment'] = pd.to_numeric(frame.get('is_amendment', pd.Series(0, index=frame.index)), errors='coerce').fillna(0).eq(1)
    frame['scope_issue'] = frame.get('worker_count_scope', pd.Series('', index=frame.index)).isin(['workforce_region', 'multi_site'])
    precision = frame.get('notice_date_precision', pd.Series('', index=frame.index)).fillna('')
    basis = frame.get('notification_reference_date_basis', pd.Series('', index=frame.index)).fillna('')
    # Current export contains day/month precision; conservatively exclude explicit coarser notice dates.
    frame['reference_coarse'] = basis.eq('notice_date') & precision.isin(['year', 'range', 'unknown'])
    frame['notice_date'] = frame.notice_date.mask(precision.isin(['year', 'range', 'unknown']))
    effective_precision = frame.get('effective_date_precision', pd.Series('', index=frame.index)).fillna('')
    frame['effective_date'] = frame.effective_date.mask(effective_precision.isin(['year', 'range', 'unknown']))
    frame['notification_reference_date'] = frame.notification_reference_date.mask(frame.reference_coarse)
    return frame


def monthly_counts(frame, states, start, end, limits):
    """Return observed activity and separately labelled conditional span counts.

    Worker gaps/revision/scope issues mask the conditional estimate. Quiet months
    receive conditional zero ONLY inside a state's first/last reference month,
    in years with reference activity, outside explicit coverage-limit years.
    This is a retrospective support assumption; it does not certify completeness.
    A known-activity sum never gains observations by this conditional zero fill.
    """
    months = pd.date_range(start, end, freq='MS')
    grid = pd.MultiIndex.from_product([states, months], names=['state', 'date'])
    source = frame[frame.state.isin(states) & frame.notification_reference_date.between(months[0], months[-1])].copy()
    source['date'] = source.notification_reference_date
    source['missing_workers'] = source.workers.isna()
    source['conservative_issue'] = source.missing_workers | source.amendment | source.scope_issue
    groups = source.groupby(['state', 'date'])
    result = pd.DataFrame(index=grid)
    result['notice_rows'] = groups.size().reindex(grid, fill_value=0)
    result['known_workers'] = groups.workers.sum(min_count=1).reindex(grid)
    for name in ['missing_workers', 'invalid_workers', 'amendment', 'scope_issue', 'conservative_issue']:
        result[name] = groups[name].sum().reindex(grid, fill_value=0)
    result['all_workers_known'] = result.notice_rows.gt(0) & result.missing_workers.eq(0)
    result['reference_activity_year'] = False
    result['inside_reference_span'] = False
    history = frame[frame.state.isin(states) & frame.notification_reference_date.le(months[-1])]
    for state, rows in history.groupby('state'):
        state_mask = grid.get_level_values('state') == state
        dates = grid.get_level_values('date')
        result.loc[state_mask & dates.year.isin(rows.notification_reference_date.dt.year.unique()), 'reference_activity_year'] = True
        result.loc[state_mask & (dates >= rows.notification_reference_date.min()) & (dates <= rows.notification_reference_date.max()), 'inside_reference_span'] = True
    result['coverage_limit'] = False
    for assertion in limits['assertions']:
        mask = ((grid.get_level_values('state') == assertion['state']) &
                (grid.get_level_values('date').year >= assertion['start_year']) &
                (grid.get_level_values('date').year <= assertion['end_year']))
        result.loc[mask, 'coverage_limit'] = True
    supported = result.reference_activity_year & result.inside_reference_span & ~result.coverage_limit
    clean = supported & result.conservative_issue.eq(0)
    # K&L-like reported-count diagnostic retains known sums alongside issue flags.
    # Unknown workers are not asserted to be zero; all-unknown active cells stay NaN.
    result['reported_workers_candidate'] = result.known_workers.where(supported)
    result.loc[supported & result.notice_rows.eq(0), 'reported_workers_candidate'] = 0.
    result['conditional_workers'] = result.known_workers.where(clean)
    result.loc[clean & result.notice_rows.eq(0), 'conditional_workers'] = 0.
    result['conditional_zero'] = clean & result.notice_rows.eq(0)
    result['status'] = np.select(
        [result.coverage_limit, ~result.inside_reference_span, ~result.reference_activity_year,
         result.conservative_issue.gt(0), result.conditional_zero],
        ['coverage_limit_year', 'outside_reference_span', 'no_reference_year_activity',
         'worker_revision_or_scope_issue', 'conditional_quiet_month'], default='observed_complete_count')
    return result.reset_index()


def state_inventory(frame, kl, panel):
    records = []
    for state in panel.state.unique():
        source = frame[frame.state == state]
        cells = panel[panel.state == state].set_index('date')
        benchmark = kl[state] if state in kl else pd.Series(dtype=float)
        row = dict(state=state, kl_first=benchmark.first_valid_index(), kl_last=benchmark.last_valid_index(),
                   kl_observed_months=int(benchmark.notna().sum()),
                   kl_internal_missing=int(benchmark.loc[benchmark.first_valid_index():benchmark.last_valid_index()].isna().sum()) if benchmark.notna().any() else 0)
        for date in DATE_FIELDS:
            usable = source[source[date].notna() & source.workers.notna()]
            row[date + '_first'] = usable[date].min()
            row[date + '_last'] = usable[date].max()
            row[date + '_rows'] = len(usable)
            row[date + '_pre2006_rows'] = int(usable[date].between(pd.Timestamp('1996-07-01'), pd.Timestamp('2005-12-01')).sum())
        row['notice_rows'] = len(source)
        row['missing_reference_rows'] = int(source.notification_reference_date.isna().sum())
        row['effective_without_reference_rows'] = int((source.effective_date.notna() & source.notification_reference_date.isna()).sum())
        row['reference_basis_counts'] = json.dumps(source.notification_reference_date_basis.fillna('absent').value_counts().to_dict(), sort_keys=True)
        both = cells.kl_workers.notna() & cells.conditional_workers.notna()
        row['shared_months'] = int(both.sum())
        row['kl_workers_shared'] = float(cells.loc[both, 'kl_workers'].sum())
        row['live_workers_shared'] = float(cells.loc[both, 'conditional_workers'].sum())
        row['worker_ratio_shared'] = row['live_workers_shared']/row['kl_workers_shared'] if row['kl_workers_shared'] > 0 else np.nan
        row['equal_count_shared_months'] = int(np.isclose(cells.loc[both, 'conditional_workers'], cells.loc[both, 'kl_workers'], rtol=0, atol=1e-8).sum())
        records.append(row)
    return pd.DataFrame(records)


def overlap_summaries(panel, count_column='conditional_workers'):
    """Separate coverage of benchmark input mass from worker-count agreement."""
    records = []
    for label, start, end in PERIODS:
        selected = panel[panel.date.between(start, end) & panel.kl_workers.notna()]
        for state, group in [('ALL', selected), *list(selected.groupby('state'))]:
            total = float(group.kl_workers.sum())
            shared = group[count_column].notna()
            positive = group.kl_workers.gt(0)
            same = shared & positive
            benchmark_shared = float(group.loc[shared, 'kl_workers'].sum())
            records.append(dict(period=label, state=state, kl_cells=len(group),
                live_activity_cells=int(group.notice_rows.gt(0).sum()), shared_conditional_cells=int(shared.sum()),
                kl_workers=total, kl_workers_in_supported_cells=benchmark_shared,
                kl_input_mass_supported_fraction=benchmark_shared/total if total else np.nan,
                live_workers_shared=float(group.loc[shared, count_column].sum()),
                live_over_kl_shared=float(group.loc[shared, count_column].sum())/benchmark_shared if benchmark_shared else np.nan,
                positive_kl_cells=int(positive.sum()), exact_shared_positive_cells=int(np.isclose(group.loc[same, 'kl_workers'], group.loc[same, count_column], rtol=0, atol=1e-8).sum()),
                conditional_zeros=int((shared & group.notice_rows.eq(0)).sum()),
                shared_issue_cells=int((shared & group.conservative_issue.gt(0)).sum())))
    return pd.DataFrame(records)


def pooled_comparisons(panel):
    """Monthly support and counts; same-support sums remain NaN if no overlap."""
    records = []
    for date, group in panel.groupby('date'):
        observed = group.kl_workers.notna()
        shared = observed & group.conditional_workers.notna()
        reported = observed & group.reported_workers_candidate.notna()
        mass = float(group.loc[observed, 'kl_workers'].sum()) if observed.any() else np.nan
        shared_kl = float(group.loc[shared, 'kl_workers'].sum()) if shared.any() else np.nan
        records.append(dict(date=date, kl_states=int(observed.sum()),
            live_states_with_activity=int(group.notice_rows.gt(0).sum()),
            live_states_conditional=int(group.conditional_workers.notna().sum()), shared_states=int(shared.sum()),
            live_states_reported=int(group.reported_workers_candidate.notna().sum()), reported_shared_states=int(reported.sum()),
            kl_total_workers=mass, kl_shared_workers=shared_kl,
            live_shared_workers=float(group.loc[shared, 'conditional_workers'].sum()) if shared.any() else np.nan,
            kl_input_mass_supported_fraction=shared_kl/mass if mass and np.isfinite(mass) else np.nan,
            kl_reported_shared_workers=float(group.loc[reported, 'kl_workers'].sum()) if reported.any() else np.nan,
            live_reported_shared_workers=float(group.loc[reported, 'reported_workers_candidate'].sum()) if reported.any() else np.nan,
            kl_input_mass_reported_fraction=float(group.loc[reported, 'kl_workers'].sum())/mass if mass and np.isfinite(mass) else np.nan))
    return pd.DataFrame(records)
