# -*- coding: utf-8 -*-
"""
Current Period Forecast Visualization

This script uses the forecasting infrastructure to generate forecasts from the
most recent available data and creates visualizations comparing model trajectories.
"""

import os
import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime
from dateutil.relativedelta import relativedelta
from fredapi import Fred
from dotenv import load_dotenv

# Add path to forecasting modules
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, '../../'))
sys.path.append(os.path.join(project_root, 'code/analysis/dfm'))

# Import forecasting functions
sys.path.append(os.path.join(project_root, 'code/analysis'))
from forecasting_exercise import (
    load_warn_data, load_macro_data, seasonal_adjust_warn,
    estimate_dfm_factor, calc_labor_flows, run_var_forecast,
    seasonal_adjust_series, orthogonalize_sectors, extract_sector_factors
)

# Configuration
load_dotenv()
FRED_API_KEY = os.getenv("FRED_API_KEY")
OUTPUT_DIR = os.path.join(project_root, "results/analysis/figures")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Plotting style
sns.set_style("whitegrid")
sns.set_context("paper", font_scale=1.3)

# State exclusions (from forecasting_exercise.py)
EXCLUDED_STATES = ['AK', 'ID', 'KY', 'ND', 'NM', 'OK', 'RI', 'UT', 'WV']

def generate_current_forecast():
    """
    Generate forecasts from the most recent available data.
    Returns DataFrame with forecast trajectories for all models.
    """
    print("Loading WARN data...")
    df_state, df_sector = load_warn_data()

    # Determine valid start date
    counts = df_state.groupby('month')['state'].nunique()
    start_state = max(counts[counts >= 5].index.min(), pd.Timestamp("2000-01-01"))
    start_sector = df_sector['month'].min()
    valid_start = max(start_state, start_sector, pd.Timestamp("2000-01-01"))

    df_state = df_state[df_state['month'] >= valid_start]
    df_sector = df_sector[df_sector['month'] >= valid_start]

    print("Loading macro data...")
    df_macro = load_macro_data(valid_start)

    # Data availability note:
    # FRED macro data is typically published with a 1-month lag
    # For example, October 2025 unemployment data is released in early November
    # We use the most recent available data for pseudo real-time forecasting

    latest_macro_date = df_macro.index[-1]
    print(f"\nLatest available macro data: {latest_macro_date.strftime('%B %Y')}")
    print(f"Note: FRED macro data typically has ~1 month publication lag")

    # Use most recent date as forecast origin
    # In real-time, we forecast from T using data up to T-1
    curr_date = latest_macro_date  # Most recent macro data point
    est_date = curr_date - relativedelta(months=1)  # Estimate on T-1

    print(f"\nForecast origin: {curr_date.strftime('%B %Y')}")
    print(f"Estimation sample ends: {est_date.strftime('%B %Y')}")

    # Subset data for estimation
    curr_state = df_state[df_state['month'] <= est_date]
    curr_sector = df_sector[df_sector['month'] <= est_date]
    curr_macro = df_macro[df_macro.index <= est_date]

    # 1. Seasonal Adjustment (State-level WARN)
    print("Seasonal adjustment of state-level WARN data...")
    sa_state_data = {}
    for state_abbr in curr_state['state_abbr'].unique():
        if state_abbr in EXCLUDED_STATES:
            continue

        s_data = curr_state[curr_state['state_abbr'] == state_abbr].set_index('month')['layoffs_announced']
        s_data = s_data.asfreq('MS', fill_value=0)

        if len(s_data) < 24:
            continue

        try:
            sa_vals = seasonal_adjust_warn(s_data, test_mode=False)
            sa_state_data[state_abbr] = sa_vals
        except Exception as e:
            continue

    if not sa_state_data:
        print("Error: No state data available for DFM")
        return None

    df_state_sa = pd.DataFrame(sa_state_data)

    # 2. DFM Estimation
    print("Estimating DFM...")
    warn_hat, factor = estimate_dfm_factor(df_state_sa, test_mode=False)

    if warn_hat is None or factor is None:
        print("Warning: DFM estimation failed, WARN_hat models will be unavailable")
        has_dfm = False
    else:
        has_dfm = True
        warn_df = pd.DataFrame({
            'warn_hat': warn_hat,
            'factor': factor
        })
        warn_df['d_warn'] = warn_df['warn_hat'] - warn_df['warn_hat'].shift(1)
        warn_df['d_factor'] = warn_df['factor'] - warn_df['factor'].shift(1)

    # 3. SA Sector Data
    print("Seasonal adjustment of sector-level WARN data...")
    df_sector_wide = curr_sector.pivot(index='month', columns='sector', values='implied_national_layoffs').fillna(0)
    df_sector_sa = pd.DataFrame(index=df_sector_wide.index)
    for col in df_sector_wide.columns:
        data = df_sector_wide[[col]].to_numpy()
        sa = seasonal_adjust_series(data, col, 20000, 1e-3)
        df_sector_sa[col] = sa.flatten()

    warn_agg_series = df_sector_sa.sum(axis=1)

    if has_dfm:
        warn_df['warn_agg'] = warn_agg_series
        warn_df['d_warn_agg'] = warn_df['warn_agg'] - warn_df['warn_agg'].shift(1)
    else:
        warn_df = pd.DataFrame({
            'warn_agg': warn_agg_series
        })
        warn_df['d_warn_agg'] = warn_df['warn_agg'] - warn_df['warn_agg'].shift(1)

    # 4. Sector Factors
    print("Extracting sector factors...")
    if has_dfm:
        sector_factors = orthogonalize_sectors(df_sector_sa, warn_agg_series, n_factors=2)
        if sector_factors is None:
            print("Warning: Sector factor extraction failed")
            has_sectors = False
        else:
            has_sectors = True
    else:
        has_sectors = False

    # 5. Calculate Labor Flows
    print("Calculating labor flows...")
    df_flows = calc_labor_flows(curr_macro)

    # 6. Merge all VAR data
    if has_dfm and has_sectors:
        var_data = df_flows.join(warn_df).join(sector_factors).dropna()
    elif has_dfm:
        var_data = df_flows.join(warn_df).dropna()
    else:
        var_data = df_flows.join(warn_df).dropna()

    if len(var_data) < 12:
        print("Error: Not enough data for VAR estimation")
        return None

    # 7. Define Models
    base_cols = ['ln_find', 'ln_sep', 'd_ln_ur', 'ln_uic', 'd_uspriv']

    models = {
        'Baseline': base_cols,
    }

    if has_dfm:
        models['WARN_factor'] = base_cols + ['d_factor']
        models['WARN_hat'] = base_cols + ['d_warn']
        if has_sectors:
            models['WARN_hat_sectors'] = base_cols + ['d_warn', 'PC1', 'PC2']

    models['WARN_agg'] = base_cols + ['d_warn_agg']
    if has_sectors:
        models['WARN_agg_sectors'] = base_cols + ['d_warn_agg', 'PC1', 'PC2']

    # 8. Generate Forecasts
    print("Generating forecasts for all models...")
    forecast_horizon = 24  # 2 years ahead

    last_ur = curr_macro['UNRATE'].iloc[-1]
    last_pe = curr_macro['USPRIV'].iloc[-1]

    forecast_results = []

    for m_name, cols in models.items():
        print(f"  Forecasting with {m_name}...")

        # Check if cols exist
        valid_cols = [c for c in cols if c in var_data.columns]
        if len(valid_cols) != len(cols):
            print(f"    Skipping {m_name}: missing variables")
            continue

        # Estimate and Forecast
        fc_df = run_var_forecast(var_data[valid_cols], lags=2, horizon=forecast_horizon)

        if fc_df is None:
            print(f"    Skipping {m_name}: VAR estimation failed")
            continue

        # Recover forecast trajectories
        pred_d_pe = fc_df['d_uspriv'].values
        pred_g = fc_df['ln_find'].values
        pred_s = fc_df['ln_sep'].values
        pred_d_ln_ur = fc_df['d_ln_ur'].values

        # Employment changes (direct from VAR)
        fc_d_pe = pred_d_pe

        # UR: SSUR method
        fc_ur_ssur = []
        curr_ur_rec = last_ur / 100

        for h_idx in range(len(fc_df)):
            g_h = np.exp(pred_g[h_idx])
            s_h = np.exp(pred_s[h_idx])

            denom = s_h + g_h
            if denom < 1e-9 or np.isnan(denom):
                next_ur = curr_ur_rec
            else:
                ur_star = s_h / denom
                lam = np.exp(-denom)
                next_ur = (1 - lam) * ur_star + lam * curr_ur_rec

            fc_ur_ssur.append(next_ur * 100)
            curr_ur_rec = next_ur

        # UR: VAR direct method
        fc_ur_var = []
        curr_ln_ur = np.log(last_ur)

        for h_idx in range(len(fc_df)):
            next_ln_ur = curr_ln_ur + pred_d_ln_ur[h_idx]
            fc_ur_var.append(np.exp(next_ln_ur))
            curr_ln_ur = next_ln_ur

        # Store results
        for h in range(forecast_horizon):
            forecast_date = curr_date + relativedelta(months=h)
            forecast_results.append({
                'forecast_origin': curr_date,
                'forecast_date': forecast_date,
                'horizon': h,
                'model': m_name,
                'ur_ssur': fc_ur_ssur[h],
                'ur_var': fc_ur_var[h],
                'd_uspriv': fc_d_pe[h]
            })

    return pd.DataFrame(forecast_results)


def plot_forecast_trajectories(df_forecast):
    """
    Create publication-quality plots of forecast trajectories.
    """
    if df_forecast is None or df_forecast.empty:
        print("No forecast data to plot")
        return

    # Get forecast origin for labeling
    origin_date = df_forecast['forecast_origin'].iloc[0]

    # Model display names and colors
    model_labels = {
        'Baseline': 'Baseline',
        'WARN_factor': 'WARN Factor',
        'WARN_hat': 'WARN Hat',
        'WARN_hat_sectors': 'WARN Hat + Sectors',
        'WARN_agg': 'WARN Aggregate',
        'WARN_agg_sectors': 'WARN Aggregate + Sectors'
    }

    # Colorblind-friendly palette
    colors = {
        'Baseline': '#000000',  # Black
        'WARN_factor': '#999999',  # Gray
        'WARN_hat': '#56B4E9',  # Sky Blue
        'WARN_hat_sectors': '#0072B2',  # Blue
        'WARN_agg': '#E69F00',  # Orange
        'WARN_agg_sectors': '#D55E00'  # Vermilion
    }

    # Filter models that exist
    available_models = df_forecast['model'].unique()

    # Create figure with two panels
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Panel 1: Unemployment Rate (SSUR)
    ax1 = axes[0]
    for model in available_models:
        model_data = df_forecast[df_forecast['model'] == model].sort_values('horizon')
        ax1.plot(
            model_data['horizon'],
            model_data['ur_ssur'],
            label=model_labels.get(model, model),
            color=colors.get(model, '#000000'),
            linewidth=2.5,
            marker='o',
            markersize=6
        )

    ax1.set_xlabel('Forecast Horizon (Months)', fontsize=12, fontweight='bold')
    ax1.set_ylabel('Unemployment Rate (%)', fontsize=12, fontweight='bold')
    ax1.set_title('Panel A: Unemployment Rate Forecast\n(SSUR Method)',
                  fontsize=13, fontweight='bold', pad=15)
    ax1.legend(loc='best', frameon=True, shadow=True)
    ax1.grid(True, alpha=0.3)

    # Panel 2: Employment Change
    ax2 = axes[1]
    for model in available_models:
        model_data = df_forecast[df_forecast['model'] == model].sort_values('horizon')
        ax2.plot(
            model_data['horizon'],
            model_data['d_uspriv'],
            label=model_labels.get(model, model),
            color=colors.get(model, '#000000'),
            linewidth=2.5,
            marker='o',
            markersize=6
        )

    # Add reference line at 0
    ax2.axhline(0, color='k', linestyle='--', linewidth=1, alpha=0.5)

    ax2.set_xlabel('Forecast Horizon (Months)', fontsize=12, fontweight='bold')
    ax2.set_ylabel('Change in Private Employment (Thousands)', fontsize=12, fontweight='bold')
    ax2.set_title('Panel B: Private Employment Change Forecast',
                  fontsize=13, fontweight='bold', pad=15)
    ax2.legend(loc='best', frameon=True, shadow=True)
    ax2.grid(True, alpha=0.3)

    # Overall title
    fig.suptitle(f'Current Period Forecasts\nForecast Origin: {origin_date.strftime("%B %Y")}',
                 fontsize=15, fontweight='bold', y=1.02)

    plt.tight_layout()

    # Save figure
    output_path = os.path.join(OUTPUT_DIR, 'current_period_forecast.pdf')
    plt.savefig(output_path, bbox_inches='tight', dpi=300)
    print(f"\nSaved forecast plot to: {output_path}")
    plt.close()

    # Also create a CSV with the forecast data
    csv_path = os.path.join(OUTPUT_DIR, 'current_period_forecast_data.csv')
    df_forecast.to_csv(csv_path, index=False)
    print(f"Saved forecast data to: {csv_path}")


def create_fan_chart(df_forecast):
    """
    Create fan chart showing uncertainty around baseline forecast.
    This is a placeholder for potential future enhancement with bootstrap CI.
    """
    pass


def main():
    print("="*70)
    print("CURRENT PERIOD FORECAST GENERATION")
    print("="*70)
    print()

    # Generate forecasts
    df_forecast = generate_current_forecast()

    if df_forecast is None:
        print("\nError: Could not generate forecasts")
        return

    print(f"\nGenerated {len(df_forecast)} forecast points across {df_forecast['model'].nunique()} models")
    print()

    # Create visualizations
    print("Creating forecast trajectory plots...")
    plot_forecast_trajectories(df_forecast)

    print()
    print("="*70)
    print("FORECAST GENERATION COMPLETE")
    print("="*70)


if __name__ == '__main__':
    main()
