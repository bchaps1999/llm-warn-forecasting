"""Deterministic real-time firm cleaning and WARN breadth/scale aggregators (DEC-032).

Python extends existing WARN signal/component libraries. Inputs: notice DataFrames
carrying employer_name, workers/Aggregate expected private-sector workers, workplace
county_fips, and optional 18-sector private NAICS expected-worker probabilities.
Outputs: zero-look-ahead firm_id_clean strings and state-month breadth/scale panels
(workers, firms, eff_firms = 1/HHI, avg_size, counties, sector_breadth).
No files, network, API keys, or paid calls.
"""

import json
import re
import numpy as np
import pandas as pd

PRIVATE_NAICS = [
    '21', '22', '23', '31-33', '42', '44-45', '48-49', '51', '52', '53',
    '54', '55', '56', '61', '62', '71', '72', '81',
]

SUFFIX_WORDS = frozenset({
    'incorporated', 'inc', 'corporation', 'corp', 'company', 'co', 'limited', 'ltd',
    'llc', 'llp', 'lp', 'pllc', 'pc', 'pa', 'na', 'plc', 'holdings', 'holding',
    'group', 'enterprises', 'enterprise', 'usa', 'us', 'america', 'americas', 'north',
})

SUFFIX_RE = re.compile(
    r'\b(?:incorporated|inc|corporation|corp|company|co|limited|ltd|llc|l\s*l\s*c|'
    r'llp|l\s*l\s*p|lp|l\s*p|pllc|pc|p\s*c|pa|na|n\s*a|plc|holdings|holding|'
    r'group|enterprises|enterprise|usa|u\s*s\s*a|us|u\s*s|america|americas|north america)\b'
)
LEAD_PAREN_RE = re.compile(r'^\([^)]*\)\s*')
DBA_RE = re.compile(r'\b(?:d/?b/?a|doing business as|f/?k/?a|a/?k/?a|t/?a)\b')
MID_PAREN_TAIL_RE = re.compile(r'\s*\([^)]*\).*$')
SITE_NUM_RE = re.compile(
    r'\b(?:store|stores|facility|plant|branch|unit|location|loc|site|warehouse|'
    r'dc|distribution center|office|building|bldg|terminal|depot|station|hub|fc|sort center)'
    r'\s*(?:#|no\.?|num\.?|number)?\s*[a-z0-9-]+\b'
)
HASH_NUM_RE = re.compile(r'#\s*[a-z0-9-]+')
DASH_SITE_RE = re.compile(r'(?:\s+-\s*|\s*-\s+).*$')
ZIP_ADDR_RE = re.compile(r'\s+\d+\s+.*?\b[a-z]{2}\s+\d{5}(?:-\d{4})?\s*$')
STREET_RE = re.compile(
    r'\s+\d+[a-z]?\s+(?:[nesw]\.?\s+)?[a-z0-9.\'\-\s]{1,45}\b'
    r'(?:ave|avenue|blvd|boulevard|rd|road|st|street|dr|drive|pkwy|parkway|'
    r'hwy|highway|ln|lane|ct|court|way|plaza|cir|circle|cutoff|by-?pass|broadway|'
    r'tpke|turnpike|fwy|freeway|expwy|expressway|trl|trail|ter|terrace|pl|place)\b.*$'
)


def _has_non_suffix(text):
    tokens = re.findall(r'[a-z0-9]+', text)
    return any(tok not in SUFFIX_WORDS for tok in tokens)


def _safe_sub(text, pattern, repl=' '):
    candidate = re.sub(pattern, repl, text).strip()
    return candidate if _has_non_suffix(candidate) else text


def firm_id_clean(name):
    """Deterministic, contemporaneous firm identifier from employer_name alone.

    Uses zero external entity-resolution databases (no CIK/QID/LEI look-ahead).
    Strips leading parenthetical IDs, DBA/FKA/AKA aliases (keeping the trade name
    when the legal prefix is only a corporate suffix), mid-string parenthetical
    qualifiers and trailing site labels, store/facility numbers, spaced-dash site
    suffixes (preserving genuine hyphens like Wal-Mart), concatenated street
    addresses, and trailing corporate suffixes. Never returns empty for non-empty input.
    """
    if not isinstance(name, str) or not name.strip():
        return ''
    s = name.strip().lower()
    s = re.sub(r'[–—−]', '-', s)
    s = re.sub(r'[’‘`]', "'", s)
    s = _safe_sub(s, LEAD_PAREN_RE, '')
    match = DBA_RE.search(s)
    if match:
        pre, post = s[:match.start()].strip(), s[match.end():].strip()
        if _has_non_suffix(pre):
            s = pre
        elif _has_non_suffix(post):
            s = post
    s = _safe_sub(s, MID_PAREN_TAIL_RE, '')
    s = _safe_sub(s, SITE_NUM_RE, ' ')
    s = _safe_sub(s, HASH_NUM_RE, ' ')
    s = _safe_sub(s, DASH_SITE_RE, '')
    s = _safe_sub(s, ZIP_ADDR_RE, '')
    s = _safe_sub(s, STREET_RE, '')
    s = re.sub(r"'s\b", ' ', s)
    s = re.sub(r'&', ' and ', s)
    s = re.sub(r'[^a-z0-9\s]', ' ', s)
    prev = None
    while prev != s:
        prev = s
        cand = re.sub(r'\s+' + SUFFIX_RE.pattern + r'\s*$', '', s.strip()).strip()
        if cand and _has_non_suffix(cand):
            s = cand
    result = re.sub(r'\s+', ' ', s).strip()
    if not result:
        fallback = re.sub(r'[^a-z0-9\s]', ' ', name.strip().lower())
        result = re.sub(r'\s+', ' ', fallback).strip()
    return result


def state_month_breadth(notices, *, firm_col='firm_id_clean', worker_col='Aggregate',
                        date_col='date', include_sectors=False):
    """Aggregate clean notice rows to state-month breadth and scale metrics.

    Expects pre-filtered notice rows with nonnegative worker_col, state, date_col,
    firm_col (computed via firm_id_clean if absent and requested), optional county_fips
    and county_role, and optional probabilities JSON (for 18-sector SectorBreadth).
    Workers are summed to (state, date, firm_col) before computing HHI = sum(s_k^2).
    """
    if notices.empty:
        cols = ['state', 'date', 'workers', 'firms', 'eff_firms', 'avg_size', 'counties', 'notice_rows']
        if include_sectors:
            cols.append('sector_breadth')
        return pd.DataFrame(columns=cols)
    df = notices.copy()
    if firm_col == 'firm_id_clean' and 'firm_id_clean' not in df.columns:
        df['firm_id_clean'] = df['employer_name'].map(firm_id_clean)
    df['date'] = pd.to_datetime(df[date_col])
    df['_w'] = pd.to_numeric(df[worker_col], errors='coerce')
    df = df[df['_w'].notna() & (df['_w'] >= 0) & df[firm_col].astype(str).str.len().gt(0)].copy()

    # Aggregate workers to (state, date, firm) FIRST before computing HHI
    firm_totals = df.groupby(['state', 'date', firm_col], sort=False)['_w'].sum().reset_index()
    cell_totals = firm_totals.groupby(['state', 'date'], sort=False)['_w'].agg(
        workers='sum', firms='size'
    )
    merged = firm_totals.merge(cell_totals[['workers']].rename(columns={'workers': '_cell_w'}),
                               on=['state', 'date'], how='left')
    merged['_share_sq'] = np.where(merged['_cell_w'] > 0, (merged['_w'] / merged['_cell_w']) ** 2, np.nan)
    hhi = merged.groupby(['state', 'date'], sort=False)['_share_sq'].sum(min_count=1)

    out = cell_totals.copy()
    out['eff_firms'] = np.where(hhi > 0, 1.0 / hhi, np.nan)
    out['avg_size'] = np.where(out['firms'] > 0, out['workers'] / out['firms'], np.nan)
    out['notice_rows'] = df.groupby(['state', 'date'], sort=False).size()

    if 'county_fips' in df.columns:
        workplace = df['county_fips'].notna() & df['county_fips'].astype(str).str.strip().ne('')
        if 'county_role' in df.columns:
            workplace &= df['county_role'].fillna('').eq('workplace')
        cnty = df.loc[workplace].groupby(['state', 'date'], sort=False)['county_fips'].nunique()
        out['counties'] = cnty.reindex(out.index, fill_value=0).astype(float)
    else:
        out['counties'] = np.nan

    if include_sectors and 'probabilities' in df.columns:
        probs = df['probabilities'].map(lambda x: json.loads(x) if isinstance(x, str) and x else {})
        sec_mat = np.zeros((len(df), len(PRIVATE_NAICS)), dtype=float)
        w_raw = pd.to_numeric(df['workers'], errors='coerce').fillna(0.0).to_numpy()
        for idx, p in enumerate(probs):
            if p:
                sec_mat[idx] = [w_raw[idx] * float(p.get(c, 0.0)) for c in PRIVATE_NAICS]
        sec_df = pd.DataFrame(sec_mat, columns=PRIVATE_NAICS, index=df.index)
        sec_df['state'] = df['state'].values
        sec_df['date'] = df['date'].values
        sec_sum = sec_df.groupby(['state', 'date'], sort=False)[PRIVATE_NAICS].sum()
        tot_sec = sec_sum.sum(axis=1)
        shares = sec_sum.div(tot_sec.where(tot_sec > 0), axis=0)
        sec_hhi = (shares ** 2).sum(axis=1, min_count=1)
        out['sector_breadth'] = np.where(sec_hhi > 0, 1.0 / sec_hhi, np.nan)

    return out.reset_index().sort_values(['state', 'date']).reset_index(drop=True)
