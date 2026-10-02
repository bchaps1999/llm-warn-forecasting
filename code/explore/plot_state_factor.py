# -*- coding: utf-8 -*-
"""
Estimate and plot K&L-style WARN DFM factors: all K&L states vs goods industries.

Fits the lib/dfm_em factor model to the state SA series and to the state x
goods-supersector SA series, then plots the factors and implied WARN_hat.

Inputs:  data/derived/aggregate/warn_state_month.csv,
         data/derived/aggregate/warn_state_sector_month.csv,
         data/derived/aggregate/warn_sa_series.csv
Outputs: output/figures/dfm/warn_factors_comparison.{pdf,png},
         output/figures/dfm/warn_hat_comparison.{pdf,png},
         output/tables/explore/warn_factors_data.csv
Network: none.

Usage: .venv/bin/python code/explore/plot_state_factor.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

import project
from seasonal import sa_func
from dfm_em import make_autocov, make_guess, em_func
from geography import KL_STATE_ABBREVS as KL_STATES, KL_STATE_NAMES
from geography import US_STATE_ABBREV as _ALL_STATE_ABBREV

# Configuration
INPUT_DIR = project.data_derived("aggregate")
OUTPUT_DIR = project.output("figures", "dfm")
TABLES_DIR = project.output("tables", "explore")

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(TABLES_DIR, exist_ok=True)

# State mapping (full names to abbreviations). The original local map listed only
# 27 of the 28 K&L states: Wisconsin was missing, so WI series are dropped here.
# Preserved as-is in the layout phase; flagged for the bug-fix phase.
US_STATE_ABBREV = {name: _ALL_STATE_ABBREV[name] for name in KL_STATE_NAMES if name != 'Wisconsin'}

def estimate_dfm_factor(df_sa, label="All", detrend=False):
    """Estimate DFM factor and WARN_hat from SA data."""
    # Filter out columns with insufficient data
    valid_cols = []
    for col in df_sa.columns:
        series = df_sa[col].copy()
        series[series < 1] = np.nan
        valid_vals = series.dropna()

        if len(valid_vals) < 2 or valid_vals.nunique() <= 1:
            continue
        valid_cols.append(col)

    X_df = df_sa[valid_cols]

    if len(valid_cols) < 5:
        print(f"  {label}: Not enough valid states ({len(valid_cols)})")
        return None, None, None

    nsample, nvars = X_df.shape
    X = X_df.to_numpy()

    # Selection matrices
    X_nan = X.copy()
    X_nan[X_nan < 1] = np.nan

    W = np.zeros((nvars, nvars, nsample))
    for jj in range(nsample):
        W[:, :, jj] = np.diag(~np.isnan(X_nan[jj, :]))

    # Log
    X_log = np.log(X_nan)
    
    if detrend:
        print(f"  {label}: Detrending data before DFM estimation (preserving mean)...")
        t = np.arange(nsample)
        for i in range(nvars):
            mask = ~np.isnan(X_log[:, i])
            if mask.sum() > 2:
                # Calculate original mean
                original_mean = np.mean(X_log[mask, i])
                
                # Linear fit (slope and intercept)
                coeffs = np.polyfit(t[mask], X_log[mask, i], 1)
                trend = np.polyval(coeffs, t)
                
                # Subtract trend and add back mean
                X_log[:, i] = X_log[:, i] - trend + original_mean

    # DFM parameters
    nlags = 1
    # DFM parameters
    nlags = 1
    nloop = 20000
    thresh = 1e-5
    thresh = 1e-5

    try:
        Fguess, Aguess, Qguess, Lguess, Rguess, Zstd, Avg, Var = make_guess(X_log, nlags)

        F0guess = np.zeros((nlags, 1))
        Qvec = np.zeros((nlags*nlags, 1))
        Qvec[0, 0] = Qguess[0, 0]
        tmp = np.eye(nlags*nlags) - np.kron(Aguess, Aguess)
        P0guess = np.linalg.solve(tmp, Qvec).reshape((nlags, nlags))

        Fhat, Phat, Ahat, Qhat, Lhat, Rhat, Loglikes, ell = \
            em_func(F0guess, P0guess, Zstd, Lguess, Rguess, Aguess, Qguess,
                    W, nloop, thresh)

        # Compute WARN_hat and SE
        warn_hat = np.zeros((nsample, 1))
        warn_hat_se = np.zeros((nsample, 1))

        for jj in range(nsample):
            tmp = np.multiply(np.sqrt(Var[:, 0]), (Lhat[:, 0]*Fhat[0, jj+1]))
            warn_hat[jj, 0] = np.sum(np.exp(Avg + tmp[:, np.newaxis]))

            # SE via delta method
            factor_var = Phat[0, 0, jj+1]
            deriv_sum = 0
            for i in range(nvars):
                loading = Lhat[i, 0] * np.sqrt(Var[i, 0])
                exp_term = np.exp(Avg[i, 0] + loading * Fhat[0, jj+1])
                deriv_sum += (loading * exp_term) ** 2
            warn_hat_se[jj, 0] = np.sqrt(deriv_sum * factor_var)

        factor_series = pd.Series(Fhat[0, 1:].flatten(), index=X_df.index)
        warn_hat_series = pd.Series(warn_hat.flatten(), index=X_df.index)
        warn_hat_se_series = pd.Series(warn_hat_se.flatten(), index=X_df.index)

        print(f"  {label}: Successfully estimated DFM with {nvars} states")
        return factor_series, warn_hat_series, warn_hat_se_series

    except Exception as e:
        print(f"  {label}: DFM Estimation failed: {e}")
        return None, None, None

def main():
    print("Loading WARN data...")

    # Load state-month data
    state_file = os.path.join(INPUT_DIR, "warn_state_month.csv")
    df_state = pd.read_csv(state_file)
    df_state['month'] = pd.to_datetime(df_state['month'])

    # Map and filter to K&L states
    df_state['state_abbr'] = df_state['state'].map(US_STATE_ABBREV)
    df_state = df_state[df_state['state_abbr'].isin(KL_STATES)]

    # Filter by Minimum Active States (>= 5) to match national aggregate
    active_counts = df_state.groupby('month')['state'].nunique()
    valid_months = active_counts[active_counts >= 5].index
    if not valid_months.empty:
        start_date = valid_months.min()
        print(f"Filtering data to start from {start_date.date()} (>= 5 active states)")
        df_state = df_state[df_state['month'] >= start_date]
    else:
        print("Warning: No months with >= 5 active states found.")

    print(f"Loaded {len(df_state)} observations from {df_state['state'].nunique()} states")

    # Load state-sector data for goods
    state_sector_file = os.path.join(INPUT_DIR, "warn_state_sector_month.csv")
    df_state_sector = pd.read_csv(state_sector_file)
    df_state_sector['month'] = pd.to_datetime(df_state_sector['month'])
    df_state_sector['state_abbr'] = df_state_sector['state'].map(US_STATE_ABBREV)
    df_state_sector = df_state_sector[df_state_sector['state_abbr'].isin(KL_STATES)]

    # 1. Load Pre-calculated SA Data
    print("\nLoading pre-calculated SA data...")
    sa_file = os.path.join(INPUT_DIR, "warn_sa_series.csv")
    if not os.path.exists(sa_file):
        print("Error: warn_sa_series.csv not found. Run seasonal_adjust_series.py first.")
        return

    df_sa_all = pd.read_csv(sa_file)
    # Use format='mixed' to handle potential timestamp strings
    df_sa_all['date'] = pd.to_datetime(df_sa_all['date'], format='mixed')
    
    # 2. Prepare Dataframes for DFM
    
    # A. All States (from State series in warn_sa_series.csv)
    print("\nPreparing All States data...")
    state_sa_long = df_sa_all[df_sa_all['series_type'] == 'State'].copy()
    
    # Map to abbreviation
    state_sa_long['state_abbr'] = state_sa_long['series_id'].map(US_STATE_ABBREV)
    
    # Pivot
    df_all_sa = state_sa_long.pivot(index='date', columns='state_abbr', values='value_sa')
    # Filter to K&L states
    df_all_sa = df_all_sa[df_all_sa.columns.intersection(KL_STATES)]
        
    # B. Goods Industries (from SuperSector_State series)
    # B. Goods Industries (from SuperSector_State series)
    print("\nPreparing Goods Industries data...")
    goods_sa_long = df_sa_all[
        (df_sa_all['series_type'] == 'SuperSector_State') & 
        (df_sa_all['series_id'].str.startswith('Goods_'))
    ].copy()
    
    # Extract state name from series_id (Goods_California -> California)
    goods_sa_long['state_name'] = goods_sa_long['series_id'].str.replace('Goods_', '')
    # Map to abbreviation
    goods_sa_long['state_abbr'] = goods_sa_long['state_name'].map(US_STATE_ABBREV)
    
    # Pivot
    df_goods_sa = goods_sa_long.pivot(index='date', columns='state_abbr', values='value_sa')
    # Filter to K&L states
    df_goods_sa = df_goods_sa[df_goods_sa.columns.intersection(KL_STATES)]
    
    # C. Services Industries (from SuperSector_State series)
    # print("\nPreparing Services Industries data...")
    # services_sa_long = df_sa_all[
    #     (df_sa_all['series_type'] == 'SuperSector_State') & 
    #     (df_sa_all['series_id'].str.startswith('Services_'))
    # ].copy()
    # 
    # # Extract state name
    # services_sa_long['state_name'] = services_sa_long['series_id'].str.replace('Services_', '')
    # # Map to abbreviation
    # services_sa_long['state_abbr'] = services_sa_long['state_name'].map(US_STATE_ABBREV)
    # 
    # df_services_sa = services_sa_long.pivot(index='date', columns='state_abbr', values='value_sa')
    # df_services_sa = df_services_sa[df_services_sa.columns.intersection(KL_STATES)]

    # 3. Estimate DFMs
    print("\nEstimating DFM factors...")
    factor_all, warn_hat_all, warn_hat_se_all = estimate_dfm_factor(df_all_sa, "All States")
    factor_goods, warn_hat_goods, warn_hat_se_goods = estimate_dfm_factor(df_goods_sa, "Goods Industries", detrend=True)
    # factor_services, warn_hat_services, warn_hat_se_services = estimate_dfm_factor(df_services_sa, "Services Industries")

    if factor_all is None or warn_hat_all is None:
        print("DFM estimation failed.")
        return

    # Combine results
    results = pd.DataFrame({
        'Factor_All': factor_all,
        'WARN_hat_All': warn_hat_all,
        'WARN_hat_SE_All': warn_hat_se_all
    })

    if factor_goods is not None:
        results['Factor_Goods'] = factor_goods
        results['WARN_hat_Goods'] = warn_hat_goods
        results['WARN_hat_SE_Goods'] = warn_hat_se_goods
        
    # if factor_services is not None:
    #     results['Factor_Services'] = factor_services
    #     results['WARN_hat_Services'] = warn_hat_services
    #     results['WARN_hat_SE_Services'] = warn_hat_se_services

    # Recessions
    recessions = [
        ('2001-03-01', '2001-11-01'),
        ('2007-12-01', '2009-06-01'),
        ('2020-02-01', '2020-04-01')
    ]

    # 4. Create Plots
    print("\nCreating comparison plots...")

    # Plot: Factors comparison
    fig1, ax1 = plt.subplots(figsize=(12, 6))

    for start, end in recessions:
        ax1.axvspan(pd.to_datetime(start), pd.to_datetime(end), color='grey', alpha=0.2)

    ax1.axhline(0, color='black', linewidth=0.5)
    ax1.plot(results.index, results['Factor_All'], color='black', linewidth=2, label='All States')

    if 'Factor_Goods' in results.columns:
        ax1.plot(results.index, results['Factor_Goods'], color='#D55E00', linewidth=2, label='Goods Industries')
        
    # if 'Factor_Services' in results.columns:
    #     ax1.plot(results.index, results['Factor_Services'], color='#0072B2', linewidth=2, label='Services Industries')

    ax1.set_title("WARN Factors: All States vs. Goods")
    ax1.set_ylabel("Standard Deviations")
    
    # Scale Y-axis (0 to 10% higher than highest value outside 2020-2021)
    mask_valid = ~results.index.year.isin([2020, 2021])
    
    # Calculate global min/max across plotted series outside 2020-2021
    series_to_check = ['Factor_All']
    if 'Factor_Goods' in results.columns:
        series_to_check.append('Factor_Goods')
        
    y_min = results.loc[mask_valid, series_to_check].min().min()
    y_max = results.loc[mask_valid, series_to_check].max().max()
    
    # Add 10% padding
    y_range = y_max - y_min
    ax1.set_ylim(y_min - 0.1 * y_range, y_max + 0.1 * y_range)

    # Annotate last point
    last_date = results.index[-1]
    last_val = results['Factor_All'].iloc[-1]
    label_text = last_date.strftime("%b") + ".*"
    ax1.annotate(label_text, 
                xy=(last_date, last_val), 
                xytext=(5, 0), textcoords='offset points',
                va='center',
                fontsize=8, color='black')

    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # Add footnote
    last_month_name = results.index[-1].strftime("%B")
    ax1.text(0, -0.15, f"* {last_month_name} value may be revised as more notices are received", 
             transform=ax1.transAxes, ha="left", fontsize=8, style='italic')

    factor_path = os.path.join(OUTPUT_DIR, "warn_factors_comparison.pdf")
    plt.savefig(factor_path, dpi=300, bbox_inches='tight')
    plt.savefig(factor_path.replace(".pdf", ".png"), dpi=300, bbox_inches='tight')
    print(f"Saved to {factor_path} and PNG")

    # Plot: WARN_hat comparison
    fig2, ax2 = plt.subplots(figsize=(12, 6))

    for start, end in recessions:
        ax2.axvspan(pd.to_datetime(start), pd.to_datetime(end), color='grey', alpha=0.2)

    ax2.plot(results.index, results['WARN_hat_All'] / 1000, color='black', linewidth=2, label='All States')

    # Add CI for All
    ci_lower = (results['WARN_hat_All'] - 1.96 * results['WARN_hat_SE_All']) / 1000
    ci_upper = (results['WARN_hat_All'] + 1.96 * results['WARN_hat_SE_All']) / 1000
    ax2.fill_between(results.index, ci_lower, ci_upper, color='black', alpha=0.2)

    if 'WARN_hat_Goods' in results.columns:
        ax2.plot(results.index, results['WARN_hat_Goods'] / 1000, color='#D55E00', linewidth=2, label='Goods Industries')

        # Add CI for Goods
        ci_lower_g = (results['WARN_hat_Goods'] - 1.96 * results['WARN_hat_SE_Goods']) / 1000
        ci_upper_g = (results['WARN_hat_Goods'] + 1.96 * results['WARN_hat_SE_Goods']) / 1000
        ax2.fill_between(results.index, ci_lower_g, ci_upper_g, color='#D55E00', alpha=0.2)
        
    # if 'WARN_hat_Services' in results.columns:
    #     ax2.plot(results.index, results['WARN_hat_Services'] / 1000, color='#0072B2', linewidth=2, label='Services Industries')
    #
    #     # Add CI for Services
    #     ci_lower_s = (results['WARN_hat_Services'] - 1.96 * results['WARN_hat_SE_Services']) / 1000
    #     ci_upper_s = (results['WARN_hat_Services'] + 1.96 * results['WARN_hat_SE_Services']) / 1000
    #     ax2.fill_between(results.index, ci_lower_s, ci_upper_s, color='#0072B2', alpha=0.2)

    ax2.set_title("WARN Hat: All States vs. Goods (with 95% CI)")
    ax2.set_ylabel("Number of Workers (Thousands, SA)")
    ax2.yaxis.set_major_formatter(ticker.StrMethodFormatter('{x:,.0f}'))
    
    # Scale Y-axis (0 to 10% higher than highest value outside 2020-2021)
    mask_valid = ~results.index.year.isin([2020, 2021])
    
    # Check max of lines and upper CIs
    # Let's calculate CI max outside 2020-2021
    ci_max_all = ((results.loc[mask_valid, 'WARN_hat_All'] + 1.96 * results.loc[mask_valid, 'WARN_hat_SE_All']) / 1000).max()
    max_vals = [ci_max_all]
    
    if 'WARN_hat_Goods' in results.columns:
        ci_max_goods = ((results.loc[mask_valid, 'WARN_hat_Goods'] + 1.96 * results.loc[mask_valid, 'WARN_hat_SE_Goods']) / 1000).max()
        max_vals.append(ci_max_goods)
        
    global_max = max(max_vals)
    ax2.set_ylim(0, global_max * 1.1)

    # Annotate last point
    last_date = results.index[-1]
    last_val = results['WARN_hat_All'].iloc[-1] / 1000 # Scaled
    label_text = last_date.strftime("%b") + ".*"
    ax2.annotate(label_text, 
                xy=(last_date, last_val), 
                xytext=(5, 0), textcoords='offset points',
                va='center',
                fontsize=8, color='black')

    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    # Add footnote
    last_month_name = results.index[-1].strftime("%B")
    ax2.text(0, -0.15, f"* {last_month_name} value may be revised as more notices are received", 
             transform=ax2.transAxes, ha="left", fontsize=8, style='italic')

    warn_hat_path = os.path.join(OUTPUT_DIR, "warn_hat_comparison.pdf")
    plt.savefig(warn_hat_path, dpi=300, bbox_inches='tight')
    plt.savefig(warn_hat_path.replace(".pdf", ".png"), dpi=300, bbox_inches='tight')
    print(f"Saved to {warn_hat_path} and PNG")

    # Summary Stats
    print("\n" + "="*80)
    print("SUMMARY STATISTICS")
    print("="*80)

    print("\nAll States Factor:")
    print(results['Factor_All'].describe())

    if 'Factor_Goods' in results.columns:
        print("\nGoods Industries Factor:")
        print(results['Factor_Goods'].describe())
        print(f"\nCorrelation (Factors): {results['Factor_All'].corr(results['Factor_Goods']):.3f}")

    print("\nAll States WARN_hat (Thousands):")
    print((results['WARN_hat_All']/1000).describe())

    if 'WARN_hat_Goods' in results.columns:
        print("\nGoods Industries WARN_hat (Thousands):")
        print((results['WARN_hat_Goods']/1000).describe())
        print(f"\nCorrelation (WARN_hat All vs Goods): {results['WARN_hat_All'].corr(results['WARN_hat_Goods']):.3f}")
        
    if 'WARN_hat_Services' in results.columns:
        print("\nServices Industries WARN_hat (Thousands):")
        print((results['WARN_hat_Services']/1000).describe())
        print(f"\nCorrelation (WARN_hat All vs Services): {results['WARN_hat_All'].corr(results['WARN_hat_Services']):.3f}")

    # Save results
    results_path = os.path.join(TABLES_DIR, "warn_factors_data.csv")
    results.to_csv(results_path)
    print(f"\nSaved data to {results_path}")

if __name__ == '__main__':
    main()
