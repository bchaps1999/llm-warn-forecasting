# -*- coding: utf-8 -*-
"""
Forecasting Exercise: DFM with Tradable/Non-Tradable Sector Decomposition

Extension of K&L (2023) using DFM-based sector factors instead of simple aggregates.
All factors (tradable, non-tradable, K&L aggregate) are re-estimated at each vintage
using only data available up to T-1, ensuring no data leakage.
"""

import os
import sys
import argparse
import pandas as pd
import numpy as np
import time
from datetime import datetime
from dateutil.relativedelta import relativedelta
from fredapi import Fred
from statsmodels.tsa.api import VAR
import warnings
try:
    from joblib import Parallel, delayed
    JOBLIB_AVAILABLE = True
except ImportError:
    JOBLIB_AVAILABLE = False

# Suppress warnings
warnings.filterwarnings("ignore")

# Add path to replication modules
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, '../../'))
sys.path.append(os.path.join(project_root, 'code/analysis/dfm'))

try:
    from modules.seasonal_module import sa_func
    from modules.dfm_em_module import make_guess, em_func
except ImportError:
    print("Error: Could not import replication modules. Ensure code/dfm/modules exists.")
    sys.exit(1)

# Configuration
from dotenv import load_dotenv

load_dotenv()
FRED_API_KEY = os.getenv("FRED_API_KEY")
if not FRED_API_KEY:
    print("Warning: FRED_API_KEY not found in environment variables.")

INPUT_DIR = os.path.join(project_root, "results/build/aggregate")
OUTPUT_DIR = os.path.join(project_root, "results/analysis/forecasts")

STATE_INPUT_FILE = os.path.join(INPUT_DIR, "warn_state_month.csv")
SECTOR_INPUT_FILE = os.path.join(INPUT_DIR, "warn_sector_month.csv")

# State name to abbreviation mapping
US_STATE_ABBREV = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
    'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
    'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ',
    'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH',
    'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC',
    'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT',
    'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY',
    'District of Columbia': 'DC'
}

# K&L (2023) use 28 states in their DFM estimation
KL_STATES = [
    'CT', 'NJ', 'NY', 'PA',  # Northeast
    'IA', 'IL', 'IN', 'KS', 'MI', 'MN', 'MO', 'OH', 'WI',  # Midwest
    'AL', 'FL', 'LA', 'MD', 'MS', 'NC', 'SC', 'TN', 'TX', 'VA',  # South
    'AZ', 'CA', 'CO', 'OR', 'WA'  # West
]
EXCLUDED_STATES = [s for s in US_STATE_ABBREV.values() if s not in KL_STATES]

# Sector Classification
TRADABLE = ['Manufacturing', 'Mining and Logging', 'Information', 'Financial Activities']
NON_TRADABLE = [
    'Leisure and Hospitality', 'Construction', 'Private Education and Health Services',
    'Government', 'Professional and Business Services', 'Trade, Transportation, and Utilities',
    'Other Services'
]


def load_warn_data():
    """Load raw WARN data."""
    print("Loading WARN data...")
    df_state = pd.read_csv(STATE_INPUT_FILE)
    df_sector = pd.read_csv(SECTOR_INPUT_FILE)
    
    df_state['month'] = pd.to_datetime(df_state['month'])
    df_sector['month'] = pd.to_datetime(df_sector['month'])
    
    df_state['state_abbr'] = df_state['state'].map(US_STATE_ABBREV)
    
    return df_state, df_sector


def load_macro_data(start_date):
    """Load macro data from FRED."""
    fred = Fred(api_key=FRED_API_KEY)
    
    series_ids = {
        'UNRATE': 'UNRATE',
        'UEMPLT5': 'UEMPLT5',
        'CLF16OV': 'CLF16OV',
        'USPRIV': 'USPRIV'
    }
    
    data = {}
    for name, sid in series_ids.items():
        try:
            s = fred.get_series(sid, observation_start=start_date)
            data[name] = s
        except Exception as e:
            print(f"Error fetching {sid}: {e}")
            
    df = pd.DataFrame(data)
    
    # ICSA is weekly, resample to monthly mean
    icsa = fred.get_series('ICSA', observation_start=start_date)
    icsa_monthly = icsa.resample('MS').mean()
    df['ICSA'] = icsa_monthly
    
    df = df.resample('MS').first()
    df['ICSA'] = icsa_monthly.reindex(df.index)
    
    return df.dropna()


def seasonal_adjust_series(series_data, name="Series", nloop=10000, thresh=1e-3):
    """Seasonal adjust a series using K&L methodology."""
    if len(series_data) < 12:
        return series_data
    try:
        sa_data = sa_func(series_data, loopmax=nloop, crit=thresh, str_name=name)
        return sa_data
    except Exception as e:
        return series_data


def seasonal_adjust_warn(series, test_mode=False):
    """Seasonal adjust a WARN series."""
    nloop = 100 if test_mode else 20000
    thresh = 0.1 if test_mode else 1e-3
    
    series = series.sort_index()
    data_np = series.values.reshape(-1, 1)
    sa_data_np = seasonal_adjust_series(data_np, str(series.name), nloop, thresh)
    
    return pd.Series(sa_data_np.flatten(), index=series.index, name=series.name)


def estimate_dfm_factor(df_sa, exclude_states=None, test_mode=False, detrend=True):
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
        # print(f"DFM Estimation failed: {e}")
        return None, None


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
    
    df['ln_find'] = np.log(df['find_rate'])
    df['ln_sep'] = np.log(df['sep_rate'])
    df['d_ln_ur'] = np.log(df['UNRATE']) - np.log(df['UNRATE'].shift(1))
    df['ln_uic'] = np.log(df['ICSA'])
    df['d_uspriv'] = df['USPRIV'] - df['USPRIV'].shift(1)
    
    return df.dropna()


def run_var_forecast(data, lags=2, horizon=12):
    """Run VAR forecast."""
    std = data.std()
    valid_cols = std[std > 1e-6].index
    if len(valid_cols) < 2:
        return None
    
    data_subset = data[valid_cols]
    
    try:
        model = VAR(data_subset)
        results = model.fit(lags)
        lag_order = results.k_ar
        forecast = results.forecast(data_subset.values[-lag_order:], steps=horizon)
        return pd.DataFrame(forecast, columns=valid_cols)
    except Exception as e:
        return None


def process_vintage(curr_date, df_state, df_sector, df_macro, horizons, models, 
                   vintage_idx, total_vintages, test_mode=False, verbose=True):
    """
    Process a single forecasting vintage using DFM sector decomposition.
    All factors are re-estimated using only data up to T-1.
    """
    import time
    vintage_start = time.time()
    
    # Log buffer
    logs = []
    def log(msg, end="\n"):
        logs.append(msg + end)

    if verbose:
        log(f"\n[{vintage_idx}/{total_vintages}] Processing {curr_date.date()}...")
    
    est_date = curr_date - relativedelta(months=1)
    
    # Filter data up to estimation date
    curr_state = df_state[df_state['month'] <= est_date].copy()
    curr_sector = df_sector[df_sector['month'] <= est_date].copy()
    curr_macro = df_macro[df_macro.index <= est_date].copy()
    
    # Remove COVID period from training
    covid_start = pd.Timestamp('2020-01-01')
    covid_end = pd.Timestamp('2021-12-31')
    curr_state = curr_state[(curr_state['month'] < covid_start) | (curr_state['month'] > covid_end)]
    curr_sector = curr_sector[(curr_sector['month'] < covid_start) | (curr_sector['month'] > covid_end)]
    curr_macro = curr_macro[(curr_macro.index < covid_start) | (curr_macro.index > covid_end)]
    
    if verbose:
        log(f"  Data: {len(curr_state)} state obs, {len(curr_sector)} sector obs, {len(curr_macro)} macro obs")
    
    if len(curr_macro) < 30:
        if verbose:
            log(f"  SKIP: Insufficient macro data")
            print("".join(logs), flush=True)
        return []
    
    min_history_months = 36
    
    # =========================================================================
    # 1. K&L DFM: State-level (same as original forecasting_exercise.py)
    # =========================================================================
    if verbose:
        log(f"  [1/3] K&L State DFM: SA {len(KL_STATES)} states...", end="")
    sa_start = time.time()
    sa_state_data = {}
    for state_abbr in curr_state['state_abbr'].unique():
        if state_abbr in EXCLUDED_STATES or pd.isna(state_abbr):
            continue
        
        s_data = curr_state[curr_state['state_abbr'] == state_abbr].set_index('month')['layoffs_announced']
        s_data_observed = s_data.dropna()
        
        if len(s_data_observed) < 12:
            continue
        
        try:
            sa_vals = seasonal_adjust_warn(s_data_observed, test_mode=test_mode)
            sa_state_data[state_abbr] = sa_vals
        except Exception:
            continue
    
    # Filter states with sufficient history
    states_to_keep = []
    for state, series in sa_state_data.items():
        start = series.dropna().index.min()
        history_length = (est_date - start).days / 30.0
        if history_length >= min_history_months:
            states_to_keep.append(state)
    
    if verbose:
        log(f" SA done ({time.time()-sa_start:.1f}s), {len(states_to_keep)} valid states")
    
    # Estimate K&L DFM
    kl_warn_hat, kl_factor = None, None
    if len(states_to_keep) >= 5:
        if verbose:
            log(f"       Estimating K&L DFM...", end="")
        dfm_start = time.time()
        df_state_sa = pd.DataFrame({s: sa_state_data[s] for s in states_to_keep})
        kl_warn_hat, kl_factor = estimate_dfm_factor(df_state_sa, test_mode=test_mode, detrend=False)
        status = "OK" if kl_factor is not None else "FAILED"
        if verbose:
            log(f" {status} ({time.time()-dfm_start:.1f}s)")
    else:
        if verbose:
            log(f"       K&L DFM: SKIP (only {len(states_to_keep)} states)")
    
    # =========================================================================
    # 2. Sector DFMs: Tradable and Non-Tradable
    # =========================================================================
    if verbose:
        log(f"  [2/3] Sector DFMs: SA sectors...", end="")
    sa_start = time.time()
    # SA sector data
    sa_sector_data = {}
    for sector in curr_sector['sector'].unique():
        s_data = curr_sector[curr_sector['sector'] == sector].set_index('month')['observed_layoffs']
        s_data_observed = s_data.dropna()
        
        if len(s_data_observed) < 12:
            continue
        
        try:
            sa_vals = seasonal_adjust_warn(s_data_observed, test_mode=test_mode)
            sa_sector_data[sector] = sa_vals
        except Exception:
            continue
    
    if verbose:
        log(f" SA done ({time.time()-sa_start:.1f}s), {len(sa_sector_data)} sectors")
    
    # Tradable DFM
    tradable_sectors = [s for s in TRADABLE if s in sa_sector_data]
    tradable_warn_hat, tradable_factor = None, None
    if len(tradable_sectors) >= 2:
        if verbose:
            log(f"       Tradable DFM ({len(tradable_sectors)} sectors)...", end="")
        dfm_start = time.time()
        df_tradable = pd.DataFrame({s: sa_sector_data[s] for s in tradable_sectors})
        tradable_warn_hat, tradable_factor = estimate_dfm_factor(df_tradable, test_mode=test_mode, detrend=True)
        status = "OK" if tradable_factor is not None else "FAILED"
        if verbose:
            log(f" {status} ({time.time()-dfm_start:.1f}s)")
    else:
        if verbose:
            log(f"       Tradable DFM: SKIP (only {len(tradable_sectors)} sectors)")
    
    # Non-tradable DFM
    nontradable_sectors = [s for s in NON_TRADABLE if s in sa_sector_data]
    nontradable_warn_hat, nontradable_factor = None, None
    if len(nontradable_sectors) >= 3:
        if verbose:
            log(f"       Non-tradable DFM ({len(nontradable_sectors)} sectors)...", end="")
        dfm_start = time.time()
        df_nontradable = pd.DataFrame({s: sa_sector_data[s] for s in nontradable_sectors})
        nontradable_warn_hat, nontradable_factor = estimate_dfm_factor(df_nontradable, test_mode=test_mode, detrend=True)
        status = "OK" if nontradable_factor is not None else "FAILED"
        if verbose:
            log(f" {status} ({time.time()-dfm_start:.1f}s)")
    else:
        if verbose:
            log(f"       Non-tradable DFM: SKIP (only {len(nontradable_sectors)} sectors)")
    
    # Skip if we don't have at least one sector DFM
    if tradable_factor is None and nontradable_factor is None:
        if verbose:
            log(f"  SKIP: No sector DFMs estimated")
            print("".join(logs), flush=True)
        return []
    
    # =========================================================================
    # 3. Prepare VAR Data
    # =========================================================================
    if verbose:
        log(f"  [3/3] VAR forecasting...", end="")
    var_start = time.time()
    
    df_flows = calc_labor_flows(curr_macro)
    
    # Combine DFM results
    dfm_results = pd.DataFrame(index=df_flows.index)
    
    if tradable_factor is not None:
        dfm_results['Tradable_Factor'] = tradable_factor
        dfm_results['Tradable_WARN_hat'] = tradable_warn_hat
    if nontradable_factor is not None:
        dfm_results['NonTradable_Factor'] = nontradable_factor
        dfm_results['NonTradable_WARN_hat'] = nontradable_warn_hat
    if kl_factor is not None:
        dfm_results['KL_Factor'] = kl_factor
        dfm_results['KL_WARN_hat'] = kl_warn_hat
    
    # Calculate differences
    for col in dfm_results.columns:
        dfm_results[f'd_{col}'] = dfm_results[col] - dfm_results[col].shift(1)
    
    var_data_full = df_flows.join(dfm_results)
    
    if len(var_data_full.dropna()) < 12:
        return []
    
    # =========================================================================
    # 4. VAR Forecasting
    # =========================================================================
    max_steps = 25
    last_ur = curr_macro['UNRATE'].iloc[-1]
    
    results = []
    
    for m_name, cols in models.items():
        # Check if all required columns exist
        missing_cols = [c for c in cols if c not in var_data_full.columns]
        if missing_cols:
            continue
        
        var_data = var_data_full[cols].dropna()
        
        if len(var_data) < 12:
            continue
        
        fc_df = run_var_forecast(var_data, lags=2, horizon=max_steps)
        
        if fc_df is None:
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
    
    n_models = len([m for m in models if not any(c not in var_data_full.columns for c in models[m])])
    if verbose:
        log(f" {n_models} models, {len(results)} forecasts ({time.time()-var_start:.1f}s)")
        log(f"  Vintage complete in {time.time()-vintage_start:.1f}s")
        print("".join(logs), flush=True)
    
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test_mode", action="store_true", help="Run in fast test mode")
    parser.add_argument("--subsample", action="store_true", help="Run on subsample (every 6 months)")
    parser.add_argument("--only_vintage", type=str, help="Run for a single vintage (YYYY-MM-DD)")
    parser.add_argument("--n_jobs", type=int, default=1, help="Number of parallel jobs (default: 1)")
    args = parser.parse_args()
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    print("=" * 80)
    print("Forecasting Exercise: DFM with Tradable/Non-Tradable Sector Decomposition")
    print("All factors re-estimated at each vintage (no data leakage)")
    if args.n_jobs > 1:
        print(f"Parallel execution with {args.n_jobs} jobs")
    print("=" * 80)
    
    # Load data
    df_state, df_sector = load_warn_data()
    
    valid_start = max(df_state['month'].min(), df_sector['month'].min())
    print(f"Training sample start date: {valid_start.date()}")
    
    print("\nLoading macro data...")
    df_macro = load_macro_data(valid_start)
    
    # Define models
    base_cols = ['ln_find', 'ln_sep', 'd_ln_ur', 'ln_uic', 'd_uspriv']
    models = {
        'Baseline': base_cols,
        'Tradable_Factor': base_cols + ['d_Tradable_Factor'],
        'NonTradable_Factor': base_cols + ['d_NonTradable_Factor'],
        'Both_Factors': base_cols + ['d_Tradable_Factor', 'd_NonTradable_Factor'],
        'Tradable_WARN_hat': base_cols + ['d_Tradable_WARN_hat'],
        'NonTradable_WARN_hat': base_cols + ['d_NonTradable_WARN_hat'],
        'Both_WARN_hat': base_cols + ['d_Tradable_WARN_hat', 'd_NonTradable_WARN_hat'],
        'KL_Factor': base_cols + ['d_KL_Factor'],
        'KL_WARN_hat': base_cols + ['d_KL_WARN_hat'],
        'KL_Tradable_Factor': base_cols + ['d_KL_Factor', 'd_Tradable_Factor'],
        'KL_Tradable_WARN_hat': base_cols + ['d_KL_WARN_hat', 'd_Tradable_WARN_hat'],
        'All_Three_Factors': base_cols + ['d_Tradable_Factor', 'd_NonTradable_Factor', 'd_KL_Factor'],
        'All_Three_WARN_hat': base_cols + ['d_Tradable_WARN_hat', 'd_NonTradable_WARN_hat', 'd_KL_WARN_hat'],
    }
    
    # Evaluation dates
    if args.only_vintage:
        try:
            target_vintage = pd.to_datetime(args.only_vintage)
            eval_dates = pd.DatetimeIndex([target_vintage])
            print(f"\nRunning for single vintage: {target_vintage.date()}")
        except ValueError:
            print("Error: Invalid date format. Use YYYY-MM-DD.")
            return
    elif args.test_mode:
        eval_dates = pd.date_range("2009-04-01", "2009-10-01", freq='MS')
    elif args.subsample:
        dates_pre = pd.date_range("2008-01-01", "2017-12-01", freq='6MS')
        dates_post = pd.date_range("2022-01-01", "2025-11-01", freq='6MS')
        eval_dates = dates_pre.union(dates_post)
    else:
        dates_pre = pd.date_range("2008-01-01", "2017-12-01", freq='MS')
        dates_post = pd.date_range("2022-01-01", "2025-11-01", freq='MS')
        eval_dates = dates_pre.union(dates_post)
    
    horizons = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 18, 24]
    
    print(f"\nStarting forecasts for {len(eval_dates)} vintages...")
    print(f"Horizons: {horizons}")
    print(f"Models: {list(models.keys())}")
    
    total_vintages = len(eval_dates)
    results_list = []
    
    if args.n_jobs > 1 and JOBLIB_AVAILABLE:
        print(f"Running parallel execution with {args.n_jobs} workers...")
        results_list_nested = Parallel(n_jobs=args.n_jobs, verbose=0)(
            delayed(process_vintage)(
                curr_date, df_state, df_sector, df_macro, horizons, models,
                i+1, total_vintages, args.test_mode, verbose=True
            ) for i, curr_date in enumerate(eval_dates)
        )
        results_list = [item for sublist in results_list_nested for item in sublist]
    else:
        if args.n_jobs > 1 and not JOBLIB_AVAILABLE:
            print("Warning: joblib not installed. Falling back to sequential execution.")
            
        for i, curr_date in enumerate(eval_dates):
            vintage_results = process_vintage(
                curr_date, df_state, df_sector, df_macro, horizons, models,
                i+1, total_vintages, args.test_mode, verbose=True
            )
            results_list.extend(vintage_results)
    
    # Evaluation
    if not results_list:
        print("No forecasts generated.")
        return
    
    df_res = pd.DataFrame(results_list)
    
    # Join actuals
    df_macro_eval = df_macro[['UNRATE', 'USPRIV']].copy()
    df_macro_eval['act_d_uspriv'] = df_macro_eval['USPRIV'].diff()
    df_macro_eval.columns = ['act_ur', 'act_uspriv', 'act_d_uspriv']
    
    df_eval = df_res.merge(df_macro_eval, left_on='target_date', right_index=True, how='left')
    
    df_eval['error_ur'] = df_eval['pred_ur'] - df_eval['act_ur']
    df_eval['error_ur_var'] = df_eval['pred_ur_var'] - df_eval['act_ur']
    df_eval['error_d_uspriv'] = df_eval['pred_d_uspriv'] - df_eval['act_d_uspriv']
    
    # Save
    output_file = os.path.join(OUTPUT_DIR, "forecast_errors_dfm_sectors.csv")
    
    if args.only_vintage and os.path.exists(output_file):
        print(f"\nAppending results for {args.only_vintage}...")
        df_existing = pd.read_csv(output_file)
        df_existing['origin_date'] = pd.to_datetime(df_existing['origin_date'])
        vintage_date = pd.to_datetime(args.only_vintage)
        df_existing = df_existing[df_existing['origin_date'] != vintage_date]
        df_final = pd.concat([df_existing, df_eval], ignore_index=True)
        df_final.to_csv(output_file, index=False)
    else:
        df_eval.to_csv(output_file, index=False)
    
    print(f"\nSaved forecast errors to {output_file}")
    
    # Calculate RMSPE
    metrics = df_eval.groupby(['model', 'horizon']).agg({
        'error_ur': lambda x: np.sqrt(np.mean(x**2)),
        'error_ur_var': lambda x: np.sqrt(np.mean(x**2)),
        'error_d_uspriv': lambda x: np.sqrt(np.mean(x**2))
    }).rename(columns={'error_ur': 'RMSPE_UR', 'error_ur_var': 'RMSPE_UR_VAR', 'error_d_uspriv': 'RMSPE_D_USPRIV'})
    
    metrics.to_csv(os.path.join(OUTPUT_DIR, "metrics_dfm_sectors.csv"))
    
    # Relative RMSPE
    rmse_ur = metrics['RMSPE_UR'].unstack(level=0)
    
    if 'Baseline' in rmse_ur.columns:
        baseline = rmse_ur['Baseline']
        ratios = rmse_ur.div(baseline, axis=0).T
        
        print("\n" + "=" * 80)
        print("Relative RMSPE (Unemployment Rate) - DFM Tradable/Non-Tradable Sectors")
        print("=" * 80)
        print(ratios.round(3))
        
        ratios.to_csv(os.path.join(OUTPUT_DIR, "table_relative_rmspe_dfm_sectors.csv"))
        print(f"\nResults saved to {OUTPUT_DIR}")
    else:
        print("Baseline model missing, cannot compute ratios.")


if __name__ == '__main__':
    main()
