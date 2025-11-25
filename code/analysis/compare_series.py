# -*- coding: utf-8 -*-
"""
Formal Series Comparison: National Aggregate vs K&L Series
Replaces code/analysis/01_compare_series.R
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
WARN_AGG_FILE = os.path.join(PROJECT_ROOT, "results/build/aggregate/warn_national_aggregate.csv")
KL_JOLTS_FILE = os.path.join(PROJECT_ROOT, "attic/KL_JAE_rep_files/Sections2_3/data/data_output/step1_final_dataset_by_timenotice_sa_JOLTS.csv")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/analysis/figures")

os.makedirs(OUTPUT_DIR, exist_ok=True)

def generate_comparison(data, start_year, end_year, suffix):
    print(f"\nGenerating comparison for {start_year}-{end_year}...")
    
    # Filter Data
    mask = (data['date'].dt.year >= start_year) & (data['date'].dt.year <= end_year)
    plot_data = data[mask].copy()
    plot_data = plot_data.dropna(subset=['warn_sa', 'kl_jolts_sa'])
    
    if plot_data.empty:
        print("No overlapping data found.")
        return
        
    # Correlation
    cor_data = plot_data[['warn_sa', 'kl_warn_hat_sa', 'kl_jolts_sa']].dropna()
    cor_matrix = cor_data.corr()
    cor_matrix.columns = ["Our WARN", "K&L WARN", "K&L JOLTS"]
    cor_matrix.index = ["Our WARN", "K&L WARN", "K&L JOLTS"]
    
    print("Correlation Matrix:")
    print(cor_matrix.round(3))
    
    # Visualization
    fig, ax1 = plt.subplots(figsize=(10, 6))
    
    # Left Axis: WARN
    ax1.plot(plot_data['date'], plot_data['warn_sa'], color='#E41A1C', linewidth=2, label='Our WARN')
    ax1.plot(plot_data['date'], plot_data['kl_warn_hat_sa'], color='#377EB8', linewidth=2, linestyle='--', label='K&L WARN')
    ax1.set_ylabel("WARN Layoffs (Thousands, SA)", color='black')
    ax1.tick_params(axis='y', labelcolor='black')
    ax1.yaxis.set_major_formatter(ticker.StrMethodFormatter('{x:,.0f}'))
    
    # Right Axis: JOLTS
    ax2 = ax1.twinx()
    ax2.plot(plot_data['date'], plot_data['kl_jolts_sa'], color='#4DAF4A', linewidth=2, label='K&L JOLTS')
    ax2.set_ylabel("JOLTS Layoffs (Thousands, SA)", color='black')
    ax2.tick_params(axis='y', labelcolor='black')
    ax2.yaxis.set_major_formatter(ticker.StrMethodFormatter('{x:,.0f}'))
    
    # Title and Legend
    plt.title(f"WARN vs JOLTS ({start_year}-{end_year})\nComparison of Our National Aggregate with K&L Series")
    
    # Combine legends
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='lower center', bbox_to_anchor=(0.5, -0.2), ncol=3)
    
    plt.tight_layout()
    
    filename = os.path.join(OUTPUT_DIR, f"comparison_{suffix}.pdf")
    plt.savefig(filename)
    print(f"Plot saved to: {filename}")
    plt.close()

def main():
    print("Loading data...")
    
    # Load Our WARN
    if not os.path.exists(WARN_AGG_FILE):
        print("WARN aggregate file not found.")
        return
        
    warn_data = pd.read_csv(WARN_AGG_FILE)
    warn_data['date'] = pd.to_datetime(warn_data['date'])
    warn_data = warn_data[(warn_data['series_type'] == 'National') & (warn_data['series_id'] == 'Total')]
    warn_data = warn_data[['date', 'value_sa']].rename(columns={'value_sa': 'warn_sa'})
    warn_data['warn_sa'] = warn_data['warn_sa'] / 1000 # Thousands
    
    # Load K&L Data
    if not os.path.exists(KL_JOLTS_FILE):
        print("K&L JOLTS file not found.")
        return
        
    kl_data = pd.read_csv(KL_JOLTS_FILE)
    kl_data['date'] = pd.to_datetime(kl_data[['year', 'month']].assign(day=1))
    kl_data = kl_data[['date', 'layoffs_JOLTS_SA', 'num_affected_sa']]
    kl_data = kl_data.rename(columns={'layoffs_JOLTS_SA': 'kl_jolts_sa', 'num_affected_sa': 'kl_warn_hat_sa'})
    kl_data['kl_warn_hat_sa'] = kl_data['kl_warn_hat_sa'] / 1000 # Thousands
    
    # Merge
    full_data = pd.merge(warn_data, kl_data, on='date', how='outer').sort_values('date')
    
    # Run Comparisons
    generate_comparison(full_data, 2006, 2019, "2006_2019")
    generate_comparison(full_data, 2006, 2021, "2006_2021")

if __name__ == '__main__':
    main()
