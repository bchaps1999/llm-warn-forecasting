"""Download immutable seasonally adjusted state CES Total Private and LAUS unemployment snapshots from FRED.

Python extends the existing FRED/CES downloaders. Inputs: state FIPS map, year range,
and FRED_API_KEY from .env. Outputs: NEW long-format CSV (date, state, series, series_id, value),
immutable raw FRED metadata/observation JSONs, and manifest.json with SHA-256 hashes.
Network: api.stlouisfed.org (FRED_API_KEY). No paid model calls. Never overwrites existing outputs.
Usage: .venv/bin/python code/build/get_state_macro.py --start-year 2000 --end-year 2026 --output CSV --raw-dir DIR [--states AL NY] [--max-api-requests 250]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import hashlib
import json
import math
import os
import time
from datetime import datetime, timezone
import pandas as pd
import requests
from dotenv import load_dotenv
import project

STATE_FIPS = {
    'AL': '01', 'AK': '02', 'AZ': '04', 'AR': '05', 'CA': '06', 'CO': '08', 'CT': '09',
    'DE': '10', 'DC': '11', 'FL': '12', 'GA': '13', 'HI': '15', 'ID': '16', 'IL': '17',
    'IN': '18', 'IA': '19', 'KS': '20', 'KY': '21', 'LA': '22', 'ME': '23', 'MD': '24',
    'MA': '25', 'MI': '26', 'MN': '27', 'MS': '28', 'MO': '29', 'MT': '30', 'NE': '31',
    'NV': '32', 'NH': '33', 'NJ': '34', 'NM': '35', 'NY': '36', 'NC': '37', 'ND': '38',
    'OH': '39', 'OK': '40', 'OR': '41', 'PA': '42', 'RI': '44', 'SC': '45', 'SD': '46',
    'TN': '47', 'TX': '48', 'UT': '49', 'VT': '50', 'VA': '51', 'WA': '53', 'WV': '54',
    'WI': '55', 'WY': '56',
}

FRED_BASE = 'https://api.stlouisfed.org/fred'


def series_specs(states=None):
    """Return list of dicts naming SA state LAUS unemployment and SA state CES Total Private series."""
    selected = sorted(STATE_FIPS) if states is None else list(states)
    unknown = set(selected) - set(STATE_FIPS)
    if unknown:
        raise ValueError(f'Unknown state abbreviations: {sorted(unknown)}')
    rows = []
    for state in selected:
        fips = STATE_FIPS[state]
        rows.append(dict(state=state, series='laus_ur_sa', series_id=f'{state}UR',
                         expected_units='Percent', expected_sa='SA'))
        rows.append(dict(state=state, series='ces_priv_sa', series_id=f'SMS{fips}00000' + '05000000' + '01',
                         expected_units='Thousands of Persons', expected_sa='SA'))
    return rows


def fetch_json(session, endpoint, params):
    for attempt in range(4):
        response = session.get(f'{FRED_BASE}/{endpoint}', params=params, timeout=30)
        if response.status_code == 429:
            time.sleep(2 ** (attempt + 1))
            continue
        if response.status_code >= 400:
            raise RuntimeError(f'FRED HTTP {response.status_code} on {endpoint} series_id={params.get("series_id")}')
        return response.json()
    raise RuntimeError(f'FRED rate-limited on {endpoint} {params.get("series_id")}')


def parse_saved(raw_dir, specs, start_year, end_year):
    """Validate metadata and assemble clean long DataFrame from saved raw JSONs."""
    records = []
    for spec in specs:
        sid = spec['series_id']
        meta = json.loads((raw_dir / f'{sid}_metadata.json').read_text())['seriess'][0]
        if (meta['id'] != sid or meta['frequency'] != 'Monthly'
                or meta['seasonal_adjustment_short'] != spec['expected_sa']
                or meta['units'] != spec['expected_units']):
            raise ValueError(
                f"Unexpected FRED metadata for {sid}: freq={meta['frequency']} "
                f"sa={meta['seasonal_adjustment_short']} units={meta['units']}"
            )
        obs = json.loads((raw_dir / f'{sid}_observations.json').read_text())['observations']
        for row in obs:
            val_str = row.get('value', '.')
            if val_str == '.':
                continue
            dt = pd.Timestamp(row['date'])
            if start_year <= dt.year <= end_year:
                val = float(val_str)
                if not math.isfinite(val) or val < 0:
                    raise ValueError(f'Invalid value for {sid} at {row["date"]}: {val}')
                records.append(dict(
                    date=str(dt.date()), state=spec['state'], series=spec['series'],
                    series_id=sid, value=val,
                ))
    frame = pd.DataFrame(records)
    if frame.empty or frame.duplicated(['state', 'series', 'date']).any():
        raise ValueError('Empty or duplicate state macro observations')
    return frame.sort_values(['series', 'state', 'date']).reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--start-year', type=int, required=True)
    parser.add_argument('--end-year', type=int, required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--raw-dir', required=True)
    parser.add_argument('--states', nargs='+')
    parser.add_argument('--max-api-requests', type=int, default=250)
    args = parser.parse_args()

    out = project.path(args.output)
    raw_dir = project.path(args.raw_dir)
    if out.exists() or raw_dir.exists():
        raise FileExistsError('Output CSV and raw directory must both be new')

    load_dotenv(project.root() / '.env')
    api_key = os.getenv('FRED_API_KEY')
    if not api_key:
        raise ValueError('FRED_API_KEY not found in .env')

    specs = series_specs(args.states)
    needed_requests = 2 * len(specs)
    if needed_requests > args.max_api_requests:
        raise ValueError(f'Need {needed_requests} requests, exceeding --max-api-requests {args.max_api_requests}')

    raw_dir.mkdir(parents=True)
    session = requests.Session()
    for i, spec in enumerate(specs, 1):
        sid = spec['series_id']
        meta = fetch_json(session, 'series', dict(series_id=sid, api_key=api_key, file_type='json'))
        (raw_dir / f'{sid}_metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
        obs = fetch_json(session, 'series/observations', dict(
            series_id=sid, api_key=api_key, file_type='json',
            observation_start=f'{args.start_year}-01-01',
            observation_end=f'{args.end_year}-12-31',
        ))
        (raw_dir / f'{sid}_observations.json').write_text(json.dumps(obs, indent=2) + '\n')
        if i % 20 == 0:
            print(f'Fetched {i}/{len(specs)} series...', flush=True)
            time.sleep(0.5)

    frame = parse_saved(raw_dir, specs, args.start_year, args.end_year)
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out, index=False)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    manifest = dict(
        retrieved_utc=datetime.now(timezone.utc).isoformat(),
        provider='FRED',
        start_year=args.start_year,
        end_year=args.end_year,
        series_count=len(specs),
        rows=len(frame),
        states=sorted(frame.state.unique().tolist()),
        counts_by_series=frame.groupby('series').size().to_dict(),
        date_range_by_series={
            s: [str(g.date.min()), str(g.date.max())]
            for s, g in frame.groupby('series')
        },
        output_csv=str(out.relative_to(project.root())),
        output_sha256=digest,
    )
    (raw_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
