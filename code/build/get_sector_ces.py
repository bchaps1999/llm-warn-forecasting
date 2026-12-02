"""Fetch national seasonally adjusted CES sector payroll levels from FRED.

Python extends the existing frozen FRED adapter (code/lib/vacancies.py).
Inputs: FRED_API_KEY in .env; network retrieves metadata and monthly SA
observations (Thousands of Persons) for Total Private, Goods-Producing,
Private Service-Providing, the ten private supersectors, and Retail Trade.
Outputs: new dated snapshot under data/raw/fred/<snapshot>/ with immutable
raw FRED JSON responses, sector_ces_monthly.csv (raw series plus Goods/Services
and four-group aggregates), and manifest.json with SHA-256 hashes and additivity
diagnostics. No paid calls.
Usage: .venv/bin/python code/build/get_sector_ces.py --snapshot LABEL
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import numpy as np
import pandas as pd
import project
from vacancies import fetch_series
from warn_signals import digest

SERIES_IDS = [
    'USPRIV', 'USGOOD', 'CES0800000001',
    'USMINE', 'USCONS', 'MANEMP', 'USTPU', 'USTRADE',
    'USINFO', 'USFIRE', 'USPBS', 'USEHS', 'USLAH', 'USSERV',
]


def build_sector_table(responses, start='1990-01-01'):
    """Validate FRED SA monthly CES responses and construct 2-way and 4-way levels."""
    series = {}
    for sid in SERIES_IDS:
        meta = json.loads((responses / f'{sid}_metadata.json').read_text())['seriess'][0]
        if (meta['units'] != 'Thousands of Persons'
                or meta['seasonal_adjustment_short'] != 'SA'
                or meta['frequency_short'] != 'M'):
            raise ValueError(f'Unexpected metadata for {sid}: {meta["units"]}, {meta["seasonal_adjustment_short"]}, {meta["frequency_short"]}')
        obs = pd.DataFrame(json.loads((responses / f'{sid}_observations.json').read_text())['observations'])
        dates = pd.to_datetime(obs['date'])
        if dates.duplicated().any():
            raise ValueError(f'Duplicate dates in {sid}')
        vals = pd.Series(pd.to_numeric(obs['value'], errors='coerce').to_numpy(), index=dates)
        if (vals.dropna() < 0).any():
            raise ValueError(f'Negative employment level in {sid}')
        series[sid] = vals
    df = pd.DataFrame(series).loc[start:].sort_index()
    df.index.name = 'date'
    # Drop trailing months where any series is not yet released.
    df = df.dropna(how='any')
    df['Goods'] = df['USGOOD']
    df['Services'] = df['CES0800000001']
    df['Production and distribution'] = df['USMINE'] + df['USCONS'] + df['MANEMP'] + (df['USTPU'] - df['USTRADE'])
    df['Information and business services'] = df['USINFO'] + df['USFIRE'] + df['USPBS']
    df['Consumer services'] = df['USTRADE'] + df['USLAH'] + df['USSERV']
    df['Education and health'] = df['USEHS']
    if (df[['Goods', 'Services', 'Production and distribution',
            'Information and business services', 'Consumer services', 'Education and health']] <= 0).any().any():
        raise ValueError('Nonpositive grouped employment level')
    gap_2way = (df['Goods'] + df['Services'] - df['USPRIV']).abs()
    gap_4way = (
        df['Production and distribution']
        + df['Information and business services']
        + df['Consumer services']
        + df['Education and health']
        - df['USPRIV']
    ).abs()
    audit = dict(
        start=str(df.index.min().date()),
        end=str(df.index.max().date()),
        months=int(len(df)),
        max_abs_gap_2way_thousands=float(gap_2way.max()),
        max_abs_gap_4way_thousands=float(gap_4way.max()),
        max_rel_gap_2way=float((gap_2way / df['USPRIV']).max()),
        max_rel_gap_4way=float((gap_4way / df['USPRIV']).max()),
    )
    if audit['max_rel_gap_2way'] > 0.002 or audit['max_rel_gap_4way'] > 0.005:
        raise ValueError(f'Sector CES additivity check failed: {audit}')
    return df, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', required=True)
    parser.add_argument('--start', default='1990-01-01')
    args = parser.parse_args()
    folder = project.data_raw('fred', args.snapshot)
    if folder.exists():
        raise FileExistsError(folder)
    responses = folder / 'responses'
    fetch_series(responses, SERIES_IDS, minimum_interval=0.55)
    df, audit = build_sector_table(responses, start=args.start)
    out_csv = folder / 'sector_ces_monthly.csv'
    df.to_csv(out_csv)
    sources = {str(p.relative_to(project.root())): digest(p) for p in sorted(responses.iterdir())}
    manifest = dict(
        series_ids=SERIES_IDS,
        sources=sources,
        output_sha256=digest(out_csv),
        retrieval=(responses / 'retrieved_at.txt').read_text().strip(),
        audit=audit,
    )
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(dict(output=str(out_csv), sha256=manifest['output_sha256'], audit=audit), indent=2))


if __name__ == '__main__':
    main()
