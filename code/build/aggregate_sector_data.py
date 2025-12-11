# -*- coding: utf-8 -*-
"""
WARN Data Aggregation: CES-Weighted Sector Aggregates
Replaces code/build/03_aggregate/02b_aggregate_sector_data.R
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime
from dateutil.relativedelta import relativedelta

# Configuration
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../'))
CLEAN_DATA_DIR = os.path.join(PROJECT_ROOT, "data/clean")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "results/build/aggregate")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# K&L (2023) use 28 states in their DFM estimation
KL_STATES = [
    # Northeast
    'Connecticut', 'New Jersey', 'New York', 'Pennsylvania',
    # Midwest
    'Iowa', 'Illinois', 'Indiana', 'Kansas', 'Michigan', 'Minnesota', 'Missouri', 'Ohio', 'Wisconsin',
    # South
    'Alabama', 'Florida', 'Louisiana', 'Maryland', 'Mississippi', 'North Carolina',
    'South Carolina', 'Tennessee', 'Texas', 'Virginia',
    # West
    'Arizona', 'California', 'Colorado', 'Oregon', 'Washington'
]

# State Mapping
US_STATE_ABBREV = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
    'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO',
    'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ',
    'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH',
    'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC',
    'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT',
    'Virginia': 'VA', 'Washington': 'WA', 'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY',
    'District of Columbia': 'DC'
}

def get_ces_sector_from_label(naics_label):
    """Map NAICS label to CES Sector."""
    if pd.isna(naics_label):
        return "Unclassified"
        
    label = str(naics_label)
    
    if any(x in label for x in ["Agriculture", "Mining"]):
        return "Mining and Logging"
    elif "Construction" in label:
        return "Construction"
    elif "Manufacturing" in label:
        return "Manufacturing"
    elif any(x in label for x in ["Retail", "Wholesale", "Transportation", "Warehousing", "Utilities"]):
        return "Trade, Transportation, and Utilities"
    elif "Information" in label:
        return "Information"
    elif any(x in label for x in ["Finance", "Insurance", "Real Estate", "Rental"]):
        return "Financial Activities"
    elif any(x in label for x in ["Professional", "Scientific", "Technical", "Management", "Administrative", "Support", "Waste"]):
        return "Professional and Business Services"
    elif any(x in label for x in ["Educational", "Health", "Social"]):
        return "Private Education and Health Services"
    elif any(x in label for x in ["Arts", "Entertainment", "Recreation", "Accommodation", "Food"]):
        return "Leisure and Hospitality"
    elif "Other Services" in label:
        return "Other Services"
    elif "Public Administration" in label:
        return "Government"
    else:
        return "Unclassified"

# Super-Sector Definitions
GOODS_SECTORS = [
    "Mining and Logging",
    "Construction",
    "Manufacturing"
]

SERVICES_SECTORS = [
    "Trade, Transportation, and Utilities",
    "Information",
    "Financial Activities",
    "Professional and Business Services",
    "Private Education and Health Services",
    "Leisure and Hospitality",
    "Other Services",
    "Government"
]

def get_supersector(sector):
    """Map CES sector to Super-Sector."""
    if sector in GOODS_SECTORS:
        return "Goods"
    elif sector in SERVICES_SECTORS:
        return "Services"
    else:
        return "Other"



def main():
    print("Loading data...")
    
    # Load state-sector-month aggregates
    warn_state_sector = pd.read_csv(os.path.join(OUTPUT_DIR, "warn_state_sector_month.csv"))

    # Filter to K&L 28 states
    initial_count = len(warn_state_sector)
    warn_state_sector = warn_state_sector[warn_state_sector['state'].isin(KL_STATES)]
    filtered_count = len(warn_state_sector)
    print(f"Filtered to K&L 28 states: {initial_count} -> {filtered_count} rows ({initial_count - filtered_count} excluded)")

    # Load active windows
    state_windows = pd.read_csv(os.path.join(OUTPUT_DIR, "state_active_windows.csv"))
    state_windows = state_windows[state_windows['state'].isin(KL_STATES)]
    
    # Load CES data
    ces_df = pd.read_csv(os.path.join(CLEAN_DATA_DIR, "ces_data.csv"))
    ces_df['month'] = pd.to_datetime(ces_df['date'])
    ces_df['employment'] = ces_df['employment_thousands'] * 1000
    ces_df = ces_df[['month', 'state', 'sector', 'employment']].rename(columns={'state': 'state_abbr'})
    
    print(f"Loaded {len(warn_state_sector)} WARN observations and {len(ces_df)} CES observations.")
    
    # 3. Map NAICS to CES
    print("Mapping sectors...")
    
    warn_state_sector['ces_sector'] = warn_state_sector['sector'].apply(get_ces_sector_from_label)
    
    # Add state abbr
    warn_state_sector['state_abbr'] = warn_state_sector['state'].map(US_STATE_ABBREV)
    warn_state_sector = warn_state_sector.dropna(subset=['state_abbr'])
    
    # Join active windows
    warn_state_sector = warn_state_sector.merge(state_windows, on='state', how='left')
    
    # Filter active windows
    warn_state_sector['month'] = pd.to_datetime(warn_state_sector['month'])
    warn_state_sector['first_active'] = pd.to_datetime(warn_state_sector['first_active'])
    warn_state_sector['last_active'] = pd.to_datetime(warn_state_sector['last_active'])
    
    warn_state_sector = warn_state_sector[
        (warn_state_sector['month'] >= warn_state_sector['first_active']) & 
        (warn_state_sector['month'] <= warn_state_sector['last_active'])
    ]
    
    # 4. Extend CES Data
    print("Checking CES data coverage...")
    ces_last_month = ces_df['month'].max()
    warn_last_month = warn_state_sector['month'].max()
    
    
    if warn_last_month > ces_last_month:
        print(f"Extending CES data from {ces_last_month.date()} to {warn_last_month.date()}...")
        months_to_fill = pd.date_range(ces_last_month + pd.DateOffset(months=1), warn_last_month, freq='MS')
        ces_last = ces_df[ces_df['month'] == ces_last_month].copy()
        
        extended_dfs = []
        for m in months_to_fill:
            df_m = ces_last.copy()
            df_m['month'] = m
            extended_dfs.append(df_m)
            
        ces_df = pd.concat([ces_df] + extended_dfs, ignore_index=True)
        
    # 5. Calculate Aggregates
    print("Calculating CES-weighted aggregates...")
    
    # Join WARN and CES
    # CES sector names match get_ces_sector_from_label output exactly?
    # CES: "Mining and Logging", "Construction", etc.
    # Yes, they should match.
    
    warn_ces = warn_state_sector.merge(
        ces_df, 
        left_on=['month', 'state_abbr', 'ces_sector'], 
        right_on=['month', 'state_abbr', 'sector'],
        how='left',
        suffixes=('', '_ces')
    )
    
    # National CES Employment
    national_ces = ces_df.groupby(['month', 'sector'])['employment'].sum().reset_index()
    national_ces = national_ces.rename(columns={'employment': 'national_employment'})
    
    # Aggregate to Sector-Month
    warn_sector_month = warn_ces.groupby(['month', 'ces_sector']).agg(
        observed_layoffs=('layoffs_announced', 'sum'),
        observed_employment=('employment', 'sum'),
        notice_count=('notice_count', 'sum'),
        n_states_reporting=('state_abbr', 'nunique')
    ).reset_index()
    
    # Join national employment
    warn_sector_month = warn_sector_month.merge(
        national_ces, 
        left_on=['month', 'ces_sector'], 
        right_on=['month', 'sector'],
        how='left'
    )
    
    # Drop duplicate sector column from merge
    warn_sector_month = warn_sector_month.drop(columns=['sector'])
    
    # Calculate rates and implied layoffs
    warn_sector_month['layoff_rate_per_1k'] = np.where(
        warn_sector_month['observed_employment'] > 0,
        (warn_sector_month['observed_layoffs'] / warn_sector_month['observed_employment']) * 1000,
        0
    )
    
    warn_sector_month['implied_national_layoffs'] = np.where(
        warn_sector_month['observed_employment'] > 0,
        (warn_sector_month['observed_layoffs'] / warn_sector_month['observed_employment']) * warn_sector_month['national_employment'],
        warn_sector_month['observed_layoffs']
    )
    
    warn_sector_month = warn_sector_month.rename(columns={'ces_sector': 'sector'})
    warn_sector_month = warn_sector_month.drop(columns=['sector_y'], errors='ignore') # Drop duplicate sector col if exists
    
    # Filter by Minimum Active States (>= 5)
    print("Filtering by minimum active states (>= 5)...")
    # Calculate active states per month
    active_states_per_month = warn_state_sector.groupby('month')['state'].nunique().reset_index()
    active_states_per_month.columns = ['month', 'n_active_states']
    
    # Filter sector data (National)
    warn_sector_month = warn_sector_month.merge(active_states_per_month, on='month', how='left')
    warn_sector_month = warn_sector_month[warn_sector_month['n_active_states'] >= 5]

    # Filter state-sector data (for State Super-Sector Aggregates)
    warn_state_sector = warn_state_sector.merge(active_states_per_month, on='month', how='left')
    warn_state_sector = warn_state_sector[warn_state_sector['n_active_states'] >= 5]
    
    # Export
    print("Exporting data...")
    
    warn_sector_month.to_csv(os.path.join(OUTPUT_DIR, "warn_sector_month.csv"), index=False)
    
    print("Success!")

    # 6. Calculate Super-Sector Aggregates
    print("Calculating Super-Sector aggregates...")
    
    # Add super-sector column
    warn_sector_month['supersector'] = warn_sector_month['sector'].apply(get_supersector)
    
    # Filter out 'Other'
    warn_supersector = warn_sector_month[warn_sector_month['supersector'] != 'Other'].copy()
    
    # Aggregate to Super-Sector-Month
    # We need to re-aggregate observed values and national employment
    # National employment for super-sector is sum of sector national employments
    
    warn_supersector_month = warn_supersector.groupby(['month', 'supersector']).agg(
        observed_layoffs=('observed_layoffs', 'sum'),
        observed_employment=('observed_employment', 'sum'),
        notice_count=('notice_count', 'sum'),
        national_employment=('national_employment', 'sum'),
        # n_active_states is same for all sectors in a month, so mean/min/max works
        n_active_states=('n_active_states', 'max') 
    ).reset_index()
    
    # Calculate rates and implied layoffs for super-sectors
    warn_supersector_month['layoff_rate_per_1k'] = np.where(
        warn_supersector_month['observed_employment'] > 0,
        (warn_supersector_month['observed_layoffs'] / warn_supersector_month['observed_employment']) * 1000,
        0
    )
    
    warn_supersector_month['implied_national_layoffs'] = np.where(
        warn_supersector_month['observed_employment'] > 0,
        (warn_supersector_month['observed_layoffs'] / warn_supersector_month['observed_employment']) * warn_supersector_month['national_employment'],
        warn_supersector_month['observed_layoffs']
    )
    
    # Export National Super-Sector Data
    print("Exporting national super-sector data...")
    warn_supersector_month.to_csv(os.path.join(OUTPUT_DIR, "warn_supersector_month.csv"), index=False)
    
    # 7. Calculate State-Super-Sector Aggregates (for DFM)
    print("Calculating State-Super-Sector aggregates...")
    
    # We need to aggregate by month, state, and supersector
    # Join with CES data again? Or just aggregate warn_state_sector?
    # warn_state_sector has 'sector' and 'state'.
    # We need to map 'sector' to 'supersector'.
    
    warn_state_sector['supersector'] = warn_state_sector['sector'].apply(get_supersector)
    warn_state_super = warn_state_sector[warn_state_sector['supersector'] != 'Other'].copy()
    
    warn_state_super_month = warn_state_super.groupby(['month', 'state', 'supersector']).agg(
        observed_layoffs=('layoffs_announced', 'sum'),
        notice_count=('notice_count', 'sum')
    ).reset_index()
    
    # We don't necessarily need employment for the DFM factor estimation (it uses log layoffs),
    # but it's good to have. But getting state-sector employment and summing it up is a bit more work
    # because we need the CES data at state-sector level.
    # We have 'warn_ces' dataframe earlier which has state-sector employment.
    
    # Let's use warn_ces if possible, but it was merged and processed.
    # Let's just stick to layoffs for now as that's what DFM uses (log(layoffs)).
    # Wait, DFM uses SA series. SA uses raw values.
    
    # Export State Super-Sector Data
    print("Exporting state super-sector data...")
    warn_state_super_month.to_csv(os.path.join(OUTPUT_DIR, "warn_state_supersector_month.csv"), index=False)
    
    print("Success!")

if __name__ == '__main__':
    main()
