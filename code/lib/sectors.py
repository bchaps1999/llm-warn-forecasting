"""Canonical industry taxonomies shared by classification, build, explore and run scripts.

Defines:
1. Private-sector CES forecasting partitions (NAICS-2 -> 10 private supersectors,
   2-way Goods/Services, 4-group EXP-024/041 split, and Tradable/Nontradable).
   Agriculture (11) and Public Administration (92) are outside private CES and
   tracked separately as excluded_mass.
2. Legacy K&L benchmark scoring helpers (`GOODS_SECTORS`, `SERVICE_SECTORS`,
   `TRADABLE_SECTORS`, `NONTRADABLE_SECTORS`, `get_ces_sector_from_label`,
   `get_supersector`), which retain the 11-sector scoring convention used by
   `classification_data.py` on the K&L 2019 benchmark.

Inputs/outputs: none (constants and pure functions; no files, no network).
"""

import pandas as pd

# Full 20 two-digit NAICS sector codes returned by the probability classifier.
NAICS_20_CODES = [
    '11', '21', '22', '23', '31-33', '42', '44-45', '48-49', '51', '52',
    '53', '54', '55', '56', '61', '62', '71', '72', '81', '92',
]

# Private-sector CES supersector mapping (10 sectors; excludes NAICS 11 and 92).
CES_CODES = {
    'Mining and Logging': ['21'],
    'Construction': ['23'],
    'Manufacturing': ['31-33'],
    'Trade, Transportation, and Utilities': ['22', '42', '44-45', '48-49'],
    'Information': ['51'],
    'Financial Activities': ['52', '53'],
    'Professional and Business Services': ['54', '55', '56'],
    'Private Education and Health Services': ['61', '62'],
    'Leisure and Hospitality': ['71', '72'],
    'Other Services': ['81'],
}
TEN_WAY = CES_CODES
TEN_WAY_CES_COL = {
    'Mining and Logging': 'USMINE',
    'Construction': 'USCONS',
    'Manufacturing': 'MANEMP',
    'Trade, Transportation, and Utilities': 'USTPU',
    'Information': 'USINFO',
    'Financial Activities': 'USFIRE',
    'Professional and Business Services': 'USPBS',
    'Private Education and Health Services': 'USEHS',
    'Leisure and Hospitality': 'USLAH',
    'Other Services': 'USSERV',
}

# Private-sector Goods vs Services (2-way exact BLS CES private partition).
GOODS_CODES = ['21', '23', '31-33']
SERVICES_CODES = [
    '22', '42', '44-45', '48-49', '51', '52', '53', '54', '55', '56',
    '61', '62', '71', '72', '81',
]
TWO_WAY = {'Goods': GOODS_CODES, 'Services': SERVICES_CODES}

# Private-sector 4-group partition (EXP-024 / EXP-040 / EXP-041).
GROUPS = {
    'Production and distribution': ['21', '22', '23', '31-33', '42', '48-49'],
    'Information and business services': ['51', '52', '53', '54', '55', '56'],
    'Consumer services': ['44-45', '71', '72', '81'],
    'Education and health': ['61', '62'],
}
FOUR_GROUP = GROUPS

PARTITION_DEFS = {
    'two_way': TWO_WAY,
    'four_group': FOUR_GROUP,
    'ten_way': TEN_WAY,
}

# Private-sector Tradable CES supersectors (EXP-020 / EXP-035 / EXP-036).
TRADABLE_PRIVATE = ['Mining and Logging', 'Manufacturing', 'Information', 'Financial Activities']

# Legacy 11-sector K&L benchmark scoring lists (used by classification_data.py).
GOODS_SECTORS = ['Construction', 'Manufacturing', 'Mining and Logging']
SERVICE_SECTORS = [
    'Financial Activities', 'Government', 'Information',
    'Leisure and Hospitality', 'Other Services',
    'Private Education and Health Services',
    'Professional and Business Services',
    'Trade, Transportation, and Utilities',
]
TRADABLE_SECTORS = ['Manufacturing', 'Mining and Logging', 'Information', 'Financial Activities']
NONTRADABLE_SECTORS = [
    'Leisure and Hospitality', 'Construction', 'Private Education and Health Services',
    'Government', 'Professional and Business Services', 'Trade, Transportation, and Utilities',
    'Other Services',
]


def get_ces_sector_from_label(naics_label):
    """Map NAICS label to CES Sector (11-sector K&L benchmark convention)."""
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
