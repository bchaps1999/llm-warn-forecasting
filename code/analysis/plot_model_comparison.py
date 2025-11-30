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


def calculate_metrics(errors_df, sample_name, date_filter_mask):
    """Calculate RMSPE, P-values, and CIs for a given sample."""
    sample_df = errors_df[date_filter_mask].copy()
    print(f"DEBUG: {sample_name} - Rows: {len(sample_df)}")
    if not sample_df.empty:
        print(f"DEBUG: {sample_name} - Date Range: {sample_df['target_date'].min()} to {sample_df['target_date'].max()}")
    
    # Get unique horizons and models
    horizons = sorted(sample_df['horizon'].unique())
    models = sample_df['model'].unique()
    
    results = []
    
    for h in horizons:
        df_h = sample_df[sample_df['horizon'] == h]
        
        # Get Baseline errors for this horizon
        base_df = df_h[df_h['model'] == 'Baseline']
        if base_df.empty:
            print(f"DEBUG: No Baseline for horizon {h}")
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
                print(f"DEBUG: Baseline missing in pivoted columns for {metric_name} at h={h}")
                continue
                
            e_base = pivoted[err_col]['Baseline'].dropna()
            # Common index for all models
            common_idx = e_base.index
            
            # Calculate Baseline RMSPE
            rmspe_base = np.sqrt(np.mean(e_base**2))
            
            for m in models:
                if m not in pivoted[err_col].columns:
                    # print(f"DEBUG: Model {m} not in columns for {metric_name} at h={h}")
                    continue
                
                e_model = pivoted[err_col][m].reindex(common_idx).dropna()
                # Intersect indices
                idx = e_base.index.intersection(e_model.index)
                
                if len(idx) < 2: # Minimum sample size check
                    # print(f"DEBUG: Insufficient sample size for {m} at h={h} (n={len(idx)})")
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
    """Create and save comparison plot (Relative RMSPE) with CIs."""
    print(f"DEBUG: metrics_df columns: {metrics_df.columns}")
    if metrics_df.empty:
        print("DEBUG: metrics_df is empty!")
        return
        
    # Filter out Baseline AND WARN_factor from plotting
    plot_data = metrics_df[~metrics_df['model'].isin(['Baseline', 'WARN_factor'])].copy()
    
    plot_data['metric_label'] = plot_data['metric'].map({
        'RMSPE_UR': 'Unemployment Rate (SSUR)',
        'RMSPE_UR_VAR': 'Unemployment Rate (VAR)',
        'RMSPE_D_USPRIV': 'Private Employment Change'
    })
    
    # Format Model Names
    model_label_map = {
        "WARN_hat": "WARN Hat",
        "WARN_hat_sectors": "WARN Hat + Sectors",
        "WARN_hat_goods_services": "WARN Hat + Goods/Services",
        "WARN_agg": "WARN Aggregate",
        "WARN_agg_sectors": "WARN Aggregate + Sectors",
        "WARN_agg_goods_services": "WARN Aggregate + Goods/Services"
    }

    plot_data['model_name'] = plot_data['model'].map(model_label_map)

    # Define Color Palette (Colorblind Friendly)
    custom_palette = {
        "WARN Hat": "#56B4E9",                      # Sky Blue
        "WARN Hat + Sectors": "#0072B2",            # Blue
        "WARN Hat + Goods/Services": "#009E73",     # Green
        "WARN Aggregate": "#E69F00",                # Orange
        "WARN Aggregate + Sectors": "#D55E00",      # Vermilion
        "WARN Aggregate + Goods/Services": "#CC79A7" # Purple
    }

    # Order models
    model_order = [model_label_map[m] for m in ["WARN_hat", "WARN_hat_sectors", "WARN_hat_goods_services", "WARN_agg", "WARN_agg_sectors", "WARN_agg_goods_services"] if m in model_label_map]
    plot_data['model_name'] = pd.Categorical(plot_data['model_name'], categories=model_order, ordered=True)
    
    # Plot
    g = sns.relplot(
        data=plot_data, kind="line",
        x="horizon", y="rmspe", hue="model_name", col="metric_label",
        palette=custom_palette, height=5, aspect=1.2, 
        marker='o', markersize=8, linewidth=2.5,
        facet_kws={'sharey': False}
    )
    
    # Add Confidence Intervals (Shading)
    # Iterate over axes and models to add fill_between
    # We need to map metric_label to axes
    axes = g.axes.flat
    metric_labels = plot_data['metric_label'].unique()
    # Ensure order matches columns
    # relplot columns are sorted by the col variable usually?
    # Let's check the titles or data in axes
    
    # Better way: iterate over the FacetGrid
    for ax_idx, ax in enumerate(axes):
        # Get the title to identify the metric
        # seaborn sets title as "metric_label = ..." or just value if set_titles used
        # We used set_titles("{col_name}") so title is the metric label
        title = ax.get_title()
        
        # Filter data for this metric
        subset = plot_data[plot_data['metric_label'] == title]
        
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
                alpha=0.2
            )
    
    # Clean up titles
    g.set_titles("{col_name}")
    
    # Add reference line at 1.0
    for ax in g.axes.flat:
        ax.axhline(1.0, color='k', linestyle='--', linewidth=1)
    
    g.fig.suptitle(f"{title}\n{subtitle}", y=1.05, fontsize=16, fontweight='bold')
    g.set_axis_labels("Forecast Horizon (Months)", "Relative RMSPE (Ratio to Baseline)")
    g._legend.set_title("Model")
    
    # Move legend to bottom
    sns.move_legend(g, "lower center", bbox_to_anchor=(0.5, -0.15), ncol=4, title=None, frameon=False)
    g.fig.subplots_adjust(bottom=0.2) # Make room for legend
    
    output_path = os.path.join(OUTPUT_DIR, filename)
    g.savefig(output_path, bbox_inches='tight')
    print(f"Saved {output_path}")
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
    
    # Reorder columns if needed (to match model_order)
    model_order = ["Baseline", "WARN_factor", "WARN_hat", "WARN_hat_sectors", "WARN_hat_goods_services",
                   "WARN_agg", "WARN_agg_sectors", "WARN_agg_goods_services"]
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
    errors_df['origin_date'] = pd.to_datetime(errors_df['origin_date'])
    errors_df['target_date'] = pd.to_datetime(errors_df['target_date'])
    
    # 1. K&L Sample (2008-2019) - Primary comparison, matches K&L paper
    print("Generating K&L Sample plot...")
    mask_kl = (errors_df['target_date'] >= '2008-01-01') & (errors_df['target_date'] <= '2019-12-01')
    metrics_kl = calculate_metrics(errors_df, "K&L Sample", mask_kl)

    create_comparison_plot(
        metrics_kl,
        "Forecast Accuracy Comparison (RMSPE)",
        "K&L Sample: 2008-2019 (pre-COVID)",
        "model_comparison_kl_sample.pdf"
    )

    # Save Table 4 Replication for K&L Sample
    save_relative_rmspe_table(metrics_kl, "table4_replication_kl_sample.csv")

    # 2. Post-COVID Sample (2022+)
    print("Generating Post-COVID Sample plot...")
    mask_post = (errors_df['target_date'] >= '2022-01-01')
    metrics_post = calculate_metrics(errors_df, "Post-COVID Sample", mask_post)

    create_comparison_plot(
        metrics_post,
        "Forecast Accuracy Comparison (RMSPE)",
        "Post-COVID Sample: 2022-Present",
        "model_comparison_post_covid.pdf"
    )

    # 3. Combined Sample (excluding COVID period 2020-2021)
    print("Generating Combined Sample (ex COVID) plot...")
    # Exclude 2020-2021 from both origins and targets for consistency
    mask_combined = (
        (errors_df['target_date'] >= '2008-01-01') &
        (errors_df['target_date'].dt.year != 2020) &
        (errors_df['target_date'].dt.year != 2021) &
        (errors_df['origin_date'].dt.year != 2020) &
        (errors_df['origin_date'].dt.year != 2021)
    )
    metrics_combined = calculate_metrics(errors_df, "Combined (ex COVID)", mask_combined)

    create_comparison_plot(
        metrics_combined,
        "Forecast Accuracy Comparison (RMSPE)",
        "Combined Sample: 2008-2019 + 2022-Present (excluding COVID)",
        "model_comparison_combined.pdf"
    )

    # Save combined metrics
    all_metrics = pd.concat([metrics_kl, metrics_post, metrics_combined], ignore_index=True)
    all_metrics.to_csv(os.path.join(OUTPUT_DIR, "model_metrics_by_sample.csv"), index=False)
    print("Saved combined metrics.")

if __name__ == '__main__':
    main()
