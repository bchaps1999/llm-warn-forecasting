"""Frozen FRED and ALFRED retrieval helpers.

Inputs: FRED_API_KEY in .env (or environment), destination snapshot folder,
and FRED series IDs (optionally with ALFRED realtime_start/realtime_end).
Outputs: immutable metadata and observation JSON responses plus retrieval
timestamp; never overwrites an existing snapshot directory.
Network: api.stlouisfed.org (FRED/ALFRED public API); no paid calls.
"""
import datetime
import json
import os
import time
import requests
from dotenv import load_dotenv
import project


def _fred_api_key():
    load_dotenv(project.path('.env'))
    key = os.environ.get('FRED_API_KEY')
    if not key:
        raise ValueError('FRED_API_KEY required')
    return key


def fetch_series(snapshot, series_ids, *, minimum_interval=0):
    """Retrieve immutable FRED metadata/observations without logging credentials."""
    if minimum_interval < 0:
        raise ValueError('Nonnegative request interval required')
    if snapshot.exists():
        raise FileExistsError('Use a new snapshot directory')
    key = _fred_api_key()
    snapshot.mkdir(parents=True)
    for series in series_ids:
        for endpoint in ('series', 'series/observations'):
            if minimum_interval:
                time.sleep(minimum_interval)
            response = requests.get(
                'https://api.stlouisfed.org/fred/' + endpoint,
                params=dict(series_id=series, api_key=key, file_type='json'),
                timeout=60,
            )
            if response.status_code != 200:
                raise RuntimeError(f'FRED failed: {series}, {endpoint}, HTTP {response.status_code}')
            name = series + ('_metadata.json' if endpoint == 'series' else '_observations.json')
            (snapshot / name).write_text(json.dumps(response.json(), indent=2) + '\n')
    (snapshot / 'retrieved_at.txt').write_text(
        datetime.datetime.now(datetime.timezone.utc).isoformat() + '\n'
    )


def fetch_alfred_vintages(snapshot, series_ids, realtime_start='1990-01-01', realtime_end='9999-12-31', *, minimum_interval=0.55):
    """Retrieve full ALFRED revision history (all vintage records) for each series.

    Uses FRED's output_type=2 (observations by real-time period, or output_type=1
    with full realtime_start..realtime_end which returns every (date, realtime_start,
    realtime_end, value) vintage record in a single call per series).
    """
    if minimum_interval < 0:
        raise ValueError('Nonnegative request interval required')
    if snapshot.exists():
        raise FileExistsError('Use a new snapshot directory')
    key = _fred_api_key()
    snapshot.mkdir(parents=True)
    for series in series_ids:
        if minimum_interval:
            time.sleep(minimum_interval)
        meta_resp = requests.get(
            'https://api.stlouisfed.org/fred/series',
            params=dict(series_id=series, api_key=key, file_type='json'),
            timeout=60,
        )
        if meta_resp.status_code != 200:
            raise RuntimeError(f'FRED metadata failed: {series}, HTTP {meta_resp.status_code}')
        (snapshot / f'{series}_metadata.json').write_text(json.dumps(meta_resp.json(), indent=2) + '\n')
        if minimum_interval:
            time.sleep(minimum_interval)
        obs_resp = requests.get(
            'https://api.stlouisfed.org/fred/series/observations',
            params=dict(
                series_id=series,
                api_key=key,
                file_type='json',
                realtime_start=realtime_start,
                realtime_end=realtime_end,
            ),
            timeout=120,
        )
        if obs_resp.status_code != 200:
            raise RuntimeError(f'ALFRED observations failed: {series}, HTTP {obs_resp.status_code}')
        (snapshot / f'{series}_alfred_observations.json').write_text(json.dumps(obs_resp.json(), indent=2) + '\n')
    (snapshot / 'retrieved_at.txt').write_text(
        datetime.datetime.now(datetime.timezone.utc).isoformat() + '\n'
    )
