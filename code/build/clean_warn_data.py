# -*- coding: utf-8 -*-
"""
Clean raw WARN notices: standardize names, parse dates, filter, deduplicate.

Also merges the existing LLM NAICS predictions (predicted_naics_label/code) from
warn_clean_ind_enhanced.csv back onto the cleaned notices by a composite key.

Inputs:  data/raw/warn_raw.csv, data/raw/warn_raw_2025.csv,
         data/derived/clean/warn_clean_ind_enhanced.csv (optional, merged if present)
Outputs: data/derived/clean/warn_clean.csv, data/derived/clean/warn_companies.csv
Network: none.

Usage: .venv/bin/python code/build/clean_warn_data.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import re
import pandas as pd
import numpy as np
from datetime import datetime

import project

# Configuration
RAW_DATA_DIR = project.data_raw()
CLEAN_DATA_DIR = project.data_derived("clean")

os.makedirs(CLEAN_DATA_DIR, exist_ok=True)

def clean_names(df):
    """
    Standardize column names to snake_case.
    """
    df.columns = df.columns.str.lower().str.replace(r"[^a-z0-9]+", "_", regex=True).str.strip("_")
    return df

def clean_company_name(name):
    """
    Clean company names for standardization.
    Clean company names for standardization.
    """
    if pd.isna(name):
        return ""
        
    name = str(name).lower()
    
    # First pass: structural cleaning patterns
    first_patterns = [
        r",.*",                    # Everything after comma
        r"- .*",                   # Everything after dash
        r"\s*\([^\)]+\)",          # Parenthetical content
        r" #.*",                   # Number suffixes
        r" at .*", r" of .*",      # Location/relationship phrases
        r" and", r" &",            # Conjunctions
        r"/.*",                    # Slashes and after
        r";.*",
        r"[\.,'\-:&+]",            # Punctuation
        r"@.*", r"\"",             # Special characters
        r" ^[0-9]+$",              # Standalone numbers
        r"\*",                     # Asterisks
        r"\s+\d+$",                # Trailing numbers with space
        r" dba .*",                # Doing business as
        r"the ",                   # Articles
        r" store",                 # Retail identifier
        r"  .*",                   # Multiple spaces
        r" north america",         # Geographic
        r"update", r"\*update\*"   # Update markers
    ]
    
    for pat in first_patterns:
        name = re.sub(pat, "", name)
        
    name = name.strip()
    
    # Second pass: legal suffixes (must be at end after first cleaning)
    suffix_patterns = [
        r" inc+$", r" llc+$", r" corp+$", r" co+$", r" company+$"
    ]
    
    for pat in suffix_patterns:
        name = re.sub(pat, "", name)
        
    # Remove all spaces
    name = name.replace(" ", "")
    
    return name

def parse_effective_range(date_str):
    """
    Parse date ranges from effective_date field.
    Returns tuple (start, end).
    """
    if pd.isna(date_str):
        return pd.NaT, pd.NaT
        
    # Normalize separators
    xx = re.sub(r"(?:\bto\b|–|—|--)", "-", str(date_str))
    
    # Extract dates
    # Python regex for dates is tricky without a strict format.
    # We'll try to find date-like patterns.
    # We'll try to find date-like patterns.
    
    date_pattern = r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{1,2}-\d{1,2})"
    matches = re.findall(date_pattern, xx)
    
    start_date = pd.NaT
    end_date = pd.NaT
    
    if len(matches) >= 1:
        start_date = pd.to_datetime(matches[0], errors='coerce')
    
    if len(matches) >= 2:
        end_date = pd.to_datetime(matches[1], errors='coerce')
        
    return start_date, end_date

def main():
    print("Loading raw WARN data...")
    
    # Load raw data
    files = ["warn_raw.csv", "warn_raw_2025.csv"]
    dfs = []
    for f in files:
        path = os.path.join(RAW_DATA_DIR, f)
        if os.path.exists(path):
            dfs.append(pd.read_csv(path))
        else:
            print(f"Warning: {f} not found.")
            
    if not dfs:
        print("No data found.")
        return
        
    df_raw = pd.concat(dfs, ignore_index=True)
    
    # Clean names
    df_raw = clean_names(df_raw)
    
    print("Cleaning company names...")
    df_raw['company_name_clean'] = df_raw['company'].apply(clean_company_name)
    
    print("Parsing dates...")
    # Parse effective dates
    # Parse effective dates
    
    dates = df_raw['effective_date'].apply(parse_effective_range)
    df_raw['start_effective_date'] = [d[0] for d in dates]
    df_raw['end_effective_date'] = [d[1] for d in dates]
    
    # Parse received date
    df_raw['warn_received_date'] = pd.to_datetime(df_raw['warn_received_date'], errors='coerce')
    
    # Fill missing end date with start date
    df_raw['end_effective_date'] = df_raw['end_effective_date'].fillna(df_raw['start_effective_date'])
    
    # Parse number of workers
    df_raw['number_of_workers'] = pd.to_numeric(df_raw['number_of_workers'], errors='coerce')
    
    print("Applying data quality filters...")
    # Fix inverted ranges
    df_raw['real_start'] = df_raw[['start_effective_date', 'end_effective_date']].min(axis=1)
    df_raw['real_end'] = df_raw[['start_effective_date', 'end_effective_date']].max(axis=1)
    
    df_raw['start_effective_date'] = df_raw['real_start']
    df_raw['end_effective_date'] = df_raw['real_end']
    
    # Date bounds (1990-2030) - Keep NaT
    # If date exists, must be in range. If NaT, keep.
    mask_start = (df_raw['start_effective_date'].isnull()) | (df_raw['start_effective_date'].dt.year >= 1990)
    mask_end = (df_raw['end_effective_date'].isnull()) | (df_raw['end_effective_date'].dt.year <= 2030)
    
    # Filter out future received dates
    # Use current time for "today"
    now = pd.Timestamp.now()
    mask_received = (df_raw['warn_received_date'].isnull()) | (df_raw['warn_received_date'] <= now)
    
    df = df_raw[mask_start & mask_end & mask_received].copy()
    
    print(f"Filtered out {(~mask_received).sum()} future notices.")
    
    print("Identifying temporary layoffs and updates...")
    # Sort
    df = df.sort_values(['start_effective_date', 'company', 'state', 'city'])
    
    # Helper columns
    df['layoff_minus_notice'] = (df['start_effective_date'] - df['warn_received_date']).dt.days
    df['is_future'] = df['layoff_minus_notice'] > 0
    
    # Temporary flags
    closure_lower = df['closure_layoff'].fillna("").str.lower()
    temp_perm_lower = df['temporary_permanent'].fillna("").str.lower()
    df['is_temporary'] = closure_lower.str.contains("temp") | temp_perm_lower.str.contains("temp")
    
    # Updates logic (using shift for lead)
    # Updates logic (using shift for lead)
    df['lead_company'] = df['company'].shift(-1)
    df['lead_state'] = df['state'].shift(-1)
    df['lead_city'] = df['city'].shift(-1)
    df['lead_closure_lower'] = df['closure_layoff'].shift(-1).fillna("").str.lower()
    df['lead_notes_lower'] = df['notes'].shift(-1).fillna("").str.lower()
    df['lead_company_lower'] = df['company'].shift(-1).fillna("").str.lower()
    df['lead_effective_date'] = df['effective_date'].shift(-1)
    df['lead_warn_received'] = df['warn_received_date'].shift(-1)
    
    notes_lower = df['notes'].fillna("").str.lower()
    company_lower = df['company'].fillna("").str.lower()
    
    # Boolean conditions
    cond1 = (df['company'] == df['lead_company']) & \
            (df['state'] == df['lead_state']) & \
            (df['city'] == df['lead_city']) & \
            (df['lead_closure_lower'].str.contains("amendment"))
            
    cond2 = (df['effective_date'] == df['lead_effective_date']) & \
            (df['company'] == df['lead_company']) & \
            (df['state'] == df['lead_state']) & \
            (df['city'] == df['lead_city'])
            
    cond3 = df['lead_notes_lower'].str.contains(r"^\*?update") | \
            df['lead_company_lower'].str.contains(r"^\*?update")
            
    cond4 = notes_lower.str.contains("updated|rescind") | \
            company_lower.str.contains("updated|rescind")
            
    df['is_updated'] = cond1 | cond2 | cond3 | cond4
    
    df['updated_at'] = np.where(df['is_updated'], df['lead_warn_received'], pd.NaT)
    
    # Identify Update Notices (Records that ARE updates)
    print("Identifying update notices...")
    # Keywords indicating an update notice
    update_keywords = r"update|amendment|revision|rescind|correction|supplemental|addendum|cancellation|withdraw"
    
    # Check various columns
    is_update_notes = df['notes'].fillna("").str.lower().str.contains(update_keywords)
    is_update_company = df['company'].fillna("").str.lower().str.contains(update_keywords)
    is_update_type = pd.Series(False, index=df.index)
    if 'notice_type' in df.columns:
        is_update_type = df['notice_type'].fillna("").str.lower().str.contains(update_keywords)
        
    df['is_update'] = is_update_notes | is_update_company | is_update_type
    
    # Select columns
    cols = [
        'company', 'company_name_clean', 'state', 'county', 'city',
        'number_of_workers', 'warn_received_date', 'start_effective_date',
        'end_effective_date', 'layoff_minus_notice', 'industry',
        'is_temporary', 'is_updated', 'updated_at', 'is_future', 'union',
        'is_update'
    ]
    
    # Keep only columns that exist
    cols = [c for c in cols if c in df.columns]
    df_clean = df[cols].copy()
    
    # Distinct
    df_clean = df_clean.drop_duplicates(subset=['state', 'county', 'city', 'number_of_workers', 'warn_received_date', 'start_effective_date'])
    
    # Merge Enhanced Data (Preserve Predictions)
    enhanced_path = os.path.join(CLEAN_DATA_DIR, "warn_clean_ind_enhanced.csv")
    if os.path.exists(enhanced_path):
        print("Merging enhanced NAICS predictions...")
        df_enhanced = pd.read_csv(enhanced_path)
        
        # Create merge keys
        # We use a composite key to match records
        merge_cols = ['company_name_clean', 'state', 'city', 'warn_received_date', 'start_effective_date']
        
        # Ensure types match
        for c in merge_cols:
            if c in df_clean.columns and c in df_enhanced.columns:
                df_clean[c] = df_clean[c].astype(str)
                df_enhanced[c] = df_enhanced[c].astype(str)
        
        # Select columns to merge
        cols_to_merge = merge_cols + ['predicted_naics_label', 'predicted_naics_code']
        # Only keep if they exist
        cols_to_merge = [c for c in cols_to_merge if c in df_enhanced.columns]
        
        if 'predicted_naics_label' in cols_to_merge:
            # Drop duplicates in enhanced to avoid explosion
            df_enhanced_dedup = df_enhanced[cols_to_merge].drop_duplicates(subset=merge_cols)
            
            df_clean = pd.merge(df_clean, df_enhanced_dedup, on=merge_cols, how='left')
            print(f"Merged {df_clean['predicted_naics_label'].notna().sum()} predictions.")
    else:
        print("No enhanced data found to merge.")

    # Companies summary
    print("Generating companies summary...")
    df_companies = df_clean.groupby('company_name_clean').agg({
        'company': lambda x: " | ".join(sorted(set(x.dropna().astype(str)))),
        'industry': lambda x: " | ".join(sorted(set(x.dropna().astype(str)))),
        'state': lambda x: " | ".join(sorted(set(x.dropna().astype(str))))
    }).reset_index()
    
    # Save
    print("Saving data...")
    df_clean.to_csv(os.path.join(CLEAN_DATA_DIR, "warn_clean.csv"), index=False)
    df_companies.to_csv(os.path.join(CLEAN_DATA_DIR, "warn_companies.csv"), index=False)
    
    print(f"Success! Saved {len(df_clean)} records.")

if __name__ == '__main__':
    main()
