# -*- coding: utf-8 -*-
"""
Aggregate cleaned WARN notices to state-month and state-sector-month counts.

Keeps the 28 K&L states, builds each state's active reporting window, and
counts announced layoffs by state and month (and by state x NAICS label).

Inputs:  data/derived/clean/warn_clean_ind_enhanced.csv
Outputs: data/derived/aggregate/state_active_windows.csv,
         data/derived/aggregate/warn_state_month.csv,
         data/derived/aggregate/warn_state_sector_month.csv
Network: none.

Usage: .venv/bin/python code/build/aggregate_state_data.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import pandas as pd
import numpy as np
from datetime import datetime
from dateutil.relativedelta import relativedelta

import project
from geography import KL_STATE_NAMES as KL_STATES  # K&L 28 states (full names)

# Configuration
CLEAN_DATA_DIR = project.data_derived("clean")
OUTPUT_DIR = project.data_derived("aggregate")

os.makedirs(OUTPUT_DIR, exist_ok=True)




def main():
    print("Loading data...")
    
    # Load clean data (which now includes merged enhanced predictions)
    warn_clean_path = os.path.join(CLEAN_DATA_DIR, "warn_clean_ind_enhanced.csv")
    
    if os.path.exists(warn_clean_path):
        print(f"Loading clean data from {warn_clean_path}")
        warn_df = pd.read_csv(warn_clean_path)
        # Use predicted label if available, else industry
        if 'predicted_naics_label' in warn_df.columns:
            warn_df['sector'] = warn_df['predicted_naics_label'].fillna("Unknown")
        else:
            warn_df['sector'] = warn_df['industry'].fillna("Unknown")
    else:
        print("Error: Clean data not found.")
        return
        
    warn_df['warn_received_date'] = pd.to_datetime(warn_df['warn_received_date'])
    warn_df = warn_df.dropna(subset=['warn_received_date'])

    # Filter to K&L 28 states
    initial_count = len(warn_df)
    warn_df = warn_df[warn_df['state'].isin(KL_STATES)]
    filtered_count = len(warn_df)
    print(f"Filtered to K&L 28 states: {initial_count} -> {filtered_count} notices ({initial_count - filtered_count} excluded)")

    # Month
    warn_df['month'] = warn_df['warn_received_date'].dt.to_period('M').dt.to_timestamp()

    print(f"Loaded {len(warn_df)} notices from {warn_df['state'].nunique()} states.")
    
    # 2. State Active Windows
    print("Calculating state active windows...")
    
    state_bounds = warn_df.groupby('state').agg(
        first_notice_month=('month', 'min'),
        last_notice_month=('month', 'max'),
        n_total_notices=('month', 'count')
    ).reset_index()
    
    # Active window: use full range from first notice to last notice
    state_bounds['first_active'] = state_bounds['first_notice_month']
    state_bounds['last_active'] = state_bounds['last_notice_month']
    
    # Filter valid windows (first <= last)
    state_bounds = state_bounds[state_bounds['first_active'] <= state_bounds['last_active']]
    
    print(f"{len(state_bounds)} states with valid active windows.")
    
    # 3. Filter
    print("Filtering to active windows...")
    
    # Join bounds
    warn_filtered = warn_df.merge(state_bounds[['state', 'first_active', 'last_active']], on='state')
    
    # Filter dates
    warn_filtered = warn_filtered[
        (warn_filtered['month'] >= warn_filtered['first_active']) & 
        (warn_filtered['month'] <= warn_filtered['last_active'])
    ]
    
    # Filter out rows where 'is_update' is True
    if 'is_update' in warn_filtered.columns:
        initial_count = len(warn_filtered)
        warn_filtered = warn_filtered[~warn_filtered['is_update']]
        print(f"Filtered out {initial_count - len(warn_filtered)} update notices (is_update == True).")

    # Exclude same-month updates
    # is_updated is boolean, updated_at is date
    warn_filtered['updated_at'] = pd.to_datetime(warn_filtered['updated_at'])
    
    exclude_mask = (
        (warn_filtered['is_updated'] == True) & 
        (warn_filtered['updated_at'].notna()) & 
        (warn_filtered['updated_at'].dt.to_period('M') == warn_filtered['month'].dt.to_period('M'))
    )
    
    warn_filtered = warn_filtered[~exclude_mask]
    
    print(f"Kept {len(warn_filtered)} notices.")
    
    # 4. Aggregate State-Sector-Month
    print("Aggregating State-Sector-Month...")
    
    # Raw aggregate
    agg_sector = warn_filtered.groupby(['state', 'sector', 'month']).agg(
        layoffs_announced=('number_of_workers', 'sum'),
        notice_count=('number_of_workers', 'count')
    ).reset_index()
    
    # Complete Panel
    # Grid: state x sector x month (within active window)
    all_sectors = warn_filtered['sector'].unique()
    
    grid_rows = []
    for _, row in state_bounds.iterrows():
        state = row['state']
        months = pd.date_range(row['first_active'], row['last_active'], freq='MS')
        for s in all_sectors:
            for m in months:
                grid_rows.append({'state': state, 'sector': s, 'month': m})
                
    grid_df = pd.DataFrame(grid_rows)
    
    warn_state_sector_month = grid_df.merge(agg_sector, on=['state', 'sector', 'month'], how='left')
    warn_state_sector_month['layoffs_announced'] = warn_state_sector_month['layoffs_announced'].fillna(0)
    warn_state_sector_month['notice_count'] = warn_state_sector_month['notice_count'].fillna(0)
    
    # 5. Aggregate State-Month
    print("Aggregating State-Month...")
    
    agg_state = warn_filtered.groupby(['state', 'month']).agg(
        layoffs_announced=('number_of_workers', 'sum'),
        notice_count=('number_of_workers', 'count')
    ).reset_index()
    
    grid_rows_state = []
    for _, row in state_bounds.iterrows():
        state = row['state']
        months = pd.date_range(row['first_active'], row['last_active'], freq='MS')
        for m in months:
            grid_rows_state.append({'state': state, 'month': m})
            
    grid_state_df = pd.DataFrame(grid_rows_state)
    
    warn_state_month = grid_state_df.merge(agg_state, on=['state', 'month'], how='left')
    warn_state_month['layoffs_announced'] = warn_state_month['layoffs_announced'].fillna(0)
    warn_state_month['notice_count'] = warn_state_month['notice_count'].fillna(0)
    
    # Export
    print("Exporting data...")
    
    state_bounds[['state', 'first_active', 'last_active']].to_csv(
        os.path.join(OUTPUT_DIR, "state_active_windows.csv"), index=False
    )
    
    warn_state_month.to_csv(
        os.path.join(OUTPUT_DIR, "warn_state_month.csv"), index=False
    )
    
    warn_state_sector_month.to_csv(
        os.path.join(OUTPUT_DIR, "warn_state_sector_month.csv"), index=False
    )
    
    print("Success!")

if __name__ == '__main__':
    main()
