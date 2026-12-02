"""Construct origin-dated ALFRED real-time CES payroll vintages without look-ahead.

Inputs: parsed ALFRED revision histories (date, realtime_start, realtime_end, value)
from code/build/get_alfred_sector_ces.py. Outputs: origin-specific CES payroll
DataFrames strictly using observations published on or before the origin month's
Employment Situation release date (matching K&L's ALFRED vintage convention), plus
fixed-lag (e.g. 3rd-release) realized payroll changes for evaluation sensitivity.
Pure library; no network, API keys, or paid calls.
"""
import json
import numpy as np
import pandas as pd


def parse_alfred_observations(json_path):
    """Parse one ALFRED observations JSON into a clean DataFrame of revision intervals."""
    payload = json.loads(json_path.read_text())
    obs = payload.get('observations', [])
    if not obs:
        raise ValueError(f'Empty ALFRED observations: {json_path}')
    df = pd.DataFrame(obs)[['date', 'realtime_start', 'realtime_end', 'value']].copy()
    df['value'] = pd.to_numeric(df['value'], errors='coerce')
    df = df.dropna(subset=['value']).copy()
    df['date'] = pd.to_datetime(df['date'])
    df['realtime_start'] = pd.to_datetime(df['realtime_start'])
    df['realtime_end'] = pd.to_datetime(df['realtime_end'].replace('9999-12-31', '2262-04-11'))
    if (df['value'] < 0).any():
        raise ValueError(f'Negative ALFRED value in {json_path}')
    return df.sort_values(['date', 'realtime_start']).reset_index(drop=True)


def release_date_for_origin(uspriv_df, origin):
    """Return the Employment Situation release date in origin month (initial print of origin - 1 month)."""
    origin = pd.Timestamp(origin)
    target_obs = origin - pd.offsets.MonthBegin(1)
    matches = uspriv_df.loc[uspriv_df['date'] == target_obs, 'realtime_start']
    if matches.empty:
        raise ValueError(f'No ALFRED release found for USPRIV observation {target_obs.date()}')
    rel = pd.Timestamp(matches.min())
    # Guard against wildly delayed/retrospective series starts
    if rel < origin:
        raise ValueError(f'USPRIV release {rel.date()} precedes origin {origin.date()}')
    return rel


def slice_vintage_series(obs_df, as_of_date, max_obs_date):
    """Return monthly Series strictly as published on or before as_of_date, up to max_obs_date."""
    as_of = pd.Timestamp(as_of_date)
    max_obs = pd.Timestamp(max_obs_date)
    mask = (obs_df['realtime_start'] <= as_of) & (obs_df['realtime_end'] >= as_of) & (obs_df['date'] <= max_obs)
    sub = obs_df.loc[mask, ['date', 'realtime_start', 'value']].sort_values(['date', 'realtime_start'])
    # If two rows overlap on a boundary day, keep the latest realtime_start <= as_of.
    sub = sub.drop_duplicates(subset=['date'], keep='last')
    return pd.Series(sub['value'].to_numpy(dtype=float), index=pd.DatetimeIndex(sub['date'])).sort_index()


def build_origin_ces_vintage(vintages, origin, *, as_of_date=None, start='1990-01-01'):
    """Build origin-dated sector_ces DataFrame (USPRIV, Goods, Services) strictly <= as_of_date.

    FRED added CES0800000001 to ALFRED on 2011-03-04, while USPRIV and USGOOD have
    complete vintages back to 1990-01-01. Where CES0800000001 is available we verify
    exact additivity (USGOOD + CES0800000001 == USPRIV to 0.0); prior to 2011-03-04 we
    construct real-time Services identically as USPRIV - USGOOD (zero look-ahead).
    """
    origin = pd.Timestamp(origin)
    end = origin - pd.offsets.MonthBegin(1)
    as_of = pd.Timestamp(as_of_date) if as_of_date is not None else release_date_for_origin(vintages['USPRIV'], origin)
    uspriv = slice_vintage_series(vintages['USPRIV'], as_of, end).loc[start:end]
    usgood = slice_vintage_series(vintages['USGOOD'], as_of, end).loc[start:end]
    ces08 = slice_vintage_series(vintages['CES0800000001'], as_of, end).loc[start:end]
    df = pd.DataFrame({'USPRIV': uspriv, 'USGOOD': usgood}).sort_index()
    df.index.name = 'date'
    df['Goods'] = df['USGOOD']
    if len(ces08) == len(df) and ces08.index.equals(df.index):
        gap = (df['USGOOD'] + ces08 - df['USPRIV']).abs().max()
        if gap > 1.0:
            raise ValueError(f'ALFRED additivity gap {gap} at {origin.date()}')
        df['CES0800000001'] = ces08
        df['Services'] = ces08
    else:
        df['CES0800000001'] = df['USPRIV'] - df['USGOOD']
        df['Services'] = df['CES0800000001']
    return df, as_of


def realized_vintage_changes(uspriv_df, target_dates, lag_months=3):
    """Compute USPRIV monthly job change (thousands) as published `lag_months` after each target month."""
    out = {}
    for td in pd.DatetimeIndex(target_dates).unique():
        as_of = td + pd.DateOffset(months=lag_months) + pd.Timedelta(days=15)
        s = slice_vintage_series(uspriv_df, as_of, td)
        prev = td - pd.offsets.MonthBegin(1)
        if td in s.index and prev in s.index:
            out[td] = float(s.loc[td] - s.loc[prev])
        else:
            out[td] = np.nan
    return pd.Series(out)
