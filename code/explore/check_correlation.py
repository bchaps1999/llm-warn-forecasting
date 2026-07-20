# -*- coding: utf-8 -*-
"""
Explore: Correlation of Goods vs. Services WARN Aggregates

Quick check of how monthly changes in goods-sector and service-sector WARN
layoff notices co-move in the recent (post-2022) period. Prints a correlation
matrix and standard deviations; writes no files.
"""

import os
import pandas as pd

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
SECTOR_INPUT_FILE = os.path.join(PROJECT_ROOT, 'results/build/aggregate/warn_sector_month.csv')

GOODS_SECTORS = ['Construction', 'Manufacturing', 'Mining and Logging']
SERVICE_SECTORS = [
    'Financial Activities', 'Government', 'Information',
    'Leisure and Hospitality', 'Other Services',
    'Private Education and Health Services',
    'Professional and Business Services',
    'Trade, Transportation, and Utilities'
]


def main():
    print("Loading Sector Data...")
    df_sector = pd.read_csv(SECTOR_INPUT_FILE)
    df_sector['month'] = pd.to_datetime(df_sector['month'])

    # Filter out Unclassified
    df_sector = df_sector[df_sector['sector'] != 'Unclassified']

    # Prefer seasonally adjusted values when available
    val_col = 'warn_sa' if 'warn_sa' in df_sector.columns else 'implied_national_layoffs'
    df_wide = df_sector.pivot(index='month', columns='sector', values=val_col)

    # Calculate aggregates and their month-over-month changes
    d_warn = df_wide.sum(axis=1).diff()
    d_warn_goods = df_wide[GOODS_SECTORS].sum(axis=1).diff()
    d_warn_services = df_wide[SERVICE_SECTORS].sum(axis=1).diff()

    df_corr = pd.DataFrame({
        'd_warn': d_warn,
        'd_warn_goods': d_warn_goods,
        'd_warn_services': d_warn_services
    })

    # Filter for recent period
    df_recent = df_corr[df_corr.index >= '2022-01-01']

    print("\nCorrelation Matrix (2022-2025):")
    print(df_recent.corr())

    print("\nStandard Deviations:")
    print(df_recent.std())


if __name__ == "__main__":
    main()
