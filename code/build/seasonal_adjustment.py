# -*- coding: utf-8 -*-
"""
WARN Data Seasonal Adjustment (K&L State Space Model)
Replaces code/build/03_aggregate/03_seasonal_adjustment.R
"""

import os
import sys
import pandas as pd
import numpy as np

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
INPUT_DIR = os.path.join(PROJECT_ROOT, "results/build/aggregate")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/build/aggregate")
MODULES_DIR = os.path.join(PROJECT_ROOT, "code/dfm_replicate/modules")

# Add path to modules
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, '../../'))
sys.path.append(os.path.join(project_root, 'code/analysis/dfm'))

try:
    from modules.seasonal_module import sa_func
except ImportError:
    print("Error: Could not import seasonal_module. Ensure code/dfm/modules exists.")
    sys.exit(1)

os.makedirs(OUTPUT_DIR, exist_ok=True)

def run_sa(df, id_col, value_col, series_type):
    """Run SA on a dataframe grouped by id_col."""
    results = []
    
    unique_ids = df[id_col].unique()
    print(f"Adjusting {len(unique_ids)} {series_type} series...")
    
    for uid in unique_ids:
        series_df = df[df[id_col] == uid].sort_values('month')
        
        # Prepare data for sa_func
        # sa_func expects a numpy array
        # It handles log transformation internally?
        # Let's check sa_func signature or usage in forecasting_exercise.py
        # In forecasting_exercise.py:
        # sa_data, seas_factors = sa_func(series_data.values, nloop, thresh_sa)
        # It returns exp(sa_data) if input was raw?
        # K&L code usually takes log internally or expects log?
        # In warn_dfm_program.py:
        # temp = np.log(temp + 1e-5) # Log transform before SA?
        # No, wait.
        # In seasonal_module.py:
        # def sa_func(y, nloop, thresh):
        #   ...
        #   y_sa = y - s
        # It seems it expects log-transformed data if the model is additive (y = trend + seasonal).
        # If y is raw levels, it should be multiplicative?
        # K&L paper says "log of the series".
        # In forecasting_exercise.py, I did:
        # series_data = np.log(series_data + 1)
        # sa_data, ... = sa_func(series_data, ...)
        # sa_data = np.exp(sa_data)
        
        # So I need to log-transform here.
        
        values = series_df[value_col].values.reshape(-1, 1)
        # sa_func expects raw values (it logs internally) and 2D array
        
        try:
            # SA Parameters
            nloop = 5000 # Increased to 5000 to allow convergence
            thresh_sa = 1e-3
            
            # sa_func returns the seasonally adjusted series (back-transformed)
            sa_values = sa_func(values.copy(), nloop, thresh_sa, str(uid))
            
            # Flatten back to 1D
            sa_values = sa_values.flatten()
            
            # Create result df
            res_df = series_df.copy()
            res_df['value_raw'] = values
            res_df['value_sa'] = sa_values
            res_df['series_type'] = series_type
            res_df['series_id'] = uid
            res_df = res_df.rename(columns={'month': 'date'})
            
            results.append(res_df[['series_type', 'series_id', 'date', 'value_raw', 'value_sa']])
            
        except KeyboardInterrupt:
            print("\nInterrupted by user. Exiting...")
            sys.exit(1)
        except Exception as e:
            print(f"  Failed for {uid}: {e}")
            pass
            
    if results:
        return pd.concat(results, ignore_index=True)
    else:
        return pd.DataFrame()

def main():
    print("Loading data...")
    
    # Load State Data
    state_path = os.path.join(INPUT_DIR, "warn_state_month.csv")
    if os.path.exists(state_path):
        state_df = pd.read_csv(state_path)
        state_df['month'] = pd.to_datetime(state_df['month'])
        
        print("Processing State data (Skipping SA)...")
        # We skip SA for states in the build pipeline as it's done in the forecasting pipeline.
        # We just need the raw data passed through for counting active states in national_aggregate.py
        state_sa = state_df.copy()
        state_sa['value_raw'] = state_df['layoffs_announced']
        state_sa['value_sa'] = np.nan # No SA value
        state_sa['series_type'] = 'State'
        state_sa['series_id'] = state_df['state']
        state_sa = state_sa.rename(columns={'month': 'date'})
        state_sa = state_sa[['series_type', 'series_id', 'date', 'value_raw', 'value_sa']]
        
    # Load Sector Data
    sector_path = os.path.join(INPUT_DIR, "warn_sector_month.csv")
    if os.path.exists(sector_path):
        sector_df = pd.read_csv(sector_path)
        sector_df['month'] = pd.to_datetime(sector_df['month'])
        
        print("Running Sector SA...")
        # Use implied_national_layoffs for sectors
        sector_sa = run_sa(sector_df, 'sector', 'implied_national_layoffs', 'Sector')
    else:
        sector_sa = pd.DataFrame()
        
    # Combine
    final_df = pd.concat([state_sa, sector_sa], ignore_index=True)
    
    # Export
    output_path = os.path.join(OUTPUT_DIR, "warn_sa_series.csv")
    final_df.to_csv(output_path, index=False)
    
    print(f"Saved {len(final_df)} SA records to {output_path}")

if __name__ == '__main__':
    main()
