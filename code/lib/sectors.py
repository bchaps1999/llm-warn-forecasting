"""Industry classification shared by the build, explore and run scripts.

Maps LLM-predicted NAICS sector labels to BLS CES supersectors, and defines the
goods/services and tradable/non-tradable groupings of CES sectors used to build
the sectoral WARN series. List order follows the adopted forecasting code
(code/run/run_forecasts.py); summation order of grouped series depends on it.

Inputs/outputs: none (constants and pure functions; no files, no network).
"""

import pandas as pd

# Goods vs Services (BLS classification)
GOODS_SECTORS = ['Construction', 'Manufacturing', 'Mining and Logging']
SERVICE_SECTORS = [
    'Financial Activities', 'Government', 'Information',
    'Leisure and Hospitality', 'Other Services',
    'Private Education and Health Services',
    'Professional and Business Services',
    'Trade, Transportation, and Utilities'
]

# Tradable vs Non-Tradable (economic classification)
TRADABLE_SECTORS = ['Manufacturing', 'Mining and Logging', 'Information', 'Financial Activities']
NONTRADABLE_SECTORS = [
    'Leisure and Hospitality', 'Construction', 'Private Education and Health Services',
    'Government', 'Professional and Business Services', 'Trade, Transportation, and Utilities',
    'Other Services'
]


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


def get_supersector(sector):
    """Map CES sector to Super-Sector."""
    if sector in GOODS_SECTORS:
        return "Goods"
    elif sector in SERVICE_SECTORS:
        return "Services"
    else:
        return "Other"
