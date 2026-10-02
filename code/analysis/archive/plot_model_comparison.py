# -*- coding: utf-8 -*-
"""
Model Comparison Visualization
Replaces code/analysis/03_plot_model_comparison.R
"""

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import warnings

# Suppress warnings
warnings.filterwarnings('ignore', category=RuntimeWarning)
warnings.filterwarnings('ignore', message='Degrees of freedom')
warnings.filterwarnings('ignore', message='divide by zero')
warnings.filterwarnings('ignore', message='invalid value encountered')

# Set style
sns.set_style("whitegrid")
sns.set_context("paper", font_scale=1.2)

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
ERRORS_FILE = os.path.join(PROJECT_ROOT, "results/analysis/forecasts/forecast_errors.csv")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/analysis/figures")

os.makedirs(OUTPUT_DIR, exist_ok=True)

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
    d_var = np.var(d, ddof=1) # Use ddof=1 for sample variance
    
    if d_var == 0:
        return np.nan
    
    # Long-run variance with rectangular kernel (lag h-1)
    gamma = np.zeros(h)
    gamma[0] = d_var
    
    for lag in range(1, h):
        # Check if we have enough data for this lag
        if len(d) <= lag:
            break
            
        # Covariance
        # Handle small samples where lag might be large relative to T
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

def bootstrap_ci(actual, pred_model, pred_base, n_boot=1000, block_size=12):
    """
    Block Bootstrap for Relative RMSPE Confidence Intervals.
    Returns (lower, upper) bounds of 95% CI.
    """
    e_model = (actual - pred_model).dropna()
    e_base = (actual - pred_base).dropna()

    # Align indices
    idx = e_model.index.intersection(e_base.index)
    e_model = e_model.loc[idx]
    e_base = e_base.loc[idx]

    T = len(e_model)
    if T < 2:
        return np.nan, np.nan

    ratios = []
    e_model_values = e_model.values
    e_base_values = e_base.values

    # Circular Block Bootstrap
    for _ in range(n_boot):
        indices = []
        while len(indices) < T:
            start_idx = np.random.randint(0, T)
            # Wrap around indices
            block = [ (start_idx + i) % T for i in range(block_size) ]
            indices.extend(block)

        indices = indices[:T] # Trim to size

        e_m_boot = e_model_values[indices]
        e_b_boot = e_base_values[indices]

        # Handle all-NaN slice (though we dropped NaNs earlier, bootstrap might pick empty if T=0)
        if len(e_m_boot) == 0:
            ratios.append(np.nan)
            continue

        rmspe_m = np.sqrt(np.mean(e_m_boot**2))
        rmspe_b = np.sqrt(np.mean(e_b_boot**2))

        if rmspe_b == 0 or np.isnan(rmspe_b):
            ratios.append(np.nan)
        else:
            ratios.append(rmspe_m / rmspe_b)

    # Remove NaNs from ratios before percentile
    ratios = [r for r in ratios if not np.isnan(r)]

    if len(ratios) < n_boot * 0.1: # If too many failures
        return np.nan, np.nan

    return np.percentile(ratios, 2.5), np.percentile(ratios, 97.5)

def bootstrap_ci_from_errors(e_model, e_base, n_boot=1000, block_size=12):
    """
    Block Bootstrap for Relative RMSPE Confidence Intervals from error series directly.
    Returns (lower, upper) bounds of 95% CI.
    """
    # Align indices
    idx = e_model.index.intersection(e_base.index)
    e_model = e_model.loc[idx]
    e_base = e_base.loc[idx]

    T = len(e_model)
    if T < 2:
        return np.nan, np.nan

    ratios = []
    e_model_values = e_model.values
    e_base_values = e_base.values

    # Circular Block Bootstrap
    for _ in range(n_boot):
        indices = []
        while len(indices) < T:
            start_idx = np.random.randint(0, T)
            # Wrap around indices
            block = [(start_idx + i) % T for i in range(block_size)]
            indices.extend(block)

        indices = indices[:T]  # Trim to size

        e_m_boot = e_model_values[indices]
        e_b_boot = e_base_values[indices]

        if len(e_m_boot) == 0:
            ratios.append(np.nan)
            continue

        rmspe_m = np.sqrt(np.mean(e_m_boot**2))
        rmspe_b = np.sqrt(np.mean(e_b_boot**2))

        if rmspe_b == 0 or np.isnan(rmspe_b):
            ratios.append(np.nan)
        else:
            ratios.append(rmspe_m / rmspe_b)

    # Remove NaNs from ratios before percentile
    ratios = [r for r in ratios if not np.isnan(r)]

    if len(ratios) < n_boot * 0.1:  # If too many failures
        return np.nan, np.nan

    return np.percentile(ratios, 2.5), np.percentile(ratios, 97.5)


def calculate_metrics(errors_df, sample_name, date_filter_mask):
    """Calculate RMSPE, P-values, and CIs for a given sample."""
    sample_df = errors_df[date_filter_mask].copy()

    # Get unique horizons and models
    horizons = sorted(sample_df['horizon'].unique())
    models = sample_df['model'].unique()

    results = []

    for h in horizons:
        df_h = sample_df[sample_df['horizon'] == h]

        # Get Baseline errors for this horizon
        base_df = df_h[df_h['model'] == 'Baseline']
        if base_df.empty:
            continue
            
        # We need to ensure alignment by target_date
        # Pivot to get errors side-by-side
        # We have 3 error types: error_ur, error_ur_var, error_uspriv
        
        # Process each metric type
        metric_map = {
            'RMSPE_UR': ('error_ur', 'act_ur', 'pred_ur'),
            'RMSPE_UR_VAR': ('error_ur_var', 'act_ur', 'pred_ur_var'),
            'RMSPE_D_USPRIV': ('error_d_uspriv', 'act_d_uspriv', 'pred_d_uspriv')
        }
        
        for metric_name, (err_col, act_col, pred_col) in metric_map.items():
            # Pivot to get errors for all models at this horizon
            # Index by target_date to ensure alignment
            pivoted = df_h.pivot(index='target_date', columns='model', values=[err_col, act_col, pred_col])
            
            # Baseline data
            if 'Baseline' not in pivoted[err_col].columns:
                continue

            e_base = pivoted[err_col]['Baseline'].dropna()
            # Common index for all models
            common_idx = e_base.index

            # Calculate Baseline RMSPE
            rmspe_base = np.sqrt(np.mean(e_base**2))

            for m in models:
                if m not in pivoted[err_col].columns:
                    continue

                e_model = pivoted[err_col][m].reindex(common_idx).dropna()
                # Intersect indices
                idx = e_base.index.intersection(e_model.index)

                if len(idx) < 2: # Minimum sample size check
                    continue
                    
                e_b = e_base.loc[idx]
                e_m = e_model.loc[idx]
                
                # RMSPE
                rmspe_m = np.sqrt(np.mean(e_m**2))
                rmspe_b_aligned = np.sqrt(np.mean(e_b**2)) # Should be same as rmspe_base if no missing data
                
                ratio = rmspe_m / rmspe_b_aligned
                
                # Stats
                if m == 'Baseline':
                    p_val = np.nan
                    ci_lower, ci_upper = np.nan, np.nan
                else:
                    # Actual values (needed for DM test? No, just errors)
                    # My dm_test takes actual, pred1, pred2. 
                    # But d = e1^2 - e2^2. So I can just pass errors if I modify dm_test 
                    # or reconstruct "actual" and "pred".
                    # Actually, dm_test implementation above takes actual, pred1, pred2.
                    # Let's just pass 0, -e1, -e2. Since e = a - p => p = a - e. 
                    # If a=0, p = -e. e = 0 - (-e) = e. Correct.
                    
                    # Horizon for DM test (h=0 is 1-step for lag purposes? No, h=0 is 1 lag? 
                    # h is the forecast horizon. For h=0 (nowcast), lag=1? 
                    # Let's assume h=1 minimum for lag.
                    lag_h = max(1, h)
                    
                    p_val = dm_test(np.zeros(len(e_m)), -e_m.values, -e_b.values, lag_h)
                    
                    # Bootstrap CI
                    # We want CI for the ratio.
                    # Pass actual=0, pred_model=-e_m, pred_base=-e_b
                    ci_lower, ci_upper = bootstrap_ci(pd.Series(np.zeros(len(e_m))), -e_m, -e_b, n_boot=1000)
                
                results.append({
                    'horizon': h,
                    'model': m,
                    'metric': metric_name,
                    'rmspe': ratio, # Relative RMSPE
                    'p_value': p_val,
                    'ci_lower': ci_lower,
                    'ci_upper': ci_upper,
                    'sample': sample_name
                })
                
    return pd.DataFrame(results)

def create_comparison_plot(metrics_df, title, subtitle, filename):
    """
    Create and save comparison plot (Relative RMSPE) with CIs.

    Models selected based on weighted average RMSPE that prioritizes short horizons:
    - Horizons 0-3: weights 3.0-1.8 (most important for practical forecasting)
    - Horizons 4-9: weights 1.5-1.0
    - Horizons 12-24: weights 0.8-0.5 (less weight on long-term)

    This weighting scheme reflects the greater practical importance and reliability
    of short-term forecasts.
    """
    if metrics_df.empty:
        return

    # Filter out Baseline from plotting (it's the reference line)
    plot_data = metrics_df[~metrics_df['model'].isin(['Baseline'])].copy()
    
    plot_data['metric_label'] = plot_data['metric'].map({
        'RMSPE_UR': 'Unemployment Rate (SSUR)',
        'RMSPE_UR_VAR': 'Unemployment Rate (VAR)',
        'RMSPE_D_USPRIV': 'Private Employment Change'
    })
    
    # Format Model Names - Top 8 by weighted RMSPE (prioritizing short horizons) + KL_WARN_hat
    model_label_map = {
        "KL_WARN_hat": "K&L State Aggregate",
        "KL_DFM_Goods_Services": "K&L + G/S DFM",
        "All_Three_DFM_GS": "K&L + G/S DFM (3-way)",
        "DFM_Goods_Services_WARN": "Goods+Services DFM",
        "KL_DFM_Services": "K&L + Services DFM",
        "All_Three_DFM_TN": "K&L + T/NT DFM (3-way)",
        "KL_DFM_Tradable_NonTradable": "K&L + T/NT DFM",
        "KL_Agg_Goods_Services": "K&L + G/S Aggregate",
        "All_Three_Agg_GS": "All Three (Agg G/S)"
    }

    plot_data['model_name'] = plot_data['model'].map(model_label_map)

    # Drop any models not in our label map (keeps only the models we want to plot)
    plot_data = plot_data.dropna(subset=['model_name'])

    # Define Color Palette (Colorblind Friendly - K&L in red, sector models in cool colors)
    custom_palette = {
        "K&L State Aggregate": "#d62728",           # Red (baseline)
        "K&L + G/S DFM": "#ff7f0e",                 # Orange (best weighted)
        "K&L + G/S DFM (3-way)": "#2ca02c",         # Green
        "Goods+Services DFM": "#1f77b4",            # Blue
        "K&L + Services DFM": "#9467bd",            # Purple
        "K&L + T/NT DFM (3-way)": "#e377c2",        # Pink
        "K&L + T/NT DFM": "#8c564b",                # Brown
        "K&L + G/S Aggregate": "#bcbd22",           # Yellow-green
        "All Three (Agg G/S)": "#17becf"            # Cyan
    }

    # Order models - KL first, then by weighted RMSPE ranking
    model_order = [model_label_map[m] for m in [
        "KL_WARN_hat",
        "KL_DFM_Goods_Services",
        "All_Three_DFM_GS",
        "DFM_Goods_Services_WARN",
        "KL_DFM_Services",
        "All_Three_DFM_TN",
        "KL_DFM_Tradable_NonTradable",
        "KL_Agg_Goods_Services",
        "All_Three_Agg_GS"
    ] if m in model_label_map]
    plot_data['model_name'] = pd.Categorical(plot_data['model_name'], categories=model_order, ordered=True)
    
    # Plot
    with sns.axes_style("whitegrid", {"grid.linestyle": ":", "axes.edgecolor": "0.3"}):
        g = sns.relplot(
            data=plot_data, kind="line",
            x="horizon", y="rmspe", hue="model_name", col="metric_label",
            palette=custom_palette, height=5, aspect=1.2, 
            marker='o', markersize=9, linewidth=3,
            facet_kws={'sharey': False, 'legend_out': False}
        )
    
    # Add Confidence Intervals (Shading)
    # Iterate over axes and models to add fill_between
    axes = g.axes.flat
    
    for ax in axes:
        # Get the title to identify the metric
        title = ax.get_title()
        # Clean title if it still has "metric_label =" (seaborn sometimes keeps it)
        clean_title = title.replace("metric_label = ", "")
        ax.set_title(clean_title, fontsize=14, fontweight='bold', pad=15)
        
        # Filter data for this metric
        subset = plot_data[plot_data['metric_label'] == clean_title]
        
        for model_name in model_order:
            model_subset = subset[subset['model_name'] == model_name]
            if model_subset.empty:
                continue
                
            # Sort by horizon
            model_subset = model_subset.sort_values('horizon')
            
            # Plot CI
            ax.fill_between(
                model_subset['horizon'],
                model_subset['ci_lower'],
                model_subset['ci_upper'],
                color=custom_palette[model_name],
                alpha=0.15
            )
            
        # Add reference line
        ax.axhline(1.0, color='black', linestyle='--', linewidth=1.5, alpha=0.7)
        
        # Customize ticks
        ax.tick_params(axis='both', which='major', labelsize=12)
        ax.grid(True, linestyle=':', alpha=0.6)

    # Clean up titles (already done in loop, but ensure seaborn doesn't overwrite)
    # g.set_titles("{col_name}") 
    
    g.fig.suptitle(f"{subtitle}", y=1.08, fontsize=18, fontweight='bold')
    g.set_axis_labels("Forecast Horizon (Months)", "Relative RMSPE (Ratio to Baseline)", fontsize=14)
    
    # Legend
    # Remove default legend and create a custom one at the bottom
    if g._legend:
        g._legend.remove()
        
    handles, labels = axes[0].get_legend_handles_labels()
    # Filter handles/labels to match model_order
    ordered_handles = []
    ordered_labels = []
    for model_name in model_order:
        if model_name in labels:
            idx = labels.index(model_name)
            ordered_handles.append(handles[idx])
            ordered_labels.append(model_name)
            
    g.fig.legend(ordered_handles, ordered_labels, loc='lower center', bbox_to_anchor=(0.5, -0.15),
                 ncol=4, frameon=False, fontsize=13, title_fontsize=14)

    # Add caption below legend
    g.fig.text(0.5, -0.22,
               'RMSPE ratios relative to AR baseline. Values < 1.0 indicate outperformance.',
               ha='center', fontsize=11, style='italic', color='#333333')

    g.fig.subplots_adjust(bottom=0.25, top=0.85, wspace=0.15) # Make room for legend, caption, and title

    output_path = os.path.join(OUTPUT_DIR, filename)
    g.savefig(output_path, bbox_inches='tight')
    g.savefig(output_path.replace(".pdf", ".png"), bbox_inches='tight', dpi=300)
    print(f"Saved {output_path} and PNG")
    plt.close()

def calculate_metrics_relative_to_model(errors_df, sample_name, date_filter_mask, baseline_model='WARN_hat'):
    """Calculate RMSPE, P-values, and CIs relative to a specific model (not Baseline)."""
    sample_df = errors_df[date_filter_mask].copy()

    # Get unique horizons and models
    horizons = sorted(sample_df['horizon'].unique())
    models = sample_df['model'].unique()

    results = []

    for h in horizons:
        df_h = sample_df[sample_df['horizon'] == h]

        # Get baseline model errors for this horizon
        base_df = df_h[df_h['model'] == baseline_model]
        if base_df.empty:
            continue

        # Process each metric type
        metric_map = {
            'RMSPE_UR': ('error_ur', 'act_ur', 'pred_ur'),
            'RMSPE_UR_VAR': ('error_ur_var', 'act_ur', 'pred_ur_var'),
            'RMSPE_D_USPRIV': ('error_d_uspriv', 'act_d_uspriv', 'pred_d_uspriv')
        }

        for metric_name, (err_col, act_col, pred_col) in metric_map.items():
            # Pivot to get errors for all models at this horizon
            pivoted = df_h.pivot(index='target_date', columns='model', values=[err_col, act_col, pred_col])

            # Baseline model data
            if baseline_model not in pivoted[err_col].columns:
                continue

            e_base = pivoted[err_col][baseline_model].dropna()
            common_idx = e_base.index

            # Calculate baseline model RMSPE
            rmspe_base = np.sqrt(np.mean(e_base**2))

            for m in models:
                if m not in pivoted[err_col].columns:
                    continue

                e_model = pivoted[err_col][m].reindex(common_idx).dropna()
                # Intersect indices
                idx = e_base.index.intersection(e_model.index)

                if len(idx) < 2:
                    continue

                e_b = e_base.loc[idx]
                e_m = e_model.loc[idx]

                # RMSPE
                rmspe_m = np.sqrt(np.mean(e_m**2))
                rmspe_b_aligned = np.sqrt(np.mean(e_b**2))

                ratio = rmspe_m / rmspe_b_aligned

                # Stats
                if m == baseline_model:
                    p_val = np.nan
                    ci_lower, ci_upper = np.nan, np.nan
                else:
                    lag_h = max(1, h)
                    p_val = dm_test(np.zeros(len(e_m)), -e_m.values, -e_b.values, lag_h)
                    ci_lower, ci_upper = bootstrap_ci_from_errors(e_m, e_b, n_boot=1000)

                results.append({
                    'horizon': h,
                    'model': m,
                    'metric': metric_name,
                    'rmspe': ratio,
                    'p_value': p_val,
                    'ci_lower': ci_lower,
                    'ci_upper': ci_upper,
                    'sample': sample_name
                })

    return pd.DataFrame(results)

def create_goods_services_comparison_plot(metrics_df, title, subtitle, filename):
    """Create comparison plot showing top sector models vs K&L WARN Hat."""
    if metrics_df.empty:
        return

    # Plot top 4 sector models by weighted RMSPE (KL_WARN_hat is the reference line at 1.0)
    top_sector_models = ["KL_DFM_Goods_Services", "All_Three_DFM_GS",
                         "DFM_Goods_Services_WARN", "KL_DFM_Services"]
    plot_data = metrics_df[metrics_df['model'].isin(top_sector_models)].copy()

    plot_data['metric_label'] = plot_data['metric'].map({
        'RMSPE_UR': 'Unemployment Rate (SSUR)',
        'RMSPE_UR_VAR': 'Unemployment Rate (VAR)',
        'RMSPE_D_USPRIV': 'Private Employment Change'
    })

    # Format Model Names
    model_label_map = {
        "KL_DFM_Goods_Services": "K&L + G/S DFM",
        "All_Three_DFM_GS": "K&L + G/S DFM (3-way)",
        "DFM_Goods_Services_WARN": "Goods+Services DFM",
        "KL_DFM_Services": "K&L + Services DFM"
    }

    plot_data['model_name'] = plot_data['model'].map(model_label_map)
    plot_data = plot_data.dropna(subset=['model_name'])

    # Color Palette
    custom_palette = {
        "K&L + G/S DFM": "#ff7f0e",                 # Orange (best)
        "K&L + G/S DFM (3-way)": "#2ca02c",         # Green
        "Goods+Services DFM": "#1f77b4",            # Blue
        "K&L + Services DFM": "#9467bd"             # Purple
    }

    # Order models by weighted RMSPE ranking
    model_order = ["K&L + G/S DFM", "K&L + G/S DFM (3-way)", "Goods+Services DFM", "K&L + Services DFM"]
    plot_data['model_name'] = pd.Categorical(plot_data['model_name'], categories=model_order, ordered=True)

    # Plot
    with sns.axes_style("whitegrid", {"grid.linestyle": ":", "axes.edgecolor": "0.3"}):
        g = sns.relplot(
            data=plot_data, kind="line",
            x="horizon", y="rmspe", hue="model_name", col="metric_label",
            palette=custom_palette, height=5, aspect=1.2,
            marker='o', markersize=9, linewidth=3,
            facet_kws={'sharey': False, 'legend_out': False}
        )

    # Add Confidence Intervals
    axes = g.axes.flat

    for ax in axes:
        title = ax.get_title()
        clean_title = title.replace("metric_label = ", "")
        ax.set_title(clean_title, fontsize=14, fontweight='bold', pad=15)

        subset = plot_data[plot_data['metric_label'] == clean_title]

        for model_name in model_order:
            model_subset = subset[subset['model_name'] == model_name]
            if model_subset.empty:
                continue

            model_subset = model_subset.sort_values('horizon')

            # Plot CI
            ax.fill_between(
                model_subset['horizon'],
                model_subset['ci_lower'],
                model_subset['ci_upper'],
                color=custom_palette[model_name],
                alpha=0.15
            )

        # Add reference line at 1.0
        ax.axhline(1.0, color='black', linestyle='--', linewidth=1.5, alpha=0.7)

        ax.tick_params(axis='both', which='major', labelsize=12)
        ax.grid(True, linestyle=':', alpha=0.6)

    g.fig.suptitle(f"{subtitle}", y=1.08, fontsize=18, fontweight='bold')
    g.set_axis_labels("Forecast Horizon (Months)", "Relative RMSPE (Ratio to WARN Hat)", fontsize=14)

    # Legend
    if g._legend:
        g._legend.remove()

    handles, labels = axes[0].get_legend_handles_labels()
    ordered_handles = []
    ordered_labels = []
    for model_name in model_order:
        if model_name in labels:
            idx = labels.index(model_name)
            ordered_handles.append(handles[idx])
            ordered_labels.append(model_name)

    g.fig.legend(ordered_handles, ordered_labels, loc='lower center', bbox_to_anchor=(0.5, -0.15),
                 ncol=1, frameon=False, fontsize=13, title_fontsize=14)

    # Add caption
    g.fig.text(0.5, -0.22,
               'RMSPE ratios relative to WARN Hat model (dashed line at 1.0). Values < 1.0 indicate outperformance.',
               ha='center', fontsize=11, style='italic', color='#333333')

    g.fig.subplots_adjust(bottom=0.25, top=0.85, wspace=0.15)

    output_path = os.path.join(OUTPUT_DIR, filename)
    g.savefig(output_path, bbox_inches='tight')
    g.savefig(output_path.replace(".pdf", ".png"), bbox_inches='tight', dpi=300)
    print(f"Saved {output_path} and PNG")
    plt.close()

def save_relative_rmspe_table(metrics_df, filename):
    """Save Relative RMSPE table (Table 4 replication) with significance stars."""

    def format_val(row):
        val = row['rmspe']
        p = row['p_value']

        if pd.isna(val):
            return ""

        s = f"{val:.2f}"

        if pd.isna(p):
            return s

        if p < 0.01:
            s += "***"
        elif p < 0.05:
            s += "**"
        elif p < 0.1:
            s += "*"

        return s

    metrics_df['formatted'] = metrics_df.apply(format_val, axis=1)

    # Pivot using formatted values
    # Panel A: SSUR Models (RMSPE_UR)
    rmse_ur = metrics_df[metrics_df['metric'] == 'RMSPE_UR'].pivot(index='horizon', columns='model', values='formatted')

    # Panel B: VAR Models (RMSPE_UR_VAR)
    rmse_ur_var = metrics_df[metrics_df['metric'] == 'RMSPE_UR_VAR'].pivot(index='horizon', columns='model', values='formatted')

    # Panel C: Employment Change (RMSPE_D_USPRIV)
    rmse_pe = metrics_df[metrics_df['metric'] == 'RMSPE_D_USPRIV'].pivot(index='horizon', columns='model', values='formatted')

    # Panel A
    ratios_a = rmse_ur.copy()
    ratios_a['Panel'] = 'Panel A: SSUR'

    # Panel B
    ratios_b = rmse_ur_var.copy()
    ratios_b['Panel'] = 'Panel B: VAR UR'

    # Panel C
    ratios_c = rmse_pe.copy()
    ratios_c['Panel'] = 'Panel C: Employment Change'

    # Combine
    all_ratios = pd.concat([ratios_a, ratios_b, ratios_c])

    # Reorder columns if needed (to match top models by weighted RMSPE)
    model_order = ["Baseline", "KL_WARN_hat", "KL_DFM_Goods_Services", "All_Three_DFM_GS",
                   "DFM_Goods_Services_WARN", "KL_DFM_Services", "All_Three_DFM_TN",
                   "KL_DFM_Tradable_NonTradable", "KL_Agg_Goods_Services", "All_Three_Agg_GS"]
    # Filter cols that exist
    cols = [c for c in model_order if c in all_ratios.columns] + ['Panel']
    all_ratios = all_ratios[cols]

    output_path = os.path.join(OUTPUT_DIR, filename)
    all_ratios.to_csv(output_path)
    print(f"Saved Relative RMSPE table to {output_path}")

def main():
    if not os.path.exists(ERRORS_FILE):
        print("Forecast errors file not found. Run forecasting exercise first.")
        return

    print("Loading forecast errors...")
    errors_df = pd.read_csv(ERRORS_FILE)
    errors_df['origin_date'] = pd.to_datetime(errors_df['origin_date'], format='mixed')
    errors_df['target_date'] = pd.to_datetime(errors_df['target_date'], format='mixed')

    # Full Sample: 2008-2019 + 2022-2023 (excluding COVID period 2020-2021)
    print("Generating full sample plot (2008-2019 + 2022-2023)...")
    # Exclude 2020-2021 from both origins and targets for consistency
    mask_full = (
        (errors_df['target_date'] >= '2008-01-01') &
        (errors_df['target_date'].dt.year != 2020) &
        (errors_df['target_date'].dt.year != 2021) &
        (errors_df['origin_date'].dt.year != 2020) &
        (errors_df['origin_date'].dt.year != 2021)
    )
    metrics_full = calculate_metrics(errors_df, "Full Sample", mask_full)

    create_comparison_plot(
        metrics_full,
        "Forecast Accuracy Comparison (RMSPE)",
        "Full Sample: 2008-2019 + 2022-2023 (excluding COVID)",
        "model_comparison_full_sample.pdf"
    )

    # Save Table 4 Replication
    save_relative_rmspe_table(metrics_full, "table4_replication_full_sample.csv")

    # Save metrics
    metrics_full.to_csv(os.path.join(OUTPUT_DIR, "model_metrics_by_sample.csv"), index=False)
    print("Saved metrics.")

    # Generate sector model comparison (relative to KL_WARN_hat)
    print("\nGenerating sector model comparison relative to K&L...")
    metrics_gs = calculate_metrics_relative_to_model(
        errors_df,
        "Full Sample",
        mask_full,
        baseline_model='KL_WARN_hat'
    )

    create_goods_services_comparison_plot(
        metrics_gs,
        "Sector Model Performance vs K&L State Aggregate",
        "Performance Relative to K&L WARN Hat: 2008-2019 + 2022-2023 (excluding COVID)",
        "model_comparison_sectors_vs_kl.pdf"
    )

    # Save the metrics for this comparison
    metrics_gs.to_csv(os.path.join(OUTPUT_DIR, "model_metrics_sectors_vs_kl.csv"), index=False)
    print("Saved sector model comparison metrics.")

if __name__ == '__main__':
    main()
