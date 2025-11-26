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

EXCLUDED_STATES = ['AK', 'ID', 'KY', 'ND', 'NM', 'OK', 'RI', 'UT', 'WV']

def load_warn_data():
    print("Loading WARN data...")
    df_state = pd.read_csv(STATE_INPUT_FILE)
    df_sector = pd.read_csv(SECTOR_INPUT_FILE)
    
    df_state['month'] = pd.to_datetime(df_state['month'])
    df_sector['month'] = pd.to_datetime(df_sector['month'])
    
    # Map states
    df_state['state_abbr'] = df_state['state'].map(US_STATE_ABBREV)
    df_state = df_state.dropna(subset=['state_abbr'])
    
    return df_state, df_sector

def load_macro_data(start_date):
    print("Loading Macro data from FRED...")
    fred = Fred(api_key=FRED_API_KEY)
    
    series_ids = {
        'UNRATE': 'UNRATE',
        'UEMPLT5': 'UEMPLT5',
        'CLF16OV': 'CLF16OV',
        'PAYEMS': 'PAYEMS',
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

def seasonal_adjust_series(series_data, name="Series", nloop=20000, thresh=1e-3):
    # series_data: numpy array (T, 1)
    # Returns: sa_data (T, 1)
    
    # Handle short series
    if len(series_data) < 12:
        return series_data
        
    try:
        sa_data = sa_func(series_data, nloop, thresh, name)
        return sa_data
    except Exception as e:
        # print(f"SA failed for {name}: {e}")
        return series_data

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

def estimate_dfm_factor(df_state_sa, test_mode=False):
    # Filter states
    cols_to_keep = [c for c in df_state_sa.columns if c not in EXCLUDED_STATES]
    X_df = df_state_sa[cols_to_keep]
    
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

def orthogonalize_sectors(df_sector_sa, national_agg, n_factors=3):
    # Regress each sector on national aggregate and take residuals
    # Then PCA on residuals
    
    residuals = pd.DataFrame(index=df_sector_sa.index)
    
    # Align
    common_idx = df_sector_sa.index.intersection(national_agg.index)
    if len(common_idx) == 0:
        return None
        
    Y = df_sector_sa.loc[common_idx]
    X = national_agg.loc[common_idx].values.reshape(-1, 1)
    
    # Add constant
    X_const = np.hstack([np.ones((len(X), 1)), X])
    
    for col in Y.columns:
        y = Y[col].values
        # OLS: beta = (X'X)^-1 X'y
        try:
            beta = np.linalg.inv(X_const.T @ X_const) @ X_const.T @ y
            y_pred = X_const @ beta
            res = y - y_pred
            residuals[col] = res
        except:
            residuals[col] = 0
            
    # PCA on residuals
    residuals = residuals.fillna(0)
    pca = PCA(n_components=n_factors)
    factors = pca.fit_transform(residuals)
    
    df_factors = pd.DataFrame(factors, index=common_idx, columns=[f'PC{i+1}' for i in range(n_factors)])
    return df_factors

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
    
    # VAR Inputs
    df['ln_find'] = 100 * np.log(df['find_rate'])
    df['ln_sep'] = 100 * np.log(df['sep_rate'])
    df['d_ln_ur'] = 100 * (np.log(df['UNRATE']) - np.log(df['UNRATE'].shift(1)))
    df['ln_uic'] = 100 * np.log(df['ICSA'])
    df['d_payems'] = df['PAYEMS'] - df['PAYEMS'].shift(1)
    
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

def run_var_forecast_h0(data, lags=2):
    # Special case for h=0 (Nowcast)
    # We want to predict the current period values given lags.
    # In a VAR, the fitted values for time T are the forecast for T given T-1, T-2...
    # So we just need the fitted value for the last observation.
    
    # Check for constant columns
    std = data.std()
    valid_cols = std[std > 1e-6].index
    if len(valid_cols) < 2:
        return None
        
    data_subset = data[valid_cols]
    
    try:
        model = VAR(data_subset)
        results = model.fit(lags)
        
        # Fitted values
        # results.fittedvalues is aligned with data index (excluding initial lags)
        # We want the last fitted value
        last_fitted = results.fittedvalues.iloc[[-1]]
        
        return last_fitted
    except Exception as e:
        return None

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--test-mode', action='store_true')
    args = parser.parse_args()
    
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # 1. Load Data
    df_state, df_sector = load_warn_data()
    
    # Determine start date
    # R script: >= 5 states, min 2000-01-01
    counts = df_state.groupby('month')['state'].nunique()
    valid_start = max(counts[counts >= 5].index.min(), pd.Timestamp("2000-01-01"))
    
    df_state = df_state[df_state['month'] >= valid_start]
    df_sector = df_sector[df_sector['month'] >= valid_start]
    
    # Load Macro
    df_macro = load_macro_data(valid_start)
    
    # 2. Forecasting Loop
    if args.test_mode:
        eval_dates = pd.date_range("2010-01-01", "2010-03-01", freq='MS')
    else:
        eval_dates = pd.date_range("2006-01-01", "2023-12-01", freq='MS')
        
    results_list = []
    horizons = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 12, 18, 24]
    
    print(f"Starting forecasting loop over {len(eval_dates)} periods...")
    
    for i, curr_date in enumerate(eval_dates):
        print(f"[{i+1}/{len(eval_dates)}] Processing {curr_date.date()}...")
        
        # Subset Data (Pseudo Real-Time)
        curr_state = df_state[df_state['month'] <= curr_date]
        curr_sector = df_sector[df_sector['month'] <= curr_date]
        curr_macro = df_macro[df_macro.index <= curr_date]
        
        if len(curr_macro) < 30:
            print("  Skipping: Not enough macro data")
            continue
            
        # Seasonal Adjustment
        try:
            curr_state_sa, curr_sector_sa = run_seasonal_adjustment(curr_state, curr_sector, args.test_mode)
        except Exception as e:
            print(f"  Skipping: SA failed ({e})")
            continue
            
        # DFM Estimation (WARN_hat)
        warn_hat_series, factor_series = estimate_dfm_factor(curr_state_sa, args.test_mode)
        if warn_hat_series is None:
            print("  Skipping: DFM failed")
            continue
            
        # National Aggregates
        # Calculate national aggregate as sum of SA sectors
        warn_agg_series = curr_sector_sa.sum(axis=1)
        
        # Sector Factors
        sector_factors = orthogonalize_sectors(curr_sector_sa, warn_agg_series)
        if sector_factors is None:
            print("  Skipping: Sector factors failed")
            continue
            
        # Prepare VAR Data
        macro_vars = calc_labor_flows(curr_macro)
        
        # Merge
        # warn_hat_series index is month.
        warn_df = pd.DataFrame({
            'warn_hat': warn_hat_series,
            'factor': factor_series,
            'warn_agg': warn_agg_series
        })
        
        # Calculate d_warn (scaled by 1000)
        warn_df['d_warn'] = (warn_df['warn_hat'] - warn_df['warn_hat'].shift(1)) / 1000
        warn_df['d_factor'] = (warn_df['factor'] - warn_df['factor'].shift(1)) # Factor is already log-like or standardized? 
        # In DFM code: X_log = np.log(X_nan). Factor is latent factor for log data.
        # K&L use difference of factor.
        
        warn_df['d_warn_agg'] = (warn_df['warn_agg'] - warn_df['warn_agg'].shift(1)) / 1000
        
        # Merge all
        var_data = macro_vars.join(warn_df).join(sector_factors).dropna()
        
        if len(var_data) < 12:
            print("  Skipping: Not enough VAR data")
            continue
            
        # Define Models
        # Baseline: [ln_find, ln_sep, d_ln_ur, ln_uic, d_payems]
        base_cols = ['ln_find', 'ln_sep', 'd_ln_ur', 'ln_uic', 'd_payems']
        
        models = {
            'Baseline': base_cols,
            'WARN_factor': base_cols + ['d_factor'],
            'WARN_hat': base_cols + ['d_warn'],
            'WARN_hat_sectors': base_cols + ['d_warn', 'PC1', 'PC2', 'PC3'],
            'WARN_agg': base_cols + ['d_warn_agg'],
            'WARN_agg_sectors': base_cols + ['d_warn_agg', 'PC1', 'PC2', 'PC3']
        }
        
        # Forecast
        last_ur = curr_macro['UNRATE'].iloc[-1]
        last_pe = curr_macro['PAYEMS'].iloc[-1]
        
        for m_name, cols in models.items():
            # Check if cols exist
            valid_cols = [c for c in cols if c in var_data.columns]
            if len(valid_cols) != len(cols):
                continue
            
            # 1. Forecast h=1 to h=24
            fc_df = run_var_forecast(var_data[valid_cols], lags=2, horizon=max(horizons))
            
            # 2. Nowcast h=0
            nc_df = run_var_forecast_h0(var_data[valid_cols], lags=2)
            
            if fc_df is not None:
                # Combine h=0 and h=1..24
                # nc_df is 1 row (fitted value for T). fc_df is T+1..T+H
                
                # Recover Levels
                # Payrolls: cumsum changes
                pred_d_pe = fc_df['d_payems'].values
                fc_pe_level = last_pe + np.cumsum(pred_d_pe)
                
                # UR: SSUR method
                pred_g = fc_df['ln_find'].values
                pred_s = fc_df['ln_sep'].values
                
                fc_ur_ssur = []
                curr_ur_rec = last_ur / 100
                
                for h in range(len(fc_df)):
                    g_h = np.exp(pred_g[h] / 100)
                    s_h = np.exp(pred_s[h] / 100)
                    ur_star = s_h / (s_h + g_h)
                    lam = np.exp(-(s_h + g_h))
                    next_ur = (1 - lam) * ur_star + lam * curr_ur_rec
                    fc_ur_ssur.append(next_ur * 100)
                    curr_ur_rec = next_ur
                
                # Direct VAR UR Forecast (Panel B)
                # d_ln_ur is change in log UR * 100
                # ln(UR_t) = ln(UR_{t-1}) + d_ln_ur_t / 100
                pred_d_ln_ur = fc_df['d_ln_ur'].values
                
                fc_ur_var = []
                curr_ln_ur = np.log(last_ur)
                
                for h in range(len(fc_df)):
                    next_ln_ur = curr_ln_ur + pred_d_ln_ur[h] / 100
                    fc_ur_var.append(np.exp(next_ln_ur))
                    curr_ln_ur = next_ln_ur
                    
                # Handle h=0
                if nc_df is not None:
                    # h=0 predictions (fitted values)
                    h0_d_pe = nc_df['d_payems'].values[0]
                    # h=0 predictions (fitted values for time T)
                    # This represents the prediction of T given information up to T-1.
                    
                    # h=0 Levels
                    # PE: fitted d_payems at T.
                    # We need PE at T-1.
                    pe_t_minus_1 = curr_macro['PAYEMS'].iloc[-2]
                    h0_pe_level = pe_t_minus_1 + h0_d_pe
                    
                    # UR SSUR:
                    h0_g = np.exp(nc_df['ln_find'].values[0] / 100)
                    h0_s = np.exp(nc_df['ln_sep'].values[0] / 100)
                    ur_star_0 = h0_s / (h0_s + h0_g)
                    lam_0 = np.exp(-(h0_s + h0_g))
                    ur_t_minus_1 = curr_macro['UNRATE'].iloc[-2] / 100
                    h0_ur_ssur = ((1 - lam_0) * ur_star_0 + lam_0 * ur_t_minus_1) * 100
                    
                    # UR VAR:
                    h0_d_ln_ur = nc_df['d_ln_ur'].values[0]
                    ln_ur_t_minus_1 = np.log(curr_macro['UNRATE'].iloc[-2])
                    h0_ur_var = np.exp(ln_ur_t_minus_1 + h0_d_ln_ur / 100)
                    
                    # Add h=0 result
                    if 0 in horizons:
                        results_list.append({
                            'origin_date': curr_date,
                            'target_date': curr_date,
                            'horizon': 0,
                            'model': m_name,
                            'pred_ur': h0_ur_ssur,
                            'pred_ur_var': h0_ur_var,
                            'pred_payems': h0_pe_level
                        })
                        
                # Store h=1..24
                for h_idx, h in enumerate(range(1, max(horizons) + 1)):
                    if h in horizons:
                        target_date = curr_date + relativedelta(months=h)
                        results_list.append({
                            'origin_date': curr_date,
                            'target_date': target_date,
                            'horizon': h,
                            'model': m_name,
                            'pred_ur': fc_ur_ssur[h_idx],
                            'pred_ur_var': fc_ur_var[h_idx],
                            'pred_payems': fc_pe_level[h_idx]
                        })

    # 3. Evaluation
    if not results_list:
        print("No forecasts generated.")
        return
        
    df_res = pd.DataFrame(results_list)
    
    # Join Actuals
    df_macro_eval = load_macro_data(valid_start)[['UNRATE', 'PAYEMS']]
    df_macro_eval.columns = ['act_ur', 'act_payems']
    
    df_eval = df_res.merge(df_macro_eval, left_on='target_date', right_index=True, how='left')
    
    df_eval['error_ur'] = df_eval['pred_ur'] - df_eval['act_ur']
    df_eval['error_ur_var'] = df_eval['pred_ur_var'] - df_eval['act_ur']
    df_eval['error_payems'] = df_eval['pred_payems'] - df_eval['act_payems']
    
    # Save forecast errors for analysis
    df_eval.to_csv(os.path.join(OUTPUT_DIR, "forecast_errors.csv"), index=False)
    print(f"Saved forecast errors to {os.path.join(OUTPUT_DIR, 'forecast_errors.csv')}")
    
    # Calculate RMSPE
    metrics = df_eval.groupby(['model', 'horizon']).agg({
        'error_ur': lambda x: np.sqrt(np.mean(x**2)),
        'error_ur_var': lambda x: np.sqrt(np.mean(x**2)),
        'error_payems': lambda x: np.sqrt(np.mean(x**2))
    }).rename(columns={'error_ur': 'RMSPE_UR', 'error_ur_var': 'RMSPE_UR_VAR', 'error_payems': 'RMSPE_PAYEMS'})
    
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

if __name__ == '__main__':
    main()
