# -*- coding: utf-8 -*-
"""
Focused Figures for Best Short-Run Model

Creates publication-quality figures focusing on the best-performing model
for short-run forecasting: K&L + Tradable/Non-Tradable Aggregate.

This model achieves 12.0% improvement in RMSPE over the baseline at horizons 0-6.
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import warnings
from scipy import stats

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

# Best model focus
BEST_MODEL = 'KL_Agg_Tradable_NonTradable'
BEST_MODEL_LABEL = 'K&L + Tradable/Non-Tradable'
KL_MODEL = 'KL_WARN_hat'
KL_LABEL = 'K&L State Aggregate'

# Comparison models (for context)
COMPARISON_MODELS = [
    ('Baseline', 'Baseline VAR'),
    ('KL_WARN_hat', 'K&L State Aggregate'),
    ('KL_Agg_Tradable_NonTradable', 'K&L + T/NT Aggregate'),
    ('KL_Agg_Goods_Services', 'K&L + G/S Aggregate'),
]

MODEL_COLORS = {
    'Baseline VAR': '#808080',
    'K&L State Aggregate': '#d62728',
    'K&L + T/NT Aggregate': '#1f77b4',
    'K&L + G/S Aggregate': '#ff7f0e',
}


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


def load_data():
    """Load forecasting results."""
    print("Loading forecast data...")
    df_metrics = pd.read_csv(METRICS_FILE)
    df_errors = pd.read_csv(ERRORS_FILE)
    df_errors['origin_date'] = pd.to_datetime(df_errors['origin_date'])
    df_errors['target_date'] = pd.to_datetime(df_errors['target_date'])
    return df_metrics, df_errors


def get_relative_rmspe(df_metrics, metric_col):
    """Calculate relative RMSPE for a specific metric."""
    df_pivoted = df_metrics.pivot(index='model', columns='horizon', values=metric_col)
    if 'Baseline' not in df_pivoted.index:
        return None
    baseline = df_pivoted.loc['Baseline']
    relative_rmspe = df_pivoted.div(baseline, axis=1)
    return relative_rmspe


def calculate_significance_vs_kl(df_errors, best_model, kl_model='KL_WARN_hat'):
    """Calculate DM test significance for best model vs K&L at each horizon."""
    df_errors = df_errors[df_errors['target_date'] >= '2008-01-01'].copy()
    pvals = {}

    for horizon in range(25):
        df_h = df_errors[df_errors['horizon'] == horizon]

        df_kl = df_h[df_h['model'] == kl_model][['target_date', 'pred_ur', 'act_ur']].copy()
        df_best = df_h[df_h['model'] == best_model][['target_date', 'pred_ur']].copy()

        df_kl.columns = ['target_date', 'pred_kl', 'actual']
        df_best.columns = ['target_date', 'pred_best']

        df_merged = df_kl.merge(df_best, on='target_date', how='inner')

        if len(df_merged) < 10:
            pvals[horizon] = np.nan
            continue

        actual = df_merged['actual'].values
        pred_kl = df_merged['pred_kl'].values
        pred_best = df_merged['pred_best'].values

        pvals[horizon] = dm_test(actual, pred_best, pred_kl, max(1, horizon))

    return pvals


def plot_best_model_vs_kl(df_rmspe, pvals):
    """
    Main figure: Best model performance relative to K&L State Aggregate.
    Publication-quality figure for the paper.
    """
    fig, ax = plt.subplots(figsize=(10, 6))

    # Use actual horizons from data
    horizons = [int(h) for h in df_rmspe.columns]

    # Calculate improvement over K&L
    kl_values = df_rmspe.loc[KL_MODEL].values
    best_values = df_rmspe.loc[BEST_MODEL].values
    improvement = (kl_values - best_values) * 100  # percentage points

    # Plot improvement line
    ax.plot(horizons, improvement, '-', linewidth=2.5, color='#1f77b4', alpha=0.85)

    # Add markers with stars for significant points
    for i, h in enumerate(horizons):
        p_val = pvals.get(h, np.nan)
        if pd.notna(p_val) and p_val < 0.10:
            ax.plot(h, improvement[i], '*', markersize=14, color='#1f77b4', zorder=15)
        else:
            ax.plot(h, improvement[i], 'o', markersize=7, color='#1f77b4', zorder=12)

    # Reference line at 0
    ax.axhline(y=0, color='black', linestyle='-', linewidth=1.5, alpha=0.7)

    # Highlight 6-month window
    ax.axvspan(-0.5, 6.5, alpha=0.08, color='green', zorder=0)
    ax.text(3, ax.get_ylim()[0] + 0.5, 'Short-run window (0-6 months)',
            ha='center', fontsize=10, style='italic', color='darkgreen', alpha=0.8)

    ax.set_xlabel('Forecast Horizon (months)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Improvement over K&L State Aggregate\n(percentage points of RMSPE)', fontsize=11, fontweight='bold')
    ax.set_title('Tradable/Non-Tradable Sector Model Performance\nRelative to K&L State Aggregate',
                 fontsize=13, fontweight='bold', pad=15)
    ax.set_xticks(horizons)
    ax.grid(True, alpha=0.3)

    # Add footnote
    ax.text(0.99, 0.02, '* significant at 10% level (DM test)',
            transform=ax.transAxes, ha='right', va='bottom', fontsize=9, style='italic', alpha=0.7)

    # Add summary annotation
    avg_6mo = np.mean(improvement[:7])
    ax.annotate(f'Avg. improvement (0-6 mo): {avg_6mo:.1f} pp',
                xy=(3, avg_6mo), xytext=(8, avg_6mo + 2),
                fontsize=10, ha='left',
                arrowprops=dict(arrowstyle='->', color='gray', alpha=0.6))

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'best_model_vs_kl.png'), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, 'best_model_vs_kl.pdf'), bbox_inches='tight')
    plt.close()
    print("  Saved: best_model_vs_kl.png/pdf")


def plot_three_model_comparison(df_rmspe, df_metrics):
    """
    Compare Baseline, K&L, and Best Model across horizons.
    Shows the incremental value of each addition.
    """
    fig, ax = plt.subplots(figsize=(12, 7))

    horizons = [int(h) for h in df_rmspe.columns]

    models_to_plot = [
        ('KL_WARN_hat', 'K&L State Aggregate', '#d62728', 'o'),
        ('KL_Agg_Tradable_NonTradable', 'K&L + T/NT Aggregate', '#1f77b4', 's'),
        ('KL_Agg_Goods_Services', 'K&L + G/S Aggregate', '#ff7f0e', '^'),
    ]

    for model_id, label, color, marker in models_to_plot:
        if model_id not in df_rmspe.index:
            continue
        values = df_rmspe.loc[model_id].values
        ax.plot(horizons, values, f'{marker}-', linewidth=2.5, markersize=8,
                color=color, label=label, alpha=0.85)

    # Reference line at 1.0 (baseline)
    ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5,
               label='Baseline VAR', alpha=0.7)

    ax.set_xlabel('Forecast Horizon (months)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Relative RMSPE (vs. Baseline VAR)', fontsize=12, fontweight='bold')
    ax.set_title('Unemployment Rate Forecast Performance\nSector-Augmented Models vs. Baseline',
                 fontsize=14, fontweight='bold', pad=15)
    ax.legend(loc='upper right', fontsize=10, framealpha=0.95)
    ax.set_xticks(horizons)
    ax.grid(True, alpha=0.3)
    ax.set_ylim(0.80, 1.02)

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'three_model_comparison.png'), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, 'three_model_comparison.pdf'), bbox_inches='tight')
    plt.close()
    print("  Saved: three_model_comparison.png/pdf")


def plot_short_horizon_bar(df_rmspe):
    """
    Bar chart comparing average RMSPE improvement at 0-6 month horizon.
    Clean summary figure for the paper.
    """
    fig, ax = plt.subplots(figsize=(10, 6))

    models = [
        ('KL_WARN_hat', 'K&L State\nAggregate'),
        ('KL_Agg_Tradable_NonTradable', 'K&L + T/NT\nAggregate'),
        ('KL_Agg_Goods_Services', 'K&L + G/S\nAggregate'),
        ('All_Three_Agg_GS', 'All Three\n(Agg G/S)'),
        ('KL_DFM_Goods_Services', 'K&L + G/S\nDFM'),
    ]

    short_horizons = list(range(7))
    improvements = []
    labels = []
    colors = []

    for model_id, label in models:
        if model_id in df_rmspe.index:
            avg_rmspe = df_rmspe.loc[model_id, short_horizons].mean()
            improvement = (1 - avg_rmspe) * 100
            improvements.append(improvement)
            labels.append(label)
            if model_id == 'KL_Agg_Tradable_NonTradable':
                colors.append('#1f77b4')  # Highlight best model
            elif model_id == 'KL_WARN_hat':
                colors.append('#d62728')
            else:
                colors.append('#808080')

    # Sort by improvement
    sorted_idx = np.argsort(improvements)[::-1]
    improvements = [improvements[i] for i in sorted_idx]
    labels = [labels[i] for i in sorted_idx]
    colors = [colors[i] for i in sorted_idx]

    bars = ax.barh(range(len(improvements)), improvements, color=colors, alpha=0.8, edgecolor='black')

    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=11)
    ax.set_xlabel('Improvement over Baseline VAR (%)', fontsize=12, fontweight='bold')
    ax.set_title('Short-Run Forecast Performance (0-6 month average)\nUnemployment Rate RMSPE Improvement',
                 fontsize=13, fontweight='bold', pad=15)
    ax.grid(True, alpha=0.3, axis='x')

    # Add value labels
    for i, (bar, val) in enumerate(zip(bars, improvements)):
        ax.text(val + 0.3, i, f'{val:.1f}%', va='center', fontsize=10, fontweight='bold')

    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, 'short_horizon_bar.png'), dpi=300, bbox_inches='tight')
    plt.savefig(os.path.join(OUTPUT_DIR, 'short_horizon_bar.pdf'), bbox_inches='tight')
    plt.close()
    print("  Saved: short_horizon_bar.png/pdf")


def create_summary_table(df_rmspe, pvals):
    """Create summary table for the paper."""
    horizons = [0, 1, 2, 3, 4, 5, 6, 9, 12, 18, 24]

    rows = []
    for h in horizons:
        kl_val = df_rmspe.loc[KL_MODEL, h]
        best_val = df_rmspe.loc[BEST_MODEL, h]
        improvement = (kl_val - best_val) * 100
        p_val = pvals.get(h, np.nan)
        sig = '*' if pd.notna(p_val) and p_val < 0.10 else ''
        sig += '*' if pd.notna(p_val) and p_val < 0.05 else ''

        rows.append({
            'Horizon': h,
            'K&L State Agg': f'{kl_val:.3f}',
            'K&L + T/NT Agg': f'{best_val:.3f}',
            'Improvement (pp)': f'{improvement:.2f}{sig}',
            'p-value': f'{p_val:.3f}' if pd.notna(p_val) else '-'
        })

    df_table = pd.DataFrame(rows)
    df_table.to_csv(os.path.join(OUTPUT_DIR, 'best_model_summary_table.csv'), index=False)
    print("  Saved: best_model_summary_table.csv")

    # Also create LaTeX version
    latex = df_table.to_latex(index=False, escape=False)
    with open(os.path.join(OUTPUT_DIR, 'best_model_summary_table.tex'), 'w') as f:
        f.write(latex)
    print("  Saved: best_model_summary_table.tex")


def main():
    print("=" * 70)
    print("Creating Focused Figures for Best Short-Run Model")
    print("Best Model: K&L + Tradable/Non-Tradable Aggregate")
    print("=" * 70)

    df_metrics, df_errors = load_data()

    # Get relative RMSPE for unemployment rate
    df_rmspe = get_relative_rmspe(df_metrics, 'RMSPE_UR')
    if df_rmspe is None:
        print("Error: Could not calculate relative RMSPE")
        return

    # Calculate significance
    print("\nCalculating DM test significance...")
    pvals = calculate_significance_vs_kl(df_errors, BEST_MODEL, KL_MODEL)

    # Print summary
    print(f"\n{BEST_MODEL_LABEL} vs {KL_LABEL}:")
    print("-" * 50)
    short_horizons = list(range(7))
    avg_improvement = (df_rmspe.loc[KL_MODEL, short_horizons].mean() -
                       df_rmspe.loc[BEST_MODEL, short_horizons].mean()) * 100
    print(f"Average improvement (0-6 mo): {avg_improvement:.2f} percentage points")

    sig_horizons = [h for h, p in pvals.items() if pd.notna(p) and p < 0.10]
    print(f"Significant horizons (p<0.10): {sig_horizons}")

    # Create figures
    print("\nGenerating figures...")
    plot_best_model_vs_kl(df_rmspe, pvals)
    plot_three_model_comparison(df_rmspe, df_metrics)
    plot_short_horizon_bar(df_rmspe)
    create_summary_table(df_rmspe, pvals)

    print(f"\n{'='*70}")
    print(f"All figures saved to: {OUTPUT_DIR}")
    print(f"{'='*70}")


if __name__ == '__main__':
    main()
