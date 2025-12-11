import pandas as pd
import numpy as np

# Define paths
SECTOR_INPUT_FILE = 'results/build/aggregate/warn_sector_month.csv'

def main():
    print("Loading Sector Data...")
    df_sector = pd.read_csv(SECTOR_INPUT_FILE)
    df_sector['month'] = pd.to_datetime(df_sector['month'])
    
    # Filter out Unclassified
    df_sector = df_sector[df_sector['sector'] != 'Unclassified']
    
    # Define sectors
    GOODS_SECTORS = ['Construction', 'Manufacturing', 'Mining and Logging']
    SERVICE_SECTORS = [
        'Financial Activities', 'Government', 'Information',
        'Leisure and Hospitality', 'Other Services',
        'Private Education and Health Services',
        'Professional and Business Services',
        'Trade, Transportation, and Utilities'
    ]
    
    # Aggregate
    # Note: warn_sa is already seasonally adjusted in the build step? 
    # Actually, forecasting_exercise.py does SA on the fly.
    # But warn_sector_month.csv might contain raw counts.
    # Let's check the column names in df_sector.
    # If it has 'warn_sa', use it. If 'warn', use it (and assume raw correlation is proxy).
    
    if 'warn_sa' not in df_sector.columns:
        # print("Warning: 'warn_sa' column not found. Using 'implied_national_layoffs'.")
        val_col = 'implied_national_layoffs'
        df_wide = df_sector.pivot(index='month', columns='sector', values='implied_national_layoffs')
    else:
        val_col = 'warn_sa'
        df_wide = df_sector.pivot(index='month', columns='sector', values='warn_sa')
        
    # Calculate Aggregates
    warn_agg = df_wide.sum(axis=1)
    warn_goods = df_wide[GOODS_SECTORS].sum(axis=1)
    warn_services = df_wide[SERVICE_SECTORS].sum(axis=1)
    
    # Calculate Differences (d_warn)
    d_warn = warn_agg.diff()
    d_warn_goods = warn_goods.diff()
    d_warn_services = warn_services.diff()
    
    # Combine
    df_corr = pd.DataFrame({
        'd_warn': d_warn,
        'd_warn_goods': d_warn_goods,
        'd_warn_services': d_warn_services
    })
    
    # Filter for recent period (Post-2020)
    df_recent = df_corr[df_corr.index >= '2022-01-01']
    
    print("\nCorrelation Matrix (2022-2025):")
    print(df_recent.corr())
    
    print("\nStandard Deviations:")
    print(df_recent.std())

if __name__ == "__main__":
    main()
