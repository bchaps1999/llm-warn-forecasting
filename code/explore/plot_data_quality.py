# -*- coding: utf-8 -*-
"""
Explore: WARN Data Quality Diagnostics

Plots coverage and classification-quality diagnostics for the cleaned and
LLM-enhanced WARN data. Outputs go to results/explore/figures/.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os
import sys

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
DATA_FILE = os.path.join(PROJECT_ROOT, "data/clean/warn_clean_ind_enhanced.csv")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/explore/figures")

os.makedirs(OUTPUT_DIR, exist_ok=True)

def load_data():
    """Load raw enhanced data."""
    if not os.path.exists(DATA_FILE):
        print(f"Data file not found: {DATA_FILE}")
        return None
    
    df = pd.read_csv(DATA_FILE)
    return df

def shorten_label(label):
    """Shorten long industry names for plotting."""
    mapping = {
        "Administrative and Support and Waste Management and Remediation Services": "Admin & Support",
        "Administrative and waste services": "Admin & Support",
        "Agriculture, Forestry, Fishing and Hunting": "Agriculture",
        "Agriculture, forestry, fishing, and hunting": "Agriculture",
        "Health Care and Social Assistance": "Health Care",
        "Health care and social assistance": "Health Care",
        "Transportation and Warehousing": "Transport & Warehousing",
        "Transportation and warehousing": "Transport & Warehousing",
        "Professional, Scientific, and Technical Services": "Prof. & Tech. Svcs",
        "Professional and technical services": "Prof. & Tech. Svcs",
        "Management of Companies and Enterprises": "Management",
        "Management of companies and enterprises": "Management",
        "Real Estate and Rental and Leasing": "Real Estate",
        "Real estate rental and leasing": "Real Estate",
        "Arts, Entertainment, and Recreation": "Arts & Recreation",
        "Arts, entertainment, and recreation": "Arts & Recreation",
        "Accommodation and Food Services": "Accommodation & Food",
        "Accommodation and food services": "Accommodation & Food",
        "Other Services (except Public Administration)": "Other Services",
        "Other services (excl public administration)": "Other Services",
        "Mining, Quarrying, and Oil and Gas Extraction": "Mining & Oil",
        "Mining": "Mining & Oil",
        "Retail Trade": "Retail",
        "Retail trade": "Retail",
        "Wholesale Trade": "Wholesale",
        "Wholesale trade": "Wholesale",
        "Finance and Insurance": "Finance",
        "Finance and insurance": "Finance",
        "Educational Services": "Education",
        "Educational services": "Education",
        "Public Administration (not covered in economic census)": "Public Admin",
        "Public administration": "Public Admin"
    }
    return mapping.get(label, label)

def plot_industry_distribution(df):
    """Plot distribution of notice counts by industry."""
    # Count notices by industry
    col_name = 'predicted_naics_label'
    
    if col_name not in df.columns:
        print(f"Column '{col_name}' not found in data.")
        return

    # Filter out Unknown/Unclassified
    df_filtered = df[~df[col_name].isin(["Unknown", "Unclassified", "nan", np.nan])].copy()
    
    # Shorten labels
    df_filtered['short_label'] = df_filtered[col_name].apply(shorten_label)
    
    counts = df_filtered['short_label'].value_counts()
    
    plt.figure(figsize=(12, 8))
    sns.barplot(x=counts.values, y=counts.index, palette="viridis")
    
    plt.title("Distribution of WARN Notices by Industry", fontsize=16, fontweight='bold')
    plt.xlabel("Number of Notices", fontsize=12)
    plt.ylabel("Industry", fontsize=12)
    plt.grid(axis='x', alpha=0.3)
    
    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "industry_distribution.pdf")
    plt.savefig(output_path)
    plt.savefig(output_path.replace(".pdf", ".png"), dpi=300)
    print(f"Saved {output_path} and PNG")
    plt.close()

def main():
    print("Loading data...")
    df = load_data()
    if df is not None:
        print("Plotting Industry Distribution...")
        plot_industry_distribution(df)

if __name__ == '__main__':
    main()
