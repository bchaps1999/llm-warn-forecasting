# -*- coding: utf-8 -*-
"""
Forecasting Exercise: Replicating K&L (2023) and Extending with Sector Data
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
from sklearn.decomposition import PCA
import warnings
from joblib import Parallel, delayed
from visualize_forecast import plot_forecast_trajectories

# Suppress warnings
warnings.filterwarnings("ignore")

# Add path to replication modules
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, '../../'))
sys.path.append(os.path.join(project_root, 'code/analysis/dfm'))

try:
    from modules.seasonal_module import sa_func
    from modules.dfm_em_module import make_autocov, make_guess, em_func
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
STATE_SECTOR_INPUT_FILE = os.path.join(INPUT_DIR, "warn_state_sector_month.csv")

# State Mapping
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
# Using a whitelist to match their sample exactly
KL_STATES = [
    # Northeast
    'CT', 'NJ', 'NY', 'PA',
    # Midwest
    'IA', 'IL', 'IN', 'KS', 'MI', 'MN', 'MO', 'OH', 'WI',
    # South
    'AL', 'FL', 'LA', 'MD', 'MS', 'NC', 'SC', 'TN', 'TX', 'VA',
    # West
    'AZ', 'CA', 'CO', 'OR', 'WA'
]

# For backwards compatibility, also define excluded states
EXCLUDED_STATES = [s for s in US_STATE_ABBREV.values() if s not in KL_STATES]

# Goods sectors for separate DFM estimation
# Goods sectors for separate DFM estimation
GOODS_SECTORS = ['Construction', 'Manufacturing', 'Mining and Logging']

# Service sectors for separate DFM estimation
SERVICE_SECTORS = [
    'Financial Activities', 'Government', 'Information',
    'Leisure and Hospitality', 'Other Services',
    'Private Education and Health Services',
    'Professional and Business Services',
    'Trade, Transportation, and Utilities'
]

def load_warn_data():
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

def load_macro_data(start_date):
    print("Loading Macro data from FRED...")
    fred = Fred(api_key=FRED_API_KEY)
    
    series_ids = {
        'UNRATE': 'UNRATE',
        'UEMPLT5': 'UEMPLT5',
        'CLF16OV': 'CLF16OV',
        'CLF16OV': 'CLF16OV',
        'USPRIV': 'USPRIV',
        'ICSA': 'ICSA'
    }
    
    data = {}
    for name, sid in series_ids.items():
        try:
            s = fred.get_series(sid, observation_start=start_date)
            data[name] = s
        except Exception as e:
            print(f"Error fetching {sid}: {e}")
            
    df = pd.DataFrame(data)
    
    # Fetch ICSA separately and resample to monthly mean
    icsa = fred.get_series('ICSA', observation_start=start_date)
    icsa_monthly = icsa.resample('MS').mean()
    df['ICSA'] = icsa_monthly
    
    # Forward fill or align
    df = df.resample('MS').first() # Other series are monthly
    df['ICSA'] = icsa_monthly.reindex(df.index)
    
    return df.dropna()

def seasonal_adjust_series(series_data, name="Series", nloop=10000, thresh=1e-3):
    # series_data: numpy array (T, 1)
    # Returns: sa_data (T, 1)
    
    # Handle short series
    if len(series_data) < 12:
        return series_data
        
    try:
        sa_data = sa_func(series_data, loopmax=nloop, crit=thresh, str_name=name)
        return sa_data
    except Exception as e:
        # print(f"SA failed for {name}: {e}")
        return series_data

def seasonal_adjust_warn(series, test_mode=False):
    # series: pandas Series with DatetimeIndex
    # Returns: pandas Series with seasonally adjusted data
    
    nloop = 100 if test_mode else 20000
    thresh = 0.1 if test_mode else 1e-3
    
    # Ensure series is sorted by index
    series = series.sort_index()
    
    # Convert to numpy array for sa_func
    data_np = series.values.reshape(-1, 1)
    
    sa_data_np = seasonal_adjust_series(data_np, series.name, nloop, thresh)
    
    return pd.Series(sa_data_np.flatten(), index=series.index, name=series.name)

def run_seasonal_adjustment(df_state, df_sector, test_mode=False):
    # Pivot state data
    df_state_wide = df_state.pivot(index='month', columns='state_abbr', values='layoffs_announced').fillna(0)
    
    # Pivot sector data
    # Use implied_national_layoffs to account for non-reporting states
    
    df_sector_wide = df_sector.pivot(index='month', columns='sector', values='implied_national_layoffs').fillna(0)
    
    # SA Parameters
    nloop = 100 if test_mode else 20000
    thresh = 0.1 if test_mode else 1e-3
    
    # SA State Data
    df_state_sa = pd.DataFrame(index=df_state_wide.index)
    for col in df_state_wide.columns:
        # print(f"SA State: {col}")
        data = df_state_wide[[col]].to_numpy()
        sa = seasonal_adjust_series(data, col, nloop, thresh)
        df_state_sa[col] = sa.flatten()
        
    # SA Sector Data
    df_sector_sa = pd.DataFrame(index=df_sector_wide.index)
    for col in df_sector_wide.columns:
        # print(f"SA Sector: {col}")
        data = df_sector_wide[[col]].to_numpy()
        sa = seasonal_adjust_series(data, col, nloop, thresh)
        df_sector_sa[col] = sa.flatten()
        
    return df_state_sa, df_sector_sa

def estimate_dfm_factor(df_state_sa, test_mode=False, detrend=False):
    # Filter states
    cols_to_keep = [c for c in df_state_sa.columns if c not in EXCLUDED_STATES]
    X_df = df_state_sa[cols_to_keep]
    
    # Filter out columns with insufficient data or zero variance
    # This prevents "invalid value encountered in divide" in make_guess
    valid_cols = []
    for col in X_df.columns:
        # Replicate DFM logic for valid values
        series = X_df[col].copy()
        series[series < 1] = np.nan
        valid_vals = series.dropna()
        
        if len(valid_vals) < 2:
            # print(f"Dropping {col}: Not enough valid obs ({len(valid_vals)})")
            continue
            
        # Check for zero variance in logs (since DFM uses logs)
        # If all values are the same, variance is 0
        if valid_vals.nunique() <= 1:
             # print(f"Dropping {col}: Zero variance")
             continue
             
        valid_cols.append(col)
        
    X_df = X_df[valid_cols]
    
    nsample, nvars = X_df.shape
    X = X_df.to_numpy()
    
    # Selection matrices (handle zeros/missing)
    # K&L: set < 1 to NaN
    X_nan = X.copy()
    X_nan[X_nan < 1] = np.nan
    
    W = np.zeros((nvars, nvars, nsample))
    for jj in range(nsample):
        W[:, :, jj] = np.diag(~np.isnan(X_nan[jj, :]))
        
    # Log
    X_log = np.log(X_nan)
    
    if detrend:
        # Detrending logic
        t = np.arange(nsample)
        for i in range(nvars):
            mask = ~np.isnan(X_log[:, i])
            if mask.sum() > 2:
                # Calculate original mean
                original_mean = np.mean(X_log[mask, i])
                
                # Linear fit
                coeffs = np.polyfit(t[mask], X_log[mask, i], 1)
                trend = np.polyval(coeffs, t)
                
                # Subtract trend and add back mean
                X_log[:, i] = X_log[:, i] - trend + original_mean

    # Parameters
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
        tmp = np.zeros((nvars, 1))
        for jj in range(nsample):
            tmp[:, 0] = np.multiply(np.sqrt(Var[:, 0]), (Lhat[:, 0]*Fhat[0, jj+1]))
            warn_hat[jj, 0] = np.sum(np.exp(Avg + tmp))

        # Return both WARN_hat and Factor
        # Fhat has shape (nlags, nsample+1). We want the first factor, aligned with sample.
        # Fhat indices: 0 is initial state, 1..nsample are time steps.
        factor_series = pd.Series(Fhat[0, 1:].flatten(), index=X_df.index)
        warn_hat_series = pd.Series(warn_hat.flatten(), index=X_df.index)

        return warn_hat_series, factor_series
        
    except Exception as e:
        print(f"DFM Estimation failed: {e}")
        return None, None


def aggregate_goods_services(df_sector_sa):
    """
    Aggregate sectors into goods-producing vs service-producing super-sectors.

    Goods-producing: Construction, Manufacturing, Mining and Logging
    Service-producing: All other sectors

    Returns: DataFrame with d_warn_goods, d_warn_services columns
    """
    # Define sector categorization based on standard industry classification
    GOODS_SECTORS = ['Construction', 'Manufacturing', 'Mining and Logging']
    SERVICE_SECTORS = [
        'Financial Activities', 'Government', 'Information',
        'Leisure and Hospitality', 'Other Services',
        'Private Education and Health Services',
        'Professional and Business Services',
        'Trade, Transportation, and Utilities'
    ]

    # Get available sectors in the data
    available_goods = [s for s in GOODS_SECTORS if s in df_sector_sa.columns]
    available_services = [s for s in SERVICE_SECTORS if s in df_sector_sa.columns]

    if not available_goods or not available_services:
        return None

    # Aggregate
    warn_goods = df_sector_sa[available_goods].sum(axis=1)
    warn_services = df_sector_sa[available_services].sum(axis=1)

    # Take differences (changes)
    d_warn_goods = warn_goods - warn_goods.shift(1)
    d_warn_services = warn_services - warn_services.shift(1)

    return pd.DataFrame({
        'd_warn_goods': d_warn_goods,
        'd_warn_services': d_warn_services
    }, index=df_sector_sa.index)


def calc_labor_flows(df_macro):
    # Shimer/Barnichon logic
    # U_short = UEMPLT5 * 1.1549
    # Unemployed = (UNRATE / 100) * CLF16OV
    # Employed = CLF16OV - Unemployed
    # F_prob = 1 - (Unemployed - U_short) / U_lag
    # find_rate = -log(1 - F_prob)
    # sep_rate = U_short / (Employed * (1 - 0.5 * F_prob))
    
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

def run_var_forecast(data, lags=2, horizon=12):
    # data: DataFrame with endogenous variables
    # Returns: forecast array (horizon, n_vars)
    
    # Check for constant columns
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
        
        # Return as DataFrame with correct column names
        return pd.DataFrame(forecast, columns=valid_cols)
    except Exception as e:
        # print(f"VAR failed: {e}")
        return None


def process_vintage(curr_date, df_state, df_sector, df_state_sector, df_macro, horizons, models, vintage_idx, total_vintages, test_mode=False):
    """
    Process a single forecasting vintage (date).
    """
    print(f"[{vintage_idx}/{total_vintages}] Processing {curr_date.date()}...", flush=True)

    # Subset Data (Pseudo Real-Time)
    # Strict Real-Time: At time T (curr_date), we only have data up to T-1 for estimation.
    # We estimate on T-1, then forecast Step 1 (T), Step 2 (T+1), etc.

    # Data for estimation (up to T-1)
    est_date = curr_date - relativedelta(months=1)

    # Exclude COVID period (2020-2021) from training data to avoid bias from extreme outliers
    # For forecasts made in 2022+, we skip over 2020-2021 in the training sample
    curr_state = df_state[df_state['month'] <= est_date]
    curr_sector = df_sector[df_sector['month'] <= est_date]
    curr_state_sector = df_state_sector[df_state_sector['month'] <= est_date]
    curr_macro = df_macro[df_macro.index <= est_date]

    # Remove COVID period from training data
    covid_start = pd.Timestamp('2020-01-01')
    covid_end = pd.Timestamp('2021-12-31')
    curr_state = curr_state[(curr_state['month'] < covid_start) | (curr_state['month'] > covid_end)]
    curr_sector = curr_sector[(curr_sector['month'] < covid_start) | (curr_sector['month'] > covid_end)]
    curr_state_sector = curr_state_sector[(curr_state_sector['month'] < covid_start) | (curr_state_sector['month'] > covid_end)]
    curr_macro = curr_macro[(curr_macro.index < covid_start) | (curr_macro.index > covid_end)]
    
    if len(curr_macro) < 30:
        # print(f"  Skipping {curr_date.date()}: Not enough macro data")
        return []

    # 1. Seasonal Adjustment (WARN)
    # We need to SA the state-level data up to this point
    # Optimization: Only SA states that are needed or have enough data?
    # For now, SA all states that have data
    
    sa_state_data = {}
    for state_abbr in curr_state['state_abbr'].unique():
        if state_abbr in EXCLUDED_STATES:
            continue
            
        s_data = curr_state[curr_state['state_abbr'] == state_abbr].set_index('month')['layoffs_announced']

        # K&L approach: Drop NaNs, SA only observed values, then restore to original dates
        # Do NOT fill missing months with zeros
        state_index = s_data.dropna().index
        s_data_observed = s_data.dropna()

        # Check if enough observed data for seasonal adjustment (need at least 12 months)
        if len(s_data_observed) < 12:
            continue

        # SA only the observed values
        try:
            # Convert to numpy for SA
            X_nsa = s_data_observed.values.reshape(-1, 1)
            sa_vals = seasonal_adjust_warn(pd.Series(X_nsa[:, 0], index=state_index), test_mode=test_mode)

            # Store SA values at their original dates (preserve NaNs for missing months)
            sa_state_data[state_abbr] = sa_vals
        except Exception as e:
            # print(f"SA failed for {state_abbr}: {e}")
            continue
            
    if not sa_state_data:
        return []

    # Create DataFrame
    df_state_sa = pd.DataFrame(sa_state_data)

    # K&L approach: Allow unbalanced panel with missing data, DFM handles it via selection matrices
    # But to avoid extreme imbalance: require states to have at least 36 months of history
    # This filters out very late starters that would create mostly-missing columns
    min_history_months = 36
    start_dates = {state: series.dropna().index.min() for state, series in sa_state_data.items()}

    # Filter out states with insufficient history
    states_to_keep = []
    for state, start in start_dates.items():
        history_length = (est_date - start).days / 30.0
        if history_length >= min_history_months:
            states_to_keep.append(state)

    if len(states_to_keep) < 5:  # Need minimum 5 states for DFM
        print(f"Only {len(states_to_keep)} states with {min_history_months}+ months history")
        return []

    # Keep only states with sufficient history
    df_state_sa = df_state_sa[states_to_keep]
    
    # 2. DFM Estimation
    # Estimate Factor and WARN_hat (all states)
    warn_hat, factor = estimate_dfm_factor(df_state_sa, test_mode=test_mode)

    if warn_hat is None or factor is None:
        return []

    # 2b. DFM Estimation for Goods Industries Only
    # Skipped for speed as not needed for current plots
    warn_hat_goods = None
    factor_goods = None
    # goods_state_data = {}
    # for state_abbr in curr_state_sector['state_abbr'].unique():
    #     if state_abbr in EXCLUDED_STATES:
    #         continue
    #
    #     # Filter to goods sectors only
    #     state_goods = curr_state_sector[
    #         (curr_state_sector['state_abbr'] == state_abbr) &
    #         (curr_state_sector['sector'].isin(GOODS_SECTORS))
    #     ]
    #
    #     # Aggregate across goods sectors for this state
    #     goods_agg = state_goods.groupby('month')['layoffs_announced'].sum()
    #
    #     if len(goods_agg.dropna()) < 12:
    #         continue
    #
    #     # SA the goods series for this state
    #     try:
    #         X_nsa = goods_agg.dropna().values.reshape(-1, 1)
    #         sa_vals = seasonal_adjust_warn(pd.Series(X_nsa[:, 0], index=goods_agg.dropna().index), test_mode=test_mode)
    #         goods_state_data[state_abbr] = sa_vals
    #     except Exception as e:
    #         continue
    #
    # # Estimate goods DFM if we have enough states
    # warn_hat_goods = None
    # if len(goods_state_data) >= 5:
    #     df_goods_sa = pd.DataFrame(goods_state_data)
    #
    #     # Filter states with sufficient history (same logic as all-states DFM)
    #     goods_start_dates = {state: series.dropna().index.min() for state, series in goods_state_data.items()}
    #     goods_states_to_keep = []
    #     for state, start in goods_start_dates.items():
    #         history_length = (est_date - start).days / 30.0
    #         if history_length >= min_history_months:
    #             goods_states_to_keep.append(state)
    #
    #     if len(goods_states_to_keep) >= 5:
    #         df_goods_sa = df_goods_sa[goods_states_to_keep]
    #         warn_hat_goods, factor_goods = estimate_dfm_factor(df_goods_sa, test_mode=test_mode, detrend=True)

    # 2c. DFM Estimation for Services Industries Only
    services_state_data = {}
    for state_abbr in curr_state_sector['state_abbr'].unique():
        if state_abbr in EXCLUDED_STATES:
            continue

        # Filter to services sectors only
        state_services = curr_state_sector[
            (curr_state_sector['state_abbr'] == state_abbr) &
            (curr_state_sector['sector'].isin(SERVICE_SECTORS))
        ]

        # Aggregate across services sectors for this state
        services_agg = state_services.groupby('month')['layoffs_announced'].sum()

        if len(services_agg.dropna()) < 12:
            continue

        # SA the services series for this state
        try:
            X_nsa = services_agg.dropna().values.reshape(-1, 1)
            sa_vals = seasonal_adjust_warn(pd.Series(X_nsa[:, 0], index=services_agg.dropna().index), test_mode=test_mode)
            services_state_data[state_abbr] = sa_vals
        except Exception as e:
            continue

    # Estimate services DFM if we have enough states
    warn_hat_services = None
    # if len(services_state_data) >= 5:
    #     df_services_sa = pd.DataFrame(services_state_data)

    #     # Filter states with sufficient history
    #     services_start_dates = {state: series.dropna().index.min() for state, series in services_state_data.items()}
    #     services_states_to_keep = []
    #     for state, start in services_start_dates.items():
    #         history_length = (est_date - start).days / 30.0
    #         if history_length >= min_history_months:
    #             services_states_to_keep.append(state)

    #     if len(services_states_to_keep) >= 5:
    #         df_services_sa = df_services_sa[services_states_to_keep]
    #         warn_hat_services, _ = estimate_dfm_factor(df_services_sa, test_mode=test_mode)

    # 3. Prepare VAR Data
    # Calculate Labor Flows (using macro data)
    df_flows = calc_labor_flows(curr_macro)
    
    # Align DFM results
    # DFM index should match df_state_sa index (monthly)
    # Join with macro flows
    
    warn_df = pd.DataFrame({
        'warn_hat': warn_hat,
        'factor': factor,
        'warn_hat_goods': warn_hat_goods,
        'factor_goods': factor_goods
    })

    # Calculate d_warn (raw change, not scaled)
    warn_df['d_warn'] = warn_df['warn_hat'] - warn_df['warn_hat'].shift(1)
    warn_df['d_factor'] = warn_df['factor'] - warn_df['factor'].shift(1)
    
    warn_df['d_warn_hat_goods'] = warn_df['warn_hat_goods'] - warn_df['warn_hat_goods'].shift(1)
    warn_df['d_factor_goods'] = warn_df['factor_goods'] - warn_df['factor_goods'].shift(1)
    warn_df['d_factor'] = (warn_df['factor'] - warn_df['factor'].shift(1)) # Factor is already log-like or standardized?
    # In DFM code: X_log = np.log(X_nan). Factor is latent factor for log data.
    # K&L use difference of factor.

    # Add goods WARN hat if available
    if warn_hat_goods is not None:
        warn_df['warn_hat_goods'] = warn_hat_goods
        warn_df['d_warn_hat_goods'] = warn_df['warn_hat_goods'] - warn_df['warn_hat_goods'].shift(1)
    else:
        # Fill with NaN if goods DFM failed (will be dropped in join)
        warn_df['d_warn_hat_goods'] = np.nan

    # Add services WARN hat if available
    if warn_hat_services is not None:
        warn_df['warn_hat_services'] = warn_hat_services
        warn_df['d_warn_hat_services'] = warn_df['warn_hat_services'] - warn_df['warn_hat_services'].shift(1)
    else:
        warn_df['d_warn_hat_services'] = np.nan

    # National Aggregates
    # Calculate national aggregate as sum of SA sectors
    # Original code used df_sector_sa.sum(axis=1)
    # New code in diff implies SA of national aggregate directly
    # Let's stick to the original logic of SA'ing sectors then summing, or SA'ing the sum.
    # The diff provided for process_vintage seems to imply SA'ing the national aggregate directly.
    # Let's use the original `run_seasonal_adjustment` for sector SA, then sum.
    # Or, if the intent is to replace `run_seasonal_adjustment` entirely, then we need to SA sectors here.
    # Given the diff, it seems the user wants to SA the national aggregate directly.
    
    # Re-using the original `run_seasonal_adjustment` for sectors is cleaner.
    # However, the diff explicitly shows `seasonal_adjust_warn` being called for `agg_warn`.
    # Let's follow the diff's explicit instructions for `process_vintage`.
    
    # SA Sector Data (as per original run_seasonal_adjustment logic, but for curr_sector)
    df_sector_wide = curr_sector.pivot(index='month', columns='sector', values='implied_national_layoffs').fillna(0)
    df_sector_sa = pd.DataFrame(index=df_sector_wide.index)
    for col in df_sector_wide.columns:
        data = df_sector_wide[[col]].to_numpy()
        sa = seasonal_adjust_series(data, col, 100 if test_mode else 20000, 0.1 if test_mode else 1e-3)
        df_sector_sa[col] = sa.flatten()

    warn_agg_series = df_sector_sa.sum(axis=1)
    warn_df['warn_agg'] = warn_agg_series
    warn_df['d_warn_agg'] = warn_df['warn_agg'] - warn_df['warn_agg'].shift(1)

    # Goods vs Services Super-Sectors
    goods_services = aggregate_goods_services(df_sector_sa)
    if goods_services is None:
        print(f"  Skipping {curr_date.date()}: Goods/Services aggregation failed")
        return []

    # Merge all
    # Do NOT dropna() here, as some columns (e.g. d_warn_hat_services) might be NaN
    # while others are valid. We should dropna() per model.
    var_data_full = df_flows.join(warn_df).join(goods_services)

    # Set frequency to monthly to avoid statsmodels warnings
    # Note: We do not enforce freq='MS' here because the index may be non-continuous
    # (e.g. due to COVID gap exclusion), which would cause a ValueError.
    # statsmodels will handle the inferred frequency or lack thereof.

    if len(var_data_full) < 12: # Changed from 30 to 12 to match original main loop logic
        print(f"  Skipping {curr_date.date()}: Not enough VAR data ({len(var_data_full)} rows)")
        return []
        
    # Define Models (passed from main)
    
    # Forecast
    # We want to forecast horizons h=0 to h=24.
    # h=0 corresponds to Step 1 (predicting T given T-1)
    # h=24 corresponds to Step 25 (predicting T+24 given T-1)
    max_steps = 25
    
    last_ur = curr_macro['UNRATE'].iloc[-1]
    last_pe = curr_macro['USPRIV'].iloc[-1]
    
    results = []
    
    # Run VAR for each model
    for m_name, cols in models.items():
        # Check if all columns exist
        missing_cols = [c for c in cols if c not in var_data_full.columns]
        if missing_cols:
            # print(f"  Skipping model {m_name}: Missing columns {missing_cols}")
            continue
            
        # Prepare Data for VAR
        # Select columns and drop NaNs for THIS model only
        var_data = var_data_full[cols].dropna()
        
        if len(var_data) < 12:
            # print(f"  Skipping model {m_name}: Not enough data after dropna ({len(var_data)} rows)")
            continue
        
        # Estimate and Forecast (Single Model)
        fc_df = run_var_forecast(var_data, lags=2, horizon=max_steps)
        
        if fc_df is not None:
            # fc_df contains Step 1 to Step 25
            # Step 1 is forecast for T (h=0)
            # Step 2 is forecast for T+1 (h=1)
            # ...
            
            # Employment changes (match K&L Panel C methodology)
            # Store the forecasted changes directly, not cumulative levels
            pred_d_pe = fc_df['d_uspriv'].values
            
            # UR: SSUR method
            pred_g = fc_df['ln_find'].values
            pred_s = fc_df['ln_sep'].values
            
            fc_ur_ssur = []
            curr_ur_rec = last_ur / 100

            for h_idx in range(len(fc_df)):
                g_h = np.exp(pred_g[h_idx])
                s_h = np.exp(pred_s[h_idx])
                
                denom = s_h + g_h
                if denom < 1e-9 or np.isnan(denom):
                    # Fallback to previous UR if calculation fails
                    next_ur = curr_ur_rec
                else:
                    ur_star = s_h / denom
                    lam = np.exp(-denom)
                    next_ur = (1 - lam) * ur_star + lam * curr_ur_rec
                    
                fc_ur_ssur.append(next_ur * 100)
                curr_ur_rec = next_ur
            
            # Direct VAR UR Forecast (Panel B)
            # d_ln_ur is change in log UR (natural log units)
            # ln(UR_t) = ln(UR_{t-1}) + d_ln_ur_t
            pred_d_ln_ur = fc_df['d_ln_ur'].values

            fc_ur_var = []
            curr_ln_ur = np.log(last_ur)

            for h_idx in range(len(fc_df)):
                next_ln_ur = curr_ln_ur + pred_d_ln_ur[h_idx]
                fc_ur_var.append(np.exp(next_ln_ur))
                curr_ln_ur = next_ln_ur
                
            # Store Results (Map Steps to Horizons)
            # Step 1 (index 0) -> h=0
            # Step 25 (index 24) -> h=24
            
            for step_idx, step in enumerate(range(1, max_steps + 1)):
                h = step - 1 # Horizon
                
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
                    
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test_mode", action="store_true", help="Run in fast test mode (fewer vintages)")
    parser.add_argument("--subsample", action="store_true", help="Run on a subsample of dates (every 6 months)")
    parser.add_argument("--only_vintage", type=str, help="Run for a single specific vintage (YYYY-MM-DD)")
    args = parser.parse_args()

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 1. Load Data
    df_state, df_sector, df_state_sector = load_warn_data()

    # Use sector start date as common historical period (simplest approach)
    # This ensures all series (state, sector, macro) have consistent history
    valid_start = df_sector['month'].min()

    print(f"Training sample start date: {valid_start.date()} (Sector data start)")

    df_state = df_state[df_state['month'] >= valid_start]
    df_sector = df_sector[df_sector['month'] >= valid_start]
    df_state_sector = df_state_sector[df_state_sector['month'] >= valid_start]

    # Load Macro
    df_macro = load_macro_data(valid_start)

    # 2. Forecasting Loop
    # Full sample: 2008-2019 + 2022-2023, excluding COVID period (2020-2021)
    # Since max horizon = 24 months, an origin in Dec 2017 produces targets through Dec 2019
    # But an origin in Jan 2018 with h=24 → Jan 2020 (COVID period)
    # So last pre-COVID origin should be Dec 2017 (h=24 → Dec 2019)
    # Post-COVID: 2022-01 through 2023-12
    if args.only_vintage:
        try:
            target_vintage = pd.to_datetime(args.only_vintage)
            eval_dates = pd.DatetimeIndex([target_vintage])
            print(f"Running for single vintage: {target_vintage.date()}")
        except ValueError:
            print("Error: Invalid date format for --only_vintage. Use YYYY-MM-DD.")
            return
    elif args.test_mode:
        eval_dates = pd.date_range("2009-04-01", "2009-10-01", freq='MS')
    elif args.subsample:
        # Larger subsample: Every 6 months
        dates_pre = pd.date_range("2008-01-01", "2017-12-01", freq='6MS')
        dates_post = pd.date_range("2022-01-01", "2025-11-01", freq='6MS')
        eval_dates = dates_pre.union(dates_post)
    else:
        # Full sample: 2008-2019 + 2022-2025
        dates_pre = pd.date_range("2008-01-01", "2017-12-01", freq='MS')
        dates_post = pd.date_range("2022-01-01", "2025-11-01", freq='MS')
        eval_dates = dates_pre.union(dates_post)
        
    results_list = []
    horizons = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 18, 24]
    
    # Define Models (moved here to be accessible by process_vintage)
    base_cols = ['ln_find', 'ln_sep', 'd_ln_ur', 'ln_uic', 'd_uspriv']
    models = {
        'Baseline': base_cols,
        # 'WARN_factor': base_cols + ['d_factor'],
        # 'WARN_factor_goods': base_cols + ['d_factor_goods'],
        'WARN_hat': base_cols + ['d_warn'],
        # 'WARN_hat_goods': base_cols + ['d_warn_hat_goods'],
        # 'WARN_hat_plus_goods': base_cols + ['d_warn', 'd_warn_hat_goods'],
        # 'WARN_hat_services': base_cols + ['d_warn_hat_services'],
        # 'WARN_agg': base_cols + ['d_warn_agg'],
        # 'Goods_Services': base_cols + ['d_warn_goods', 'd_warn_services'],
        'WARN_hat_plus_goods_services': base_cols + ['d_warn', 'd_warn_goods', 'd_warn_services'],
        # 'WARN_agg_goods_services': base_cols + ['d_warn_agg', 'd_warn_goods', 'd_warn_services'],
        # 'WARN_hat_goods_services': base_cols
    }

    # Parallel Execution
    print(f"Starting forecasts for {len(eval_dates)} vintages using parallel execution...")

    total_vintages = len(eval_dates)
    # Use n_jobs=4 to balance performance and resource usage
    # This leaves plenty of CPU headroom to prevent system overload
    results_lists = Parallel(n_jobs=4, verbose=0)(
        delayed(process_vintage)(
            curr_date, df_state, df_sector, df_state_sector, df_macro, horizons, models, i+1, total_vintages, args.test_mode
        ) for i, curr_date in enumerate(eval_dates)
    )
    
    # Flatten results
    results_list = [item for sublist in results_lists for item in sublist]

    # 3. Evaluation
    if not results_list:
        print("No forecasts generated.")
        return
        
    df_res = pd.DataFrame(results_list)
    
    # Join Actuals
    # Reuse df_macro loaded at the beginning
    df_macro_eval = df_macro[['UNRATE', 'USPRIV']].copy()
    df_macro_eval = df_macro_eval[df_macro_eval.index >= valid_start]

    # Calculate actual changes in employment (match K&L Panel C)
    df_macro_eval['act_d_uspriv'] = df_macro_eval['USPRIV'].diff()
    df_macro_eval.columns = ['act_ur', 'act_uspriv', 'act_d_uspriv']

    df_eval = df_res.merge(df_macro_eval, left_on='target_date', right_index=True, how='left')

    df_eval['error_ur'] = df_eval['pred_ur'] - df_eval['act_ur']
    df_eval['error_ur_var'] = df_eval['pred_ur_var'] - df_eval['act_ur']
    df_eval['error_d_uspriv'] = df_eval['pred_d_uspriv'] - df_eval['act_d_uspriv']
    
    # Save forecast errors for analysis
    output_file = os.path.join(OUTPUT_DIR, "forecast_errors.csv")
    
    if args.only_vintage and os.path.exists(output_file):
        print(f"Appending results for {args.only_vintage} to existing file...")
        # Load existing
        df_existing = pd.read_csv(output_file)
        df_existing['origin_date'] = pd.to_datetime(df_existing['origin_date'])
        
        # Remove any existing rows for this vintage to avoid duplicates
        vintage_date = pd.to_datetime(args.only_vintage)
        df_existing = df_existing[df_existing['origin_date'] != vintage_date]
        
        # Concatenate
        df_final = pd.concat([df_existing, df_eval], ignore_index=True)
        df_final.to_csv(output_file, index=False)
        print(f"Updated {output_file}")
        
        # Update df_eval for metrics calculation (use full dataset or just new? usually full for metrics)
        # But here metrics are calculated on df_eval. If we want global metrics, we should use df_final.
        # However, usually we just want to see the result of this run.
        # Let's keep df_eval as is for now, but maybe we should reload for metrics if we want to see overall performance.
        # For now, let's just save.
    else:
        df_eval.to_csv(output_file, index=False)
        print(f"Saved forecast errors to {output_file}")
    
    # Calculate RMSPE
    metrics = df_eval.groupby(['model', 'horizon']).agg({
        'error_ur': lambda x: np.sqrt(np.mean(x**2)),
        'error_ur_var': lambda x: np.sqrt(np.mean(x**2)),
        'error_d_uspriv': lambda x: np.sqrt(np.mean(x**2))
    }).rename(columns={'error_ur': 'RMSPE_UR', 'error_ur_var': 'RMSPE_UR_VAR', 'error_d_uspriv': 'RMSPE_D_USPRIV'})
    
    # Save raw metrics
    metrics.to_csv(os.path.join(OUTPUT_DIR, "metrics.csv"))
    
    # Table 4 Replication (Ratios relative to Baseline)
    # Pivot to have models as columns
    rmse_ur = metrics['RMSPE_UR'].unstack(level=0)
    
    if 'Baseline' in rmse_ur.columns:
        baseline = rmse_ur['Baseline']
        ratios = rmse_ur.div(baseline, axis=0).T
        
        # Format Table
        print("\nTable 4 Replication: Relative RMSPE (Unemployment Rate)")
        print(ratios.round(2))
        ratios.to_csv(os.path.join(OUTPUT_DIR, "table4_replication.csv"))
    else:
        print("Baseline model missing, cannot compute ratios.")
        
    print(f"\nResults saved to {OUTPUT_DIR}")

    # Visualize Forecast Trajectories
    print("Generating forecast trajectory plots...")
    plot_forecast_trajectories()

if __name__ == '__main__':
    main()
