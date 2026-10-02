"""
Plot seasonally adjusted WARN layoffs for the top 3 sectors (+ other) and for supersectors.

Inputs:  data/derived/aggregate/warn_sa_series.csv
Outputs: output/figures/explore/industry_trends_top3_other.{pdf,png},
         output/figures/explore/supersector_trends.{pdf,png}
Network: none.

Usage: .venv/bin/python code/explore/plot_industry_trends.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os

import project

# Configuration
DATA_DIR = project.data_derived("aggregate")
OUTPUT_DIR = project.output("figures", "explore")

os.makedirs(OUTPUT_DIR, exist_ok=True)

def load_data():
    """Load SA series data."""
    sa_path = os.path.join(DATA_DIR, "warn_sa_series.csv")
    df = pd.read_csv(sa_path)
    df['date'] = pd.to_datetime(df['date'], format='mixed')
    return df

def plot_top_sectors(df):
    """Plot Top 3 Sectors + Other."""
    # Filter for Sectors
    df_sector = df[df['series_type'] == 'Sector'].copy()
    
    # Pivot SA and Raw
    df_sa = df_sector.pivot(index='date', columns='series_id', values='value_sa').fillna(0)
    df_raw = df_sector.pivot(index='date', columns='series_id', values='value_raw').fillna(0)
    
    # Calculate total layoffs per sector (using SA)
    sector_totals = df_sa.sum().sort_values(ascending=False)
    
    # Identify Top 3
    top_3 = sector_totals.head(3).index.tolist()
    print(f"Top 3 Sectors: {top_3}")
    
    # Calculate "Other"
    other_cols = [c for c in df_sa.columns if c not in top_3]
    df_sa['Other'] = df_sa[other_cols].sum(axis=1)
    df_raw['Other'] = df_raw[other_cols].sum(axis=1)
    
    # Select columns to plot
    plot_cols = top_3 + ['Other']
    
    # Calculate 6-month EMA of SA
    df_ema = df_sa[plot_cols].ewm(span=6, adjust=False).mean()
    
    # Plot
    fig, axes = plt.subplots(len(plot_cols), 1, figsize=(12, 10), sharex=True)
    
    palette = sns.color_palette("tab10", n_colors=len(plot_cols))
    
    for i, col in enumerate(plot_cols):
        ax = axes[i]
        color = palette[i]
        
        # Raw series (light)
        ax.plot(df_raw.index, df_raw[col], color=color, alpha=0.25, label='Raw')
        
        # EMA (dark)
        ax.plot(df_ema.index, df_ema[col], color=color, linewidth=2, label='6-Month EMA')
        
        # Scale Y-axis (0 to 10% higher than highest raw SA value outside 2020-2021)
        mask_valid = ~df_sa.index.year.isin([2020, 2021])
        max_val = df_sa.loc[mask_valid, col].max()
        
        if pd.notna(max_val) and max_val > 0:
            ax.set_ylim(0, max_val * 1.1)
        
        ax.set_title(col, fontweight='bold')
        ax.grid(True, alpha=0.3)
        
        # Annotate last point (only for the first subplot to avoid clutter, or all?)
        # User asked for "a label to the last month", implying it should be visible.
        # Let's add it to the last subplot or the one with the latest data.
        # Assuming all series end at the same time.
        last_date = df_ema.index[-1]
        last_val = df_ema[col].iloc[-1]
        if pd.notna(last_val):
            label_text = last_date.strftime("%b") + ".*"
            ax.annotate(label_text, 
                        xy=(last_date, last_val), 
                        xytext=(5, 0), textcoords='offset points',
                        va='center',
                        fontsize=8, color='black')

    # Add footnote
    # Get month name from the last date of the last plotted series
    last_month_name = df_ema.index[-1].strftime("%B")
    
    # Use the last axis to place text aligned with the left spine
    # transform=axes[-1].transAxes means (0,0) is bottom-left of the axis
    # y=-0.4 puts it below the x-axis labels
    axes[-1].text(0, -0.4, f"* {last_month_name} value may be revised as more notices are received", 
                  transform=axes[-1].transAxes, ha="left", fontsize=8, style='italic')
    
    plt.xlabel("Date")
    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "industry_trends_top3_other.pdf")
    plt.savefig(output_path)
    plt.savefig(output_path.replace(".pdf", ".png"), dpi=300)
    print(f"Saved {output_path} and PNG")
    plt.close()

def plot_supersectors(df):
    """Plot Goods vs Services."""
    # Filter for Supersectors
    df_super = df[df['series_type'] == 'SuperSector_National'].copy()
    
    # Pivot
    df_sa = df_super.pivot(index='date', columns='series_id', values='value_sa').fillna(0)
    df_raw = df_super.pivot(index='date', columns='series_id', values='value_raw').fillna(0)
    
    # Ensure we have Goods and Services
    cols = ['Goods', 'Services']
    if not all(c in df_sa.columns for c in cols):
        print("Missing Goods or Services columns in supersector data.")
        return
        
    # Calculate 6-month EMA of SA
    df_ema = df_sa[cols].ewm(span=6, adjust=False).mean()
    
    # Plot
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    
    colors = {'Goods': '#D55E00', 'Services': '#0072B2'} # Colorblind friendly
    
    for i, col in enumerate(cols):
        ax = axes[i]
        color = colors[col]
        
        # Raw series (light)
        ax.plot(df_raw.index, df_raw[col], color=color, alpha=0.25, label='Raw')
        
        # EMA of SA (dark)
        ax.plot(df_ema.index, df_ema[col], color=color, linewidth=2.5, label='6-Month EMA (SA)')
        
        # Scale Y-axis (0 to 10% higher than highest raw SA value outside 2020-2021)
        mask_valid = ~df_sa.index.year.isin([2020, 2021])
        max_val = df_sa.loc[mask_valid, col].max()
        
        if pd.notna(max_val) and max_val > 0:
            ax.set_ylim(0, max_val * 1.1)
        
        # Use "Providing" for Services, "Producing" for Goods
        industry_type = "Producing" if col == "Goods" else "Providing"
        ax.set_title(f"{col}-{industry_type} Industries", fontweight='bold')
        ax.grid(True, alpha=0.3)
        if i == 0:
            ax.legend(loc='upper left')
            
        # Annotate last point
        last_date = df_ema.index[-1]
        last_val = df_ema[col].iloc[-1]
        if pd.notna(last_val):
            label_text = last_date.strftime("%b") + ".*"
            ax.annotate(label_text, 
                        xy=(last_date, last_val), 
                        xytext=(5, 0), textcoords='offset points',
                        va='center',
                        fontsize=8, color='black')

    # Add footnote
    # Get month name from the last date of the last plotted series
    last_month_name = df_ema.index[-1].strftime("%B")
    
    # Use the last axis to place text aligned with the left spine
    axes[-1].text(0, -0.3, f"* {last_month_name} value may be revised as more notices are received", 
                  transform=axes[-1].transAxes, ha="left", fontsize=8, style='italic')

    plt.xlabel("Date")
    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "supersector_trends.pdf")
    plt.savefig(output_path)
    plt.savefig(output_path.replace(".pdf", ".png"), dpi=300)
    print(f"Saved {output_path} and PNG")
    plt.close()

def main():
    print("Loading data...")
    df = load_data()
    
    print("Plotting Top 3 Sectors + Other...")
    plot_top_sectors(df)
    
    print("Plotting Supersectors...")
    plot_supersectors(df)

if __name__ == '__main__':
    main()
