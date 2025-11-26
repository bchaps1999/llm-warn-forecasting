# -*- coding: utf-8 -*-
"""
Visualize WARN State Factor (K&L Figure 4 Replication)
Replaces code/dfm/02a_visualize_state_factor.R
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
INPUT_FILE = os.path.join(PROJECT_ROOT, "results/dfm/warn_dfm_results.csv")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/dfm/figures")

os.makedirs(OUTPUT_DIR, exist_ok=True)

def main():
    print("Loading WARN state factor...")
    if not os.path.exists(INPUT_FILE):
        print("Input file not found.")
        return
        
    df = pd.read_csv(INPUT_FILE, index_col=0)
    df.index = pd.to_datetime(df.index)
    
    print(f"Loaded {len(df)} observations from {df.index.min().date()} to {df.index.max().date()}")
    
    # Recessions
    recessions = [
        ('2001-03-01', '2001-11-01'),
        ('2007-12-01', '2009-06-01'),
        ('2020-02-01', '2020-04-01')
    ]
    
    # Compute CIs
    df['se'] = np.sqrt(df['MSE'])
    df['ci95_lower'] = df['WARN Factor'] - 1.96 * df['se']
    df['ci95_upper'] = df['WARN Factor'] + 1.96 * df['se']
    
    # Plot 1: WARN Factor
    print("Creating WARN Factor plot...")
    fig, ax = plt.subplots(figsize=(10, 6))
    
    # Recessions
    for start, end in recessions:
        ax.axvspan(pd.to_datetime(start), pd.to_datetime(end), color='grey', alpha=0.3)
        
    ax.axhline(0, color='black', linewidth=0.5)
    ax.fill_between(df.index, df['ci95_lower'], df['ci95_upper'], color='grey', alpha=0.4, label='95% CI')
    ax.plot(df.index, df['WARN Factor'], color='black', linewidth=1.5, label='WARN Factor')
    
    ax.set_title("WARN Factor and 95 Percent Confidence Interval")
    ax.set_ylabel("Standard Deviations")
    ax.set_ylim(-3.5, 6.5)
    ax.grid(False)
    
    # Plot 2: WARN_hat
    print("Creating WARN_hat plot...")
    fig2, ax2 = plt.subplots(figsize=(10, 6))
    
    for start, end in recessions:
        ax2.axvspan(pd.to_datetime(start), pd.to_datetime(end), color='grey', alpha=0.3)
        
    ax2.axhline(0, color='black', linewidth=0.5)
    ax2.plot(df.index, df['WARN_hat'] / 1000, color='black', linewidth=1.5)
    
    ax2.set_title("Number of WARN Layoffs Implied by the WARN Factor")
    ax2.set_ylabel("Number of Workers (Thousands, SA)")
    ax2.set_ylim(0, 140)
    ax2.yaxis.set_major_formatter(ticker.StrMethodFormatter('{x:,.0f}'))
    ax2.grid(False)
    
    # Combined Plot
    print("Creating combined figure...")
    fig_comb, (ax_c1, ax_c2) = plt.subplots(2, 1, figsize=(10, 10))
    
    # Top
    for start, end in recessions:
        ax_c1.axvspan(pd.to_datetime(start), pd.to_datetime(end), color='grey', alpha=0.3)
    ax_c1.axhline(0, color='black', linewidth=0.5)
    ax_c1.fill_between(df.index, df['ci95_lower'], df['ci95_upper'], color='grey', alpha=0.4)
    ax_c1.plot(df.index, df['WARN Factor'], color='black', linewidth=1.5)
    ax_c1.set_title("WARN Factor and 95 Percent Confidence Interval")
    ax_c1.set_ylabel("Standard Deviations")
    ax_c1.set_ylim(-3.5, 6.5)
    
    # Bottom
    for start, end in recessions:
        ax_c2.axvspan(pd.to_datetime(start), pd.to_datetime(end), color='grey', alpha=0.3)
    ax_c2.axhline(0, color='black', linewidth=0.5)
    ax_c2.plot(df.index, df['WARN_hat'] / 1000, color='black', linewidth=1.5)
    ax_c2.set_title("Number of WARN Layoffs Implied by the WARN Factor")
    ax_c2.set_ylabel("Number of Workers (Thousands, SA)")
    ax_c2.set_ylim(0, 140)
    ax_c2.yaxis.set_major_formatter(ticker.StrMethodFormatter('{x:,.0f}'))
    
    plt.tight_layout()
    comb_path = os.path.join(OUTPUT_DIR, "warn_state_factor_combined.png")
    plt.savefig(comb_path, dpi=300)
    print(f"Saved to {comb_path}")
    
    # Scatter
    print("Creating scatter plot...")
    fig_sc, ax_sc = plt.subplots(figsize=(8, 6))
    ax_sc.scatter(df['WARN Factor'], df['WARN_hat'] / 1000, alpha=0.5)
    
    # Trend line
    z = np.polyfit(df['WARN Factor'], df['WARN_hat'] / 1000, 1)
    p = np.poly1d(z)
    ax_sc.plot(df['WARN Factor'], p(df['WARN Factor']), "b--")
    
    ax_sc.set_title("WARN Factor vs Implied Layoffs")
    ax_sc.set_xlabel("WARN Factor (Standard Deviations)")
    ax_sc.set_ylabel("WARN_hat (Thousands)")
    
    sc_path = os.path.join(OUTPUT_DIR, "warn_factor_scatter.pdf")
    plt.savefig(sc_path)
    print(f"Saved to {sc_path}")
    
    # Summary Stats
    print("\nSUMMARY STATISTICS")
    print("="*80)
    print("\nWARN Factor:")
    print(df['WARN Factor'].describe())
    print("\nWARN_hat (Thousands):")
    print((df['WARN_hat']/1000).describe())
    print(f"\nCorrelation: {df['WARN Factor'].corr(df['WARN_hat']):.3f}")

if __name__ == '__main__':
    main()
