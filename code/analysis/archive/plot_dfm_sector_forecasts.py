# -*- coding: utf-8 -*-
"""
Plot Forecasting Performance: DFM Sector Decomposition

Visualizes the relative RMSPE across different WARN_hat specifications
for all three outcome variables:
1. Unemployment Rate (SSUR method)
2. Unemployment Rate (Direct VAR method)
3. Private Employment Growth
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# Configuration
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, '../../'))

INPUT_DIR = os.path.join(project_root, "results/analysis/forecasts")
OUTPUT_DIR = os.path.join(project_root, "results/analysis/figures")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Style
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_palette("husl")

METRICS = {
    'RMSPE_UR': {
        'name': 'Unemployment Rate (SSUR)',
        'file_suffix': 'UR_SSUR',
        'ylabel': 'Relative RMSPE',
        'ylim': (0.75, 1.15)
    },
    'RMSPE_UR_VAR': {
        'name': 'Unemployment Rate (Direct VAR)',
        'file_suffix': 'UR_VAR',
        'ylabel': 'Relative RMSPE',
        'ylim': (0.75, 1.15)
    },
    'RMSPE_D_USPRIV': {
        'name': 'Private Employment Growth',
        'file_suffix': 'USPRIV',
        'ylabel': 'Relative RMSPE',
        'ylim': (0.85, 1.05)
    }
}

def load_data():
    """Load forecasting results and calculate relative RMSPE."""
    # Load metrics
    metrics_file = os.path.join(INPUT_DIR, "metrics_dfm_sectors.csv")
    df_metrics = pd.read_csv(metrics_file)
    
    # Load detailed forecast errors
    errors_file = os.path.join(INPUT_DIR, "forecast_errors_dfm_sectors.csv")
    df_errors = pd.read_csv(errors_file)
    df_errors['origin_date'] = pd.to_datetime(df_errors['origin_date'])
    df_errors['target_date'] = pd.to_datetime(df_errors['target_date'])
    
    return df_metrics, df_errors

def get_relative_rmspe(df_metrics, metric_col):
    """Calculate relative RMSPE for a specific metric."""
    # Pivot to (model, horizon)
    df_pivoted = df_metrics.pivot(index='model', columns='horizon', values=metric_col)
    
    if 'Baseline' not in df_pivoted.index:
        print(f"Warning: Baseline model not found for {metric_col}")
        return None
        
    baseline = df_pivoted.loc['Baseline']
    relative_rmspe = df_pivoted.div(baseline, axis=1)
    
    return relative_rmspe

def plot_rmspe_by_horizon(df_rmspe, metric_info):
    """Plot relative RMSPE across horizons for WARN_hat models."""
    fig, ax = plt.subplots(figsize=(12, 7))
    
    # Select WARN_hat models
    hat_models = ['Tradable_WARN_hat', 'NonTradable_WARN_hat', 'Both_WARN_hat', 
                  'KL_WARN_hat', 'KL_Tradable_WARN_hat', 'All_Three_WARN_hat']
    
    colors = {
        'Tradable_WARN_hat': '#1f77b4',
        'NonTradable_WARN_hat': '#ff7f0e', 
        'Both_WARN_hat': '#2ca02c',
        'KL_WARN_hat': '#d62728',
        'KL_Tradable_WARN_hat': '#8c564b', # Brown
        'All_Three_WARN_hat': '#9467bd'
    }
    
    labels = {
        'Tradable_WARN_hat': 'Tradable Sectors',
        'NonTradable_WARN_hat': 'Non-Tradable Sectors',
        'Both_WARN_hat': 'Both (Tradable + Non-Tradable)',
        'KL_WARN_hat': 'K&L Aggregate',
        'KL_Tradable_WARN_hat': 'K&L + Tradable',
        'All_Three_WARN_hat': 'All Three Combined'
    }
    
    horizons = [int(h) for h in df_rmspe.columns]
    
    for model in hat_models:
        if model in df_rmspe.index:
            values = df_rmspe.loc[model].values
            ax.plot(horizons, values, 'o-', linewidth=2.5, markersize=8,
                   color=colors[model], label=labels[model])
    
    # Reference line at 1.0
    ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5, 
               label='Baseline', alpha=0.7)
    
    ax.set_xlabel('Forecast Horizon (months)', fontsize=12)
    ax.set_ylabel(metric_info['ylabel'], fontsize=12)
    ax.set_title(f"{metric_info['name']}: Forecast Performance\n(Relative to Baseline VAR)", 
                 fontsize=14, fontweight='bold')
    
    ax.legend(loc='upper right', fontsize=10)
    ax.set_xticks(horizons)
    # ax.set_ylim(metric_info['ylim']) # Let it auto-scale for flexibility
    ax.grid(True, alpha=0.3)
    
    filename = f"dfm_sector_rmspe_warn_hat_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved: {filename}")

def plot_rmspe_factors_vs_hat(df_rmspe, metric_info):
    """Compare Factor vs WARN_hat specifications."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    
    horizons = [int(h) for h in df_rmspe.columns]
    
    # Panel A: Factor models
    ax = axes[0]
    factor_models = ['Tradable_Factor', 'NonTradable_Factor', 'Both_Factors', 
                     'KL_Factor', 'KL_Tradable_Factor', 'All_Three_Factors']
    
    colors = plt.cm.Blues(np.linspace(0.4, 0.9, len(factor_models)))
    
    for i, model in enumerate(factor_models):
        if model in df_rmspe.index:
            ax.plot(horizons, df_rmspe.loc[model].values, 'o-', 
                   linewidth=2, markersize=6, color=colors[i], 
                   label=model.replace('_', ' '))
    
    ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5, alpha=0.7)
    ax.set_xlabel('Forecast Horizon (months)', fontsize=11)
    ax.set_ylabel('Relative RMSPE', fontsize=11)
    ax.set_title('(A) Factor Models', fontsize=12, fontweight='bold')
    ax.legend(loc='upper right', fontsize=9)
    ax.set_xticks(horizons)
    ax.grid(True, alpha=0.3)
    
    # Panel B: WARN_hat models
    ax = axes[1]
    hat_models = ['Tradable_WARN_hat', 'NonTradable_WARN_hat', 'Both_WARN_hat', 
                  'KL_WARN_hat', 'KL_Tradable_WARN_hat', 'All_Three_WARN_hat']
    
    colors = plt.cm.Oranges(np.linspace(0.4, 0.9, len(hat_models)))
    
    for i, model in enumerate(hat_models):
        if model in df_rmspe.index:
            ax.plot(horizons, df_rmspe.loc[model].values, 's-', 
                   linewidth=2, markersize=6, color=colors[i],
                   label=model.replace('_', ' ').replace('WARN hat', 'WARN̂'))
    
    ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5, alpha=0.7)
    ax.set_xlabel('Forecast Horizon (months)', fontsize=11)
    ax.set_ylabel('Relative RMSPE', fontsize=11)
    ax.set_title('(B) WARN_hat Models', fontsize=12, fontweight='bold')
    ax.legend(loc='upper right', fontsize=9)
    ax.set_xticks(horizons)
    ax.grid(True, alpha=0.3)
    
    plt.suptitle(f"{metric_info['name']}: Factor vs WARN̂ Specifications", 
                 fontsize=14, fontweight='bold', y=1.02)
    
    filename = f"dfm_sector_factor_vs_hat_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved: {filename}")

def plot_tradable_vs_aggregate(df_rmspe, metric_info):
    """Compare tradable sector decomposition vs K&L aggregate."""
    fig, ax = plt.subplots(figsize=(10, 6))
    
    horizons = [int(h) for h in df_rmspe.columns]
    
    # Models to compare
    comparisons = {
        'KL_WARN_hat': ('K&L Aggregate WARN̂', '#d62728', 'o'),
        'Tradable_WARN_hat': ('Tradable WARN̂', '#1f77b4', 's'),
        'Both_WARN_hat': ('Both Sectors WARN̂', '#2ca02c', '^'),
    }
    
    for model, (label, color, marker) in comparisons.items():
        if model in df_rmspe.index:
            ax.plot(horizons, df_rmspe.loc[model].values, 
                   marker=marker, linestyle='-', linewidth=2.5, markersize=9,
                   color=color, label=label)
    
    ax.axhline(y=1.0, color='black', linestyle='--', linewidth=1.5, 
               label='Baseline', alpha=0.7)
    
    # Shade region of improvement
    # ax.fill_between(horizons, 0.7, 1.0, alpha=0.1, color='green')
    
    ax.set_xlabel('Forecast Horizon (months)', fontsize=12)
    ax.set_ylabel('Relative RMSPE', fontsize=12)
    ax.set_title(f"{metric_info['name']}: Sector vs. Aggregate", 
                 fontsize=14, fontweight='bold')
    
    ax.legend(loc='upper right', fontsize=11)
    ax.set_xticks(horizons)
    ax.grid(True, alpha=0.3)
    
    filename = f"dfm_sector_vs_aggregate_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved: {filename}")

def plot_improvement_heatmap(df_rmspe, metric_info):
    """Heatmap of RMSPE improvements over baseline."""
    fig, ax = plt.subplots(figsize=(14, 8))
    
    # Calculate improvement (1 - relative RMSPE) * 100
    df_improve = (1 - df_rmspe) * 100
    
    # Remove baseline
    df_improve = df_improve.drop('Baseline', errors='ignore')
    
    # Reorder for better visualization
    order = ['Tradable_Factor', 'Tradable_WARN_hat', 
             'NonTradable_Factor', 'NonTradable_WARN_hat',
             'Both_Factors', 'Both_WARN_hat',
             'KL_Factor', 'KL_WARN_hat',
             'KL_Tradable_Factor', 'KL_Tradable_WARN_hat',
             'All_Three_Factors', 'All_Three_WARN_hat']
    df_improve = df_improve.reindex([m for m in order if m in df_improve.index])
    
    # Plot heatmap
    sns.heatmap(df_improve, annot=True, fmt='.1f', cmap='RdYlGn', center=0,
                cbar_kws={'label': 'RMSPE Improvement (%)'}, ax=ax,
                linewidths=0.5)
    
    ax.set_xlabel('Forecast Horizon (months)', fontsize=12)
    ax.set_ylabel('Model', fontsize=12)
    ax.set_title(f"{metric_info['name']}: RMSPE Improvement Over Baseline (%)", 
                 fontsize=14, fontweight='bold')
    
    # Clean up y-labels
    yticklabels = [label.get_text().replace('_', ' ') for label in ax.get_yticklabels()]
    ax.set_yticklabels(yticklabels, rotation=0)
    
    filename = f"dfm_sector_improvement_heatmap_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved: {filename}")

def plot_cumulative_improvement(df_rmspe, metric_info):
    """Bar chart showing average improvement across horizons."""
    fig, ax = plt.subplots(figsize=(12, 6))
    
    # Calculate average improvement across all horizons
    df_improve = (1 - df_rmspe) * 100
    df_improve = df_improve.drop('Baseline', errors='ignore')
    
    avg_improve = df_improve.mean(axis=1).sort_values(ascending=True)
    
    # Color by model type
    colors = []
    for model in avg_improve.index:
        if 'WARN_hat' in model:
            colors.append('#2ca02c')  # Green for WARN_hat
        else:
            colors.append('#1f77b4')  # Blue for Factor
    
    bars = ax.barh(range(len(avg_improve)), avg_improve.values, color=colors, edgecolor='black', alpha=0.8)
    
    ax.set_yticks(range(len(avg_improve)))
    ax.set_yticklabels([m.replace('_', ' ') for m in avg_improve.index])
    ax.set_xlabel('Average RMSPE Improvement (%)', fontsize=12)
    ax.set_title(f"{metric_info['name']}: Average Improvement (All Horizons)", fontsize=14, fontweight='bold')
    
    ax.axvline(x=0, color='black', linestyle='-', linewidth=1)
    
    # Add value labels
    for i, (bar, val) in enumerate(zip(bars, avg_improve.values)):
        ax.text(val + 0.1 if val >= 0 else val - 0.1, i, f'{val:.1f}%', 
               va='center', ha='left' if val >= 0 else 'right', fontsize=10)
    
    # Legend
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor='#2ca02c', edgecolor='black', label='WARN̂ Models'),
                       Patch(facecolor='#1f77b4', edgecolor='black', label='Factor Models')]
    ax.legend(handles=legend_elements, loc='lower right', fontsize=10)
    
    ax.grid(True, alpha=0.3, axis='x')
    
    filename = f"dfm_sector_avg_improvement_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved: {filename}")

def plot_forecast_errors_over_time(df_errors, metric_col, metric_info):
    """Plot forecast errors over time for key models with gap handling and colorblind palette."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    
    horizons_to_plot = [1, 3, 6, 12]
    models_to_plot = ['Baseline', 'Tradable_WARN_hat', 'Both_WARN_hat', 'KL_WARN_hat', 'KL_Tradable_WARN_hat']
    
    # Colorblind-friendly palette (Okabe-Ito)
    colors = {
        'Baseline': '#333333',          # Dark Gray/Black
        'Tradable_WARN_hat': '#0072B2', # Blue
        'Both_WARN_hat': '#D55E00',     # Vermilion
        'KL_WARN_hat': '#009E73',       # Bluish Green
        'KL_Tradable_WARN_hat': '#CC79A7' # Reddish Purple
    }
    
    # Map metric to error column
    metric_to_error = {
        'RMSPE_UR': 'error_ur',
        'RMSPE_UR_VAR': 'error_ur_var',
        'RMSPE_D_USPRIV': 'error_d_uspriv'
    }
    error_col = metric_to_error.get(metric_col)
    if not error_col:
        return

    for idx, h in enumerate(horizons_to_plot):
        ax = axes.flatten()[idx]
        
        df_h = df_errors[df_errors['horizon'] == h]
        
        for model in models_to_plot:
            df_m = df_h[df_h['model'] == model].sort_values('origin_date')
            
            if len(df_m) > 0:
                dates = df_m['origin_date'].values
                values = df_m[error_col].abs().values
                
                # Identify breaks (gap > 250 days to handle 6-month subsampling while catching pandemic gap)
                # 6 months ~ 180 days. Pandemic gap > 365 days.
                threshold = np.timedelta64(250, 'D')
                
                diffs = np.diff(dates)
                break_indices = np.where(diffs > threshold)[0] + 1
                
                # Plot chunks
                start_idx = 0
                for i, end_idx in enumerate(list(break_indices) + [len(dates)]):
                    chunk_dates = dates[start_idx:end_idx]
                    chunk_values = values[start_idx:end_idx]
                    
                    lbl = model.replace('_', ' ') if i == 0 else None
                    
                    ax.plot(chunk_dates, chunk_values, 
                           'o-', linewidth=1.5, markersize=4, alpha=0.8,
                           color=colors.get(model, 'gray'), label=lbl)
                    
                    start_idx = end_idx
        
        ax.axhline(y=0, color='black', linestyle='-', linewidth=0.5)
        ax.set_xlabel('Forecast Origin Date', fontsize=10)
        ax.set_ylabel('Absolute Forecast Error', fontsize=10)
        ax.set_title(f'Horizon = {h} months', fontsize=11, fontweight='bold')
        if idx == 0: # Only legend on first plot to avoid clutter
            ax.legend(loc='best', fontsize=8)
        ax.grid(True, alpha=0.3)
        
        # Rotate x-labels
        plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
    
    plt.suptitle(f"{metric_info['name']}: Absolute Forecast Errors Over Time", 
                 fontsize=14, fontweight='bold', y=1.02)
    
    filename = f"dfm_sector_abs_errors_over_time_{metric_info['file_suffix']}.png"
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved: {filename}")

def plot_forecast_levels(df_errors, metric_col, metric_info):
    """Plot actual vs predicted levels for key horizons."""
    # Determine which prediction column to use
    if 'UR' in metric_info['file_suffix']:
        if 'VAR' in metric_info['file_suffix']:
            pred_col = 'pred_ur_var'
            act_col = 'act_ur'
        else:
            pred_col = 'pred_ur'
            act_col = 'act_ur'
    else:
        pred_col = 'pred_d_uspriv'
        act_col = 'act_d_uspriv'

    horizons_to_plot = [6, 12, 18]
    models_to_plot = ['Baseline', 'Tradable_WARN_hat', 'Both_WARN_hat']
    
    colors = {
        'Baseline': 'gray',
        'Tradable_WARN_hat': '#1f77b4',
        'Both_WARN_hat': '#2ca02c',
        'Actual': 'black'
    }
    
    fig, axes = plt.subplots(len(horizons_to_plot), 1, figsize=(12, 4 * len(horizons_to_plot)))
    if len(horizons_to_plot) == 1:
        axes = [axes]
        
    for idx, h in enumerate(horizons_to_plot):
        ax = axes[idx]
        
        df_h = df_errors[df_errors['horizon'] == h].sort_values('target_date')
        
        # Plot Actuals (use the first model's data to get actuals to avoid duplicates)
        df_base = df_h[df_h['model'] == 'Baseline']
        if not df_base.empty:
            ax.plot(df_base['target_date'], df_base[act_col], 
                   color='black', linewidth=2, label='Actual', alpha=0.8)
        
        # Plot Models
        for model in models_to_plot:
            df_m = df_h[df_h['model'] == model]
            if not df_m.empty:
                ax.plot(df_m['target_date'], df_m[pred_col], 
                       linestyle='--', linewidth=1.5, 
                       color=colors.get(model, 'blue'), 
                       label=f"{model.replace('_', ' ')} (Forecast)")
        
        ax.set_title(f"{metric_info['name']} - {h}-Month Ahead Forecast", fontsize=12, fontweight='bold')
        ax.set_ylabel('Level', fontsize=10)
        ax.legend(loc='best', fontsize=9)
        ax.grid(True, alpha=0.3)
        
    plt.tight_layout()
    filename = f"dfm_sector_levels_{metric_info['file_suffix']}.png"
    plt.savefig(os.path.join(OUTPUT_DIR, filename), dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved: {filename}")

def main():
    print("=" * 70)
    print("Plotting DFM Sector Forecasting Results (All Metrics)")
    print("=" * 70)
    
    # Load data
    print("\nLoading data...")
    df_metrics, df_errors = load_data()
    
    print(f"Models: {list(df_metrics['model'].unique())}")
    print(f"Horizons: {list(df_metrics['horizon'].unique())}")
    
    # Loop through metrics
    for metric_col, metric_info in METRICS.items():
        print(f"\nProcessing {metric_info['name']}...")
        
        df_rmspe = get_relative_rmspe(df_metrics, metric_col)
        
        if df_rmspe is None:
            continue
            
        plot_rmspe_by_horizon(df_rmspe, metric_info)
        plot_rmspe_factors_vs_hat(df_rmspe, metric_info)
        plot_tradable_vs_aggregate(df_rmspe, metric_info)
        plot_improvement_heatmap(df_rmspe, metric_info)
        plot_cumulative_improvement(df_rmspe, metric_info)
        plot_forecast_errors_over_time(df_errors, metric_col, metric_info)
        plot_forecast_levels(df_errors, metric_col, metric_info)
    
    print(f"\nAll plots saved to: {OUTPUT_DIR}")

if __name__ == '__main__':
    main()
