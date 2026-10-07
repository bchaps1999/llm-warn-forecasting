"""Download immutable state CES snapshots from BLS or its FRED mirrors.

Python extends the existing CES builder. Inputs: state/supersector metadata,
explicit year range and optional BLS_API_KEY from .env. Outputs: NEW employment
CSV, raw public response JSONs and source manifest; M13 annual averages excluded.
Optional --provider fred uses FRED_API_KEY and preserves metadata/observations.
Network: api.bls.gov or api.stlouisfed.org; keyless batches use at most20series and a bounded request
count. No paid model calls. Never overwrites existing employment or raw snapshots.
Usage: .venv/bin/python code/build/get_ces_data.py --start-year 2025 --end-year 2026 --states AL NY --include-totals --output CSV --raw-dir DIR
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import hashlib
import json
import os
import math
import time
from datetime import datetime, timezone
import pandas as pd
import requests
from dotenv import load_dotenv
import project

# State FIPS
STATE_FIPS = pd.DataFrame({
    'abbr': ["AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
             "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
             "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
             "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
             "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"],
    'fips': ["01", "02", "04", "05", "06", "08", "09", "10", "12", "13",
             "15", "16", "17", "18", "19", "20", "21", "22", "23", "24",
             "25", "26", "27", "28", "29", "30", "31", "32", "33", "34",
             "35", "36", "37", "38", "39", "40", "41", "42", "44", "45",
             "46", "47", "48", "49", "50", "51", "53", "54", "55", "56"]
})

# Sectors
SECTORS = pd.DataFrame({
    'industry_code': [
        "10000000", "20000000", "30000000", "40000000", "50000000",
        "55000000", "60000000", "65000000", "70000000", "80000000", "90000000"
    ],
    'sector_name': [
        "Mining and Logging", "Construction", "Manufacturing",
        "Trade, Transportation, and Utilities", "Information",
        "Financial Activities", "Professional and Business Services",
        "Private Education and Health Services", "Leisure and Hospitality",
        "Other Services", "Government"
    ],
    'naics_codes': [
        "21, 1133", "23", "31-33", "22, 42, 44-45, 48-49", "51",
        "52, 53", "54, 55, 56", "61, 62", "71, 72", "81", "92"
    ]
})

def generate_series_ids(states=None, include_totals=False):
    selected = STATE_FIPS if states is None else STATE_FIPS[STATE_FIPS.abbr.isin(states)]
    if states is not None and set(states) - set(STATE_FIPS.abbr):
        raise ValueError('Unknown state abbreviation')
    sectors = SECTORS.copy()
    if include_totals:
        sectors = pd.concat([sectors, pd.DataFrame([
            dict(industry_code='05000000', sector_name='Total Private', naics_codes='private nonfarm'),
            dict(industry_code='00000000', sector_name='Total Nonfarm', naics_codes='total nonfarm')])], ignore_index=True)
    rows = []
    for state in selected.itertuples():
        for sector in sectors.itertuples():
            rows.append(dict(series_id=f'SMU{state.fips}00000{sector.industry_code}01',
                state=state.abbr, sector=sector.sector_name, industry_code=sector.industry_code, naics_codes=sector.naics_codes))
    return pd.DataFrame(rows)




def fred_series_ids(series):
    """Use canonical FRED state supersector aliases; retain original BLS IDs."""
    suffixes={'Mining and Logging':'NRMNN','Construction':'CONSN','Manufacturing':'MFGN',
        'Trade, Transportation, and Utilities':'TRADN','Information':'INFON',
        'Financial Activities':'FIREN','Professional and Business Services':'PBSVN',
        'Private Education and Health Services':'EDUHN','Leisure and Hospitality':'LEIHN',
        'Other Services':'SRVON','Government':'GOVTN','Total Nonfarm':'NAN'}
    result=series.copy();result['bls_series_id']=result.series_id
    result['series_id']=[item.state+suffixes[item.sector] if item.sector in suffixes else item.series_id for item in series.itertuples()]
    return result


def fred_data(raw_dir, series, first, last):
    """Validate exact FRED CES identifiers, NSA monthly units and state titles."""
    from geography import US_STATE_ABBREV
    state_names={abbr:name for name,abbr in US_STATE_ABBREV.items()}
    records=[]
    for item in series.itertuples():
        metadata=json.loads((raw_dir/(item.series_id+'_metadata.json')).read_text())['seriess'][0]
        title_sector='Education and Health Services: Private Education and Health Services' if item.sector=='Private Education and Health Services' else item.sector
        if (metadata['id']!=item.series_id or metadata['frequency']!='Monthly'
                or metadata['units']!='Thousands of Persons' or metadata['seasonal_adjustment_short']!='NSA'
                or metadata['title']!='All Employees: '+title_sector+' in '+state_names[item.state]):
            raise ValueError('Unexpected FRED CES metadata: '+item.series_id)
        values=json.loads((raw_dir/(item.series_id+'_observations.json')).read_text())['observations']
        for row in values:
            date=pd.Timestamp(row['date'])
            if first <= date.year <= last and row['value']!='.':
                records.append(dict(date=str(date.date()),state=item.state,sector=item.sector,
                    industry_code=item.industry_code,naics_codes=item.naics_codes,employment_thousands=float(row['value'])))
    data=pd.DataFrame(records)
    if data.empty or data.duplicated(['state','sector','date']).any() or not data.employment_thousands.map(math.isfinite).all() or data.employment_thousands.lt(0).any():
        raise ValueError('Invalid or empty FRED CES observations')
    return data.sort_values(['state','sector','date'])


def download_fred(series, first, last, output, raw_dir, maximum_requests):
    """Fetch public frozen mirror sources with a bounded request count."""
    from vacancies import fetch_series
    series=fred_series_ids(series)
    if 2*len(series)>maximum_requests:
        raise ValueError('FRED metadata+observations exceed --max-api-requests')
    print(f'Fetching {len(series)} FRED CES series, two public requests each',flush=True)
    fetch_series(raw_dir,series.series_id.tolist(),minimum_interval=.55)
    data=fred_data(raw_dir,series,first,last)
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as stream: data.to_csv(stream,index=False)
    manifest=dict(provider='FRED mirror of BLS CES',retrieved_at=(raw_dir/'retrieved_at.txt').read_text().strip(),
        vintage='current FRED/BLS NSA; immutable retrieval',output=str(output),rows=len(data),
        output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),requested_series=len(series),
        returned_series=data[['state','sector']].drop_duplicates().shape[0],first=data.date.min(),last=data.date.max(),
        source_files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(raw_dir.glob('*.json'))},
        series_mapping=series[['bls_series_id','series_id','state','sector']].to_dict('records'),
        implementation_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest())
    (raw_dir/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k not in ('source_files','series_mapping')},indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider',choices=['bls','fred'],default='bls')
    parser.add_argument('--private-only',action='store_true',help='Omit government and total nonfarm; preserve ten sectors and requested private total')
    parser.add_argument('--start-year', type=int, default=2000)
    parser.add_argument('--end-year', type=int, default=2025)
    parser.add_argument('--states', nargs='+')
    parser.add_argument('--include-totals', action='store_true')
    parser.add_argument('--output', required=True)
    parser.add_argument('--raw-dir', required=True)
    parser.add_argument('--max-api-requests', type=int, default=25)
    args = parser.parse_args()
    if args.end_year < args.start_year or args.start_year < 1900:
        parser.error('Invalid year range')
    output, raw_dir = project.path(args.output), project.path(args.raw_dir)
    if output.exists() or raw_dir.exists():
        raise FileExistsError('CES outputs must be new')
    load_dotenv(project.path('.env'))
    key = os.environ.get('BLS_API_KEY')
    series = generate_series_ids(args.states, args.include_totals)
    if args.private_only: series=series[~series.sector.isin(['Government','Total Nonfarm'])]
    if args.provider=='fred':
        download_fred(series,args.start_year,args.end_year,output,raw_dir,args.max_api_requests)
        return
    batch_size = 50 if key else 20
    chunks = [(y, min(y + 9, args.end_year)) for y in range(args.start_year, args.end_year + 1, 10)]
    ids = series.series_id.tolist()
    batches = [ids[i:i+batch_size] for i in range(0, len(ids), batch_size)]
    if len(chunks) * len(batches) > args.max_api_requests:
        raise ValueError('Requested source pull exceeds --max-api-requests; narrow states/years')
    raw_dir.mkdir(parents=True)
    observations, receipts = [], []
    for first, last in chunks:
        for number, batch in enumerate(batches):
            query = dict(seriesid=batch, startyear=str(first), endyear=str(last))
            payload = dict(query, registrationkey=key) if key else query
            response = requests.post('https://api.bls.gov/publicAPI/v2/timeseries/data/', json=payload, timeout=60)
            raw = response.content
            path = raw_dir / f'ces_{first}_{last}_{number:02d}.json'
            path.write_bytes(raw)
            receipts.append(dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), query=query, http_status=response.status_code))
            (raw_dir / 'partial_manifest.json').write_text(json.dumps(dict(requests=receipts, complete=False), indent=2)+'\n')
            response.raise_for_status()
            answer = response.json()
            if answer.get('status') != 'REQUEST_SUCCEEDED':
                raise ValueError('BLS request failed; retained public response for diagnosis')
            receipts[-1]['messages'] = answer.get('message', [])
            returned = answer.get('Results', {}).get('series', [])
            if set(s['seriesID'] for s in returned) - set(batch):
                raise ValueError('BLS returned an unexpected series')
            for item in returned:
                for row in item.get('data', []):
                    if row['period'] not in {f'M{x:02d}' for x in range(1,13)}:
                        continue
                    if not first <= int(row['year']) <= last:
                        raise ValueError('BLS returned an out-of-request year')
                    observations.append(dict(series_id=item['seriesID'], date=f"{int(row['year']):04d}-{int(row['period'][1:]):02d}-01", employment_thousands=float(row['value'].replace(',', ''))))
            print(f'Fetched {first}-{last} batch {number+1}/{len(batches)}', flush=True)
            time.sleep(.2)
    if not observations:
        raise ValueError('No monthly employment returned')
    data = pd.DataFrame(observations).merge(series, on='series_id', validate='many_to_one')
    if data.duplicated(['date','state','sector']).any() or not data.employment_thousands.map(math.isfinite).all() or (data.employment_thousands < 0).any():
        raise ValueError('Invalid or duplicate employment rows')
    data = data[['date','state','sector','industry_code','naics_codes','employment_thousands']].sort_values(['state','sector','date'])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as stream:
        data.to_csv(stream, index=False)
    manifest = dict(retrieved_at=datetime.now(timezone.utc).isoformat(), vintage='current BLS NSA; immutable retrieval',
        output=str(output), output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(), rows=len(data), requests=receipts,
        requested_series=len(ids), returned_series=data[['state','sector']].drop_duplicates().shape[0],
        absent_series=sorted(set(ids) - {o['series_id'] for o in observations}), first=data.date.min(), last=data.date.max(),
        implementation_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest())
    (raw_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps({k:v for k,v in manifest.items() if k!='requests'}, indent=2))


if __name__ == '__main__':
    main()
