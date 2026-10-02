# -*- coding: utf-8 -*-
"""
Explore: DFM Factor from State-by-Tradable-Sector Panel

This script applies a Dynamic Factor Model to extract a common factor from
seasonally adjusted, detrended state-by-sector series for tradable industries.

The panel includes state-sector combinations like:
- California Manufacturing
- California Information
- California Finance and Insurance
- New York Manufacturing
- etc.

Inputs:  data/derived/aggregate/warn_state_sector_month.csv
Outputs: output/figures/explore/dfm_factor_tradable_sectors.{pdf,png},
         output/tables/explore/dfm_factor_tradable_sectors.csv,
         output/tables/explore/dfm_loadings_tradable_sectors.csv
Network: none.

Usage: .venv/bin/python code/explore/estimate_sector_factor.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

import project
from dfm_em import make_autocov, make_guess, em_func
from geography import KL_STATE_NAMES as KL_STATES  # K&L 28 states (full names)

# Configuration
INPUT_DIR = project.data_derived("aggregate")
OUTPUT_DIR = project.output("figures", "explore")
TABLES_DIR = project.output("tables", "explore")

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(TABLES_DIR, exist_ok=True)

# Tradable sectors (using NAICS names from the data; differs from the CES-sector
# grouping sectors.TRADABLE_SECTORS used by the forecasting code)
TRADABLE_SECTORS = [
    'Manufacturing',
    'Information',
    'Mining, Quarrying, and Oil and Gas Extraction'
]

# NBER recession dates
NBER_RECESSIONS = [
    ('2001-03-01', '2001-11-01'),  # Dot-com bust
    ('2007-12-01', '2009-06-01'),  # Great Recession
    ('2020-02-01', '2020-04-01'),  # COVID-19
]


def load_and_prepare_data():
    """Load state-sector data and prepare panel for tradable sectors."""
    print("Loading state-sector data...")

    # Load the state-sector-month data
    data_path = os.path.join(INPUT_DIR, "warn_state_sector_month.csv")
    df = pd.read_csv(data_path)
    df['month'] = pd.to_datetime(df['month'])

    # Filter to K&L states and tradable sectors
    df = df[df['state'].isin(KL_STATES)]
    df = df[df['sector'].isin(TRADABLE_SECTORS)]

    print(f"  Found {df['state'].nunique()} states, {df['sector'].nunique()} tradable sectors")

    # Create state-sector identifier
    df['state_sector'] = df['state'] + '_' + df['sector']

    # Pivot to wide format (rows=months, columns=state-sector combinations)
    df_wide = df.pivot(index='month', columns='state_sector', values='layoffs_announced')
    df_wide = df_wide.fillna(0)

    print(f"  Panel shape: {df_wide.shape[0]} months x {df_wide.shape[1]} state-sector series")

    return df_wide


def seasonal_adjust_simple(series, period=12):
    """Simple seasonal adjustment via ratio-to-moving-average."""
    # Calculate centered moving average
    ma = series.rolling(window=period, center=True).mean()

    # Ratio to moving average
    ratio = series / ma

    # Seasonal factors (average ratio by month)
    seasonal = ratio.groupby(ratio.index.month).transform('mean')

    # Divide out seasonality
    sa = series / seasonal

    return sa.fillna(series)


def detrend_series(series):
    """Remove linear trend from series while preserving mean."""
    y = series.values
    t = np.arange(len(y))

    # Handle NaN/Inf
    mask = np.isfinite(y)
    if mask.sum() < 3:
        return series

    # Original mean
    original_mean = np.nanmean(y[mask])

    # Fit linear trend
    coeffs = np.polyfit(t[mask], y[mask], 1)
    trend = np.polyval(coeffs, t)

    # Detrend and restore mean
    detrended = y - trend + original_mean

    return pd.Series(detrended, index=series.index)


def estimate_dfm_factor(df_panel, label="Tradable"):
    """
    Estimate DFM factor from panel data.

    Parameters
    ----------
    df_panel : pd.DataFrame
        Wide-format panel (rows=dates, columns=series)
    label : str
        Label for logging

    Returns
    -------
    factor_series : pd.Series
        Extracted common factor
    warn_hat_series : pd.Series
        Implied layoffs series (WARN Hat)
    loadings : dict
        Factor loadings by series
    """
    print(f"\nEstimating DFM for {label}...")

    # Filter out columns with too little variation
    valid_cols = []
    for col in df_panel.columns:
        series = df_panel[col].copy()
        series[series < 1] = np.nan
        valid_vals = series.dropna()

        if len(valid_vals) < 24 or valid_vals.nunique() <= 1:
            continue
        valid_cols.append(col)

    if len(valid_cols) < 5:
        print(f"  Not enough valid series ({len(valid_cols)}). Need >= 5.")
        return None, None, None

    print(f"  Using {len(valid_cols)} valid series")

    X_df = df_panel[valid_cols]
    nsample, nvars = X_df.shape
    X = X_df.to_numpy()

    # Handle zeros/small values for log transform
    X_nan = X.copy()
    X_nan[X_nan < 1] = np.nan

    # Create selection matrices for missing values
    W = np.zeros((nvars, nvars, nsample))
    for jj in range(nsample):
        W[:, :, jj] = np.diag(~np.isnan(X_nan[jj, :]))

    # Log transform
    X_log = np.log(X_nan)

    # Detrend each series (preserving mean)
    print(f"  Detrending {nvars} series...")
    t = np.arange(nsample)
    for i in range(nvars):
        mask = ~np.isnan(X_log[:, i])
        if mask.sum() > 2:
            original_mean = np.mean(X_log[mask, i])
            coeffs = np.polyfit(t[mask], X_log[mask, i], 1)
            trend = np.polyval(coeffs, t)
            X_log[:, i] = X_log[:, i] - trend + original_mean

    # DFM parameters
    nlags = 1
    nloop = 20000
    thresh = 1e-5

    try:
        # Initial guess via PCA
        Fguess, Aguess, Qguess, Lguess, Rguess, Zstd, Avg, Var = make_guess(X_log, nlags)

        # Initial state covariance
        F0guess = np.zeros((nlags, 1))
        Qvec = np.zeros((nlags*nlags, 1))
        Qvec[0, 0] = Qguess[0, 0]
        tmp = np.eye(nlags*nlags) - np.kron(Aguess, Aguess)
        P0guess = np.linalg.solve(tmp, Qvec).reshape((nlags, nlags))

        # Run EM algorithm
        Fhat, Phat, Ahat, Qhat, Lhat, Rhat, Loglikes, ell = \
            em_func(F0guess, P0guess, Zstd, Lguess, Rguess, Aguess, Qguess,
                    W, nloop, thresh)

        print(f"  EM converged after {ell} iterations")

        # Extract factor (smoothed estimate)
        factor = Fhat[0, 1:].flatten()
        factor_series = pd.Series(factor, index=X_df.index, name='DFM_Factor')

        # Compute WARN_hat (implied layoffs)
        warn_hat = np.zeros((nsample, 1))
        for jj in range(nsample):
            tmp = np.multiply(np.sqrt(Var[:, 0]), (Lhat[:, 0] * Fhat[0, jj+1]))
            warn_hat[jj, 0] = np.sum(np.exp(Avg + tmp[:, np.newaxis]))

        warn_hat_series = pd.Series(warn_hat.flatten(), index=X_df.index, name='WARN_Hat')

        # Extract loadings
        loadings = {}
        for i, col in enumerate(valid_cols):
            loadings[col] = Lhat[i, 0]

        # Sort loadings by magnitude
        sorted_loadings = sorted(loadings.items(), key=lambda x: abs(x[1]), reverse=True)

        print(f"\n  Top 10 loadings:")
        for name, loading in sorted_loadings[:10]:
            print(f"    {name}: {loading:.3f}")

        return factor_series, warn_hat_series, loadings

    except Exception as e:
        print(f"  DFM estimation failed: {e}")
        import traceback
        traceback.print_exc()
        return None, None, None


def plot_factor(factor_series, warn_hat_series, loadings, output_path):
    """Create figure showing the extracted DFM factor and implied layoffs."""
    print("\nCreating figure...")

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    # Panel A: Factor time series
    ax = axes[0, 0]

    # Add recession shading
    ylim = (-3, 3)  # Will adjust after plotting
    for start, end in NBER_RECESSIONS:
        ax.axvspan(pd.to_datetime(start), pd.to_datetime(end),
                   color='gray', alpha=0.15, zorder=0)

    ax.axhline(0, color='black', linewidth=0.5, linestyle='--', alpha=0.5)
    ax.plot(factor_series.index, factor_series.values, color='#0072B2', linewidth=2)

    # Set y-limits excluding 2020-2021 extremes
    mask_valid = ~factor_series.index.year.isin([2020, 2021])
    if mask_valid.any():
        y_min = factor_series[mask_valid].min()
        y_max = factor_series[mask_valid].max()
        y_range = y_max - y_min
        ax.set_ylim(y_min - 0.15 * y_range, y_max + 0.15 * y_range)

    ax.set_title('Panel A: Tradable Sectors DFM Factor', fontweight='bold', loc='left')
    ax.set_ylabel('Standard Deviations')
    ax.grid(True, alpha=0.3)

    # Panel B: Factor loadings by state (averaged across sectors)
    ax = axes[0, 1]

    # Aggregate loadings by state
    state_loadings = {}
    for key, val in loadings.items():
        state = key.split('_')[0]
        if state not in state_loadings:
            state_loadings[state] = []
        state_loadings[state].append(val)

    state_avg_loadings = {k: np.mean(v) for k, v in state_loadings.items()}
    sorted_states = sorted(state_avg_loadings.items(), key=lambda x: x[1], reverse=True)

    states = [s[0] for s in sorted_states]
    values = [s[1] for s in sorted_states]
    colors = ['#D55E00' if v > 0 else '#0072B2' for v in values]

    ax.barh(range(len(states)), values, color=colors, alpha=0.7)
    ax.set_yticks(range(len(states)))
    ax.set_yticklabels(states, fontsize=8)
    ax.axvline(0, color='black', linewidth=0.5)
    ax.set_title('Panel B: Average Loading by State', fontweight='bold', loc='left')
    ax.set_xlabel('Factor Loading')
    ax.grid(True, alpha=0.3, axis='x')

    # Panel C: Factor loadings by sector (averaged across states)
    ax = axes[1, 0]

    sector_loadings = {}
    for key, val in loadings.items():
        parts = key.split('_')
        sector = '_'.join(parts[1:])  # Handle sectors with underscores in name
        if sector not in sector_loadings:
            sector_loadings[sector] = []
        sector_loadings[sector].append(val)

    sector_avg_loadings = {k: np.mean(v) for k, v in sector_loadings.items()}
    sorted_sectors = sorted(sector_avg_loadings.items(), key=lambda x: x[1], reverse=True)

    sectors = [s[0] for s in sorted_sectors]
    values = [s[1] for s in sorted_sectors]
    colors = ['#D55E00' if v > 0 else '#0072B2' for v in values]

    ax.barh(range(len(sectors)), values, color=colors, alpha=0.7)
    ax.set_yticks(range(len(sectors)))
    ax.set_yticklabels(sectors, fontsize=9)
    ax.axvline(0, color='black', linewidth=0.5)
    ax.set_title('Panel C: Average Loading by Sector', fontweight='bold', loc='left')
    ax.set_xlabel('Factor Loading')
    ax.grid(True, alpha=0.3, axis='x')

    # Panel D: Implied Layoffs (WARN Hat)
    ax = axes[1, 1]

    # Add recession shading
    for start, end in NBER_RECESSIONS:
        ax.axvspan(pd.to_datetime(start), pd.to_datetime(end),
                   color='gray', alpha=0.15, zorder=0)

    # Plot WARN_hat in thousands
    warn_hat_thousands = warn_hat_series / 1000
    ax.plot(warn_hat_series.index, warn_hat_thousands.values, color='#D55E00', linewidth=2)

    # Set y-limits excluding 2020-2021 extremes
    mask_valid = ~warn_hat_series.index.year.isin([2020, 2021])
    if mask_valid.any():
        y_max = warn_hat_thousands[mask_valid].max()
        ax.set_ylim(0, y_max * 1.15)

    ax.set_title('Panel D: Implied Layoffs (WARN Hat)', fontweight='bold', loc='left')
    ax.set_ylabel('Thousands of Workers')
    ax.grid(True, alpha=0.3)

    plt.tight_layout()

    # Save
    plt.savefig(output_path, dpi=300, bbox_inches='tight')
    print(f"  Saved to {output_path}")

    # Also save PNG
    png_path = output_path.replace('.pdf', '.png')
    plt.savefig(png_path, dpi=300, bbox_inches='tight')
    print(f"  Saved to {png_path}")

    plt.close()


def main():
    """Main function."""
    print("="*70)
    print("DFM Factor Extraction: State-by-Tradable-Sector Panel")
    print("="*70)

    # Load and prepare data
    df_panel = load_and_prepare_data()

    # Estimate DFM
    factor_series, warn_hat_series, loadings = estimate_dfm_factor(df_panel, label="Tradable Sectors")

    if factor_series is None:
        print("\nFailed to estimate factor. Exiting.")
        return

    # Create figure
    output_path = os.path.join(OUTPUT_DIR, "dfm_factor_tradable_sectors.pdf")
    plot_factor(factor_series, warn_hat_series, loadings, output_path)

    # Save factor data
    factor_df = pd.DataFrame({
        'date': factor_series.index,
        'factor': factor_series.values,
        'warn_hat': warn_hat_series.values
    })
    factor_csv = os.path.join(TABLES_DIR, "dfm_factor_tradable_sectors.csv")
    factor_df.to_csv(factor_csv, index=False)
    print(f"\nSaved factor data to {factor_csv}")

    # Save loadings
    loadings_df = pd.DataFrame([
        {'state_sector': k, 'loading': v} for k, v in loadings.items()
    ])
    loadings_csv = os.path.join(TABLES_DIR, "dfm_loadings_tradable_sectors.csv")
    loadings_df.to_csv(loadings_csv, index=False)
    print(f"Saved loadings to {loadings_csv}")

    print("\nDone!")


if __name__ == '__main__':
    main()
