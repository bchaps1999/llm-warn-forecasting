# -*- coding: utf-8 -*-
"""
Download monthly CES employment by state and supersector from the BLS API.

Inputs:  .env at the repository root (BLS_API_KEY; runs keyless with a warning).
Outputs: data/derived/clean/ces_data.csv
Network: BLS public data API (api.bls.gov), 2000-2025, current vintage.

Usage: .venv/bin/python code/build/get_ces_data.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import json
import time
import requests
import pandas as pd
import numpy as np
from datetime import datetime

# Configuration
from dotenv import load_dotenv

import project

load_dotenv(project.path(".env"))
BLS_KEY = os.getenv("BLS_API_KEY")
if not BLS_KEY:
    print("Warning: BLS_API_KEY not found in environment variables.")
START_YEAR = 2000
END_YEAR = 2025
CLEAN_DATA_DIR = project.data_derived("clean")

os.makedirs(CLEAN_DATA_DIR, exist_ok=True)

# State FIPS
STATE_FIPS = pd.DataFrame({
    'abbr': ["AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
             "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
             "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
             "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
             "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"],
    'fips': ["01", "02", "04", "05", "06", "08", "09", "10", "12", "13",
             "15", "16", "17", "18", "19", "20", "21", "22", "23", "24",
             "25", "26", "27", "28", "29", "30", "31", "32", "33", "34",
             "35", "36", "37", "38", "39", "40", "41", "42", "44", "45",
             "46", "47", "48", "49", "50", "51", "53", "54", "55", "56"]
})

# Sectors
SECTORS = pd.DataFrame({
    'industry_code': [
        "10000000", "20000000", "30000000", "40000000", "50000000",
        "55000000", "60000000", "65000000", "70000000", "80000000", "90000000"
    ],
    'sector_name': [
        "Mining and Logging", "Construction", "Manufacturing",
        "Trade, Transportation, and Utilities", "Information",
        "Financial Activities", "Professional and Business Services",
        "Private Education and Health Services", "Leisure and Hospitality",
        "Other Services", "Government"
    ],
    'naics_codes': [
        "21, 1133", "23", "31-33", "22, 42, 44-45, 48-49", "51",
        "52, 53", "54, 55, 56", "61, 62", "71, 72", "81", "92"
    ]
})

def generate_series_ids():
    print("Generating series IDs...")
    series_list = []
    
    for _, state_row in STATE_FIPS.iterrows():
        for _, sector_row in SECTORS.iterrows():
            # SMU + State(2) + Area(00000) + Industry(8) + DataType(01)
            series_id = f"SMU{state_row['fips']}00000{sector_row['industry_code']}01"
            
            series_list.append({
                'series_id': series_id,
                'state': state_row['abbr'],
                'sector': sector_row['sector_name'],
                'industry_code': sector_row['industry_code'],
                'naics_codes': sector_row['naics_codes']
            })
            
    return pd.DataFrame(series_list)

def fetch_bls_data(series_ids, start_year, end_year):
    url = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
    headers = {'Content-type': 'application/json'}
    
    # Batch size 50
    batch_size = 50
    batches = [series_ids[i:i + batch_size] for i in range(0, len(series_ids), batch_size)]
    
    all_data = []
    
    for i, batch in enumerate(batches):
        print(f"  Batch {i+1}/{len(batches)}...")
        
        payload = json.dumps({
            "seriesid": batch,
            "startyear": str(start_year),
            "endyear": str(end_year),
            "registrationkey": BLS_KEY
        })
        
        try:
            response = requests.post(url, data=payload, headers=headers)
            response.raise_for_status()
            json_data = response.json()
            
            if json_data['status'] == 'REQUEST_SUCCEEDED':
                for series in json_data['Results']['series']:
                    sid = series['seriesID']
                    for item in series['data']:
                        all_data.append({
                            'series_id': sid,
                            'year': int(item['year']),
                            'period': item['period'],
                            'value': float(item['value'])
                        })
            else:
                print(f"    API Error: {json_data['message']}")
                
        except Exception as e:
            print(f"    Request failed: {e}")
            
        time.sleep(0.2) # Polite pause
        
    return pd.DataFrame(all_data)

def main():
    # 1. Generate IDs
    df_series = generate_series_ids()
    print(f"Generated {len(df_series)} series IDs.")
    
    # 2. Fetch Data (Chunk by years)
    # BLS limit is 20 years, but safer to do 10
    year_chunks = []
    start = START_YEAR
    while start <= END_YEAR:
        end = min(start + 9, END_YEAR)
        year_chunks.append((start, end))
        start = end + 1
        
    print(f"Fetching data in {len(year_chunks)} year chunks...")
    
    all_data_frames = []
    series_ids_list = df_series['series_id'].tolist()
    
    for idx, (chunk_start, chunk_end) in enumerate(year_chunks):
        print(f"\nYear chunk {idx+1}/{len(year_chunks)}: {chunk_start}-{chunk_end}")
        df_chunk = fetch_bls_data(series_ids_list, chunk_start, chunk_end)
        if not df_chunk.empty:
            all_data_frames.append(df_chunk)
            
    if not all_data_frames:
        print("Error: No data retrieved.")
        return
        
    df_all = pd.concat(all_data_frames, ignore_index=True)
    
    # 3. Process
    print("\nProcessing data...")
    
    # Join metadata
    df_final = df_all.merge(df_series, on='series_id', how='left')
    
    # Date
    # period is M01..M12
    df_final['month_num'] = df_final['period'].str.replace("M", "").astype(int)
    df_final['date'] = pd.to_datetime(
        df_final['year'].astype(str) + "-" + df_final['month_num'].astype(str) + "-01"
    )
    
    # Select/Rename
    df_final = df_final[['date', 'state', 'sector', 'industry_code', 'naics_codes', 'value']]
    df_final = df_final.rename(columns={'value': 'employment_thousands'})
    df_final = df_final.sort_values(['state', 'sector', 'date'])
    
    # Save
    output_file = os.path.join(CLEAN_DATA_DIR, "ces_data.csv")
    df_final.to_csv(output_file, index=False)
    
    print(f"\nSuccess! Saved {len(df_final)} records to {output_file}")
    print(f"States: {df_final['state'].nunique()}")
    print(f"Sectors: {df_final['sector'].nunique()}")
    print(f"Date range: {df_final['date'].min().date()} to {df_final['date'].max().date()}")

if __name__ == '__main__':
    main()
