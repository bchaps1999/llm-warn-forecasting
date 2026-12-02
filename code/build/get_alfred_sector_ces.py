"""Fetch full ALFRED revision histories for national SA CES payrolls (USPRIV, USGOOD, CES0800000001).

Python extends code/lib/fred_io.py. Inputs: FRED_API_KEY in .env; network
retrieves metadata and complete ALFRED revision records (realtime_start=1990-01-01,
realtime_end=9999-12-31) for Total Private, Goods-Producing, and Private
Service-Providing payroll employment (monthly SA, Thousands of Persons).
Outputs: immutable dated snapshot under data/raw/fred/<snapshot>/ with raw
ALFRED JSONs, manifest.json (SHA-256 hashes and vintage coverage audit), and
vintage_audit.csv summarizing origin-by-origin additivity across 2009-17 and 2022-26.
No paid calls.
Usage: .venv/bin/python code/build/get_alfred_sector_ces.py --snapshot LABEL
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import pandas as pd
import alfred_vintages as av
import fred_io
import project

SERIES_IDS = ['USPRIV', 'USGOOD', 'CES0800000001']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', required=True)
    args = parser.parse_args()
    folder = project.data_raw('fred', args.snapshot)
    if folder.exists():
        raise FileExistsError(folder)
    responses = folder / 'responses'
    fred_io.fetch_alfred_vintages(responses, SERIES_IDS, realtime_start='1990-01-01', realtime_end='9999-12-31', minimum_interval=0.55)

    vintages = {}
    series_audit = {}
    for sid in SERIES_IDS:
        meta = json.loads((responses / f'{sid}_metadata.json').read_text())['seriess'][0]
        if (meta['units'] != 'Thousands of Persons'
                or meta['seasonal_adjustment_short'] != 'SA'
                or meta['frequency_short'] != 'M'):
            raise ValueError(f'Unexpected ALFRED metadata for {sid}: {meta}')
        df = av.parse_alfred_observations(responses / f'{sid}_alfred_observations.json')
        vintages[sid] = df
        series_audit[sid] = dict(
            rows=int(len(df)),
            distinct_vintages=int(df['realtime_start'].nunique()),
            min_obs=str(df['date'].min().date()),
            max_obs=str(df['date'].max().date()),
            min_realtime=str(df['realtime_start'].min().date()),
        )

    origins = pd.date_range('2009-01-01', '2017-12-01', freq='MS').union(
        pd.date_range('2022-04-01', '2026-09-01', freq='MS')
    )
    audit_rows = []
    for orig in origins:
        ces_v, as_of = av.build_origin_ces_vintage(vintages, orig)
        gap = (ces_v['Goods'] + ces_v['Services'] - ces_v['USPRIV']).abs().dropna()
        audit_rows.append(dict(
            origin_date=str(orig.date()),
            as_of_date=str(as_of.date()),
            months=int(len(ces_v.dropna())),
            max_obs=str(ces_v.dropna().index.max().date()),
            max_abs_gap_thousands=float(gap.max()) if len(gap) else float('nan'),
        ))
    audit_df = pd.DataFrame(audit_rows)
    audit_df.to_csv(folder / 'vintage_audit.csv', index=False)

    sources = {str(p.relative_to(project.root())): project.digest(p) for p in sorted(responses.iterdir())}
    manifest = dict(
        series_ids=SERIES_IDS,
        sources=sources,
        series_audit=series_audit,
        origins_checked=int(len(audit_df)),
        max_abs_gap_thousands=float(audit_df['max_abs_gap_thousands'].max()),
        retrieval=(responses / 'retrieved_at.txt').read_text().strip(),
    )
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(dict(folder=str(folder), series_audit=series_audit, max_gap=manifest['max_abs_gap_thousands']), indent=2))


if __name__ == '__main__':
    main()
