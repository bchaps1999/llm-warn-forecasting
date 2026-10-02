# -*- coding: utf-8 -*-
"""
Comprehensive Forecast Model Comparison Visualization

Merges plot_model_comparison.py and plot_dfm_sector_forecasts.py into a single script
that produces multiple comparison figures focused on models with best 6-month window performance.

Models selected based on average RMSPE in horizons 0-6 (short-run forecasting window).
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import warnings
from scipy import stats

# Suppress warnings
warnings.filterwarnings('ignore')

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
ERRORS_FILE = os.path.join(PROJECT_ROOT, "results/analysis/forecasts/forecast_errors.csv")
METRICS_FILE = os.path.join(PROJECT_ROOT, "results/analysis/forecasts/metrics.csv")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/analysis/figures")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Style
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_context("paper", font_scale=1.2)

# TOP MODELS BY 6-MONTH WINDOW PERFORMANCE (horizons 0-6)
TOP_MODELS = [
    'KL_WARN_hat',                      # Baseline comparison (K&L)
    'KL_Agg_Tradable_NonTradable',     # 1st: Best 6-month avg
    'All_Three_Agg_GS',                # 3rd
    'KL_Agg_Goods_Services',           # 4th
    'KL_DFM_Goods_Services',           # 7th: Best DFM in short run
    'All_Three_DFM_GS',                # 8th
    'KL_DFM_Tradable_NonTradable',     # Top T/NT DFM
    'DFM_Goods_Services_WARN',         # Standalone sector DFM
]

MODEL_LABELS = {
    'KL_WARN_hat': 'K&L State Aggregate',
    'KL_Agg_Tradable_NonTradable': 'K&L + T/NT Aggregate',
    'All_Three_Agg_GS': 'All Three (Agg G/S)',
    'KL_Agg_Goods_Services': 'K&L + G/S Aggregate',
    'KL_DFM_Goods_Services': 'K&L + G/S DFM',
    'All_Three_DFM_GS': 'K&L + G/S DFM (3-way)',
    'KL_DFM_Tradable_NonTradable': 'K&L + T/NT DFM',
    'DFM_Goods_Services_WARN': 'G/S DFM (standalone)',
}

MODEL_COLORS = {
    'K&L State Aggregate': '#d62728',               # Red (baseline)
    'K&L + T/NT Aggregate': '#1f77b4',              # Blue (best 6-month)
    'All Three (Agg G/S)': '#2ca02c',               # Green
    'K&L + G/S Aggregate': '#ff7f0e',               # Orange
    'K&L + G/S DFM': '#9467bd',                     # Purple
    'K&L + G/S DFM (3-way)': '#8c564b',             # Brown
    'K&L + T/NT DFM': '#e377c2',                    # Pink
    'G/S DFM (standalone)': '#7f7f7f',              # Gray
}

METRICS = {
    'RMSPE_UR': {
        'name': 'Unemployment Rate (SSUR)',
        'file_suffix': 'UR_SSUR',
        'ylabel': 'Relative RMSPE',
        'error_col': 'error_ur',
    },
    'RMSPE_UR_VAR': {
        'name': 'Unemployment Rate (Direct VAR)',
        'file_suffix': 'UR_VAR',
        'ylabel': 'Relative RMSPE',
        'error_col': 'error_ur_var',
    },
    'RMSPE_D_USPRIV': {
        'name': 'Private Employment Growth',
        'file_suffix': 'USPRIV',
        'ylabel': 'Relative RMSPE',
        'error_col': 'error_d_uspriv',
    }
}


def load_data():
    """Load forecasting results."""
    print("Loading forecast data...")
    df_metrics = pd.read_csv(METRICS_FILE)
    df_errors = pd.read_csv(ERRORS_FILE)
    df_errors['origin_date'] = pd.to_datetime(df_errors['origin_date'])
    df_errors['target_date'] = pd.to_datetime(df_errors['target_date'])
    return df_metrics, df_errors


def dm_test(actual, pred1, pred2, h):
    """
    Diebold-Mariano test with Harvey-Leybourne-Newbold correction.
    Tests if predictive accuracy of pred1 and pred2 are significantly different.
    Returns p-value.
    """
    e1 = actual - pred1
    e2 = actual - pred2
    d = e1**2 - e2**2

    # Remove NaNs
    d = d[~np.isnan(d)]
    T = len(d)

    if T < 2:
        return np.nan

    d_mean = np.mean(d)
    d_var = np.var(d, ddof=1)

    if d_var == 0:
        return np.nan

    # Long-run variance with rectangular kernel (lag h-1)
    gamma = np.zeros(h)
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

    # HLN Correction
    k = (T + 1 - 2*h + h*(h-1)/T) / T
    adj_dm_stat = dm_stat * np.sqrt(k)

    # Two-sided p-value (t-distribution)
    p_value = 2 * (1 - stats.t.cdf(abs(adj_dm_stat), df=T-1))

    return p_value


def get_relative_rmspe(df_metrics, metric_col):
    """Calculate relative RMSPE for a specific metric."""
    df_pivoted = df_metrics.pivot(index='model', columns='horizon', values=metric_col)
    if 'Baseline' not in df_pivoted.index:
        print(f"Warning: Baseline model not found for {metric_col}")
        return None
    baseline = df_pivoted.loc['Baseline']
    relative_rmspe = df_pivoted.div(baseline, axis=1)
    return relative_rmspe


def calculate_dm_significance(df_errors, metric_info, baseline_model='KL_WARN_hat'):
    """
    Calculate DM test p-values for each model vs baseline at each horizon.
    Returns DataFrame with models as index, horizons as columns, values are p-values.
    """
    error_col = metric_info['error_col']

    # Determine prediction and actual column names
    if error_col == 'error_ur':
        pred_col = 'pred_ur'
        act_col = 'act_ur'
    elif error_col == 'error_ur_var':
        pred_col = 'pred_ur_var'
        act_col = 'act_ur'
    elif error_col == 'error_d_uspriv':
        pred_col = 'pred_d_uspriv'
        act_col = 'act_d_uspriv'
    else:
        print(f"Unknown error column: {error_col}")
        return pd.DataFrame()

    # Filter to post-2008 sample
    df_errors = df_errors[df_errors['target_date'] >= '2008-01-01'].copy()

    results = {}

    for model in TOP_MODELS:
        if model == baseline_model:
            continue

        model_pvals = {}

        for horizon in range(25):  # horizons 0-24
            # Get predictions for this horizon
            df_h = df_errors[df_errors['horizon'] == horizon]

            # Get baseline and model predictions
            df_base = df_h[df_h['model'] == baseline_model][['target_date', pred_col, act_col]].copy()
            df_model = df_h[df_h['model'] == model][['target_date', pred_col]].copy()

            df_base.columns = ['target_date', 'pred_base', 'actual']
            df_model.columns = ['target_date', 'pred_model']

            df_merged = df_base.merge(df_model, on='target_date', how='inner')

            if len(df_merged) < 10:  # Need sufficient observations
                model_pvals[horizon] = np.nan
                continue

            actual = df_merged['actual'].values
            pred_base = df_merged['pred_base'].values
            pred_model = df_merged['pred_model'].values

            # DM test: model vs baseline
            p_val = dm_test(actual, pred_model, pred_base, max(1, horizon))
            model_pvals[horizon] = p_val

        results[model] = model_pvals

    return pd.DataFrame(results).T


def plot_main_comparison(df_rmspe, df_pvals, metric_info):
    """Main comparison plot: Top models across all horizons."""
    fig, ax = plt.subplots(figsize=(14, 8))
    horizons = [int(h) for h in df_rmspe.columns]

    for model in TOP_MODELS:
        if model not in df_rmspe.index:
            print(f"  Warning: {model} not found in results")
            continue
        values = df_rmspe.loc[model].values
        label = MODEL_LABELS.get(model, model)
        color = MODEL_COLORS.get(label, 'gray')

        if model == 'KL_WARN_hat':
            ax.plot(horizons, values, 'o-', linewidth=3.5, markersize=10,
                   color=color, label=label, alpha=0.9, zorder=10)
        else:
            # Plot line
            ax.plot(horizons, values, '-', linewidth=2.5, color=color, label=label, alpha=0.85)

            # Add markers: stars for significant, squares for non-significant
            if model in df_pvals.index:
                for i, h in enumerate(horizons):
                    if h in df_pvals.columns:
                        p_val = df_pvals.loc[model, h]
                        if pd.notna(p_val) and p_val < 0.10:  # 10% significance level
                            ax.plot(h, values[i], '*', markersize=12, color=color, zorder=15)
                        else:
                            ax.plot(h, values[i], 's', markersize=7, color=color, zorder=12)
                    else:
                        ax.plot(h, values[i], 's', markersize=7, color=color, zorder=12)
            else:
                ax.plot(horizons, values, 's', markersize=7, color=color, zorder=12)

    ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5,
               label='Baseline VAR', alpha=0.7, zorder=5)

    ax.set_xlabel('Forecast Horizon (months)', fontsize=13, fontweight='bold')
    ax.set_ylabel(metric_info['ylabel'], fontsize=13, fontweight='bold')
    ax.set_title(f"{metric_info['name']}: Best Short-Run Models vs. K&L State Aggregate",
                 fontsize=15, fontweight='bold', pad=20)
    ax.legend(loc='upper left', fontsize=9, framealpha=0.95, ncol=2)
    ax.set_xticks(horizons)
    ax.grid(True, alpha=0.3)

    # Add footnote about significance
    ax.text(0.99, 0.01, '* indicates significant improvement over K&L at 10% level (DM test)',
            transform=ax.transAxes, ha='right', va='bottom', fontsize=8, style='italic', alpha=0.7)

    filename = f"main_comparison_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, filename.replace('.png', '.pdf')), bbox_inches='tight')
    plt.close()
    print(f"  Saved: {filename}")


def plot_improvement_over_kl(df_rmspe, df_pvals, metric_info):
    """Plot improvement over K&L (percentage points)."""
    if 'KL_WARN_hat' not in df_rmspe.index:
        return
    fig, ax = plt.subplots(figsize=(14, 8))
    kl_baseline = df_rmspe.loc['KL_WARN_hat']
    horizons = [int(h) for h in df_rmspe.columns]

    for model in TOP_MODELS:
        if model == 'KL_WARN_hat' or model not in df_rmspe.index:
            continue
        improvement = (kl_baseline - df_rmspe.loc[model]) * 100
        label = MODEL_LABELS.get(model, model)
        color = MODEL_COLORS.get(label, 'gray')

        # Plot line
        ax.plot(horizons, improvement.values, '-', linewidth=2.5, color=color, label=label, alpha=0.85)

        # Add markers: stars for significant, squares for non-significant
        if model in df_pvals.index:
            for i, h in enumerate(horizons):
                if h in df_pvals.columns:
                    p_val = df_pvals.loc[model, h]
                    if pd.notna(p_val) and p_val < 0.10:  # 10% significance level
                        ax.plot(h, improvement.values[i], '*', markersize=12, color=color, zorder=15)
                    else:
                        ax.plot(h, improvement.values[i], 's', markersize=7, color=color, zorder=12)
                else:
                    ax.plot(h, improvement.values[i], 's', markersize=7, color=color, zorder=12)
        else:
            ax.plot(horizons, improvement.values, 's', markersize=7, color=color, zorder=12)

    ax.axhline(y=0, color='black', linestyle='-', linewidth=1.5, alpha=0.7)
    ax.set_xlabel('Forecast Horizon (months)', fontsize=13, fontweight='bold')
    ax.set_ylabel('Improvement over K&L (percentage points)', fontsize=13, fontweight='bold')
    ax.set_title(f"{metric_info['name']}: Sector Model Improvements over K&L State Aggregate",
                 fontsize=15, fontweight='bold', pad=20)
    ax.legend(loc='best', fontsize=9, framealpha=0.95, ncol=2)
    ax.set_xticks(horizons)
    ax.grid(True, alpha=0.3)

    # Add footnote about significance
    ax.text(0.99, 0.01, '* indicates significant improvement over K&L at 10% level (DM test)',
            transform=ax.transAxes, ha='right', va='bottom', fontsize=8, style='italic', alpha=0.7)

    filename = f"improvement_over_kl_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, filename.replace('.png', '.pdf')), bbox_inches='tight')
    plt.close()
    print(f"  Saved: {filename}")


def plot_short_vs_long_horizon(df_rmspe, df_pvals, metric_info):
    """Compare short (0-6 mo) vs long (12-24 mo) horizon performance."""
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))
    short_horizons = [0, 1, 2, 3, 4, 5, 6]
    long_horizons = [12, 18, 24]

    for idx, (ax, horizons_list, title) in enumerate([
        (axes[0], short_horizons, '(A) Short-Term Forecasts (0-6 months)'),
        (axes[1], long_horizons, '(B) Long-Term Forecasts (12-24 months)')
    ]):
        for model in TOP_MODELS:
            if model not in df_rmspe.index:
                continue
            vals = df_rmspe.loc[model, horizons_list].values
            label = MODEL_LABELS.get(model, model)
            color = MODEL_COLORS.get(label, 'gray')

            if model == 'KL_WARN_hat':
                ax.plot(horizons_list, vals, 'o-', linewidth=3, markersize=10,
                       color=color, label=label, alpha=0.9)
            else:
                # Plot line
                ax.plot(horizons_list, vals, '-', linewidth=2, color=color, label=label, alpha=0.8)

                # Add markers: stars for significant, squares for non-significant
                if model in df_pvals.index:
                    for i, h in enumerate(horizons_list):
                        if h in df_pvals.columns:
                            p_val = df_pvals.loc[model, h]
                            if pd.notna(p_val) and p_val < 0.10:
                                ax.plot(h, vals[i], '*', markersize=11, color=color, zorder=15)
                            else:
                                ax.plot(h, vals[i], 's', markersize=7, color=color, zorder=12)
                        else:
                            ax.plot(h, vals[i], 's', markersize=7, color=color, zorder=12)
                else:
                    ax.plot(horizons_list, vals, 's', markersize=7, color=color, zorder=12)

        ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5, alpha=0.7)
        ax.set_xlabel('Forecast Horizon (months)', fontsize=12, fontweight='bold')
        ax.set_ylabel('Relative RMSPE', fontsize=12, fontweight='bold')
        ax.set_title(title, fontsize=13, fontweight='bold')
        ax.set_xticks(horizons_list)
        ax.grid(True, alpha=0.3)
        ax.legend(loc='best', fontsize=8)

    plt.suptitle(f"{metric_info['name']}: Short vs. Long Horizon Performance",
                 fontsize=15, fontweight='bold', y=1.02)

    # Add footnote about significance
    fig.text(0.99, 0.01, '* indicates significant improvement over K&L at 10% level (DM test)',
             ha='right', va='bottom', fontsize=8, style='italic', alpha=0.7)

    filename = f"short_vs_long_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, filename.replace('.png', '.pdf')), bbox_inches='tight')
    plt.close()
    print(f"  Saved: {filename}")


def plot_heatmap(df_rmspe, metric_info):
    """Heatmap showing relative RMSPE across horizons."""
    fig, ax = plt.subplots(figsize=(14, 8))
    df_top = df_rmspe.loc[[m for m in TOP_MODELS if m in df_rmspe.index]]
    df_top.index = [MODEL_LABELS.get(m, m) for m in df_top.index]

    sns.heatmap(df_top, annot=True, fmt='.3f', cmap='RdYlGn_r', center=1.0,
                cbar_kws={'label': 'Relative RMSPE'}, ax=ax,
                linewidths=0.5, vmin=0.80, vmax=1.10)

    ax.set_xlabel('Forecast Horizon (months)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Model', fontsize=12, fontweight='bold')
    ax.set_title(f"{metric_info['name']}: Relative RMSPE Heatmap",
                 fontsize=14, fontweight='bold')
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    ax.axvline(x=7, color='blue', linewidth=3, alpha=0.3)

    filename = f"heatmap_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, filename.replace('.png', '.pdf')), bbox_inches='tight')
    plt.close()
    print(f"  Saved: {filename}")


def save_performance_table(df_rmspe):
    """Save performance table with 6-month average highlighted."""
    short_horizons = list(range(7))
    short_avg = df_rmspe.loc[TOP_MODELS, short_horizons].mean(axis=1)
    all_avg = df_rmspe.loc[TOP_MODELS].mean(axis=1)

    table = pd.DataFrame({
        'Model': [MODEL_LABELS.get(m, m) for m in TOP_MODELS],
        'Avg_6month': short_avg.values,
        'Avg_All': all_avg.values,
        'Improvement_6mo_%': (1 - short_avg.values) * 100,
        'Improvement_All_%': (1 - all_avg.values) * 100
    })
    table = table.round(4).sort_values('Avg_6month')
    
    filename = "performance_summary.csv"
    table.to_csv(os.path.join(OUTPUT_DIR, filename), index=False)
    print(f"  Saved: {filename}")


def main():
    print("=" * 80)
    print("Comprehensive Forecast Model Comparison")
    print("Models selected by 6-month window performance (horizons 0-6)")
    print("=" * 80)

    df_metrics, df_errors = load_data()

    print("\nTop models by 6-month average RMSPE_UR:")
    df_short = df_metrics[df_metrics['horizon'] <= 6]
    short_avg = df_short.groupby('model')['RMSPE_UR'].mean().sort_values()
    for i, (model, score) in enumerate(short_avg.head(len(TOP_MODELS)).items(), 1):
        marker = "✓" if model in TOP_MODELS else " "
        print(f"  {marker} {i}. {model:40s} {score:.4f}")

    for metric_col, metric_info in METRICS.items():
        print(f"\nProcessing {metric_info['name']}...")
        df_rmspe = get_relative_rmspe(df_metrics, metric_col)
        if df_rmspe is None:
            continue

        # Calculate DM test significance
        print("  Calculating DM test significance...")
        df_pvals = calculate_dm_significance(df_errors, metric_info, baseline_model='KL_WARN_hat')

        plot_main_comparison(df_rmspe, df_pvals, metric_info)
        plot_improvement_over_kl(df_rmspe, df_pvals, metric_info)
        plot_short_vs_long_horizon(df_rmspe, df_pvals, metric_info)
        plot_heatmap(df_rmspe, metric_info)
        if metric_col == 'RMSPE_UR':
            save_performance_table(df_rmspe)

    print(f"\n{'='*80}")
    print(f"All plots saved to: {OUTPUT_DIR}")
    print(f"{'='*80}")


if __name__ == '__main__':
    main()
