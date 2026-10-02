# -*- coding: utf-8 -*-
"""
Seasonally adjust WARN state, sector and supersector series (K&L state-space model).

Runs lib/seasonal.sa_func (EM, nloop=5000, thresh=1e-3) on each series. State
series start at the first month with >= 5 active states. With --mode other than
"all", only the chosen series types are replaced in the existing output file.

Inputs:  data/derived/aggregate/warn_state_month.csv,
         data/derived/aggregate/warn_sector_month.csv,
         data/derived/aggregate/warn_supersector_month.csv,
         data/derived/aggregate/warn_state_supersector_month.csv
Outputs: data/derived/aggregate/warn_sa_series.csv
Network: none. Runtime: about 10 minutes for --mode all (single core).

Usage: .venv/bin/python code/build/seasonal_adjust_series.py [--mode all|state|sector|supersector]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import argparse
import pandas as pd
import numpy as np

import project
from seasonal import sa_func

# Configuration
INPUT_DIR = project.data_derived("aggregate")
OUTPUT_DIR = project.data_derived("aggregate")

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
        # Let's check sa_func signature or usage in run_forecasts.py
        # In run_forecasts.py:
        # sa_data, seas_factors = sa_func(series_data.values, nloop, thresh_sa)
        # It returns exp(sa_data) if input was raw?
        # K&L code usually takes log internally or expects log?
        # In estimate_warn_factor.py:
        # temp = np.log(temp + 1e-5) # Log transform before SA?
        # No, wait.
        # In seasonal_module.py:
        # def sa_func(y, nloop, thresh):
        #   ...
        #   y_sa = y - s
        # It seems it expects log-transformed data if the model is additive (y = trend + seasonal).
        # If y is raw levels, it should be multiplicative?
        # K&L paper says "log of the series".
        # In run_forecasts.py, I did:
        # series_data = np.log(series_data + 1)
        # sa_data, ... = sa_func(series_data, ...)
        # sa_data = np.exp(sa_data)
        
        # So I need to log-transform here.
        
        values = series_df[value_col].values.reshape(-1, 1)
        # sa_func expects raw values (it logs internally) and 2D array
        
        try:
            # SA Parameters
            # SA Parameters
            nloop = 5000
            thresh_sa = 1e-3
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
    parser = argparse.ArgumentParser(description="Run Seasonal Adjustment on WARN data.")
    parser.add_argument("--mode", choices=['all', 'state', 'sector', 'supersector'], default='all', help="Which series to adjust")
    args = parser.parse_args()
    
    print("Loading data...")
    
    results_list = []
    
    # 1. State Data
    if args.mode in ['all', 'state']:
        state_path = os.path.join(INPUT_DIR, "warn_state_month.csv")
        if os.path.exists(state_path):
            state_df = pd.read_csv(state_path)
            state_df['month'] = pd.to_datetime(state_df['month'])
            
            print("Processing State data...")
            
            # Filter by Minimum Active States (>= 5) to match other series
            active_counts = state_df.groupby('month')['state'].nunique()
            valid_months = active_counts[active_counts >= 5].index
            if not valid_months.empty:
                start_date = valid_months.min()
                print(f"  Filtering state data to start from {start_date.date()} (>= 5 active states)")
                state_df = state_df[state_df['month'] >= start_date]
            
            print("Running State SA...")
            state_sa = run_sa(state_df, 'state', 'layoffs_announced', 'State')
            results_list.append(state_sa)
        
    # 2. Sector Data
    if args.mode in ['all', 'sector']:
        sector_path = os.path.join(INPUT_DIR, "warn_sector_month.csv")
        if os.path.exists(sector_path):
            sector_df = pd.read_csv(sector_path)
            sector_df['month'] = pd.to_datetime(sector_df['month'])
            
            print("Running Sector SA...")
            sector_sa = run_sa(sector_df, 'sector', 'implied_national_layoffs', 'Sector')
            results_list.append(sector_sa)
            
    # 3. Super-Sector Data (National)
    if args.mode in ['all', 'supersector']:
        super_path = os.path.join(INPUT_DIR, "warn_supersector_month.csv")
        if os.path.exists(super_path):
            super_df = pd.read_csv(super_path)
            super_df['month'] = pd.to_datetime(super_df['month'])
            
            print("Running National Super-Sector SA...")
            super_sa = run_sa(super_df, 'supersector', 'implied_national_layoffs', 'SuperSector_National')
            results_list.append(super_sa)
        else:
            print(f"Warning: {super_path} not found.")

    # 4. State-Super-Sector Data (for DFM)
    if args.mode in ['all', 'supersector']:
        state_super_path = os.path.join(INPUT_DIR, "warn_state_supersector_month.csv")
        if os.path.exists(state_super_path):
            state_super_df = pd.read_csv(state_super_path)
            state_super_df['month'] = pd.to_datetime(state_super_df['month'])
            
            # Create composite ID
            state_super_df['id'] = state_super_df['supersector'] + "_" + state_super_df['state']
            
            print("Running State Super-Sector SA...")
            # Use observed_layoffs as we don't have implied national for state-level
            state_super_sa = run_sa(state_super_df, 'id', 'observed_layoffs', 'SuperSector_State')
            results_list.append(state_super_sa)
        else:
            print(f"Warning: {state_super_path} not found.")

    # Combine
    if results_list:
        final_df = pd.concat(results_list, ignore_index=True)
        
        # If running in specific mode, we might want to append to existing file or overwrite?
        # For simplicity, if 'all', we overwrite. If specific, we load existing and update/append.
        # But the requirement says "modify the SA script to do both the state and sectors series when run independently".
        # Let's just overwrite for now or append if careful. 
        # Actually, safest is to read existing if not 'all', filter out what we are updating, and concat.
        
        output_path = os.path.join(OUTPUT_DIR, "warn_sa_series.csv")
        
        if args.mode != 'all' and os.path.exists(output_path):
            print(f"Updating existing results in {output_path}...")
            existing_df = pd.read_csv(output_path)
            
            # Remove existing entries for the types we just processed
            types_processed = []
            if args.mode == 'state': types_processed = ['State']
            if args.mode == 'sector': types_processed = ['Sector']
            if args.mode == 'supersector': types_processed = ['SuperSector_National', 'SuperSector_State']
            
            existing_df = existing_df[~existing_df['series_type'].isin(types_processed)]
            final_df = pd.concat([existing_df, final_df], ignore_index=True)
        
        final_df.to_csv(output_path, index=False)
        print(f"Saved {len(final_df)} SA records to {output_path}")
    else:
        print("No data processed.")

if __name__ == '__main__':
    main()
