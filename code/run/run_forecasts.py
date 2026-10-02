# -*- coding: utf-8 -*-
"""
Pseudo-real-time WARN forecasting exercise: K&L state DFM plus sector extensions.

At each origin T (monthly, 2008-01..2017-12 and 2022-04..2025-11), using data
through T-1 only: seasonally adjust every state and sector WARN series, estimate
the K&L state DFM and four sector DFMs, build CES-weighted sector aggregates,
fit each VAR(2) specification by OLS and iterate forecasts for h = 0..9, 12, 18,
24 (h=0 forecasts month T). 2020-21 is excluded from training without breaking
the calendar: WARN values are masked as missing and VAR rows touching the window
are dropped (DEC-002). Unemployment is forecast directly (VAR) and through the
steady-state flow identity (SSUR).

Inputs:  data/derived/aggregate/warn_state_month.csv,
         data/derived/aggregate/warn_sector_month.csv,
         data/derived/aggregate/warn_state_sector_month.csv,
         .env at the repository root (FRED_API_KEY), or a saved FRED snapshot
Outputs: data/raw/fred/<date>/fred_monthly.csv (+ retrieved_at.txt) for a fresh pull;
         output/tables/forecasts/<run_label>/forecast_errors.csv, metrics.csv,
         table4_replication.csv, run_diagnostics.csv (failed SA/DFM/VAR counts per origin)
Network: FRED API (UNRATE, UEMPLT5, CLF16OV, USPRIV, ICSA) unless --fred_snapshot is
  given; FRED returns the current vintage.
Runtime: hours in full mode (EM to 20,000 iterations per vintage, --n_jobs
  parallel workers); --test_mode / --subsample are faster. First used in EXP-002;
  COVID handling, KL_Agg and diagnostics added in EXP-005.

Usage: .venv/bin/python code/run/run_forecasts.py [--test_mode | --subsample | --only_vintage YYYY-MM-DD] [--n_jobs N] [--run_label NAME] [--fred_snapshot YYYY-MM-DD]
"""

# hygiene: long-file process_vintage() builds every model's factors per vintage in one pass; split after the EXP-005 rerun so refactoring cannot alter its results

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import argparse
import pandas as pd
import numpy as np
import time
from datetime import datetime
from dateutil.relativedelta import relativedelta
from fredapi import Fred
import warnings
from joblib import Parallel, delayed

# Suppress warnings
warnings.filterwarnings("ignore")

import project
from var_model import excluded_row_mask, fit_var, forecast_var
from seasonal import sa_func
from dfm_em import make_autocov, make_guess, em_func
from geography import US_STATE_ABBREV, KL_STATE_ABBREVS as KL_STATES  # K&L 28 states (abbreviations)
from sectors import GOODS_SECTORS, SERVICE_SECTORS, TRADABLE_SECTORS, NONTRADABLE_SECTORS

# Configuration
from dotenv import load_dotenv

load_dotenv(project.path(".env"))
FRED_API_KEY = os.getenv("FRED_API_KEY")
if not FRED_API_KEY:
    print("Warning: FRED_API_KEY not found in environment variables.")
INPUT_DIR = project.data_derived("aggregate")
OUTPUT_DIR = project.output("tables", "forecasts")

STATE_INPUT_FILE = os.path.join(INPUT_DIR, "warn_state_month.csv")
SECTOR_INPUT_FILE = os.path.join(INPUT_DIR, "warn_sector_month.csv")
STATE_SECTOR_INPUT_FILE = os.path.join(INPUT_DIR, "warn_state_sector_month.csv")

EXCLUDED_STATES = [s for s in US_STATE_ABBREV.values() if s not in KL_STATES]

# Months excluded from training (DEC-002). A VAR(2) row at t in first
# differences uses levels back to t-3, so rows t in [COVID_START, COVID_END + 3
# months] are dropped; post-COVID origins start when their conditioning rows
# (t-1, t-2) are clear of the window, i.e. 2022-04.
COVID_START = pd.Timestamp('2020-01-01')
COVID_END = pd.Timestamp('2021-12-01')
EXCLUDED_ROW_LAGS = 3


def load_warn_data():
    """Load raw WARN data from all aggregation files."""
    print("Loading WARN data...")
    df_state = pd.read_csv(STATE_INPUT_FILE)
    df_sector = pd.read_csv(SECTOR_INPUT_FILE)
    df_state_sector = pd.read_csv(STATE_SECTOR_INPUT_FILE)

    df_state['month'] = pd.to_datetime(df_state['month'])
    df_sector['month'] = pd.to_datetime(df_sector['month'])
    df_state_sector['month'] = pd.to_datetime(df_state_sector['month'])

    # Map states
    df_state['state_abbr'] = df_state['state'].map(US_STATE_ABBREV)
    df_state = df_state.dropna(subset=['state_abbr'])

    df_state_sector['state_abbr'] = df_state_sector['state'].map(US_STATE_ABBREV)
    df_state_sector = df_state_sector.dropna(subset=['state_abbr'])

    # Filter out Unclassified sector
    df_sector = df_sector[df_sector['sector'] != 'Unclassified']
    df_state_sector = df_state_sector[df_state_sector['sector'] != 'Unclassified']

    return df_state, df_sector, df_state_sector


def load_macro_data(start_date, snapshot_dir, reuse_snapshot=False):
    """Load macro data from FRED, or from a saved snapshot of an earlier pull.

    Every fresh pull is saved to snapshot_dir (fred_monthly.csv with the
    monthly series and ICSA's monthly mean, plus retrieved_at.txt), so a rerun
    can reuse the same data vintage with --fred_snapshot.
    """
    monthly_path = os.path.join(snapshot_dir, "fred_monthly.csv")
    if reuse_snapshot:
        print(f"Loading Macro data from snapshot {monthly_path}...")
        df = pd.read_csv(monthly_path, index_col=0, parse_dates=True)
        return df[df.index >= pd.Timestamp(start_date)].dropna()

    print("Loading Macro data from FRED...")
    fred = Fred(api_key=FRED_API_KEY)

    series_ids = {
        'UNRATE': 'UNRATE',
        'UEMPLT5': 'UEMPLT5',
        'CLF16OV': 'CLF16OV',
        'USPRIV': 'USPRIV',
        'ICSA': 'ICSA'
    }

    data = {}
    for name, sid in series_ids.items():
        # A failed download must stop the run rather than silently drop a series
        data[name] = fred.get_series(sid, observation_start=start_date)

    df = pd.DataFrame(data)

    # ICSA is weekly: use its monthly mean
    icsa_monthly = data['ICSA'].resample('MS').mean()
    df = df.resample('MS').first()
    df['ICSA'] = icsa_monthly.reindex(df.index)

    os.makedirs(snapshot_dir, exist_ok=True)
    df.to_csv(monthly_path)
    with open(os.path.join(snapshot_dir, "retrieved_at.txt"), "w") as fh:
        fh.write(datetime.now().isoformat(timespec="seconds") + "\n")
    print(f"Saved FRED snapshot to {snapshot_dir}")

    return df.dropna()


def seasonal_adjust_warn(series, test_mode=False):
    """Seasonally adjust a WARN series with the K&L state-space model.

    Values below 1 (true zeros and the masked 2020-21 months) are treated as
    missing by sa_func and returned as 0. Returns None if the adjustment
    fails, so the caller can count and skip the series instead of silently
    passing on unadjusted (or, previously, log-transformed) data.
    """
    nloop = 100 if test_mode else 20000
    thresh = 0.1 if test_mode else 1e-3

    series = series.sort_index()
    if len(series) < 12:
        return None
    data_np = series.to_numpy(dtype=float, copy=True).reshape(-1, 1)  # sa_func edits its input in place
    try:
        sa_data_np = sa_func(data_np, loopmax=nloop, crit=thresh, str_name=str(series.name))
    except Exception:
        return None

    return pd.Series(sa_data_np.flatten(), index=series.index, name=series.name)


def estimate_dfm_factor(df_sa, exclude_states=None, test_mode=False, detrend=False):
    """
    Estimate DFM factor from a DataFrame of SA series.

    Parameters:
    - df_sa: DataFrame with columns as series (states or sectors), index as dates
    - exclude_states: list of state abbreviations to exclude (for state-level DFM)
    - test_mode: if True, use faster but less precise estimation
    - detrend: if True, remove linear trends (recommended for sector data)

    Returns: (warn_hat_series, factor_series) or (None, None) if failed
    """
    X_df = df_sa.copy()

    # Exclude specified states
    if exclude_states:
        cols_to_keep = [c for c in X_df.columns if c not in exclude_states]
        X_df = X_df[cols_to_keep]

    # Filter out columns with insufficient data or zero variance
    valid_cols = []
    for col in X_df.columns:
        series = X_df[col].copy()
        series[series < 1] = np.nan
        valid_vals = series.dropna()

        if len(valid_vals) < 2:
            continue
        if valid_vals.nunique() <= 1:
            continue
        valid_cols.append(col)

    X_df = X_df[valid_cols]

    if len(X_df.columns) < 2:
        return None, None

    nsample, nvars = X_df.shape
    X = X_df.to_numpy()

    # Selection matrices (handle zeros/missing)
    X_nan = X.copy()
    X_nan[X_nan < 1] = np.nan

    W = np.zeros((nvars, nvars, nsample))
    for jj in range(nsample):
        W[:, :, jj] = np.diag(~np.isnan(X_nan[jj, :]))

    # Log transform
    X_log = np.log(X_nan)

    if detrend:
        t = np.arange(nsample)
        for i in range(nvars):
            mask = ~np.isnan(X_log[:, i])
            if mask.sum() > 2:
                original_mean = np.mean(X_log[mask, i])
                coeffs = np.polyfit(t[mask], X_log[mask, i], 1)
                trend = np.polyval(coeffs, t)
                X_log[:, i] = X_log[:, i] - trend + original_mean

    # DFM Parameters
    nlags = 1
    nloop = 100 if test_mode else 20000
    thresh = 1e-2 if test_mode else 1e-5

    try:
        Fguess, Aguess, Qguess, Lguess, Rguess, Zstd, Avg, Var = make_guess(X_log, nlags)

        F0guess = np.zeros((nlags, 1))
        Qvec = np.zeros((nlags*nlags, 1))
        Qvec[0, 0] = Qguess[0, 0]
        tmp = np.eye(nlags*nlags) - np.kron(Aguess, Aguess)
        P0guess = np.linalg.solve(tmp, Qvec).reshape((nlags, nlags))

        Fhat, Phat, Ahat, Qhat, Lhat, Rhat, Loglikes, ell = \
            em_func(F0guess, P0guess, Zstd, Lguess, Rguess, Aguess, Qguess,
                    W, nloop, thresh)

        # Compute WARN_hat
        warn_hat = np.zeros((nsample, 1))
        tmp_arr = np.zeros((nvars, 1))
        for jj in range(nsample):
            tmp_arr[:, 0] = np.multiply(np.sqrt(Var[:, 0]), (Lhat[:, 0]*Fhat[0, jj+1]))
            warn_hat[jj, 0] = np.sum(np.exp(Avg + tmp_arr))

        factor_series = pd.Series(Fhat[0, 1:].flatten(), index=X_df.index)
        warn_hat_series = pd.Series(warn_hat.flatten(), index=X_df.index)

        return warn_hat_series, factor_series

    except Exception as e:
        return None, None


def aggregate_sector_groups(df_sector_sa):
    """
    Aggregate sectors into goods/services and tradable/nontradable super-sectors.

    Returns: DataFrame with d_warn_goods, d_warn_services, d_warn_tradable, d_warn_nontradable
    """
    result = pd.DataFrame(index=df_sector_sa.index)

    # Goods vs Services
    available_goods = [s for s in GOODS_SECTORS if s in df_sector_sa.columns]
    available_services = [s for s in SERVICE_SECTORS if s in df_sector_sa.columns]

    if available_goods:
        warn_goods = df_sector_sa[available_goods].sum(axis=1)
        result['d_warn_goods'] = warn_goods - warn_goods.shift(1)

    if available_services:
        warn_services = df_sector_sa[available_services].sum(axis=1)
        result['d_warn_services'] = warn_services - warn_services.shift(1)

    # Tradable vs Non-Tradable
    available_tradable = [s for s in TRADABLE_SECTORS if s in df_sector_sa.columns]
    available_nontradable = [s for s in NONTRADABLE_SECTORS if s in df_sector_sa.columns]

    if available_tradable:
        warn_tradable = df_sector_sa[available_tradable].sum(axis=1)
        result['d_warn_tradable'] = warn_tradable - warn_tradable.shift(1)

    if available_nontradable:
        warn_nontradable = df_sector_sa[available_nontradable].sum(axis=1)
        result['d_warn_nontradable'] = warn_nontradable - warn_nontradable.shift(1)

    return result


def calc_labor_flows(df_macro):
    """Calculate labor flows using Shimer/Barnichon methodology."""
    df = df_macro.copy()
    df['u_short'] = df['UEMPLT5'] * 1.1549
    df['Unemployed'] = (df['UNRATE'] / 100) * df['CLF16OV']
    df['Employed'] = df['CLF16OV'] - df['Unemployed']
    df['U_lag'] = df['Unemployed'].shift(1)

    df['F_prob'] = 1 - (df['Unemployed'] - df['u_short']) / df['U_lag']
    df['F_prob'] = df['F_prob'].clip(0, 1)

    df['find_rate'] = -np.log(1 - df['F_prob'])
    df['sep_rate'] = df['u_short'] / (df['Employed'] * (1 - 0.5 * df['F_prob']))

    # VAR Inputs (natural log units to match K&L)
    df['ln_find'] = np.log(df['find_rate'])
    df['ln_sep'] = np.log(df['sep_rate'])
    df['d_ln_ur'] = np.log(df['UNRATE']) - np.log(df['UNRATE'].shift(1))
    df['ln_uic'] = np.log(df['ICSA'])
    df['d_uspriv'] = df['USPRIV'] - df['USPRIV'].shift(1)

    return df.dropna()


def run_var_forecast(data, lags=2, horizon=12, row_ok=None):
    """Fit a VAR(lags) by OLS on the rows allowed by row_ok and forecast.

    data must be on the full monthly calendar; rows excluded by row_ok or with
    missing values never enter estimation. Returns None if the fit fails.
    """
    used = data[row_ok] if row_ok is not None else data
    std = used.std()
    valid_cols = std[std > 1e-6].index
    if len(valid_cols) < 2:
        return None

    data_subset = data[valid_cols]

    try:
        coefs, cols = fit_var(data_subset, lags=lags, row_ok=row_ok)
        forecast = forecast_var(coefs, data_subset.to_numpy()[-lags:], lags, horizon)
        return pd.DataFrame(forecast, columns=cols)
    except (ValueError, np.linalg.LinAlgError):
        return None


def process_vintage(curr_date, df_state, df_sector, df_state_sector, df_macro, horizons, models,
                   vintage_idx, total_vintages, test_mode=False, verbose=True):
    """
    Process a single forecasting vintage.

    Estimates all DFM factors and aggregate measures, then runs VAR forecasts
    for all model specifications.
    """
    vintage_start = time.time()

    logs = []
    def log(msg, end="\n"):
        logs.append(msg + end)

    if verbose:
        log(f"\n[{vintage_idx}/{total_vintages}] Processing {curr_date.date()}...")

    est_date = curr_date - relativedelta(months=1)

    # Filter data up to estimation date
    curr_state = df_state[df_state['month'] <= est_date].copy()
    curr_sector = df_sector[df_sector['month'] <= est_date].copy()
    curr_state_sector = df_state_sector[df_state_sector['month'] <= est_date].copy()
    curr_macro = df_macro[df_macro.index <= est_date].copy()

    # Exclude 2020-21 from training without breaking the monthly calendar
    # (DEC-002): WARN values are set to 0, which the seasonal and DFM code
    # treat as missing; macro rows stay so that flows and differences are
    # computed on true month-to-month changes, and the VAR drops every row
    # whose value or lags touch the window (see EXCLUDED_ROW_LAGS).
    in_covid = lambda m: (m >= COVID_START) & (m <= COVID_END)
    curr_state.loc[in_covid(curr_state['month']), 'layoffs_announced'] = 0.0
    curr_sector.loc[in_covid(curr_sector['month']), 'implied_national_layoffs'] = 0.0
    curr_state_sector.loc[in_covid(curr_state_sector['month']), 'layoffs_announced'] = 0.0
    diag = {'origin_date': curr_date, 'sa_failed': 0, 'dfm_failed': 0, 'var_failed': 0, 'models_skipped': 0,
            'sa_failed_series': ''}

    if len(curr_macro) < 30:
        if verbose:
            log(f"  SKIP: Insufficient macro data")
            print("".join(logs), flush=True)
        return [], diag

    min_history_months = 36

    # =========================================================================
    # 1. K&L State-Level DFM (original paper approach)
    # =========================================================================
    if verbose:
        log(f"  [1/4] K&L State DFM...", end="")

    sa_state_data = {}
    for state_abbr in curr_state['state_abbr'].unique():
        if state_abbr in EXCLUDED_STATES or pd.isna(state_abbr):
            continue

        s_data = curr_state[curr_state['state_abbr'] == state_abbr].set_index('month')['layoffs_announced']
        s_data_observed = s_data.dropna()

        if len(s_data_observed) < 12:
            continue

        sa_vals = seasonal_adjust_warn(s_data_observed, test_mode=test_mode)
        if sa_vals is None:
            diag['sa_failed'] += 1
            diag['sa_failed_series'] += f"{state_abbr}({len(s_data_observed)}m);"
            continue
        sa_state_data[state_abbr] = sa_vals

    # Filter states with sufficient history
    states_to_keep = []
    for state, series in sa_state_data.items():
        # History counts from the first month outside the excluded window, as
        # when those months were dropped
        observed = series.dropna().index
        start = observed[~in_covid(observed)].min()
        history_length = (est_date - start).days / 30.0
        if history_length >= min_history_months:
            states_to_keep.append(state)

    # Estimate K&L DFM
    kl_warn_hat, kl_factor = None, None
    if len(states_to_keep) >= 5:
        df_state_sa = pd.DataFrame({s: sa_state_data[s] for s in states_to_keep})
        kl_warn_hat, kl_factor = estimate_dfm_factor(df_state_sa, test_mode=test_mode, detrend=False)
        if kl_factor is None:
            diag['dfm_failed'] += 1

    if verbose:
        status = "OK" if kl_factor is not None else "SKIP"
        log(f" {status}")

    # =========================================================================
    # 2. Sector SA and Aggregate Measures
    # =========================================================================
    if verbose:
        log(f"  [2/4] Sector SA & Aggregates...", end="")

    # SA sector data
    sa_sector_data = {}
    for sector in curr_sector['sector'].unique():
        s_data = curr_sector[curr_sector['sector'] == sector].set_index('month')['implied_national_layoffs']
        s_data_observed = s_data.dropna()

        if len(s_data_observed) < 12:
            continue

        sa_vals = seasonal_adjust_warn(s_data_observed, test_mode=test_mode)
        if sa_vals is None:
            diag['sa_failed'] += 1
            diag['sa_failed_series'] += f"{sector}({len(s_data_observed)}m);"
            continue
        sa_sector_data[sector] = sa_vals

    df_sector_sa = pd.DataFrame(sa_sector_data)

    # National aggregate
    warn_agg = df_sector_sa.sum(axis=1)
    d_warn_agg = warn_agg - warn_agg.shift(1)

    # Aggregate sector groups (goods/services, tradable/nontradable)
    sector_aggregates = aggregate_sector_groups(df_sector_sa)

    if verbose:
        log(f" {len(sa_sector_data)} sectors")

    # =========================================================================
    # 3. DFM-Based Sector Factors (Goods, Services, Tradable, Non-Tradable)
    # =========================================================================
    if verbose:
        log(f"  [3/4] Sector DFMs...")

    # Goods DFM
    goods_sectors = [s for s in GOODS_SECTORS if s in sa_sector_data]
    goods_warn_hat, goods_factor = None, None
    if len(goods_sectors) >= 2:
        df_goods = pd.DataFrame({s: sa_sector_data[s] for s in goods_sectors})
        goods_warn_hat, goods_factor = estimate_dfm_factor(df_goods, test_mode=test_mode, detrend=True)
        if goods_factor is None:
            diag['dfm_failed'] += 1
        if verbose:
            status = "OK" if goods_factor is not None else "FAIL"
            log(f"       Goods DFM ({len(goods_sectors)} sectors): {status}")

    # Services DFM
    services_sectors = [s for s in SERVICE_SECTORS if s in sa_sector_data]
    services_warn_hat, services_factor = None, None
    if len(services_sectors) >= 3:
        df_services = pd.DataFrame({s: sa_sector_data[s] for s in services_sectors})
        services_warn_hat, services_factor = estimate_dfm_factor(df_services, test_mode=test_mode, detrend=True)
        if services_factor is None:
            diag['dfm_failed'] += 1
        if verbose:
            status = "OK" if services_factor is not None else "FAIL"
            log(f"       Services DFM ({len(services_sectors)} sectors): {status}")

    # Tradable DFM
    tradable_sectors = [s for s in TRADABLE_SECTORS if s in sa_sector_data]
    tradable_warn_hat, tradable_factor = None, None
    if len(tradable_sectors) >= 2:
        df_tradable = pd.DataFrame({s: sa_sector_data[s] for s in tradable_sectors})
        tradable_warn_hat, tradable_factor = estimate_dfm_factor(df_tradable, test_mode=test_mode, detrend=True)
        if tradable_factor is None:
            diag['dfm_failed'] += 1
        if verbose:
            status = "OK" if tradable_factor is not None else "FAIL"
            log(f"       Tradable DFM ({len(tradable_sectors)} sectors): {status}")

    # Non-Tradable DFM
    nontradable_sectors = [s for s in NONTRADABLE_SECTORS if s in sa_sector_data]
    nontradable_warn_hat, nontradable_factor = None, None
    if len(nontradable_sectors) >= 3:
        df_nontradable = pd.DataFrame({s: sa_sector_data[s] for s in nontradable_sectors})
        nontradable_warn_hat, nontradable_factor = estimate_dfm_factor(df_nontradable, test_mode=test_mode, detrend=True)
        if nontradable_factor is None:
            diag['dfm_failed'] += 1
        if verbose:
            status = "OK" if nontradable_factor is not None else "FAIL"
            log(f"       NonTradable DFM ({len(nontradable_sectors)} sectors): {status}")

    # =========================================================================
    # 4. Prepare VAR Data
    # =========================================================================
    if verbose:
        log(f"  [4/4] VAR forecasting...", end="")

    df_flows = calc_labor_flows(curr_macro)

    # Combine all DFM results
    dfm_results = pd.DataFrame(index=df_flows.index)

    # K&L State DFM
    if kl_factor is not None:
        dfm_results['KL_Factor'] = kl_factor
        dfm_results['KL_WARN_hat'] = kl_warn_hat
        dfm_results['d_KL_Factor'] = dfm_results['KL_Factor'] - dfm_results['KL_Factor'].shift(1)
        dfm_results['d_KL_WARN_hat'] = dfm_results['KL_WARN_hat'] - dfm_results['KL_WARN_hat'].shift(1)

    # Aggregate (sum of all sectors)
    dfm_results['d_warn_agg'] = d_warn_agg

    # Goods/Services DFM factors
    if goods_factor is not None:
        dfm_results['Goods_Factor'] = goods_factor
        dfm_results['Goods_WARN_hat'] = goods_warn_hat
        dfm_results['d_Goods_Factor'] = dfm_results['Goods_Factor'] - dfm_results['Goods_Factor'].shift(1)
        dfm_results['d_Goods_WARN_hat'] = dfm_results['Goods_WARN_hat'] - dfm_results['Goods_WARN_hat'].shift(1)

    if services_factor is not None:
        dfm_results['Services_Factor'] = services_factor
        dfm_results['Services_WARN_hat'] = services_warn_hat
        dfm_results['d_Services_Factor'] = dfm_results['Services_Factor'] - dfm_results['Services_Factor'].shift(1)
        dfm_results['d_Services_WARN_hat'] = dfm_results['Services_WARN_hat'] - dfm_results['Services_WARN_hat'].shift(1)

    # Tradable/NonTradable DFM factors
    if tradable_factor is not None:
        dfm_results['Tradable_Factor'] = tradable_factor
        dfm_results['Tradable_WARN_hat'] = tradable_warn_hat
        dfm_results['d_Tradable_Factor'] = dfm_results['Tradable_Factor'] - dfm_results['Tradable_Factor'].shift(1)
        dfm_results['d_Tradable_WARN_hat'] = dfm_results['Tradable_WARN_hat'] - dfm_results['Tradable_WARN_hat'].shift(1)

    if nontradable_factor is not None:
        dfm_results['NonTradable_Factor'] = nontradable_factor
        dfm_results['NonTradable_WARN_hat'] = nontradable_warn_hat
        dfm_results['d_NonTradable_Factor'] = dfm_results['NonTradable_Factor'] - dfm_results['NonTradable_Factor'].shift(1)
        dfm_results['d_NonTradable_WARN_hat'] = dfm_results['NonTradable_WARN_hat'] - dfm_results['NonTradable_WARN_hat'].shift(1)

    # Merge all data
    var_data_full = df_flows.join(dfm_results).join(sector_aggregates)

    if len(var_data_full.dropna(subset=['ln_find', 'ln_sep', 'd_ln_ur'])) < 12:
        if verbose:
            log(f" SKIP (insufficient data)")
            print("".join(logs), flush=True)
        return [], diag

    # =========================================================================
    # 5. VAR Forecasting
    # =========================================================================
    max_steps = 25
    last_ur = curr_macro['UNRATE'].iloc[-1]

    results = []
    row_ok = excluded_row_mask(var_data_full.index, COVID_START, COVID_END, EXCLUDED_ROW_LAGS)

    for m_name, cols in models.items():
        # Check if all required columns exist
        missing_cols = [c for c in cols if c not in var_data_full.columns]
        if missing_cols:
            diag['models_skipped'] += 1
            continue

        var_data = var_data_full[cols]

        if var_data[row_ok].dropna().shape[0] < 12:
            diag['models_skipped'] += 1
            continue

        fc_df = run_var_forecast(var_data, lags=2, horizon=max_steps, row_ok=row_ok)

        if fc_df is None:
            diag['var_failed'] += 1
            continue

        pred_d_pe = fc_df['d_uspriv'].values
        pred_g = fc_df['ln_find'].values
        pred_s = fc_df['ln_sep'].values

        # UR: SSUR method
        fc_ur_ssur = []
        curr_ur_rec = last_ur / 100

        for h_idx in range(len(fc_df)):
            g_h = np.exp(pred_g[h_idx])
            s_h = np.exp(pred_s[h_idx])

            denom = s_h + g_h
            if denom < 1e-9 or np.isnan(denom):
                next_ur = curr_ur_rec
            else:
                ur_star = s_h / denom
                lam = np.exp(-denom)
                next_ur = (1 - lam) * ur_star + lam * curr_ur_rec

            fc_ur_ssur.append(next_ur * 100)
            curr_ur_rec = next_ur

        # Direct VAR UR forecast
        pred_d_ln_ur = fc_df['d_ln_ur'].values
        fc_ur_var = []
        curr_ln_ur = np.log(last_ur)

        for h_idx in range(len(fc_df)):
            next_ln_ur = curr_ln_ur + pred_d_ln_ur[h_idx]
            fc_ur_var.append(np.exp(next_ln_ur))
            curr_ln_ur = next_ln_ur

        # Store results
        for step_idx, step in enumerate(range(1, max_steps + 1)):
            h = step - 1
            if h in horizons:
                target_date = curr_date + relativedelta(months=h)
                results.append({
                    'origin_date': curr_date,
                    'target_date': target_date,
                    'horizon': h,
                    'model': m_name,
                    'pred_ur': fc_ur_ssur[step_idx],
                    'pred_ur_var': fc_ur_var[step_idx],
                    'pred_d_uspriv': pred_d_pe[step_idx]
                })

    n_models = len(set(r['model'] for r in results))
    if verbose:
        log(f" {n_models} models, {len(results)} forecasts")
        log(f"  Vintage complete in {time.time()-vintage_start:.1f}s")
        print("".join(logs), flush=True)

    return results, diag


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test_mode", action="store_true", help="Run in fast test mode (fewer vintages)")
    parser.add_argument("--subsample", action="store_true", help="Run on a subsample of dates (every 6 months)")
    parser.add_argument("--only_vintage", type=str, help="Run for a single specific vintage (YYYY-MM-DD)")
    parser.add_argument("--n_jobs", type=int, default=4, help="Number of parallel jobs (default: 4)")
    parser.add_argument("--run_label", type=str, default=None,
                        help="Output folder under output/tables/forecasts/ (default: <today>_<mode>)")
    parser.add_argument("--fred_snapshot", type=str, default=None,
                        help="Reuse data/raw/fred/<DATE>/ instead of pulling FRED (default: pull and save under today)")
    args = parser.parse_args()

    mode = "test" if args.test_mode else "subsample" if args.subsample else "single" if args.only_vintage else "full"
    run_label = args.run_label or f"{datetime.now():%Y-%m-%d}_{mode}"
    out_dir = os.path.join(OUTPUT_DIR, run_label)
    os.makedirs(out_dir, exist_ok=True)
    print(f"Writing outputs to {out_dir}")

    print("=" * 80)
    print("Unified Forecasting Exercise: K&L + Sector Extensions")
    print("All factors re-estimated at each vintage (no data leakage)")
    print("=" * 80)

    # 1. Load Data
    df_state, df_sector, df_state_sector = load_warn_data()

    valid_start = df_sector['month'].min()
    print(f"Training sample start date: {valid_start.date()} (Sector data start)")

    df_state = df_state[df_state['month'] >= valid_start]
    df_sector = df_sector[df_sector['month'] >= valid_start]
    df_state_sector = df_state_sector[df_state_sector['month'] >= valid_start]

    snapshot_date = args.fred_snapshot or f"{datetime.now():%Y-%m-%d}"
    df_macro = load_macro_data(valid_start, str(project.data_raw("fred", snapshot_date)),
                               reuse_snapshot=args.fred_snapshot is not None)

    # 2. Define Models
    base_cols = ['ln_find', 'ln_sep', 'd_ln_ur', 'ln_uic', 'd_uspriv']

    models = {
        # Baseline (no WARN)
        'Baseline': base_cols,

        # K&L State DFM (original paper)
        'KL_Factor': base_cols + ['d_KL_Factor'],
        'KL_WARN_hat': base_cols + ['d_KL_WARN_hat'],

        # Simple Aggregate
        'Agg': base_cols + ['d_warn_agg'],

        # K&L + total CES-weighted aggregate: control for adding a second WARN
        # level measure, against which the split models are compared (DEC-005)
        'KL_Agg': base_cols + ['d_KL_WARN_hat', 'd_warn_agg'],

        # =====================================================================
        # Aggregate Goods/Services Split
        # =====================================================================
        'Agg_Goods': base_cols + ['d_warn_goods'],
        'Agg_Services': base_cols + ['d_warn_services'],
        'Agg_Goods_Services': base_cols + ['d_warn_goods', 'd_warn_services'],

        # K&L + Aggregate Goods/Services
        'KL_Agg_Goods': base_cols + ['d_KL_WARN_hat', 'd_warn_goods'],
        'KL_Agg_Services': base_cols + ['d_KL_WARN_hat', 'd_warn_services'],
        'KL_Agg_Goods_Services': base_cols + ['d_KL_WARN_hat', 'd_warn_goods', 'd_warn_services'],

        # =====================================================================
        # Aggregate Tradable/NonTradable Split
        # =====================================================================
        'Agg_Tradable': base_cols + ['d_warn_tradable'],
        'Agg_NonTradable': base_cols + ['d_warn_nontradable'],
        'Agg_Tradable_NonTradable': base_cols + ['d_warn_tradable', 'd_warn_nontradable'],

        # K&L + Aggregate Tradable/NonTradable
        'KL_Agg_Tradable': base_cols + ['d_KL_WARN_hat', 'd_warn_tradable'],
        'KL_Agg_NonTradable': base_cols + ['d_KL_WARN_hat', 'd_warn_nontradable'],
        'KL_Agg_Tradable_NonTradable': base_cols + ['d_KL_WARN_hat', 'd_warn_tradable', 'd_warn_nontradable'],

        # =====================================================================
        # DFM Goods/Services Factors
        # =====================================================================
        'DFM_Goods_Factor': base_cols + ['d_Goods_Factor'],
        'DFM_Services_Factor': base_cols + ['d_Services_Factor'],
        'DFM_Goods_Services_Factor': base_cols + ['d_Goods_Factor', 'd_Services_Factor'],

        'DFM_Goods_WARN': base_cols + ['d_Goods_WARN_hat'],
        'DFM_Services_WARN': base_cols + ['d_Services_WARN_hat'],
        'DFM_Goods_Services_WARN': base_cols + ['d_Goods_WARN_hat', 'd_Services_WARN_hat'],

        # K&L + DFM Goods/Services
        'KL_DFM_Goods': base_cols + ['d_KL_WARN_hat', 'd_Goods_WARN_hat'],
        'KL_DFM_Services': base_cols + ['d_KL_WARN_hat', 'd_Services_WARN_hat'],
        'KL_DFM_Goods_Services': base_cols + ['d_KL_WARN_hat', 'd_Goods_WARN_hat', 'd_Services_WARN_hat'],

        # =====================================================================
        # DFM Tradable/NonTradable Factors
        # =====================================================================
        'DFM_Tradable_Factor': base_cols + ['d_Tradable_Factor'],
        'DFM_NonTradable_Factor': base_cols + ['d_NonTradable_Factor'],
        'DFM_Tradable_NonTradable_Factor': base_cols + ['d_Tradable_Factor', 'd_NonTradable_Factor'],

        'DFM_Tradable_WARN': base_cols + ['d_Tradable_WARN_hat'],
        'DFM_NonTradable_WARN': base_cols + ['d_NonTradable_WARN_hat'],
        'DFM_Tradable_NonTradable_WARN': base_cols + ['d_Tradable_WARN_hat', 'd_NonTradable_WARN_hat'],

        # K&L + DFM Tradable/NonTradable
        'KL_DFM_Tradable': base_cols + ['d_KL_WARN_hat', 'd_Tradable_WARN_hat'],
        'KL_DFM_NonTradable': base_cols + ['d_KL_WARN_hat', 'd_NonTradable_WARN_hat'],
        'KL_DFM_Tradable_NonTradable': base_cols + ['d_KL_WARN_hat', 'd_Tradable_WARN_hat', 'd_NonTradable_WARN_hat'],

        # =====================================================================
        # All Three (K&L + Both Sector Splits)
        # =====================================================================
        'All_Three_Agg_GS': base_cols + ['d_KL_WARN_hat', 'd_warn_goods', 'd_warn_services'],
        'All_Three_Agg_TN': base_cols + ['d_KL_WARN_hat', 'd_warn_tradable', 'd_warn_nontradable'],
        'All_Three_DFM_GS': base_cols + ['d_KL_WARN_hat', 'd_Goods_WARN_hat', 'd_Services_WARN_hat'],
        'All_Three_DFM_TN': base_cols + ['d_KL_WARN_hat', 'd_Tradable_WARN_hat', 'd_NonTradable_WARN_hat'],
    }

    print(f"\nModels defined: {len(models)}")
    for name in models.keys():
        print(f"  - {name}")

    # 3. Forecasting Loop
    if args.only_vintage:
        try:
            target_vintage = pd.to_datetime(args.only_vintage)
            eval_dates = pd.DatetimeIndex([target_vintage])
            print(f"\nRunning for single vintage: {target_vintage.date()}")
        except ValueError:
            print("Error: Invalid date format for --only_vintage. Use YYYY-MM-DD.")
            return
    elif args.test_mode:
        eval_dates = pd.date_range("2009-04-01", "2009-10-01", freq='MS')
    elif args.subsample:
        dates_pre = pd.date_range("2008-01-01", "2017-12-01", freq='6MS')
        dates_post = pd.date_range("2022-04-01", "2025-11-01", freq='6MS')
        eval_dates = dates_pre.union(dates_post)
    else:
        dates_pre = pd.date_range("2008-01-01", "2017-12-01", freq='MS')
        dates_post = pd.date_range("2022-04-01", "2025-11-01", freq='MS')
        eval_dates = dates_pre.union(dates_post)

    horizons = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 18, 24]

    print(f"\nStarting forecasts for {len(eval_dates)} vintages...")
    print(f"Horizons: {horizons}")

    total_vintages = len(eval_dates)

    results_lists = Parallel(n_jobs=args.n_jobs, verbose=0)(
        delayed(process_vintage)(
            curr_date, df_state, df_sector, df_state_sector, df_macro, horizons, models,
            i+1, total_vintages, args.test_mode
        ) for i, curr_date in enumerate(eval_dates)
    )

    results_list = [item for sublist, _ in results_lists for item in sublist]
    df_diag = pd.DataFrame([diag for _, diag in results_lists])
    df_diag.to_csv(os.path.join(out_dir, "run_diagnostics.csv"), index=False)
    print("\nFailure counts over all vintages (sa_failed, dfm_failed, var_failed, models_skipped):")
    print(df_diag[['sa_failed', 'dfm_failed', 'var_failed', 'models_skipped']].sum().to_dict())

    # 4. Evaluation
    if not results_list:
        print("No forecasts generated.")
        return

    df_res = pd.DataFrame(results_list)

    # Join Actuals
    df_macro_eval = df_macro[['UNRATE', 'USPRIV']].copy()
    df_macro_eval = df_macro_eval[df_macro_eval.index >= valid_start]
    df_macro_eval['act_d_uspriv'] = df_macro_eval['USPRIV'].diff()
    df_macro_eval.columns = ['act_ur', 'act_uspriv', 'act_d_uspriv']

    df_eval = df_res.merge(df_macro_eval, left_on='target_date', right_index=True, how='left')

    df_eval['error_ur'] = df_eval['pred_ur'] - df_eval['act_ur']
    df_eval['error_ur_var'] = df_eval['pred_ur_var'] - df_eval['act_ur']
    df_eval['error_d_uspriv'] = df_eval['pred_d_uspriv'] - df_eval['act_d_uspriv']

    # Save forecast errors
    output_file = os.path.join(out_dir, "forecast_errors.csv")

    if args.only_vintage and os.path.exists(output_file):
        print(f"\nAppending results for {args.only_vintage} to existing file...")
        df_existing = pd.read_csv(output_file)
        df_existing['origin_date'] = pd.to_datetime(df_existing['origin_date'])
        vintage_date = pd.to_datetime(args.only_vintage)
        df_existing = df_existing[df_existing['origin_date'] != vintage_date]
        df_final = pd.concat([df_existing, df_eval], ignore_index=True)
        df_final.to_csv(output_file, index=False)
        print(f"Updated {output_file}")
    else:
        df_eval.to_csv(output_file, index=False)
        print(f"\nSaved forecast errors to {output_file}")

    # Calculate RMSPE
    metrics = df_eval.groupby(['model', 'horizon']).agg({
        'error_ur': lambda x: np.sqrt(np.mean(x**2)),
        'error_ur_var': lambda x: np.sqrt(np.mean(x**2)),
        'error_d_uspriv': lambda x: np.sqrt(np.mean(x**2))
    }).rename(columns={'error_ur': 'RMSPE_UR', 'error_ur_var': 'RMSPE_UR_VAR', 'error_d_uspriv': 'RMSPE_D_USPRIV'})

    metrics.to_csv(os.path.join(out_dir, "metrics.csv"))

    # Table 4 Replication (Ratios relative to Baseline)
    rmse_ur = metrics['RMSPE_UR'].unstack(level=0)

    if 'Baseline' in rmse_ur.columns:
        baseline = rmse_ur['Baseline']
        ratios = rmse_ur.div(baseline, axis=0).T

        print("\n" + "=" * 80)
        print("Relative RMSPE (Unemployment Rate)")
        print("=" * 80)
        print(ratios.round(3))
        ratios.to_csv(os.path.join(out_dir, "table4_replication.csv"))
    else:
        print("Baseline model missing, cannot compute ratios.")

    print(f"\nResults saved to {out_dir}")


if __name__ == '__main__':
    main()
