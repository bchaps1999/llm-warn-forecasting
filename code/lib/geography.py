"""US state constants shared by the build, explore and run scripts.

Defines the state-name -> postal-abbreviation map and the 28 states that
Krolikowski & Lunsford (2024, "K&L") use in their WARN DFM. Lists keep the
order of the original per-script copies (Northeast, Midwest, South, West).

Inputs/outputs: none (constants only; no files, no network access).
"""

# State name -> USPS abbreviation (50 states + DC)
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

# K&L (2024) use 28 states in their DFM estimation (full names)
KL_STATE_NAMES = [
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

# The same 28 states as postal abbreviations, in the same order
KL_STATE_ABBREVS = [US_STATE_ABBREV[name] for name in KL_STATE_NAMES]
