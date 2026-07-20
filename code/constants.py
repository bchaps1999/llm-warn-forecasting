"""Shared constants for the WARN pipeline.

KL_STATE_NAMES / KL_STATE_ABBREVS list the 28 states in the Krolikowski &
Lunsford balanced panel (same states, full names vs. postal abbreviations).
US_STATE_ABBREV maps full state names (plus DC) to postal abbreviations.
"""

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

US_STATE_ABBREV = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR',
    'California': 'CA', 'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE',
    'District of Columbia': 'DC', 'Florida': 'FL', 'Georgia': 'GA', 'Hawaii': 'HI',
    'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME',
    'Maryland': 'MD', 'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN',
    'Mississippi': 'MS', 'Missouri': 'MO', 'Montana': 'MT', 'Nebraska': 'NE',
    'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM',
    'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH',
    'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI',
    'South Carolina': 'SC', 'South Dakota': 'SD', 'Tennessee': 'TN', 'Texas': 'TX',
    'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA',
    'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY'
}

KL_STATE_ABBREVS = [US_STATE_ABBREV[name] for name in KL_STATE_NAMES]
