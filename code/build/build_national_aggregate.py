# -*- coding: utf-8 -*-
"""
Build the national WARN series (sum of sector SA series, plus 6-month EMA) and plot it.

Inputs:  data/derived/aggregate/warn_sa_series.csv
Outputs: data/derived/aggregate/warn_national_aggregate.csv,
         output/figures/explore/national_aggregate_plot.pdf
Network: none.

Usage: .venv/bin/python code/build/build_national_aggregate.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

import project

# Configuration
INPUT_DIR = project.data_derived("aggregate")
OUTPUT_DIR = project.data_derived("aggregate")
FIGURES_DIR = project.output("figures", "explore")

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(FIGURES_DIR, exist_ok=True)

EMA_WINDOW = 6

def aggregate_national_warn(sa_data, min_states_threshold=5):
    # 1. Create National Total from Sectors
    national_total = sa_data[sa_data['series_type'] == 'Sector'].groupby('date').agg({
        'value_raw': 'sum',
        'value_sa': 'sum'
    }).reset_index()
    
    national_total['series_type'] = 'National'
    national_total['series_id'] = 'Total'
    national_total['value_sa_ema'] = national_total['value_sa'].ewm(span=EMA_WINDOW, adjust=False).mean()
    
    # 2. Add EMA to Sector Series
    sector_with_ema = sa_data[sa_data['series_type'] == 'Sector'].copy()
    sector_with_ema = sector_with_ema.sort_values(['series_id', 'date'])
    sector_with_ema['value_sa_ema'] = sector_with_ema.groupby('series_id')['value_sa'].transform(
        lambda x: x.ewm(span=EMA_WINDOW, adjust=False).mean()
    )
    
    # 3. Combine
    national_aggregate = pd.concat([national_total, sector_with_ema], ignore_index=True)
    
    # 4. Filter by Minimum State Count
    state_counts = sa_data[sa_data['series_type'] == 'State'].groupby('date')['series_id'].nunique().reset_index()
    state_counts.columns = ['date', 'n_states']
    
    valid_dates = state_counts[state_counts['n_states'] >= min_states_threshold]
    
    if not valid_dates.empty:
        start_date = valid_dates['date'].min()
        national_aggregate = national_aggregate[national_aggregate['date'] >= start_date]
    else:
        print(f"Warning: No months found with >= {min_states_threshold} states!")
        
    return national_aggregate

def main():
    print("Loading SA data...")
    sa_path = os.path.join(INPUT_DIR, "warn_sa_series.csv")
    
    if os.path.exists(sa_path):
        sa_data = pd.read_csv(sa_path)
        sa_data['date'] = pd.to_datetime(sa_data['date'])
        
        print("Aggregating national data...")
        national_aggregate = aggregate_national_warn(sa_data)
        
        # Export
        output_path = os.path.join(OUTPUT_DIR, "warn_national_aggregate.csv")
        national_aggregate.to_csv(output_path, index=False)
        print(f"Saved to {output_path}")
        
        # Plot
        print("Creating visualization...")
        plot_data = national_aggregate[national_aggregate['series_type'] == 'National']
        
        plt.figure(figsize=(12, 8))
        plt.plot(plot_data['date'], plot_data['value_sa'], label='Seasonally Adjusted', color='grey', alpha=0.6)
        plt.plot(plot_data['date'], plot_data['value_sa_ema'], label='6-Month EMA', color='darkblue', linewidth=2)
        
        plt.title("WARN National Layoffs (Seasonally Adjusted)")
        plt.ylabel("Implied Layoffs")
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.ylim(0, 75000)
        
        # Add label for last data point
        if not plot_data.empty:
            last_point = plot_data.iloc[-1]
            last_date = last_point['date']
            last_val = last_point['value_sa_ema']
            label_text = last_date.strftime("%b")
            plt.text(last_date, last_val, f"  {label_text}", va='center', fontsize=10, fontweight='bold')
        
        plot_path = os.path.join(FIGURES_DIR, "national_aggregate_plot.pdf")
        plt.savefig(plot_path)
        print(f"Plot saved to {plot_path}")
        
    else:
        print("SA input file not found.")

if __name__ == '__main__':
    main()
