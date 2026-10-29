"""Map warn-live state x year coverage and closure/layoff labelling from a frozen snapshot.

Inputs: a frozen warn-live snapshot folder under data/raw/warn_live/ holding
warn_notices.csv.gz, coverage/state_year.csv and SHA256SUMS. Outputs (new
folders, never overwritten): state_year_coverage.csv, register_comparison.csv
and ingest_checks.json in --table-output; coverage heatmaps (PNG/PDF) in
--figure-output. An empty cell means no admitted notice, not a verified zero.
Python is used to share the existing frozen-snapshot and geography helpers.
No network access, API keys or paid model calls.
Usage: .venv/bin/python code/explore/map_warn_coverage.py --snapshot 2026-10-29-7f7df8c --table-output output/tables/coverage/NEW --figure-output output/figures/coverage/NEW
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import hashlib
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
import project

TYPED = ('closure', 'mass_layoff')
AXES = {'notification_reference': 'notification_reference_date', 'effective': 'effective_date'}


def sha256(path):
    """Return the SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def check_hashes(folder):
    """Compare every file listed in SHA256SUMS with its current digest."""
    rows = [line.split(None, 1) for line in (folder / 'SHA256SUMS').read_text().splitlines() if line.strip()]
    return {name.strip(): dict(expected=digest, matches=sha256(folder / name.strip()) == digest) for digest, name in rows}


def load_notices(folder):
    """Read the export as strings and derive year, worker and label fields."""
    x = pd.read_csv(folder / 'warn_notices.csv.gz', dtype=str, keep_default_na=False)
    x['headline'] = x.headline_excluded.eq('')
    workers = pd.to_numeric(x.employees_affected.replace('', np.nan), errors='coerce')
    x['workers'] = workers.where(workers >= 0)
    x['typed'] = x.layoff_type.isin(TYPED)
    x['closure'] = x.layoff_type.eq('closure')
    for axis, column in AXES.items():
        year = pd.to_numeric(x[column].str[:4], errors='coerce')
        x[f'year_{axis}'] = year.where(year.between(1980, 2100))
    return x


def state_year_cells(x, axis):
    """Count notices, headline notices/workers and type labels by state-year on one date axis."""
    year = f'year_{axis}'
    dated = x[x[year].notna()].copy()
    dated['year'] = dated[year].astype(int)
    h = dated[dated.headline]
    out = dated.groupby(['state', 'year']).size().rename('notices').to_frame()
    out['headline_notices'] = h.groupby(['state', 'year']).size()
    out['headline_workers'] = h.groupby(['state', 'year']).workers.sum(min_count=1)
    out['headline_missing_workers'] = h.workers.isna().groupby([h.state, h.year]).sum()
    out['headline_typed'] = h.groupby(['state', 'year']).typed.sum()
    out['headline_closures'] = h.groupby(['state', 'year']).closure.sum()
    out = out.fillna({'headline_notices': 0, 'headline_missing_workers': 0, 'headline_typed': 0, 'headline_closures': 0})
    out['typed_share'] = out.headline_typed / out.headline_notices.where(out.headline_notices > 0)
    out['closure_share_of_typed'] = out.headline_closures / out.headline_typed.where(out.headline_typed > 0)
    out = out.reset_index()
    out.insert(0, 'date_axis', axis)
    return out


def compare_register(cells, register):
    """Join recomputed counts with the register's own state-year coverage record."""
    reg = register[register.date_axis.isin(AXES) & register.year.str.fullmatch(r'\d{4}')].copy()
    reg['year'] = reg.year.astype(int)
    for c in ('observed_notices', 'headline_entries'):
        reg[c] = pd.to_numeric(reg[c], errors='coerce').fillna(0).astype(int)
    keep = ['date_axis', 'state', 'year', 'observed_notices', 'headline_entries', 'known_source_gap']
    m = reg[keep].merge(cells[['date_axis', 'state', 'year', 'notices', 'headline_notices']],
                        on=['date_axis', 'state', 'year'], how='outer')
    m[['observed_notices', 'headline_entries', 'notices', 'headline_notices']] = (
        m[['observed_notices', 'headline_entries', 'notices', 'headline_notices']].fillna(0).astype(int))
    m['notices_match'] = m.observed_notices.eq(m.notices)
    m['headline_match'] = m.headline_entries.eq(m.headline_notices)
    return m


def heatmap(ax, grid, title, norm=None, cmap='viridis', label=''):
    """Draw one state x year grid with an explicit colour bar."""
    im = ax.imshow(grid.values, aspect='auto', interpolation='nearest', cmap=cmap, norm=norm)
    ax.set_yticks(range(len(grid.index)), grid.index, fontsize=6)
    years = list(grid.columns)
    ticks = [i for i, y in enumerate(years) if y % 5 == 0]
    ax.set_xticks(ticks, [years[i] for i in ticks], fontsize=7)
    ax.set_title(title, fontsize=9)
    plt.colorbar(im, ax=ax, fraction=0.03, pad=0.01).set_label(label, fontsize=7)
    return im


def mark_gaps(ax, gaps, grid):
    """Overlay x markers on register-flagged known source-gap state-years."""
    rows = {s: i for i, s in enumerate(grid.index)}; cols = {y: j for j, y in enumerate(grid.columns)}
    pts = [(cols[y], rows[s]) for s, y in gaps if s in rows and y in cols]
    if pts:
        ax.scatter(*zip(*pts), marker='x', s=6, c='red', linewidths=0.5, label='known source gap')
        ax.legend(loc='lower left', fontsize=6, frameon=True)


def plot_maps(cells, gaps, start, end, figure_dir):
    """Write headline-notice and type-label heatmaps on the notification-reference axis."""
    c = cells[(cells.date_axis == 'notification_reference') & cells.year.between(start, end)]
    years = list(range(start, end + 1))
    order = c[c.headline_notices > 0].groupby('state').year.min().sort_values(kind='stable').index
    count = c.pivot(index='state', columns='year', values='headline_notices').reindex(index=order, columns=years)
    typed = c.pivot(index='state', columns='year', values='typed_share').reindex(index=order, columns=years)
    fig, axes = plt.subplots(1, 2, figsize=(15, 9), sharey=True)
    heatmap(axes[0], count.where(count > 0), 'Headline notices by state and notification-reference year',
            norm=LogNorm(vmin=1, vmax=max(1, np.nanmax(count.values))), label='notices (log scale)')
    mark_gaps(axes[0], gaps, count)
    heatmap(axes[1], typed, 'Share of headline notices labelled closure or mass layoff',
            cmap='magma', label='share with layoff_type label')
    mark_gaps(axes[1], gaps, typed)
    fig.text(0.01, 0.005, 'Blank cells: no admitted headline notice (not a verified zero). States ordered by first year.',
             fontsize=7)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    for ext in ('png', 'pdf'):
        fig.savefig(figure_dir / f'coverage_map.{ext}', dpi=200)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--snapshot', required=True, help='folder name under data/raw/warn_live/')
    parser.add_argument('--table-output', required=True)
    parser.add_argument('--figure-output', required=True)
    parser.add_argument('--start-year', type=int, default=1990)
    parser.add_argument('--end-year', type=int, default=2026)
    args = parser.parse_args()
    folder = project.data_raw('warn_live', args.snapshot)
    table_dir, figure_dir = project.path(args.table_output), project.path(args.figure_output)
    for d in (table_dir, figure_dir):
        if d.exists():
            raise SystemExit(f'Refusing to overwrite existing output folder {d}')
    hashes = check_hashes(folder)
    if not all(v['matches'] for v in hashes.values()):
        raise SystemExit('Snapshot hash mismatch; see SHA256SUMS')
    x = load_notices(folder)
    register = pd.read_csv(folder / 'coverage' / 'state_year.csv', dtype=str, keep_default_na=False)
    cells = pd.concat([state_year_cells(x, axis) for axis in AXES], ignore_index=True)
    comparison = compare_register(cells, register)
    gaps_rows = register[(register.known_source_gap == 'true') & register.year.str.fullmatch(r'\d{4}')]
    gaps = set(zip(gaps_rows.state, gaps_rows.year.astype(int)))
    checks = dict(
        snapshot=args.snapshot, files=hashes, rows=len(x), columns=len(x.columns),
        duplicate_keys=int(x.dedupe_key.duplicated().sum()), headline_rows=int(x.headline.sum()),
        undated={axis: int(x[f'year_{axis}'].isna().sum()) for axis in AXES},
        headline_missing_workers=int(x.loc[x.headline, 'workers'].isna().sum()),
        layoff_type_counts=x.layoff_type.value_counts().to_dict(),
        register_cells=int(len(comparison)),
        register_notice_mismatches=int((~comparison.notices_match).sum()),
        register_headline_mismatches=int((~comparison.headline_match).sum()),
        known_gap_state_years=len(gaps))
    table_dir.mkdir(parents=True); figure_dir.mkdir(parents=True)
    cells.to_csv(table_dir / 'state_year_coverage.csv', index=False)
    comparison.to_csv(table_dir / 'register_comparison.csv', index=False)
    (table_dir / 'ingest_checks.json').write_text(json.dumps(checks, indent=2, default=int))
    plot_maps(cells, gaps, args.start_year, args.end_year, figure_dir)
    print(json.dumps({k: v for k, v in checks.items() if k != 'files'}, indent=2, default=int))


if __name__ == '__main__':
    main()
