# -*- coding: utf-8 -*-
"""
Visualize Forecast Trajectories
Plots history and forecast for Baseline, WARN Hat, and WARN Hat + Goods/Services.
Fixed vintage: December 2024 (h=0), showing all available real data during forecast period.
"""

import os
import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime
from dateutil.relativedelta import relativedelta

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
ERRORS_FILE = os.path.join(PROJECT_ROOT, "results/analysis/forecasts/forecast_errors.csv")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/analysis/figures")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Fixed vintage for this script
VINTAGE_DATE = pd.Timestamp("2024-12-01")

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

def plot_forecast_trajectories():
    print("Loading forecast errors...")
    try:
        df_errors = pd.read_csv(ERRORS_FILE)
        df_errors['origin_date'] = pd.to_datetime(df_errors['origin_date'], format='mixed')
        df_errors['target_date'] = pd.to_datetime(df_errors['target_date'], format='mixed')
    except FileNotFoundError:
        print(f"Error: {ERRORS_FILE} not found.")
        print(f"Please run: python code/analysis/forecasting_exercise.py --only_vintage 2024-12-01")
        return

    # Use fixed vintage: December 2024 with h=0
    vintage_date = VINTAGE_DATE
    
    # Check if data exists for this vintage
    models_to_plot = ['Baseline', 'WARN_hat', 'WARN_hat_plus_goods_services']
    vintage_data = df_errors[df_errors['origin_date'] == vintage_date]
    
    if vintage_data.empty:
        print(f"No data found for vintage {vintage_date.date()}")
        print(f"Please run: python code/analysis/forecasting_exercise.py --only_vintage 2024-12-01")
        return

    print(f"Plotting for vintage: {vintage_date.date()} (December 2024 = h=0)")

    # Filter for vintage and models
    # Include h=0 and forecast horizons up to 12
    df_vintage = df_errors[
        (df_errors['origin_date'] == vintage_date) &
        (df_errors['model'].isin(models_to_plot)) &
        (df_errors['horizon'] >= 0) & # Include h=0 (December 2024)
        (df_errors['horizon'] <= 12) # Show 12 months of forecast
    ]

    if df_vintage.empty:
        print(f"No data found for vintage {vintage_date.date()}")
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

    # Combine history and actual data into one continuous series
    # Get history before vintage
    df_hist_plot = df_history[df_history.index >= (vintage_date - relativedelta(months=12))]
    df_hist_plot = df_hist_plot[df_hist_plot.index < vintage_date]

    # Get actual data from h=0 onwards (forecast period)
    df_actuals_forecast = df_vintage[
        (df_vintage['model'] == 'Baseline') & 
        (df_vintage['act_ur'].notna())
    ][['target_date', 'act_ur']].drop_duplicates().set_index('target_date')
    
    # Combine into single series
    all_actuals_ur = pd.concat([
        df_hist_plot[['act_ur']],
        df_actuals_forecast
    ]).sort_index()
    
    # Plot as single continuous line
    ax.plot(all_actuals_ur.index, all_actuals_ur['act_ur'], 
            color='black', linewidth=2, label='Actual', zorder=10)
    
    # Get last PRE-VINTAGE actual point for connecting forecasts (November 2024)
    last_pre_vintage_date = df_hist_plot.index[-1]
    last_pre_vintage_ur = df_hist_plot['act_ur'].iloc[-1]

    # Plot Forecasts (connect from last pre-vintage month to forecast)
    for model in models_to_plot:
        df_model = df_vintage[df_vintage['model'] == model].sort_values('horizon').reset_index(drop=True)
        if df_model.empty:
            continue

        # Prepend last pre-vintage actual point for continuity
        dates = [last_pre_vintage_date] + df_model['target_date'].tolist()
        values = [last_pre_vintage_ur] + df_model['pred_ur'].tolist()

        color = colors.get(model, 'blue')
        label = label_map.get(model, model)
        ax.plot(dates, values, color=color, linestyle=styles.get(model, '-'),
                linewidth=2, label=label)

        # Add Confidence Intervals (68% Asymmetric: 16th to 84th percentile)
        model_quantiles = quantiles_df[quantiles_df['model'] == model]
        if not model_quantiles.empty:
            # Merge to get Quantiles
            df_model_ci = df_model.merge(model_quantiles[['horizon', 'ur_q05', 'ur_q95']], on='horizon', how='left')

            # CI = Forecast - Error Quantile
            # Error = Forecast - Actual => Actual = Forecast - Error
            # Lower Bound of Actual corresponds to subtracting the largest positive error (95th percentile)
            # Upper Bound of Actual corresponds to subtracting the largest negative error (5th percentile)
            ci_lower = [last_pre_vintage_ur] + (df_model['pred_ur'] - df_model_ci['ur_q95']).tolist()
            ci_upper = [last_pre_vintage_ur] + (df_model['pred_ur'] - df_model_ci['ur_q05']).tolist()

            ax.fill_between(dates, ci_lower, ci_upper, color=color, alpha=0.15, edgecolor='none')

    ax.set_title(f"Unemployment Rate Forecast (SSUR)\n(December 2024 = h=0)")
    ax.set_ylabel("Unemployment Rate (%)")
    ax.set_xlabel("")
    
    # Improve Legend
    ax.legend(frameon=True, framealpha=0.9, loc='best')
    
    # Remove top and right spines
    sns.despine(ax=ax)
    
    # 2. Private Employment Change (d_uspriv)
    ax = axes[1]

    # Calculate actual changes for history
    df_history['d_uspriv'] = df_history['act_uspriv'].diff()
    df_hist_diff = df_history[df_history.index >= (vintage_date - relativedelta(months=12))]
    df_hist_diff = df_hist_diff[df_hist_diff.index < vintage_date]

    # Get actual employment changes from h=0 onwards (forecast period)
    df_actuals_emp_forecast = df_vintage[
        (df_vintage['model'] == 'Baseline') & 
        (df_vintage['act_d_uspriv'].notna())
    ][['target_date', 'act_d_uspriv']].drop_duplicates().set_index('target_date')
    
    # Combine into single series
    all_actuals_emp = pd.concat([
        df_hist_diff[['d_uspriv']].rename(columns={'d_uspriv': 'act_d_uspriv'}),
        df_actuals_emp_forecast
    ]).sort_index()
    
    # Plot as single continuous line
    ax.plot(all_actuals_emp.index, all_actuals_emp['act_d_uspriv'], 
            color='black', linewidth=2, label='Actual', zorder=10)
    
    # Get last PRE-VINTAGE actual point for connecting forecasts (November 2024)
    last_pre_vintage_date_emp = df_hist_diff.index[-1]
    last_pre_vintage_emp = df_hist_diff['d_uspriv'].iloc[-1]

    # Plot Forecasts (connect from last pre-vintage month to forecast)
    for model in models_to_plot:
        df_model = df_vintage[df_vintage['model'] == model].sort_values('horizon').reset_index(drop=True)
        if df_model.empty:
            continue

        # Prepend last pre-vintage actual point for continuity
        dates = [last_pre_vintage_date_emp] + df_model['target_date'].tolist()
        values = [last_pre_vintage_emp] + df_model['pred_d_uspriv'].tolist()

        color = colors.get(model, 'blue')
        label = label_map.get(model, model)
        ax.plot(dates, values, color=color, linestyle=styles.get(model, '-'),
                linewidth=2, label=label)

        # Add Confidence Intervals (68% Asymmetric)
        model_quantiles = quantiles_df[quantiles_df['model'] == model]
        if not model_quantiles.empty:
            df_model_ci = df_model.merge(model_quantiles[['horizon', 'uspriv_q05', 'uspriv_q95']], on='horizon', how='left')

            ci_lower = [last_pre_vintage_emp] + (df_model['pred_d_uspriv'] - df_model_ci['uspriv_q95']).tolist()
            ci_upper = [last_pre_vintage_emp] + (df_model['pred_d_uspriv'] - df_model_ci['uspriv_q05']).tolist()

            ax.fill_between(dates, ci_lower, ci_upper, color=color, alpha=0.15, edgecolor='none')
        
    ax.set_title(f"Private Employment Change Forecast (VAR)\n(December 2024 = h=0)")
    ax.set_ylabel("Monthly Change (Thousands)")
    ax.set_xlabel("")
    ax.legend(frameon=True, framealpha=0.9, loc='best')
    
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
    plot_forecast_trajectories()
