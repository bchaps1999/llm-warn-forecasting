# -*- coding: utf-8 -*-
"""
Generate All Paper Figures

Single consolidated script to generate all figures used in the final paper,
including Diebold-Mariano tests of the best model against K&L.

Figures/tables written by main() (PNG and PDF for figures):
1. industry_tradable_nontradable_trends - top-3 industries and T/NT WARN series
2. model_comparison_full_sample - Main K&L replication (3-panel)
3. all_models_vs_kl - every WARN model relative to K&L
4. forecast_trajectory_2024-12-01 - Example forecast paths (PNG only)
5. Tables: best_model_summary_table.csv, performance_summary.csv
(figure_sectoral_trends and figure_three_model_comparison are defined but not
called; best_model_summary_table.tex is not written by this script.)

Inputs:  output/tables/forecasts/forecast_errors.csv,
         output/tables/forecasts/metrics.csv,
         data/derived/aggregate/warn_sa_series.csv
Outputs: output/figures/paper/ (files listed above)
Network: none.

Usage: .venv/bin/python code/run/make_paper_figures.py
"""

# hygiene: long-file one figure function per paper exhibit sharing style constants; split deferred to avoid changing outputs during the layout phase

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import warnings
from scipy import stats

import project
from sectors import TRADABLE_SECTORS, NONTRADABLE_SECTORS as _NONTRADABLE_SECTORS

warnings.filterwarnings('ignore')

# ============================================================================
# Configuration
# ============================================================================

ERRORS_FILE = project.output("tables", "forecasts", "forecast_errors.csv")
METRICS_FILE = project.output("tables", "forecasts", "metrics.csv")
SA_FILE = project.data_derived("aggregate", "warn_sa_series.csv")
OUTPUT_DIR = project.output("figures", "paper")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Style
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_context("paper", font_scale=1.2)

# Key models
BEST_MODEL = 'KL_Agg_Tradable_NonTradable'
KL_MODEL = 'KL_WARN_hat'

# Labels for display
MODEL_LABELS = {
    'Baseline': 'Baseline VAR',
    'KL_WARN_hat': 'K&L WARN Hat',
    'KL_Agg_Tradable_NonTradable': 'K&L + T/NT Aggregate',
    'KL_Agg_Goods_Services': 'K&L + G/S Aggregate',
    'KL_DFM_Goods_Services': 'K&L + G/S DFM',
    'All_Three_Agg_GS': 'All Three (Agg G/S)',
}

# Colorblind-friendly palette (from Paul Tol's palette)
MODEL_COLORS = {
    'K&L WARN Hat': '#CC6677',               # Rose/pink
    'K&L + T/NT Aggregate': '#0173B2',       # Blue
    'K&L + G/S Aggregate': '#ECA154',        # Orange
    'K&L + G/S DFM': '#029E73',              # Teal/cyan
    'Baseline VAR': '#808080',               # Gray
}

# Line styles for additional differentiation
MODEL_LINESTYLES = {
    'K&L WARN Hat': '-',
    'K&L + T/NT Aggregate': '-',
    'K&L + G/S Aggregate': '--',
    'K&L + G/S DFM': '-.',
    'Baseline VAR': ':',
}


# ============================================================================
# NBER Recession Dates
# ============================================================================

# NBER recession dates (peak to trough)
NBER_RECESSIONS = [
    ('2001-03-01', '2001-11-01'),  # Dot-com bust
    ('2007-12-01', '2009-06-01'),  # Great Recession
    ('2020-02-01', '2020-04-01'),  # COVID-19
]


def add_recession_bars(ax, alpha=0.15, color='gray'):
    """Add NBER recession shading to a matplotlib axis."""
    ylim = ax.get_ylim()
    for start, end in NBER_RECESSIONS:
        ax.axvspan(pd.to_datetime(start), pd.to_datetime(end),
                   alpha=alpha, color=color, zorder=0, label='_nolegend_')
    ax.set_ylim(ylim)  # Restore y-limits


# ============================================================================
# Utility Functions
# ============================================================================

def load_data():
    """Load forecasting results."""
    print("Loading forecast data...")
    df_metrics = pd.read_csv(METRICS_FILE)
    df_errors = pd.read_csv(ERRORS_FILE)
    df_errors['origin_date'] = pd.to_datetime(df_errors['origin_date'])
    df_errors['target_date'] = pd.to_datetime(df_errors['target_date'])
    return df_metrics, df_errors


def get_relative_rmspe(df_metrics, metric_col='RMSPE_UR'):
    """Calculate relative RMSPE for a specific metric."""
    df_pivoted = df_metrics.pivot(index='model', columns='horizon', values=metric_col)
    if 'Baseline' not in df_pivoted.index:
        return None
    baseline = df_pivoted.loc['Baseline']
    return df_pivoted.div(baseline, axis=1)


def dm_test(actual, pred1, pred2, h):
    """Diebold-Mariano test with HLN correction."""
    e1 = actual - pred1
    e2 = actual - pred2
    d = e1**2 - e2**2
    d = d[~np.isnan(d)]
    T = len(d)

    if T < 2:
        return np.nan

    d_mean = np.mean(d)
    d_var = np.var(d, ddof=1)

    if d_var == 0:
        return np.nan

    gamma = np.zeros(max(1, h))
    gamma[0] = d_var

    for lag in range(1, h):
        if len(d) <= lag:
            break
        try:
            cov = np.cov(d[lag:], d[:-lag])[0, 1]
            gamma[lag] = cov
        except:
            gamma[lag] = 0

    lrv = gamma[0] + 2 * np.sum(gamma[1:])
    if lrv <= 0:
        return np.nan

    se = np.sqrt(lrv / T)
    if se == 0:
        return np.nan

    dm_stat = d_mean / se
    k = (T + 1 - 2*h + h*(h-1)/T) / T
    adj_dm_stat = dm_stat * np.sqrt(k)
    p_value = 2 * (1 - stats.t.cdf(abs(adj_dm_stat), df=T-1))

    return p_value


def calculate_significance_vs_baseline(df_errors, model):
    """Calculate DM test p-values for model vs Baseline at each horizon."""
    df_errors = df_errors[df_errors['target_date'] >= '2008-01-01'].copy()
    pvals = {}
    horizons = df_errors['horizon'].unique()

    for horizon in sorted(horizons):
        df_h = df_errors[df_errors['horizon'] == horizon]

        df_base = df_h[df_h['model'] == 'Baseline'][['target_date', 'pred_ur', 'act_ur']].copy()
        df_model = df_h[df_h['model'] == model][['target_date', 'pred_ur']].copy()

        df_base.columns = ['target_date', 'pred_base', 'actual']
        df_model.columns = ['target_date', 'pred_model']

        df_merged = df_base.merge(df_model, on='target_date', how='inner')

        if len(df_merged) < 10:
            pvals[horizon] = np.nan
            continue

        actual = df_merged['actual'].values
        pred_base = df_merged['pred_base'].values
        pred_model = df_merged['pred_model'].values

        pvals[horizon] = dm_test(actual, pred_model, pred_base, max(1, horizon))

    return pvals


def calculate_significance_vs_kl(df_errors, model, baseline='KL_WARN_hat'):
    """Calculate DM test p-values for model vs K&L at each horizon."""
    df_errors = df_errors[df_errors['target_date'] >= '2008-01-01'].copy()
    pvals = {}
    horizons = df_errors['horizon'].unique()

    for horizon in sorted(horizons):
        df_h = df_errors[df_errors['horizon'] == horizon]

        df_kl = df_h[df_h['model'] == baseline][['target_date', 'pred_ur', 'act_ur']].copy()
        df_model = df_h[df_h['model'] == model][['target_date', 'pred_ur']].copy()

        df_kl.columns = ['target_date', 'pred_kl', 'actual']
        df_model.columns = ['target_date', 'pred_model']

        df_merged = df_kl.merge(df_model, on='target_date', how='inner')

        if len(df_merged) < 10:
            pvals[horizon] = np.nan
            continue

        actual = df_merged['actual'].values
        pred_kl = df_merged['pred_kl'].values
        pred_model = df_merged['pred_model'].values

        pvals[horizon] = dm_test(actual, pred_model, pred_kl, max(1, horizon))

    return pvals


# ============================================================================
# Figure 1: Model Comparison Full Sample - 3 Vertical Panels (All Outcomes)
# ============================================================================

def figure_model_comparison_full_sample(df_metrics, df_errors):
    """
    3-panel vertical figure comparing all 4 models vs baseline across all outcome variables.
    Shows significance markers for each model vs baseline.
    """
    print("Generating: model_comparison_full_sample...")

    metrics = [
        ('RMSPE_UR', 'Panel A: Unemployment Rate (SSUR)', 'Relative RMSPE'),
        ('RMSPE_UR_VAR', 'Panel B: Unemployment Rate (VAR)', 'Relative RMSPE'),
        ('RMSPE_D_USPRIV', 'Panel C: Private Employment Growth', 'Relative RMSPE'),
    ]

    models_config = [
        ('KL_WARN_hat', 'K&L WARN Hat', 'o'),
        ('KL_Agg_Tradable_NonTradable', 'K&L + T/NT Aggregate', 's'),
        ('KL_Agg_Goods_Services', 'K&L + G/S Aggregate', '^'),
        ('KL_DFM_Goods_Services', 'K&L + G/S DFM', 'd'),
    ]

    # Calculate significance vs baseline for each model (using UR)
    pvals_map = {}
    for model_id, _, _ in models_config:
        pvals_map[model_id] = calculate_significance_vs_baseline(df_errors, model_id)

    fig, axes = plt.subplots(3, 1, figsize=(12, 14))

    for ax, (metric_col, title, ylabel) in zip(axes, metrics):
        df_rmspe = get_relative_rmspe(df_metrics, metric_col)
        if df_rmspe is None:
            continue

        horizons = [int(h) for h in df_rmspe.columns]

        for model_id, label, marker in models_config:
            if model_id not in df_rmspe.index:
                continue
            values = df_rmspe.loc[model_id].values
            color = MODEL_COLORS.get(label, 'gray')
            linestyle = MODEL_LINESTYLES.get(label, '-')
            pvals = pvals_map.get(model_id, {})

            # Plot line
            ax.plot(horizons, values, linestyle, linewidth=2.5, color=color, alpha=0.85, label=label)

            # Add markers: stars for significant vs baseline
            for i, h in enumerate(horizons):
                p_val = pvals.get(h, np.nan)
                if pd.notna(p_val) and p_val < 0.10:
                    ax.plot(h, values[i], '*', markersize=12, color=color, zorder=15)
                else:
                    ax.plot(h, values[i], marker, markersize=6, color=color, zorder=12)

        ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5,
                   label='Baseline VAR', alpha=0.7)
        ax.set_xlabel('Forecast Horizon (months)', fontsize=11)
        ax.set_ylabel(ylabel, fontsize=11)
        ax.set_title(title, fontweight='bold', fontsize=12)
        ax.set_xticks(horizons)
        ax.grid(True, alpha=0.3)
        ax.set_ylim(0.80, 1.05)

    # Single legend at top
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper center', ncol=5, fontsize=10,
               bbox_to_anchor=(0.5, 0.98), framealpha=0.95)

    # Add note about stars
    fig.text(0.5, 0.01, '★ = significantly better than Baseline (p < 0.10, DM test with HLN correction)',
             ha='center', fontsize=10, style='italic')

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(OUTPUT_DIR, 'model_comparison_full_sample.png'), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, 'model_comparison_full_sample.pdf'), bbox_inches='tight')
    plt.close()


# ============================================================================
# Figure 2: All Models vs K&L (with significance) - 3 Panels for All Outcomes
# ============================================================================

def figure_all_models_vs_kl(df_metrics, df_errors):
    """
    3-panel vertical figure showing all sectoral models' improvement over K&L
    with significance markers across all outcome variables.
    """
    print("Generating: all_models_vs_kl...")

    metrics = [
        ('RMSPE_UR', 'Panel A: Unemployment Rate (SSUR)'),
        ('RMSPE_UR_VAR', 'Panel B: Unemployment Rate (VAR)'),
        ('RMSPE_D_USPRIV', 'Panel C: Private Employment Growth'),
    ]

    models_config = [
        ('KL_Agg_Tradable_NonTradable', 'K&L + T/NT Aggregate', 's'),
        ('KL_Agg_Goods_Services', 'K&L + G/S Aggregate', '^'),
        ('KL_DFM_Goods_Services', 'K&L + G/S DFM', 'd'),
    ]

    # Calculate significance vs K&L for each model (using UR)
    pvals_map = {}
    for model_id, _, _ in models_config:
        pvals_map[model_id] = calculate_significance_vs_kl(df_errors, model_id, KL_MODEL)

    fig, axes = plt.subplots(3, 1, figsize=(12, 14))

    for ax, (metric_col, title) in zip(axes, metrics):
        df_rmspe = get_relative_rmspe(df_metrics, metric_col)
        if df_rmspe is None or KL_MODEL not in df_rmspe.index:
            continue

        horizons = [int(h) for h in df_rmspe.columns]
        kl_values = df_rmspe.loc[KL_MODEL].values

        for model_id, label, marker in models_config:
            if model_id not in df_rmspe.index:
                continue
            model_values = df_rmspe.loc[model_id].values
            improvement = (kl_values - model_values) * 100  # percentage points
            color = MODEL_COLORS.get(label, 'gray')
            linestyle = MODEL_LINESTYLES.get(label, '-')
            pvals = pvals_map.get(model_id, {})

            # Plot line
            ax.plot(horizons, improvement, linestyle, linewidth=2.5, color=color, alpha=0.85, label=label)

            # Add markers: stars for significant vs K&L
            for i, h in enumerate(horizons):
                p_val = pvals.get(h, np.nan)
                if pd.notna(p_val) and p_val < 0.10:
                    ax.plot(h, improvement[i], '*', markersize=12, color=color, zorder=15)
                else:
                    ax.plot(h, improvement[i], marker, markersize=6, color=color, zorder=12)

        ax.axhline(y=0, color='black', linestyle='-', linewidth=1.5, alpha=0.7, label='K&L WARN Hat')
        ax.set_xlabel('Forecast Horizon (months)', fontsize=11)
        ax.set_ylabel('Improvement over K&L WARN Hat\n(percentage points of RMSPE)', fontsize=10)
        ax.set_title(title, fontweight='bold', fontsize=12)
        ax.set_xticks(horizons)
        ax.grid(True, alpha=0.3)

    # Single legend at top
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='upper center', ncol=4, fontsize=10,
               bbox_to_anchor=(0.5, 0.98), framealpha=0.95)

    # Add note about stars
    fig.text(0.5, 0.01, '★ = significantly better than K&L WARN Hat (p < 0.10, DM test with HLN correction)',
             ha='center', fontsize=10, style='italic')

    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    plt.savefig(os.path.join(OUTPUT_DIR, 'all_models_vs_kl.png'), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, 'all_models_vs_kl.pdf'), bbox_inches='tight')
    plt.close()


# ============================================================================
# Figure 3: Three Model Comparison
# ============================================================================

def figure_three_model_comparison(df_rmspe, df_errors):
    """
    Compare K&L, T/NT Agg, G/S Agg, and G/S DFM models across all horizons.
    Shows significance vs baseline with star markers.
    """
    print("Generating: three_model_comparison...")

    fig, ax = plt.subplots(figsize=(12, 7))

    horizons = [int(h) for h in df_rmspe.columns]

    models_config = [
        ('KL_WARN_hat', 'K&L State Aggregate', 'o'),
        ('KL_Agg_Tradable_NonTradable', 'K&L + T/NT Aggregate', 's'),
        ('KL_Agg_Goods_Services', 'K&L + G/S Aggregate', '^'),
        ('KL_DFM_Goods_Services', 'K&L + G/S DFM', 'd'),
    ]

    # Calculate significance vs baseline for each model
    pvals_map = {}
    for model_id, _, _ in models_config:
        if model_id in df_rmspe.index:
            pvals_map[model_id] = calculate_significance_vs_baseline(df_errors, model_id)

    for model_id, label, marker in models_config:
        if model_id not in df_rmspe.index:
            continue
        values = df_rmspe.loc[model_id].values
        pvals = pvals_map.get(model_id, {})
        color = MODEL_COLORS.get(label, 'gray')
        linestyle = MODEL_LINESTYLES.get(label, '-')

        # Plot line
        ax.plot(horizons, values, linestyle, linewidth=2.5, color=color, alpha=0.85, label=label)

        # Add markers: stars for significant vs baseline
        for i, h in enumerate(horizons):
            p_val = pvals.get(h, np.nan)
            if pd.notna(p_val) and p_val < 0.10:
                ax.plot(h, values[i], '*', markersize=14, color=color, zorder=15)
            else:
                ax.plot(h, values[i], marker, markersize=7, color=color, zorder=12)

    ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5,
               label='Baseline VAR', alpha=0.7)

    ax.set_xlabel('Forecast Horizon (months)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Relative RMSPE (vs. Baseline VAR)', fontsize=12, fontweight='bold')
    ax.set_title('Model Comparison Across All Horizons\n★ = significantly better than Baseline (p < 0.10)',
                 fontsize=14, fontweight='bold', pad=15)
    ax.legend(loc='upper right', fontsize=10, framealpha=0.95)
    ax.set_xticks(horizons)
    ax.grid(True, alpha=0.3)
    ax.set_ylim(0.80, 1.02)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'three_model_comparison.png'), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, 'three_model_comparison.pdf'), bbox_inches='tight')
    plt.close()


# ============================================================================
# Figure 4: Forecast Trajectory
# ============================================================================

def get_history_from_errors(df_errors, end_date, months=12):
    """Reconstruct history from actuals in forecast_errors.csv"""
    from dateutil.relativedelta import relativedelta
    start_date = end_date - relativedelta(months=months)

    df_actuals = df_errors[['target_date', 'act_ur', 'act_uspriv']].dropna().drop_duplicates(subset=['target_date'])
    df_actuals = df_actuals.set_index('target_date').sort_index()

    start_date_extended = start_date - relativedelta(months=1)
    df_hist = df_actuals[(df_actuals.index >= start_date_extended) & (df_actuals.index <= end_date)]

    return df_hist


def calculate_error_quantiles(df_errors):
    """Calculate 16th and 84th percentiles for 68% asymmetric CIs."""
    df_errors = df_errors[df_errors['target_date'] >= '2008-01-01']

    quantiles = df_errors.groupby(['model', 'horizon']).agg({
        'error_ur': [lambda x: np.nanpercentile(x, 16), lambda x: np.nanpercentile(x, 84)],
        'error_d_uspriv': [lambda x: np.nanpercentile(x, 16), lambda x: np.nanpercentile(x, 84)]
    })

    quantiles.columns = ['ur_q16', 'ur_q84', 'uspriv_q16', 'uspriv_q84']
    return quantiles.reset_index()


def figure_forecast_trajectory(df_errors, origin_date='2024-12-01'):
    """
    Forecast trajectory visualization with history and confidence intervals.
    """
    from dateutil.relativedelta import relativedelta

    print(f"Generating: forecast_trajectory_{origin_date}...")

    vintage_date = pd.to_datetime(origin_date)

    # Use T/NT model (best performer) instead of G/S
    models_to_plot = ['Baseline', 'KL_WARN_hat', 'KL_Agg_Tradable_NonTradable']

    # Check if data exists for this vintage
    vintage_data = df_errors[df_errors['origin_date'] == vintage_date]
    if vintage_data.empty:
        print(f"  Warning: No data for vintage {origin_date}")
        return

    # Filter for vintage and models
    df_vintage = df_errors[
        (df_errors['origin_date'] == vintage_date) &
        (df_errors['model'].isin(models_to_plot)) &
        (df_errors['horizon'] >= 0) &
        (df_errors['horizon'] <= 12)
    ]

    if df_vintage.empty:
        print(f"  Warning: No forecast data for vintage {origin_date}")
        return

    # Calculate quantiles for CIs
    quantiles_df = calculate_error_quantiles(df_errors)

    # Get history
    df_history = get_history_from_errors(df_errors, vintage_date, months=12)
    if df_history.empty:
        print("  Warning: Could not reconstruct history")
        return

    # Colors and styles (using colorblind-friendly palette)
    colors = {
        'Baseline': '#555555',
        'KL_WARN_hat': '#CC6677',        # Rose/pink
        'KL_Agg_Tradable_NonTradable': '#0173B2'  # Blue
    }
    styles = {
        'Baseline': ':',
        'KL_WARN_hat': '-',
        'KL_Agg_Tradable_NonTradable': '-'
    }
    label_map = {
        'Baseline': 'Baseline',
        'KL_WARN_hat': 'K&L WARN Hat',
        'KL_Agg_Tradable_NonTradable': 'K&L + T/NT (Best Model)'
    }

    # Professional style
    plt.rcParams.update({
        'font.family': 'serif',
        'font.size': 12,
        'axes.labelsize': 14,
        'axes.titlesize': 16,
    })
    sns.set_style("whitegrid", {'grid.linestyle': ':'})

    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    # =========================================================================
    # Panel 1: Unemployment Rate
    # =========================================================================
    ax = axes[0]

    # History before vintage
    df_hist_plot = df_history[df_history.index >= (vintage_date - relativedelta(months=12))]
    df_hist_plot = df_hist_plot[df_hist_plot.index < vintage_date]

    # Actuals during forecast period
    df_actuals_forecast = df_vintage[
        (df_vintage['model'] == 'Baseline') &
        (df_vintage['act_ur'].notna())
    ][['target_date', 'act_ur']].drop_duplicates().set_index('target_date')

    # Combine history and forecast actuals
    all_actuals_ur = pd.concat([
        df_hist_plot[['act_ur']],
        df_actuals_forecast
    ]).sort_index()

    # Plot actual as continuous line
    ax.plot(all_actuals_ur.index, all_actuals_ur['act_ur'],
            color='black', linewidth=2, label='Actual', zorder=10)

    # Get last pre-vintage point for connecting forecasts
    last_pre_vintage_date = df_hist_plot.index[-1]
    last_pre_vintage_ur = df_hist_plot['act_ur'].iloc[-1]

    # Plot forecasts with CIs
    for model in models_to_plot:
        df_model = df_vintage[df_vintage['model'] == model].sort_values('horizon').reset_index(drop=True)
        if df_model.empty:
            continue

        # Prepend last pre-vintage point for continuity
        dates = [last_pre_vintage_date] + df_model['target_date'].tolist()
        values = [last_pre_vintage_ur] + df_model['pred_ur'].tolist()

        color = colors.get(model, 'blue')
        label = label_map.get(model, model)
        ax.plot(dates, values, color=color, linestyle=styles.get(model, '-'),
                linewidth=2, label=label)

        # Add confidence intervals
        model_quantiles = quantiles_df[quantiles_df['model'] == model]
        if not model_quantiles.empty:
            df_model_ci = df_model.merge(model_quantiles[['horizon', 'ur_q16', 'ur_q84']], on='horizon', how='left')
            ci_lower = [last_pre_vintage_ur] + (df_model['pred_ur'] - df_model_ci['ur_q84']).tolist()
            ci_upper = [last_pre_vintage_ur] + (df_model['pred_ur'] - df_model_ci['ur_q16']).tolist()
            ax.fill_between(dates, ci_lower, ci_upper, color=color, alpha=0.15, edgecolor='none')

    ax.set_title(f"Unemployment Rate Forecast (SSUR)\n(December 2024 = h=0)")
    ax.set_ylabel("Unemployment Rate (%)")
    ax.legend(frameon=True, framealpha=0.9, loc='best')
    sns.despine(ax=ax)

    # =========================================================================
    # Panel 2: Private Employment Change
    # =========================================================================
    ax = axes[1]

    # Calculate actual changes for history
    df_history['d_uspriv'] = df_history['act_uspriv'].diff()
    df_hist_diff = df_history[df_history.index >= (vintage_date - relativedelta(months=12))]
    df_hist_diff = df_hist_diff[df_hist_diff.index < vintage_date]

    # Actuals during forecast period
    df_actuals_emp_forecast = df_vintage[
        (df_vintage['model'] == 'Baseline') &
        (df_vintage['act_d_uspriv'].notna())
    ][['target_date', 'act_d_uspriv']].drop_duplicates().set_index('target_date')

    # Combine
    all_actuals_emp = pd.concat([
        df_hist_diff[['d_uspriv']].rename(columns={'d_uspriv': 'act_d_uspriv'}),
        df_actuals_emp_forecast
    ]).sort_index()

    # Plot actual
    ax.plot(all_actuals_emp.index, all_actuals_emp['act_d_uspriv'],
            color='black', linewidth=2, label='Actual', zorder=10)

    # Get last pre-vintage point
    last_pre_vintage_date_emp = df_hist_diff.index[-1]
    last_pre_vintage_emp = df_hist_diff['d_uspriv'].iloc[-1]

    # Plot forecasts with CIs
    for model in models_to_plot:
        df_model = df_vintage[df_vintage['model'] == model].sort_values('horizon').reset_index(drop=True)
        if df_model.empty:
            continue

        dates = [last_pre_vintage_date_emp] + df_model['target_date'].tolist()
        values = [last_pre_vintage_emp] + df_model['pred_d_uspriv'].tolist()

        color = colors.get(model, 'blue')
        label = label_map.get(model, model)
        ax.plot(dates, values, color=color, linestyle=styles.get(model, '-'),
                linewidth=2, label=label)

        # Add confidence intervals
        model_quantiles = quantiles_df[quantiles_df['model'] == model]
        if not model_quantiles.empty:
            df_model_ci = df_model.merge(model_quantiles[['horizon', 'uspriv_q16', 'uspriv_q84']], on='horizon', how='left')
            ci_lower = [last_pre_vintage_emp] + (df_model['pred_d_uspriv'] - df_model_ci['uspriv_q84']).tolist()
            ci_upper = [last_pre_vintage_emp] + (df_model['pred_d_uspriv'] - df_model_ci['uspriv_q16']).tolist()
            ax.fill_between(dates, ci_lower, ci_upper, color=color, alpha=0.15, edgecolor='none')

    ax.set_title(f"Private Employment Change Forecast (VAR)\n(December 2024 = h=0)")
    ax.set_ylabel("Monthly Change (Thousands)")
    ax.legend(frameon=True, framealpha=0.9, loc='best')
    sns.despine(ax=ax)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, f'forecast_trajectory_{origin_date}.png'), dpi=300)
    plt.close()


# ============================================================================
# Figure: Sectoral WARN Trends (Tradable vs Non-Tradable)
# ============================================================================

# Sector classifications: TRADABLE_SECTORS comes from lib/sectors.py. The
# non-tradable list keeps this script's original order (it sets the order in which
# sector series are summed); members are identical to sectors.NONTRADABLE_SECTORS.
NONTRADABLE_SECTORS = [
    'Construction', 'Trade, Transportation, and Utilities', 'Leisure and Hospitality',
    'Professional and Business Services', 'Private Education and Health Services',
    'Other Services', 'Government'
]
assert set(NONTRADABLE_SECTORS) == set(_NONTRADABLE_SECTORS)

# Top 3 industries for aggregate layoff series
TOP_3_INDUSTRIES = ['Manufacturing', 'Leisure and Hospitality', 'Information']

def figure_sectoral_trends():
    """
    Plot Tradable vs Non-Tradable WARN layoff trends.
    Uses raw aggregated sector counts with 6-month EMA, matching the G/S figure style.
    """
    print("Generating: sectoral_warn_trends...")

    # Load the SA series data (same source as the G/S figure)
    sa_path = SA_FILE

    if not os.path.exists(sa_path):
        print(f"  Warning: {sa_path} not found, skipping sectoral trends figure")
        return

    df = pd.read_csv(sa_path)
    df['date'] = pd.to_datetime(df['date'], format='mixed')

    # Filter for Sector data
    df_sector = df[df['series_type'] == 'Sector'].copy()

    # Pivot to get SA and Raw values by sector
    df_sa = df_sector.pivot(index='date', columns='series_id', values='value_sa').fillna(0)
    df_raw = df_sector.pivot(index='date', columns='series_id', values='value_raw').fillna(0)

    # Aggregate sectors into Tradable and Non-Tradable
    available_tradable = [s for s in TRADABLE_SECTORS if s in df_sa.columns]
    available_nontradable = [s for s in NONTRADABLE_SECTORS if s in df_sa.columns]

    print(f"  Tradable sectors ({len(available_tradable)}): {available_tradable}")
    print(f"  Non-Tradable sectors ({len(available_nontradable)}): {available_nontradable}")

    # Sum up the sectors
    df_sa['Tradable'] = df_sa[available_tradable].sum(axis=1)
    df_sa['Non-Tradable'] = df_sa[available_nontradable].sum(axis=1)
    df_raw['Tradable'] = df_raw[available_tradable].sum(axis=1)
    df_raw['Non-Tradable'] = df_raw[available_nontradable].sum(axis=1)

    # Calculate 6-month EMA of SA values
    cols = ['Tradable', 'Non-Tradable']
    df_ema = df_sa[cols].ewm(span=6, adjust=False).mean()

    # Plot
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharex=True)

    # Colors (colorblind-friendly)
    colors = {'Tradable': '#D55E00', 'Non-Tradable': '#0072B2'}

    for i, col in enumerate(cols):
        ax = axes[i]
        color = colors[col]

        # Raw series (light)
        ax.plot(df_raw.index, df_raw[col], color=color, alpha=0.25, label='Raw')

        # EMA of SA (dark)
        ax.plot(df_ema.index, df_ema[col], color=color, linewidth=2.5, label='6-Month EMA (SA)')

        # Scale Y-axis (0 to 10% higher than highest SA value outside 2020-2021)
        mask_valid = ~df_sa.index.year.isin([2020, 2021])
        max_val = df_sa.loc[mask_valid, col].max()

        if pd.notna(max_val) and max_val > 0:
            ax.set_ylim(0, max_val * 1.1)

        # Title
        ax.set_title(f"{col} Sectors", fontweight='bold', fontsize=12)
        ax.set_ylabel('WARN Layoffs', fontsize=11)
        ax.grid(True, alpha=0.3)

        # Add recession bars
        add_recession_bars(ax)

        # Legend only on first subplot
        if i == 0:
            ax.legend(loc='upper left', framealpha=0.9)

    axes[-1].set_xlabel('Date', fontsize=11)
    plt.tight_layout()

    plt.savefig(os.path.join(OUTPUT_DIR, 'sectoral_warn_trends.png'), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, 'sectoral_warn_trends.pdf'), bbox_inches='tight')
    plt.close()


# ============================================================================
# Figure: Top 3 Industries Aggregate Layoff Series
# ============================================================================

def figure_industry_and_tradable_nontradable():
    """
    Plot aggregate WARN layoff trends in two panels:
    Panel A: Top 3 industries (Manufacturing, Leisure and Hospitality, Information)
    Panel B: Tradable vs Non-Tradable sectors
    Both with 6-month exponential moving average.
    """
    print("Generating: industry_tradable_nontradable_trends...")

    # Load the SA series data
    sa_path = SA_FILE

    if not os.path.exists(sa_path):
        print(f"  Warning: {sa_path} not found, skipping figure")
        return

    df = pd.read_csv(sa_path)
    df['date'] = pd.to_datetime(df['date'], format='mixed')

    # Filter for Sector data
    df_sector = df[df['series_type'] == 'Sector'].copy()

    # Pivot to get SA and Raw values by sector
    df_sa = df_sector.pivot(index='date', columns='series_id', values='value_sa').fillna(0)
    df_raw = df_sector.pivot(index='date', columns='series_id', values='value_raw').fillna(0)

    # Panel A: Top 3 industries
    cols_top3 = [s for s in TOP_3_INDUSTRIES if s in df_sa.columns]
    if len(cols_top3) < 3:
        print(f"  Warning: Could not find all 3 industries in data. Found: {cols_top3}")
        return

    # Panel B: Tradable vs Non-Tradable
    available_tradable = [s for s in TRADABLE_SECTORS if s in df_sa.columns]
    available_nontradable = [s for s in NONTRADABLE_SECTORS if s in df_sa.columns]

    df_sa_temp = df_sa.copy()
    df_raw_temp = df_raw.copy()
    df_sa_temp['Tradable'] = df_sa[[s for s in available_tradable if s in df_sa.columns]].sum(axis=1)
    df_sa_temp['Non-Tradable'] = df_sa[[s for s in available_nontradable if s in df_sa.columns]].sum(axis=1)
    df_raw_temp['Tradable'] = df_raw[[s for s in available_tradable if s in df_raw.columns]].sum(axis=1)
    df_raw_temp['Non-Tradable'] = df_raw[[s for s in available_nontradable if s in df_raw.columns]].sum(axis=1)

    # Calculate EMAs
    df_ema_top3 = df_sa[cols_top3].ewm(span=6, adjust=False).mean()
    cols_tnt = ['Tradable', 'Non-Tradable']
    df_ema_tnt = df_sa_temp[cols_tnt].ewm(span=6, adjust=False).mean()

    # Plot
    fig, axes = plt.subplots(2, 1, figsize=(12, 10), sharex=True)

    # Panel A: Top 3 Industries
    ax = axes[0]
    colors_top3 = {
        'Manufacturing': '#E41A1C',           # Red
        'Leisure and Hospitality': '#377EB8', # Blue
        'Information': '#4DAF4A'              # Green
    }

    for col in cols_top3:
        color = colors_top3.get(col, '#808080')

        # Raw series (light)
        ax.plot(df_raw.index, df_raw[col], color=color, alpha=0.2, linewidth=1)

        # EMA of SA (dark)
        ax.plot(df_ema_top3.index, df_ema_top3[col], color=color, linewidth=2.5,
                label=col, zorder=5)

    # Set y-axis to 10% higher than highest EMA value outside 2020-2021
    mask_valid = ~df_ema_top3.index.year.isin([2020, 2021])
    max_ema = df_ema_top3.loc[mask_valid, cols_top3].max().max()
    ax.set_ylim(0, max_ema * 1.1)

    # Add recession bars
    add_recession_bars(ax)

    ax.set_ylabel('WARN Layoffs', fontsize=11, fontweight='bold')
    ax.set_title('Panel A: Top 3 Industries', fontweight='bold', fontsize=12, loc='left')
    ax.legend(loc='upper left', framealpha=0.95, fontsize=10)
    ax.grid(True, alpha=0.3)

    # Panel B: Tradable vs Non-Tradable
    ax = axes[1]
    colors_tnt = {'Tradable': '#D55E00', 'Non-Tradable': '#0072B2'}

    for col in cols_tnt:
        color = colors_tnt[col]

        # Raw series (light)
        ax.plot(df_raw_temp.index, df_raw_temp[col], color=color, alpha=0.2, linewidth=1)

        # EMA of SA (dark)
        ax.plot(df_ema_tnt.index, df_ema_tnt[col], color=color, linewidth=2.5,
                label=col, zorder=5)

    # Scale Y-axis (0 to 10% higher than highest EMA value outside 2020-2021)
    mask_valid = ~df_ema_tnt.index.year.isin([2020, 2021])
    max_val = df_ema_tnt.loc[mask_valid, cols_tnt].max().max()

    if pd.notna(max_val) and max_val > 0:
        ax.set_ylim(0, max_val * 1.1)

    # Add recession bars
    add_recession_bars(ax)

    ax.set_xlabel('Date', fontsize=11, fontweight='bold')
    ax.set_ylabel('WARN Layoffs', fontsize=11, fontweight='bold')
    ax.set_title('Panel B: Tradable vs. Non-Tradable Sectors', fontweight='bold', fontsize=12, loc='left')
    ax.legend(loc='upper left', framealpha=0.95, fontsize=10)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'industry_tradable_nontradable_trends.png'), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, 'industry_tradable_nontradable_trends.pdf'), bbox_inches='tight')
    plt.close()


# ============================================================================
# Tables
# ============================================================================

def generate_tables(df_rmspe, pvals):
    """Generate summary tables for the paper."""
    print("Generating tables...")

    # Table 1: Best model summary
    horizons = [0, 1, 2, 3, 4, 5, 6, 9, 12, 18, 24]
    rows = []
    for h in horizons:
        if h not in df_rmspe.columns:
            continue
        kl_val = df_rmspe.loc[KL_MODEL, h]
        best_val = df_rmspe.loc[BEST_MODEL, h]
        improvement = (kl_val - best_val) * 100
        p_val = pvals.get(h, np.nan)
        sig = '**' if pd.notna(p_val) and p_val < 0.05 else ('*' if pd.notna(p_val) and p_val < 0.10 else '')

        rows.append({
            'Horizon': h,
            'K&L State Agg': f'{kl_val:.3f}',
            'K&L + T/NT Agg': f'{best_val:.3f}',
            'Improvement (pp)': f'{improvement:.2f}{sig}',
            'p-value': f'{p_val:.3f}' if pd.notna(p_val) else '-'
        })

    df_table = pd.DataFrame(rows)
    df_table.to_csv(os.path.join(OUTPUT_DIR, 'best_model_summary_table.csv'), index=False)

    # Table 2: Performance summary (short vs all horizons)
    models = ['KL_WARN_hat', 'KL_Agg_Tradable_NonTradable', 'KL_Agg_Goods_Services',
              'KL_DFM_Goods_Services', 'All_Three_Agg_GS']
    short_horizons = [h for h in range(7) if h in df_rmspe.columns]

    rows = []
    for model in models:
        if model not in df_rmspe.index:
            continue
        short_avg = df_rmspe.loc[model, short_horizons].mean()
        all_avg = df_rmspe.loc[model].mean()
        rows.append({
            'Model': MODEL_LABELS.get(model, model),
            'Avg_6month': round(short_avg, 4),
            'Avg_All': round(all_avg, 4),
            'Improvement_6mo_%': round((1 - short_avg) * 100, 2),
            'Improvement_All_%': round((1 - all_avg) * 100, 2)
        })

    df_perf = pd.DataFrame(rows).sort_values('Avg_6month')
    df_perf.to_csv(os.path.join(OUTPUT_DIR, 'performance_summary.csv'), index=False)


# ============================================================================
# Main
# ============================================================================

def main():
    print("=" * 70)
    print("Generating All Paper Figures")
    print("=" * 70)

    # Load data
    df_metrics, df_errors = load_data()
    df_rmspe = get_relative_rmspe(df_metrics, 'RMSPE_UR')

    if df_rmspe is None:
        print("Error: Could not calculate relative RMSPE")
        return

    # Calculate significance for best model
    print("\nCalculating significance tests...")
    pvals = calculate_significance_vs_kl(df_errors, BEST_MODEL, KL_MODEL)

    # Generate figures
    print("\nGenerating figures...")
    figure_industry_and_tradable_nontradable()
    figure_model_comparison_full_sample(df_metrics, df_errors)
    figure_all_models_vs_kl(df_metrics, df_errors)
    figure_forecast_trajectory(df_errors, '2024-12-01')

    # Generate tables
    generate_tables(df_rmspe, pvals)

    print(f"\n{'='*70}")
    print(f"All figures saved to: {OUTPUT_DIR}")
    print(f"{'='*70}")


if __name__ == '__main__':
    main()
