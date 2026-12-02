"""Origin-safe component cells, labelled subpanels and placebo splits for WARN-hats.

Python extends the historical forecast source rebuild. Inputs: prepared notice
frames with expected sector workers, layoff_type and employer keys; origin-built
monthly rates and the rows they used. Outputs: forecast-universe masks (DEC-030),
fixed notice-level placebo assignments, labelled-subpanel decisions and
state-month component worker panels. No files, network, API keys or paid calls.
Each placebo draw is one fixed assignment over the whole universe; permutation
blocks use full calendar years, so a partial current year is a placebo-only
approximation (EXP-036).
"""
import numpy as np
import pandas as pd

TYPED = ('closure', 'mass_layoff')
UNIVERSES = ('amendment', 'non_warn', 'headline')


def universe_mask(notices, rule):
    """Rows kept in the forecast universe; amendment rows stay and are masked downstream."""
    if rule not in UNIVERSES:
        raise ValueError('Unknown universe rule')
    labels = notices.get('headline_excluded', pd.Series('', index=notices.index)).fillna('').astype(str)
    sets = labels.map(lambda text: {part for part in text.split(';') if part})
    if rule == 'amendment':
        return pd.Series(True, index=notices.index)
    if rule == 'non_warn':
        return ~sets.map(lambda s: 'non_warn' in s)
    return sets.map(lambda s: not (s - {'amendment'}))


def employer_units(frame):
    """Employer unit within state-year; notices without an employer key are their own unit."""
    key = frame.get('employer_key', pd.Series('', index=frame.index)).fillna('').astype(str)
    key = key.where(key.ne(''), 'notice:' + frame.dedupe_key.astype(str))
    return pd.DataFrame(dict(state=frame.state, year=frame.date.dt.year, key=key), index=frame.index)


def permute_within_blocks(values, weights, blocks, rng):
    """Permute weighted unit means among units within each block; returns per-row permuted values."""
    unit = blocks.assign(value=values * weights, weight=weights)
    unit = unit[np.isfinite(unit.value) & unit.weight.gt(0)]
    means = unit.groupby(list(blocks.columns)).agg(value=('value', 'sum'), weight=('weight', 'sum'))
    means['share'] = means.value / means.weight
    block_cols = [c for c in blocks.columns if c != 'key']
    codes = means.groupby(level=block_cols).ngroup().to_numpy()
    # Both orders sort by block; the random key reorders units only within their block.
    original = np.argsort(codes, kind='stable')
    shuffled_order = np.lexsort((rng.random(len(codes)), codes))
    values_out = np.empty(len(codes))
    values_out[original] = means.share.to_numpy()[shuffled_order]
    shuffled = pd.Series(values_out, index=means.index)
    lookup = pd.MultiIndex.from_frame(blocks)
    return pd.Series(shuffled.reindex(lookup).to_numpy(), index=blocks.index)


def permute_vectors_within_blocks(values_df, weights, blocks, rng):
    """Permute weighted unit share vectors among units within each block; returns aligned DataFrame."""
    cols = list(values_df.columns)
    weighted = values_df.mul(weights, axis=0)
    unit = pd.concat([blocks, weighted, weights.rename('__weight__')], axis=1)
    valid = np.isfinite(unit[cols].to_numpy()).all(axis=1) & unit['__weight__'].gt(0).to_numpy()
    unit = unit[valid]
    grouped = unit.groupby(list(blocks.columns))[[*cols, '__weight__']].sum()
    means = grouped[cols].div(grouped['__weight__'], axis=0)
    block_cols = [c for c in blocks.columns if c != 'key']
    codes = means.groupby(level=block_cols).ngroup().to_numpy()
    original = np.argsort(codes, kind='stable')
    shuffled_order = np.lexsort((rng.random(len(codes)), codes))
    arr_out = np.empty_like(means.to_numpy())
    arr_out[original] = means.to_numpy()[shuffled_order]
    shuffled = pd.DataFrame(arr_out, index=means.index, columns=cols)
    lookup = pd.MultiIndex.from_frame(blocks)
    return pd.DataFrame(shuffled.reindex(lookup).to_numpy(), index=blocks.index, columns=cols)


_units = employer_units
_permute = permute_within_blocks


def placebo_assignments(frame, draws, seed):
    """Return (pseudo-tradable mass, pseudo-closure workers) matrices, rows aligned with frame.

    T: unit tradable shares of CES-sector mass permuted among employer units within
    state x year. C: unit closure shares of typed workers permuted within state x
    year x unit-worker tercile, typed notices only; unknown types stay missing.
    """
    dated = frame.date.notna()
    units = _units(frame)
    share_t = frame.Tradable / frame.Aggregate.where(frame.Aggregate > 0)
    typed = frame.layoff_type.isin(TYPED) & dated
    closure = frame.layoff_type.eq('closure').astype(float).where(typed)
    workers = frame.workers.fillna(0.0)
    sizes = workers[typed].groupby([units.state[typed], units.year[typed], units.key[typed]]).sum()
    ranks = sizes.groupby(level=[0, 1]).rank(method='first', pct=True)
    tercile = np.ceil(ranks * 3).clip(1, 3)
    c_blocks = units[typed].copy()
    c_blocks['tercile'] = tercile.reindex(pd.MultiIndex.from_frame(c_blocks[['state', 'year', 'key']])).to_numpy()
    c_blocks = c_blocks[['state', 'year', 'tercile', 'key']]
    t_blocks = units[dated & share_t.notna()]
    pseudo_t = np.zeros((len(frame), draws))
    pseudo_c = np.full((len(frame), draws), np.nan)
    position = pd.Series(np.arange(len(frame)), index=frame.index)
    for r in range(draws):
        rng = np.random.default_rng([seed, r + 1])
        t = _permute(share_t[t_blocks.index], frame.Aggregate[t_blocks.index], t_blocks, rng)
        pseudo_t[position[t.index], r] = (frame.Aggregate[t.index] * t).to_numpy()
        c = _permute(closure[c_blocks.index], workers[c_blocks.index], c_blocks, rng)
        pseudo_c[position[c.index], r] = (frame.workers[c.index] * c).to_numpy()
    undated_t = ~frame.index.isin(t_blocks.index)
    pseudo_t[undated_t.nonzero()[0], :] = frame.Tradable.to_numpy()[undated_t][:, None]
    return pseudo_t, pseudo_c


def labelled_states(notices, admitted, end, years=3, minimum_notices=12, threshold=0.9):
    """States admitted at the origin whose previous complete years are at least 90% type-labelled."""
    end = pd.Timestamp(end)
    usable = notices[~notices.amendment & ~notices.scope_issue & notices.notification_reference_date.le(end)]
    wanted = range(end.year - years, end.year)
    chosen, audit = [], {}
    for state in admitted:
        rows = usable[usable.state.eq(state) & usable.notification_reference_date.dt.year.isin(wanted)]
        per_year = rows.groupby(rows.notification_reference_date.dt.year).layoff_type.agg(
            n='size', typed=lambda s: s.isin(TYPED).mean())
        per_year = per_year.reindex(list(wanted))
        ok = bool(per_year.n.ge(minimum_notices).all() and per_year.typed.ge(threshold).all())
        audit[state] = dict(selected=ok, years={int(y): dict(n=None if pd.isna(v.n) else int(v.n),
                            typed=None if pd.isna(v.typed) else float(v.typed)) for y, v in per_year.iterrows()})
        if ok:
            chosen.append(state)
    return chosen, audit


def cell_sums(rows, values, grid):
    """Sum per-row values (vector or matrix) into the (state, date) grid; empty cells are zero."""
    codes = grid.get_indexer(pd.MultiIndex.from_arrays([rows.state, rows.date]))
    if (codes < 0).any():
        raise ValueError('Rows outside the origin grid')
    values = np.asarray(values, float)
    out = np.zeros((len(grid),) + values.shape[1:])
    np.add.at(out, codes, np.nan_to_num(values))
    return out


_cell_sums = cell_sums


def component_cells(rates, use, frame, subpanel, pseudo_t=None, pseudo_c=None):
    """State-month worker panels for TradHat, NTHat, SubHat, CloseHat and placebo draws.

    Tradable/Nontradable reuse the origin rates' cells and masks. Placebo-T cells
    sum pseudo mass over the rows behind each Aggregate cell, with its mask. Sub
    and Closure cells cover subpanel states, masked where the Aggregate cell is
    missing or any used row has an unknown layoff type.
    """
    agg = rates[rates.sector == 'Aggregate'].set_index(['state', 'date']).workers
    grid = agg.index
    missing = agg.isna().to_numpy()
    out = {}
    for name, sector in (('Trad', 'Tradable'), ('NT', 'Nontradable')):
        out[name] = rates[rates.sector == sector].set_index(['state', 'date']).workers.reindex(grid)
    positions = frame.index.get_indexer(use.index)
    if (positions < 0).any():
        raise ValueError('Used rows missing from the notice frame')
    if pseudo_t is not None:
        sums = _cell_sums(use, pseudo_t[positions], grid)
        sums[missing] = np.nan
        out['PT'] = sums
    sub_rows = use[use.state.isin(subpanel)]
    total = rates[rates.sector == 'TotalWARN'].set_index(['state', 'date']).workers.reindex(grid)
    unknown = pd.Series(_cell_sums(sub_rows, (~sub_rows.layoff_type.isin(TYPED)).astype(float), grid), index=grid)
    in_sub = grid.get_level_values('state').isin(subpanel)
    sub_mask = ~in_sub | missing | unknown.gt(0).to_numpy() | total.isna().to_numpy()
    out['Sub'] = total.mask(sub_mask)
    closure = sub_rows.workers.where(sub_rows.layoff_type.eq('closure'), 0.0)
    out['Close'] = pd.Series(_cell_sums(sub_rows, closure, grid), index=grid).mask(sub_mask)
    if pseudo_c is not None:
        sub_positions = frame.index.get_indexer(sub_rows.index)
        sums = _cell_sums(sub_rows, pseudo_c[sub_positions], grid)
        sums[sub_mask] = np.nan
        out['PC'] = sums
    return out, grid


def placebo_accounting(frame, pseudo_t, pseudo_c, zero_tolerance=0.2, mass_tolerance=0.1):
    """Per-draw full-universe checks: zero-cell counts (T) and labelled closure mass (C).

    T: state-month cells with positive CES-sector mass; a draw passes if its
    zero-pseudo-tradable cell count is within 20% of the real count (minimum
    allowance 5 cells) and its total pseudo mass is reported against the real
    total. C: total pseudo-closure workers within 10% of real over all typed notices.
    """
    dated = frame.date.notna().to_numpy()
    keys = pd.MultiIndex.from_arrays([frame.state[dated], frame.date[dated]])
    cells = pd.Series(frame.Aggregate.to_numpy()[dated], index=keys).groupby(level=[0, 1]).sum()
    positive = cells.gt(0)
    real_t = pd.Series(frame.Tradable.to_numpy()[dated], index=keys).groupby(level=[0, 1]).sum()
    real_zero = int((real_t[positive] <= 0).sum())
    typed = frame.layoff_type.isin(TYPED).to_numpy() & dated
    real_c = float(np.nansum(frame.workers.where(frame.layoff_type.eq('closure'), 0.0).to_numpy()[typed]))
    rows = []
    for r in range(pseudo_t.shape[1]):
        fake_t = pd.Series(pseudo_t[dated, r], index=keys).groupby(level=[0, 1]).sum()
        zero = int((fake_t[positive] <= 0).sum())
        fake_c = float(np.nansum(pseudo_c[typed, r]))
        t_ok = abs(zero - real_zero) <= max(5, zero_tolerance * real_zero)
        c_ok = abs(fake_c - real_c) <= mass_tolerance * real_c
        rows.append(dict(draw=r + 1, real_zero_cells=real_zero, zero_cells=zero, t_mass_ratio=float(fake_t.sum() / real_t.sum()),
                         t_pass=bool(t_ok), c_mass_ratio=fake_c / real_c if real_c else np.nan, c_pass=bool(c_ok)))
    return pd.DataFrame(rows)
