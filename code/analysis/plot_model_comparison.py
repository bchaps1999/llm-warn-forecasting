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

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
ERRORS_FILE = os.path.join(PROJECT_ROOT, "results/analysis/forecasts/forecast_errors.csv")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/analysis/figures")

os.makedirs(OUTPUT_DIR, exist_ok=True)

def calculate_metrics(errors_df, sample_name, date_filter_mask):
    """Calculate RMSPE for a given sample."""
    sample_df = errors_df[date_filter_mask].copy()
    
    metrics = sample_df.groupby(['model', 'horizon']).agg({
        'error_ur': lambda x: np.sqrt(np.mean(x**2)),
        'error_payems': lambda x: np.sqrt(np.mean(x**2))
    }).reset_index()
    
    metrics = metrics.rename(columns={'error_ur': 'RMSPE_UR', 'error_payems': 'RMSPE_PAYEMS'})
    metrics['sample'] = sample_name
    
    return metrics

def create_comparison_plot(metrics_df, title, subtitle, filename):
    """Create and save comparison plot."""
    # Melt for plotting
    plot_data = metrics_df.melt(id_vars=['model', 'horizon', 'sample'], 
                                value_vars=['RMSPE_UR', 'RMSPE_PAYEMS'],
                                var_name='metric', value_name='rmspe')
    
    plot_data['metric_label'] = plot_data['metric'].map({
        'RMSPE_UR': 'Unemployment Rate',
        'RMSPE_PAYEMS': 'Nonfarm Payrolls'
    })
    
    # Order models
    model_order = ["Baseline", "WARN_hat", "WARN_hat_sectors", "WARN_agg", "WARN_agg_sectors"]
    plot_data['model'] = pd.Categorical(plot_data['model'], categories=model_order, ordered=True)
    
    # Plot
    g = sns.catplot(
        data=plot_data, kind="bar",
        x="horizon", y="rmspe", hue="model", col="metric_label",
        palette="Set2", height=6, aspect=1, sharey=False
    )
    
    g.fig.suptitle(f"{title}\n{subtitle}", y=1.05, fontsize=16, fontweight='bold')
    g.set_axis_labels("Forecast Horizon (Months)", "Root Mean Squared Prediction Error")
    g._legend.set_title("Model")
    
    output_path = os.path.join(OUTPUT_DIR, filename)
    g.savefig(output_path, bbox_inches='tight')
    print(f"Saved {output_path}")
    g.savefig(output_path, bbox_inches='tight')
    print(f"Saved {output_path}")
    plt.close()

def save_relative_rmspe_table(metrics_df, filename):
    """Save Relative RMSPE table (Table 4 replication)."""
    # Pivot to have models as columns
    rmse_ur = metrics_df.pivot(index='horizon', columns='model', values='RMSPE_UR')
    
    if 'Baseline' in rmse_ur.columns:
        baseline = rmse_ur['Baseline']
        ratios = rmse_ur.div(baseline, axis=0).T
        
        output_path = os.path.join(OUTPUT_DIR, filename)
        ratios.round(2).to_csv(output_path)
        print(f"Saved Relative RMSPE table to {output_path}")
    else:
        print("Baseline model missing, cannot compute ratios.")

def main():
    if not os.path.exists(ERRORS_FILE):
        print("Forecast errors file not found. Run forecasting exercise first.")
        return
        
    print("Loading forecast errors...")
    errors_df = pd.read_csv(ERRORS_FILE)
    errors_df['origin_date'] = pd.to_datetime(errors_df['origin_date'])
    
    # 1. Full Sample (2006-2023)
    print("Generating Full Sample plot...")
    mask_full = (errors_df['origin_date'] >= '2006-01-01') & (errors_df['origin_date'] <= '2023-12-01')
    metrics_full = calculate_metrics(errors_df, "Full Sample", mask_full)
    
    create_comparison_plot(
        metrics_full,
        "Forecast Accuracy Comparison (RMSPE)",
        "Full Sample: 2006-2023 (all periods)",
        "model_comparison_full_sample.pdf"
    )
    
    # 2. K&L Sample (2008-2019)
    print("Generating K&L Sample plot...")
    mask_kl = (errors_df['origin_date'] >= '2008-01-01') & (errors_df['origin_date'] <= '2019-12-01')
    metrics_kl = calculate_metrics(errors_df, "K&L Sample", mask_kl)
    
    create_comparison_plot(
        metrics_kl,
        "Forecast Accuracy Comparison (RMSPE)",
        "K&L Sample: 2008-2019 (pre-COVID)",
        "model_comparison_kl_sample.pdf"
    )
    
    # Save Table 4 Replication for K&L Sample
    save_relative_rmspe_table(metrics_kl, "table4_replication_kl_sample.csv")
    
    # 3. No COVID
    print("Generating No COVID plot...")
    mask_no_covid = (
        ((errors_df['origin_date'] >= '2006-01-01') & (errors_df['origin_date'] <= '2018-12-01')) |
        ((errors_df['origin_date'] >= '2021-01-01') & (errors_df['origin_date'] <= '2023-12-01'))
    )
    metrics_no_covid = calculate_metrics(errors_df, "No COVID", mask_no_covid)
    
    create_comparison_plot(
        metrics_no_covid,
        "Forecast Accuracy Comparison (RMSPE)",
        "Excluding COVID: 2006-2018, 2021-2023",
        "model_comparison_no_covid.pdf"
    )
    
    # Save combined metrics
    all_metrics = pd.concat([metrics_full, metrics_kl, metrics_no_covid], ignore_index=True)
    all_metrics.to_csv(os.path.join(OUTPUT_DIR, "model_metrics_by_sample.csv"), index=False)
    print("Saved combined metrics.")

if __name__ == '__main__':
    main()
