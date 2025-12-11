# -*- coding: utf-8 -*-
"""
Visualize Forecast Trajectories
Plots history and forecast for Baseline, WARN Hat, and WARN Hat + Goods/Services.
"""

import os
import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import argparse
import subprocess
from datetime import datetime
from dateutil.relativedelta import relativedelta

# Add path to load_macro_data
# current_dir = os.path.dirname(os.path.abspath(__file__))
# sys.path.append(current_dir)
# from forecasting_exercise import load_macro_data

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
ERRORS_FILE = os.path.join(PROJECT_ROOT, "results/analysis/forecasts/forecast_errors.csv")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/analysis/figures")
os.makedirs(OUTPUT_DIR, exist_ok=True)

def get_history_from_errors(df_errors, end_date, months=12):
    """
    Reconstruct history from actuals in forecast_errors.csv
    """
    start_date = end_date - relativedelta(months=months)
    
    # Get all unique target_dates and their actuals
    # We prefer actuals from recent vintages if there are revisions, but here we assume they are constant
    # or we just take the first available.
    
    df_actuals = df_errors[['target_date', 'act_ur', 'act_uspriv']].dropna().drop_duplicates(subset=['target_date'])
    df_actuals = df_actuals.set_index('target_date').sort_index()
    
    # Filter for range
    # We need start_date to end_date
    # For USPRIV diff, we might need one extra month before
    start_date_extended = start_date - relativedelta(months=1)
    
    df_hist = df_actuals[(df_actuals.index >= start_date_extended) & (df_actuals.index <= end_date)]
    
    return df_hist

def calculate_rmspe(df_errors):
    """
    Calculate RMSPE for each model and horizon based on historical errors.
    """
    # Filter out the current vintage if it's in there (we want historical performance)
    # Actually, we want all available errors to estimate performance.
    # But if we are plotting for a specific vintage, we shouldn't use its own error (which is 0 or unknown)
    # Usually we use a rolling window or full sample. Let's use full sample available.
    
    # Filter for Post-2008 sample as requested
    df_errors = df_errors[df_errors['target_date'] >= '2008-01-01']
    
    # Group by model and horizon
    # Calculate 16th and 84th percentiles for 68% Asymmetric CIs
    quantiles = df_errors.groupby(['model', 'horizon']).agg({
        'error_ur': [lambda x: np.nanpercentile(x, 16), lambda x: np.nanpercentile(x, 84)],
        'error_d_uspriv': [lambda x: np.nanpercentile(x, 16), lambda x: np.nanpercentile(x, 84)]
    })
    
    # Flatten columns
    quantiles.columns = ['_'.join(col).strip() for col in quantiles.columns.values]
    
    # Rename for clarity
    quantiles = quantiles.rename(columns={
        'error_ur_<lambda_0>': 'ur_q05',
        'error_ur_<lambda_1>': 'ur_q95',
        'error_d_uspriv_<lambda_0>': 'uspriv_q05',
        'error_d_uspriv_<lambda_1>': 'uspriv_q95'
    }).reset_index()
    
    return quantiles

def run_forecasting_for_vintage(vintage_date):
    """
    Run the forecasting exercise for a specific vintage.
    """
    print(f"Running forecasting exercise for {vintage_date.date()}...")
    script_path = os.path.join(os.path.dirname(PROJECT_ROOT), "warn/code/analysis/forecasting_exercise.py")
    
    # Use the same python interpreter as the current process
    python_executable = sys.executable
    
    cmd = [python_executable, script_path, "--only_vintage", str(vintage_date.date())]
    
    try:
        subprocess.check_call(cmd)
        print("Forecasting completed successfully.")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error running forecasting script: {e}")
        return False

def plot_forecast_trajectories(vintage_date=None, auto_run=False):
    print("Loading forecast errors...")
    try:
        df_errors = pd.read_csv(ERRORS_FILE)
        df_errors['origin_date'] = pd.to_datetime(df_errors['origin_date'], format='mixed')
        df_errors['target_date'] = pd.to_datetime(df_errors['target_date'], format='mixed')
    except FileNotFoundError:
        df_errors = pd.DataFrame(columns=['origin_date', 'target_date', 'model', 'horizon', 'pred_ur', 'pred_d_uspriv', 'act_ur', 'act_uspriv'])
        print(f"Warning: {ERRORS_FILE} not found. Will attempt to run forecasting.")

    # Select Vintage
    if vintage_date is None:
        # Default to the last available September vintage
        # "Sept = h = 0"
        if not df_errors.empty:
            sept_vintages = df_errors[df_errors['origin_date'].dt.month == 9]['origin_date'].unique()
            if len(sept_vintages) > 0:
                vintage_date = sept_vintages.max()
                print(f"Selected latest September vintage: {pd.to_datetime(vintage_date).date()}")
            else:
                vintage_date = df_errors['origin_date'].max()
                print(f"No September vintage found. Defaulting to latest: {pd.to_datetime(vintage_date).date()}")
        else:
            print("No existing data found.")
            if not auto_run:
                return
            # If no date provided and no data, default to a recent September?
            # Let's say Sept 2025 as requested
            vintage_date = pd.Timestamp("2025-09-01")
    else:
        vintage_date = pd.to_datetime(vintage_date)

    # Check if data exists for this vintage
    has_data = False
    if not df_errors.empty:
        models_to_plot = ['Baseline', 'WARN_hat', 'WARN_hat_plus_goods_services']
        # Check if we have at least one of the models
        vintage_data = df_errors[df_errors['origin_date'] == vintage_date]
        if not vintage_data.empty:
            has_data = True
    
    if not has_data:
        print(f"No data found for vintage {vintage_date.date()}")
        if auto_run:
            success = run_forecasting_for_vintage(vintage_date)
            if success:
                # Reload errors
                df_errors = pd.read_csv(ERRORS_FILE)
                df_errors['origin_date'] = pd.to_datetime(df_errors['origin_date'], format='mixed')
                df_errors['target_date'] = pd.to_datetime(df_errors['target_date'], format='mixed')
            else:
                return
        else:
            print("Use --auto_run to automatically run the forecasting script.")
            return

    print(f"Plotting for vintage: {vintage_date.date()}")

    # Filter for vintage and models
    models_to_plot = ['Baseline', 'WARN_hat', 'WARN_hat_plus_goods_services']
    df_vintage = df_errors[
        (df_errors['origin_date'] == vintage_date) &
        (df_errors['model'].isin(models_to_plot)) &
        (df_errors['horizon'] > 0) & # Remove h=0 as requested
        (df_errors['horizon'] <= 12) # Only show 12 months of forecast
    ]

    if df_vintage.empty:
        print(f"No data found for vintage {vintage_date.date()} after reload.")
        return

    # Calculate Quantiles for Asymmetric CIs
    quantiles_df = calculate_rmspe(df_errors)

    # Load History (Reconstructed)
    df_history = get_history_from_errors(df_errors, vintage_date, months=12)
    
    if df_history.empty:
        print("Could not reconstruct history from forecast_errors.csv")
        return

    # Plotting
    # Professional Style
    plt.rcParams.update({
        'font.family': 'serif',
        'font.size': 12,
        'axes.labelsize': 14,
        'axes.titlesize': 16,
        'xtick.labelsize': 11,
        'ytick.labelsize': 11,
        'legend.fontsize': 11,
        'figure.titlesize': 18
    })
    sns.set_style("whitegrid", {'grid.linestyle': ':'})
    
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    
    # Colors (Professional Palette)
    colors = {
        'Baseline': '#555555',       # Dark Grey
        'WARN_hat': '#0072B2',       # Blue
        'WARN_hat_plus_goods_services': '#E69F00' # Orange
    }
    styles = {
        'Baseline': '--', 
        'WARN_hat': '-', 
        'WARN_hat_plus_goods_services': '-.'
    }
    
    # Clean Labels for Legend
    label_map = {
        'Baseline': 'Baseline',
        'WARN_hat': 'WARN Hat',
        'WARN_hat_plus_goods_services': 'WARN Hat + Goods/Services'
    }
    
    # 1. Unemployment Rate
    ax = axes[0]
    
    # Filter history for plot (exclude the extra month used for diff)
    df_hist_plot = df_history[df_history.index >= (vintage_date - relativedelta(months=12))]
    
    # Plot History
    ax.plot(df_hist_plot.index, df_hist_plot['act_ur'], color='black', linewidth=2, label='History')
    
    # Plot Forecasts
    # Connect forecast to last history point
    if not df_hist_plot.empty:
        last_hist_date = df_hist_plot.index[-1]
        last_hist_val = df_hist_plot['act_ur'].iloc[-1]
    else:
        last_hist_date = vintage_date
        last_hist_val = np.nan # Should not happen if history exists
    
    # colors and styles defined above
    
    for model in models_to_plot:
        df_model = df_vintage[df_vintage['model'] == model].sort_values('horizon').reset_index(drop=True)
        if df_model.empty:
            continue
            
        # Prepend last history point for continuity
        dates = [last_hist_date] + df_model['target_date'].tolist()
        values = [last_hist_val] + df_model['pred_ur'].tolist()
        
        color = colors.get(model, 'blue')
        label = label_map.get(model, model)
        ax.plot(dates, values, color=color, linestyle=styles.get(model, '-'), 
                linewidth=2, label=label)
        
        # Add Confidence Intervals (90% Asymmetric: 5th to 95th percentile)
        model_quantiles = quantiles_df[quantiles_df['model'] == model]
        if not model_quantiles.empty:
            # Merge to get Quantiles
            df_model_ci = df_model.merge(model_quantiles[['horizon', 'ur_q05', 'ur_q95']], on='horizon', how='left')
            
            # CI = Forecast - Error Quantile
            # Error = Forecast - Actual => Actual = Forecast - Error
            # Lower Bound of Actual corresponds to subtracting the largest positive error (95th percentile)
            # Upper Bound of Actual corresponds to subtracting the largest negative error (5th percentile)
            ci_lower = [last_hist_val] + (df_model['pred_ur'] - df_model_ci['ur_q95']).tolist()
            ci_upper = [last_hist_val] + (df_model['pred_ur'] - df_model_ci['ur_q05']).tolist()
            
            ax.fill_between(dates, ci_lower, ci_upper, color=color, alpha=0.15, edgecolor='none')
            
            # Add a slightly darker border to CI for definition
            # ax.plot(dates, ci_lower, color=color, alpha=0.3, linewidth=0.5)
            # ax.plot(dates, ci_upper, color=color, alpha=0.3, linewidth=0.5)

    ax.set_title(f"Unemployment Rate Forecast (SSUR)\n(Vintage: {vintage_date.strftime('%b %Y')})")
    ax.set_ylabel("Unemployment Rate (%)")
    ax.set_xlabel("")
    
    # Improve Legend
    ax.legend(frameon=True, framealpha=0.9, loc='upper left')
    
    # Remove top and right spines
    sns.despine(ax=ax)
    
    # 2. Private Employment Change (d_uspriv)
    ax = axes[1]
    
    # Calculate actual changes for history
    df_history['d_uspriv'] = df_history['act_uspriv'].diff()
    df_hist_diff = df_history[df_history.index >= (vintage_date - relativedelta(months=12))]
    
    # Plot History
    ax.plot(df_hist_diff.index, df_hist_diff['d_uspriv'], color='black', linewidth=2, label='History')
    
    # Plot Forecasts
    if not df_hist_diff.empty:
        last_hist_diff = df_hist_diff['d_uspriv'].iloc[-1]
    else:
        last_hist_diff = np.nan
    
    for model in models_to_plot:
        df_model = df_vintage[df_vintage['model'] == model].sort_values('horizon').reset_index(drop=True)
        if df_model.empty:
            continue
            
        # Prepend last history point
        dates = [last_hist_date] + df_model['target_date'].tolist()
        values = [last_hist_diff] + df_model['pred_d_uspriv'].tolist()
        
        color = colors.get(model, 'blue')
        label = label_map.get(model, model)
        ax.plot(dates, values, color=color, linestyle=styles.get(model, '-'), 
                linewidth=2, label=label)
        
        # Add Confidence Intervals (90% Asymmetric)
        model_quantiles = quantiles_df[quantiles_df['model'] == model]
        if not model_quantiles.empty:
            df_model_ci = df_model.merge(model_quantiles[['horizon', 'uspriv_q05', 'uspriv_q95']], on='horizon', how='left')
            
            ci_lower = [last_hist_diff] + (df_model['pred_d_uspriv'] - df_model_ci['uspriv_q95']).tolist()
            ci_upper = [last_hist_diff] + (df_model['pred_d_uspriv'] - df_model_ci['uspriv_q05']).tolist()
            
            ax.fill_between(dates, ci_lower, ci_upper, color=color, alpha=0.15, edgecolor='none')
        
    ax.set_title(f"Private Employment Change Forecast (VAR)\n(Vintage: {vintage_date.strftime('%b %Y')})")
    ax.set_ylabel("Monthly Change (Thousands)")
    ax.set_xlabel("")
    ax.legend(frameon=True, framealpha=0.9, loc='upper left')
    
    # Remove top and right spines
    sns.despine(ax=ax)
    
    # Add Footnote
    plt.figtext(0.5, 0.01, 
                "Note: Shaded regions denote 68% asymmetric confidence intervals (16th-84th percentiles) based on historical forecast errors from the post-2008 sample.\n"
                "Unemployment Rate forecasts use the State-Space Unemployment Rate (SSUR) model. Private Employment forecasts use a direct VAR.",
                ha="center", fontsize=10, style='italic', color='#555555')
    
    plt.tight_layout(rect=[0, 0.05, 1, 1]) # Make room for footnote
    output_path = os.path.join(OUTPUT_DIR, f"forecast_trajectory_{vintage_date.date()}.png")
    plt.savefig(output_path, dpi=300)
    print(f"Saved plot to {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("date", nargs="?", help="Vintage date (YYYY-MM-DD)")
    parser.add_argument("--auto_run", action="store_true", help="Automatically run forecasting if data is missing")
    args = parser.parse_args()
    
    plot_forecast_trajectories(args.date, args.auto_run)
