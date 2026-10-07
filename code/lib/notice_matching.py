"""Build an offline audit of exact cross-role WARN candidate correspondences.

Python extends the existing classifier's CSV tooling, but this is NOT a
classification adapter. Inputs: sorted K&L state CSV snapshots and an explicit
raw LayoffData CSV or frozen warn-live CSV/gzip. Outputs: a new immutable audit
bundle; warn-live also emits label-independent exact-date adopted pairs/notices.
No network, API keys or paid calls. Dates accept only full-day US M/D/YYYY,
ISO YYYY-MM-DD, or K&L DmonYYYY (English month, e.g. 19nov2007); no imputation.
Snapshot row identities are namespace/path/hash/one-based parsed row ordinal,
not trusted notice IDs. All surviving date roles remain unaudited.
"""

import csv
import ctypes
import errno
import gzip
import hashlib
import json
import os
import re
import shutil
import tempfile
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import project
from geography import KL_STATE_ABBREVS, US_STATE_ABBREV
from classification_data import NAICS_CODES

SCHEMA = 'warn-notice-candidate-audit-v1'
MONTHS = {m: n for n, m in enumerate(
    ('jan', 'feb', 'mar', 'apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec'), 1)}
STATES = {k.casefold(): v for k, v in US_STATE_ABBREV.items()}
STATES.update({v.casefold(): v for v in US_STATE_ABBREV.values()})
NAICS = {'11', '21', '22', '23', '31', '32', '33', '31-33', '42', '44', '45',
         '44-45', '48', '49', '48-49', '51', '52', '53', '54', '55', '56', '61',
         '62', '71', '72', '81', '92'}
# Exact K&L sector names observed in naics_2digit; no fuzzy or CES-group inference.
# Canonical codes/names share the classifier's NAICS vocabulary. CES constants
# in sectors.py combine several NAICS sectors and cannot invert these references.
KL_NAICS_NAMES = dict(zip(
    ('Agriculture, forestry, fishing, and hunting', 'Mining', 'Utilities',
     'Construction', 'Manufacturing', 'Wholesale trade', 'Retail trade',
     'Transportation and warehousing', 'Information', 'Finance and insurance',
     'Real estate rental and leasing', 'Professional and technical services',
     'Management of companies and enterprises', 'Administrative and waste services',
     'Educational services', 'Health care and social assistance',
     'Arts, entertainment, and recreation', 'Accommodation and food services',
     'Other services (excl public administration)', 'Public administration'),
    ('11', '21', '22', '23', '31-33', '42', '44-45', '48-49', '51', '52',
     '53', '54', '55', '56', '61', '62', '71', '72', '81', '92')))
NAICS_REFERENCE_NAMES = {name: code for code, name in NAICS_CODES.items()}
NAICS_REFERENCE_NAMES.update(KL_NAICS_NAMES)
SOURCE_FIELDS = [
    'row_id', 'namespace', 'relative_path', 'source_sha256', 'row_ordinal',
    'file_state', 'state_raw', 'state', 'state_status', 'state_file_mismatch',
    'notice_date_raw', 'notice_date', 'notice_date_status', 'workers_raw',
    'workers', 'workers_status', 'zero_workers', 'effective_date_raw',
    'effective_date', 'effective_date_status', 'year_notice_raw',
    'year_notice_status', 'year_notice_contradiction', 'month_notice_raw',
    'time_notice_raw', 'notice_month_contradiction', 'chronology_anomaly',
    'cohort_status', 'in_cohort', 'date_role_status', 'complete_key',
    'match_eligible', 'exclusions', 'company', 'city', 'county',
    'year_in_requested_range', 'requested_year_without_exact_notice_day']
CANDIDATE_FIELDS = [
    'pair_id', 'kl_row_id', 'layoffdata_row_id', 'kl_row_ordinal',
    'layoffdata_row_ordinal', 'state', 'notice_date', 'workers',
    'kl_key_multiplicity', 'layoffdata_key_multiplicity', 'singleton_exact_key',
    'effective_comparison', 'effective_signed_diff_days', 'effective_exact_agreement',
    'effective_unchecked', 'chronology_anomaly', 'year_notice_contradiction',
    'notice_month_contradiction', 'diagnostic_exclusions', 'candidate_for_diagnostic',
    'notice_link_verified', 'reference_unit_verified', 'date_role_status']
REFERENCE_FIELDS = ['kl_row_id', 'reference_field', 'field_present', 'code_raw', 'code', 'code_status',
                    'notice_link_verified', 'reference_unit_verified']


def resolve(value):
    """Resolve user paths through the project's single path helper."""
    return project.path(value).resolve()


def digest(path):
    """SHA-256 without holding a second source copy in memory."""
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def parse_date(raw):
    """Return (ISO day or empty, valid/missing/invalid/insufficient_precision)."""
    value = str(raw or '').strip()
    if not value:
        return '', 'missing'
    iso = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', value)
    us = re.fullmatch(r'(\d{1,2})/(\d{1,2})/(\d{4})', value)
    kl = re.fullmatch(r'(\d{1,2})([A-Za-z]{3})(\d{4})', value)
    try:
        if iso:
            y, m, d = map(int, iso.groups())
        elif us:
            m, d, y = map(int, us.groups())
        elif kl:
            d, month, y = kl.groups()
            y, m, d = int(y), MONTHS[month.lower()], int(d)
        else:
            partial = re.fullmatch(r'\d{4}(?:[-/]\d{1,2}|m\d{1,2})?|\d{1,2}/\d{4}|[A-Za-z]{3}\d{4}', value)
            return '', 'insufficient_precision' if partial else 'invalid'
        return date(y, m, d).isoformat(), 'valid'
    except (ValueError, KeyError):
        return '', 'invalid'


def parse_workers(raw):
    """Finite nonnegative integral Decimal only; never round through a float."""
    value = str(raw or '').strip()
    if not value:
        return '', 'missing'
    if not re.fullmatch(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', value):
        return '', 'invalid'
    try:
        number = Decimal(value)
        if not number.is_finite() or number < 0 or number != number.to_integral_value():
            return '', 'invalid'
        return str(int(number)), 'valid'
    except (InvalidOperation, ValueError, OverflowError):
        return '', 'invalid'


def parse_naics_reference(raw):
    """Parse reference-only exact sector names or existing numeric NAICS codes.

    Whitespace at the edges is ignored. Names otherwise match an explicit
    allowlist exactly; no case folding, substring or fuzzy matching. Unknown
    nonempty references remain invalid. This function never constructs keys.
    """
    value = str(raw or '').strip()
    if not value:
        return '', 'missing'
    if value in NAICS_REFERENCE_NAMES:
        return NAICS_REFERENCE_NAMES[value], 'valid'
    normalized, status = parse_workers(value)
    if status != 'valid':
        normalized = value
    return (normalized, 'valid') if normalized in NAICS else ('', 'invalid')


def parse_state(raw):
    value = str(raw or '').strip()
    if not value:
        return '', 'missing'
    state = STATES.get(value.casefold(), '')
    return state, 'valid' if state else 'invalid'


def snapshot_row_id(namespace, relative_path, source_hash, ordinal):
    """Content/path/ordinal identity, deliberately not an underlying notice ID."""
    payload = json.dumps([namespace, relative_path, source_hash, ordinal], separators=(',', ':'))
    return namespace + ':' + hashlib.sha256(payload.encode()).hexdigest()


def known_role_exclusion(state, notice, raw_year='', raw_month='', raw_time=''):
    """Honor step1_summ_stats.do 69–91; contradictory period evidence is conservative."""
    if state in {'PA', 'NJ', 'SC'}:
        return 'known_month_only_or_unsupported_notice_role'
    periods = []
    if notice:
        periods.append(notice[:7])
    year, ys = parse_workers(raw_year)
    month, ms = parse_workers(raw_month)
    if ys == ms == 'valid' and 1 <= int(month) <= 12 and 1 <= int(year) <= 9999:
        periods.append(f'{int(year):04d}-{int(month):02d}')
    time = re.fullmatch(r'(\d{4})m(\d{1,2})', raw_time.strip())
    if time and 1 <= int(time[2]) <= 12:
        periods.append(f'{int(time[1]):04d}-{int(time[2]):02d}')
    if (state == 'MN' and any(p >= '2015-07' for p in periods)
            or state == 'AZ' and any(p >= '2019-07' for p in periods)):
        return 'known_month_only_or_unsupported_notice_role'
    return 'unaudited'


def read_snapshot(path, namespace, relative_path, file_state, start, end):
    """Parse once, verify pre/post hashes, and separate reference fields from keys."""
    before = digest(path)
    rows, references = [], []
    required = ({'state', 'date_notice', 'num_affected'} if namespace == 'kl'
                else {'State', 'WARN Received Date', 'Number of Workers'})
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not required.issubset(fields):
            raise ValueError(f'Invalid or missing required columns: {path}')
        code_fields = [f for f in fields if re.search(r'naics|(?:^|_)sic(?:_|$)|ces.*code', f, re.I)]
        if namespace == 'kl' and not code_fields:
            code_fields = ['naics_2digit']  # An absent reference column is explicit missingness.
        for ordinal, raw in enumerate(reader, 1):
            if None in raw or any(v is None for v in raw.values()):
                raise ValueError(f'Malformed CSV row {ordinal}: {path}')
            kl = namespace == 'kl'
            state_raw = raw['state' if kl else 'State']
            notice_raw = raw['date_notice' if kl else 'WARN Received Date']
            workers_raw = raw['num_affected' if kl else 'Number of Workers']
            effective_raw = raw.get('layoff_begin' if kl else 'Effective Date', '')
            state, ss = parse_state(state_raw)
            notice, ns = parse_date(notice_raw)
            workers, ws = parse_workers(workers_raw)
            effective, es = parse_date(effective_raw)
            year_raw = raw.get('year_notice', '') if kl else ''
            month_raw = raw.get('month_notice', '') if kl else ''
            time_raw = raw.get('time_notice', '') if kl else ''
            year, ys = parse_workers(year_raw)
            if ys == 'valid' and not 1 <= int(year) <= 9999:
                ys = 'invalid'
            year_conflict = bool(notice and ys == 'valid' and int(year) != int(notice[:4]))
            month, ms = parse_workers(month_raw)
            month_conflict = bool(notice and ms == 'valid' and int(month) != int(notice[5:7]))
            time = re.fullmatch(r'(\d{4})m(\d{1,2})', time_raw.strip())
            if notice and time:
                month_conflict |= f'{int(time[1]):04d}-{int(time[2]):02d}' != notice[:7]
            role = known_role_exclusion(state, notice, year_raw, month_raw, time_raw) if kl else 'unaudited'
            mismatch = bool(kl and state != file_state)
            cohort = ('unknown' if not notice else 'selected' if start <= notice <= end else 'outside')
            complete = ss == ns == ws == 'valid'
            exclusions = []
            if not complete:
                exclusions.append('incomplete_or_invalid_key')
            if cohort != 'selected':
                exclusions.append('cohort_' + cohort)
            if mismatch:
                exclusions.append('state_file_mismatch')
            if role != 'unaudited':
                exclusions.append(role)
            row_id = snapshot_row_id(namespace, relative_path, before, ordinal)
            row = dict(zip(SOURCE_FIELDS, [
                row_id, namespace, relative_path, before, ordinal,
                file_state, state_raw, state, ss, mismatch, notice_raw, notice, ns,
                workers_raw, workers, ws, workers == '0', effective_raw, effective, es,
                year_raw, ys, year_conflict, month_raw, time_raw, month_conflict,
                bool(notice and effective and effective < notice), cohort, cohort == 'selected',
                role, complete, not exclusions, ';'.join(exclusions),
                raw.get('Company', '') if not kl else '', raw.get('City', '') if not kl else '',
                raw.get('County', '') if not kl else '']))
            year_in_range = bool(kl and ys == 'valid' and int(start[:4]) <= int(year) <= int(end[:4]))
            row['year_in_requested_range'] = year_in_range
            row['requested_year_without_exact_notice_day'] = year_in_range and ns != 'valid'
            rows.append(row)
            # References never participate in typed keys, multiplicity or eligibility.
            for field in code_fields if kl else []:
                raw_code = raw.get(field, '')
                value = raw_code.strip()
                normalized, status = parse_workers(value)
                if 'naics' in field.lower():
                    normalized, status = parse_naics_reference(raw_code)
                references.append(dict(zip(REFERENCE_FIELDS, [
                    row_id, field, field in fields, raw_code, normalized if status == 'valid' else '', status,
                    False, False])))
    after = digest(path)
    if before != after:
        raise ValueError(f'Source changed during read: {path}')
    with path.open('rb') as stream:
        physical_lines = sum(1 for _ in stream)
    return rows, references, {'namespace': namespace, 'path': str(path),
        'relative_path': relative_path, 'file_state': file_state, 'sha256': before,
        'parsed_rows': len(rows), 'physical_lines': physical_lines, 'columns': fields}


def make_candidates(rows):
    """Retain every original eligible exact-key Cartesian edge before guards."""
    groups = {'kl': defaultdict(list), 'layoffdata': defaultdict(list)}
    for row in rows:
        if row['match_eligible']:
            key = (row['state'], row['notice_date'], row['workers'])
            groups[row['namespace']][key].append(row)
    candidates = []
    for key in sorted(groups['kl'].keys() & groups['layoffdata'].keys()):
        left, right = groups['kl'][key], groups['layoffdata'][key]
        singleton = len(left) == len(right) == 1
        for kl in left:
            for ld in right:
                statuses = kl['effective_date_status'], ld['effective_date_status']
                diff = ''
                if any(s not in {'valid', 'missing'} for s in statuses):
                    comparison = 'invalid'
                elif 'missing' in statuses:
                    comparison = 'missing_unchecked'
                else:
                    diff = (date.fromisoformat(ld['effective_date'])
                            - date.fromisoformat(kl['effective_date'])).days
                    comparison = 'agree' if diff == 0 else 'conflict'
                pair_id = hashlib.sha256(json.dumps([kl['row_id'], ld['row_id']]).encode()).hexdigest()
                diagnostic_exclusions = []
                if not singleton:
                    diagnostic_exclusions.append('ambiguous_key')
                if key[2] == '0':
                    diagnostic_exclusions.append('zero_workers')
                if comparison in {'conflict', 'invalid'}:
                    diagnostic_exclusions.append('effective_' + comparison)
                if kl['year_notice_contradiction'] or kl['notice_month_contradiction']:
                    diagnostic_exclusions.append('notice_period_contradiction')
                candidates.append(dict(zip(CANDIDATE_FIELDS, [
                    pair_id, kl['row_id'], ld['row_id'], kl['row_ordinal'], ld['row_ordinal'],
                    *key, len(left), len(right), singleton, comparison, diff, comparison == 'agree',
                    comparison == 'missing_unchecked', kl['chronology_anomaly'] or ld['chronology_anomaly'],
                    kl['year_notice_contradiction'], kl['notice_month_contradiction'],
                    ';'.join(diagnostic_exclusions), not diagnostic_exclusions,
                    False, False, 'unaudited'])))
    return candidates


def summarize(rows, candidates, references, file_states, start, end):
    """Reconcile saved source rows and edges, globally and by state-month."""
    linked = {c[field] for c in candidates for field in ('kl_row_id', 'layoffdata_row_id')}
    diagnostic = {c[field] for c in candidates if c['candidate_for_diagnostic']
                  for field in ('kl_row_id', 'layoffdata_row_id')}

    def source_counts(subset):
        counts = {}
        for namespace in ('kl', 'layoffdata'):
            source = [r for r in subset if r['namespace'] == namespace]
            eligible = [r for r in source if r['match_eligible']]
            workers = lambda part: str(sum(int(r['workers']) for r in part if r['workers_status'] == 'valid'))
            counts[namespace] = {
                'rows': len(source), 'cohort_selected': sum(r['in_cohort'] for r in source),
                'complete_keys': sum(r['complete_key'] for r in source),
                'incomplete_keys': sum(not r['complete_key'] for r in source),
                'match_eligible': len(eligible), 'match_excluded': len(source) - len(eligible),
                'matched_rows': sum(r['row_id'] in linked for r in eligible),
                'unmatched_rows': sum(r['row_id'] not in linked for r in eligible),
                'diagnostic_selected_rows': sum(r['row_id'] in diagnostic for r in source),
                'zero_workers': sum(r['zero_workers'] for r in source),
                'workers_valid_total': workers(source),
                'workers_cohort_selected': workers([r for r in source if r['in_cohort']]),
                'workers_match_eligible': workers(eligible),
                'workers_match_excluded': workers([r for r in source if not r['match_eligible']]),
                'workers_diagnostic_selected': workers([r for r in source if r['row_id'] in diagnostic]),
                'workers_diagnostic_excluded': workers([r for r in source if r['row_id'] not in diagnostic]),
                'exclusions': dict(Counter(reason for r in source for reason in r['exclusions'].split(';') if reason)),
                'requested_year_without_exact_notice_day': sum(r['requested_year_without_exact_notice_day'] for r in source),
                'requested_year_without_exact_notice_day_by_year': dict(Counter(
                    parse_workers(r['year_notice_raw'])[0] for r in source if r['requested_year_without_exact_notice_day'])),
                'requested_year_without_exact_notice_day_statuses': dict(Counter(
                    r['notice_date_status'] for r in source if r['requested_year_without_exact_notice_day'])),
                'notice_date_statuses': dict(Counter(r['notice_date_status'] for r in source)),
                'effective_date_statuses': dict(Counter(r['effective_date_status'] for r in source)),
                'workers_statuses': dict(Counter(r['workers_status'] for r in source)),
                'state_file_mismatches': sum(r['state_file_mismatch'] for r in source),
                'year_notice_contradictions': sum(r['year_notice_contradiction'] for r in source),
                'notice_month_contradictions': sum(r['notice_month_contradiction'] for r in source),
                'chronology_anomalies': sum(r['chronology_anomaly'] for r in source),
                'known_precision_role_excluded': sum(r['date_role_status'] != 'unaudited' for r in source)}
        return counts

    def edge_counts(edges):
        groups = {(c['state'], c['notice_date'], c['workers']) for c in edges}
        single = [c for c in edges if c['singleton_exact_key']]
        return {'edges': len(edges), 'groups': len(groups), 'singleton_groups': len(single),
                'ambiguous_groups': len(groups) - len(single), 'ambiguous_edges': len(edges) - len(single),
                'candidate_for_diagnostic': sum(c['candidate_for_diagnostic'] for c in edges),
                'diagnostic_exclusions': dict(Counter(reason for c in edges
                    for reason in c['diagnostic_exclusions'].split(';') if reason)),
                'year_notice_contradiction_edges': sum(c['year_notice_contradiction'] for c in edges),
                'notice_month_contradiction_edges': sum(c['notice_month_contradiction'] for c in edges),
                'effective_all_edges': dict(Counter(c['effective_comparison'] for c in edges)),
                'effective_singletons': dict(Counter(c['effective_comparison'] for c in single))}

    buckets, edge_buckets = defaultdict(list), defaultdict(list)
    for row in rows:
        buckets[(row['state'] or 'UNKNOWN', row['notice_date'][:7] or 'UNKNOWN')].append(row)
    for edge in candidates:
        edge_buckets[(edge['state'], edge['notice_date'][:7])].append(edge)
    warnings = []
    mismatches = sum(r['state_file_mismatch'] for r in rows)
    if mismatches:
        warnings.append(f'{mismatches} K&L row states disagree with their file state; excluded.')
    actual = set(file_states)
    return {'schema': SCHEMA, 'start_date': start, 'end_date': end,
            'interpretation': 'Cross-role exact-key candidates only. Date roles unaudited; no notice or reference unit verified; no adoption.',
            'diagnostic_policy': 'Singleton positive-worker keys only, no effective-date conflict/invalidity or notice year/month contradiction. Missing effective dates unchecked; date roles remain unaudited.',
            'requested_year_missing_day_policy': 'Raw valid year_notice overlaps requested bounds by calendar year, but notice day is missing, invalid or insufficient precision; exact cohort membership remains unknown.',
            'effective_signed_diff_definition': 'LayoffData effective day minus K&L layoff_begin day',
            'source_counts': source_counts(rows), 'candidate_counts': edge_counts(candidates),
            'state_month_coverage': [dict(state=s, month=m, source_counts=source_counts(subset),
                                        candidate_counts=edge_counts(edge_buckets[(s, m)]))
                                     for (s, m), subset in sorted(buckets.items())],
            'absent_kl_file_states': sorted(set(KL_STATE_ABBREVS) - actual),
            'unexpected_kl_file_states': sorted(actual - set(KL_STATE_ABBREVS)),
            'absent_kl_cohort_states': sorted(set(KL_STATE_ABBREVS) - {
                r['state'] for r in rows if r['namespace'] == 'kl' and r['in_cohort']}),
            'unexpected_kl_cohort_states': sorted({r['state'] for r in rows
                if r['namespace'] == 'kl' and r['in_cohort'] and r['state']} - set(KL_STATE_ABBREVS)),
            'unexpected_row_states': sorted({r['state_raw'] for r in rows if r['state_status'] == 'invalid'}),
            'reference_missing_columns': sum(not r['field_present'] for r in references),
            'reference_statuses': dict(Counter(r['code_status'] for r in references)),
            'post_link_reference_statuses': dict(Counter(r['code_status'] for r in references if r['kl_row_id'] in linked)),
            'diagnostic_reference_statuses': dict(Counter(r['code_status'] for r in references if r['kl_row_id'] in diagnostic)),
            'warnings': warnings}


def code_commit():
    """Read checkout commit metadata without invoking Git or modifying it."""
    git_dir = project.path('.git')
    if git_dir.is_file():
        git_dir = (git_dir.parent / git_dir.read_text().strip().removeprefix('gitdir: ')).resolve()
    head = git_dir / 'HEAD'
    if not head.is_file():
        return None
    value = head.read_text().strip()
    if value.startswith('ref: '):
        ref = value[5:]
        target = git_dir / ref
        if target.is_file():
            value = target.read_text().strip()
        else:
            common = git_dir / 'commondir'
            common_dir = (git_dir / common.read_text().strip()).resolve() if common.is_file() else git_dir
            target = common_dir / ref
            if target.is_file():
                value = target.read_text().strip()
            else:
                packed = common_dir / 'packed-refs'
                value = next((line.split()[0] for line in packed.read_text().splitlines()
                              if line.endswith(' ' + ref)), '') if packed.is_file() else ''
    return value if re.fullmatch(r'[0-9a-f]{40,64}', value) else None


def write_csv(path, rows, fields):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def publish_new_directory(staging, destination):
    """Atomic no-replace directory publication on supported Linux/macOS hosts."""
    libc = ctypes.CDLL(None, use_errno=True)
    if hasattr(libc, 'renamex_np'):
        call = libc.renamex_np
        call.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        result = call(os.fsencode(staging), os.fsencode(destination), 4)  # RENAME_EXCL
    elif hasattr(libc, 'renameat2'):
        call = libc.renameat2
        call.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
        result = call(-100, os.fsencode(staging), -100, os.fsencode(destination), 1)  # NOREPLACE
    else:
        raise RuntimeError('Atomic no-replace directory publication unavailable on this host')
    if result:
        error = ctypes.get_errno()
        if error in {errno.EEXIST, errno.ENOTEMPTY}:
            raise FileExistsError(destination)
        raise OSError(error, os.strerror(error), str(destination))


def build_bundle(kl_dir, layoffdata=None, output=None, start_date=None,
                 end_date=None, argv=None, *, warn_live=None, full_history=False):
    """Freeze audit outputs in a temporary sibling and atomically publish new directory."""
    if (layoffdata is None) == (warn_live is None):
        raise ValueError('Specify exactly one of layoffdata and warn_live')
    if full_history and (start_date is not None or end_date is not None):
        raise ValueError('full_history excludes explicit start/end dates')
    start_date = '0001-01-01' if full_history else '2019-01-01' if start_date is None else start_date
    end_date = '9999-12-31' if full_history else '2019-12-31' if end_date is None else end_date
    if warn_live is not None:
        return build_warn_live_bundle(kl_dir, warn_live, output, start_date, end_date, argv, full_history)
    requested_output = project.path(output)
    if requested_output.exists() or requested_output.is_symlink():
        raise FileExistsError(requested_output)
    kl_dir, layoffdata, output = map(resolve, (kl_dir, layoffdata, output))
    start, ss = parse_date(start_date)
    end, es = parse_date(end_date)
    if ss != 'valid' or es != 'valid' or start > end:
        raise ValueError('Date bounds must be full valid days in ascending order')
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    paths = sorted(kl_dir.glob('*/WARN_*_clean_NAICS.csv'))
    if not paths:
        raise ValueError('No K&L */WARN_*_clean_NAICS.csv sources')
    rows, references, inputs = [], [], []
    file_states = []
    for path in paths:
        match = re.fullmatch(r'WARN_([A-Za-z]{2})_clean_NAICS.csv', path.name)
        file_state, status = parse_state(match[1] if match else '')
        parent_state, parent_status = parse_state(path.parent.name)
        if status != 'valid' or parent_status != 'valid' or file_state != parent_state:
            raise ValueError(f'Inconsistent K&L file/directory state: {path}')
        file_states.append(file_state)
        source, refs, metadata = read_snapshot(path, 'kl', path.relative_to(kl_dir).as_posix(), file_state, start, end)
        rows.extend(source)
        references.extend(refs)
        inputs.append(metadata)
    source, _, metadata = read_snapshot(layoffdata, 'layoffdata', layoffdata.name, '', start, end)
    rows.extend(source)
    inputs.append(metadata)
    if len({r['row_id'] for r in rows}) != len(rows):
        raise ValueError('Snapshot row ID collision')
    candidates = make_candidates(rows)
    if len({c['pair_id'] for c in candidates}) != len(candidates):
        raise ValueError('Candidate pair ID collision')
    audit = summarize(rows, candidates, references, file_states, start, end)
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.' + output.name + '-', dir=output.parent))
    try:
        write_csv(staging / 'source_rows.csv', rows, SOURCE_FIELDS)
        write_csv(staging / 'candidates.csv', candidates, CANDIDATE_FIELDS)
        write_csv(staging / 'references.csv', references, REFERENCE_FIELDS)
        (staging / 'audit.json').write_text(json.dumps(audit, indent=2) + '\n', encoding='utf-8')
        manifest = {'schema': SCHEMA, 'argv': list(argv or []), 'code_commit': code_commit(),
                    'code_commit_note': 'Checkout HEAD; working-tree code hashes identify the executed files independently.',
                    'code_sha256': {name: digest(path) for name, path in (
                        ('notice_matching.py', Path(__file__)),
                        ('build_match_candidates.py', project.path('code', 'build', 'classify', 'build_match_candidates.py')))},
                    'inputs': inputs, 'namespace_roots': {'kl': str(kl_dir), 'layoffdata': str(layoffdata.parent)},
                    'date_bounds': [start, end],
                    'output_sha256': {p.name: digest(p) for p in sorted(staging.iterdir())},
                    'output_rows': {'source_rows.csv': len(rows), 'candidates.csv': len(candidates),
                                    'references.csv': len(references)},
                    'csv_schema': {'source_rows.csv': SOURCE_FIELDS, 'candidates.csv': CANDIDATE_FIELDS,
                                   'references.csv': REFERENCE_FIELDS}}
        (staging / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        for metadata in inputs:
            if digest(Path(metadata['path'])) != metadata['sha256']:
                raise ValueError(f"Source changed before publication: {metadata['path']}")
        publish_new_directory(staging, output)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return {'output': str(output), 'source_rows': len(rows), 'candidate_edges': len(candidates),
            'diagnostic_candidates': audit['candidate_counts']['candidate_for_diagnostic'],
            'notice_link_verified': False, 'reference_unit_verified': False,
            'warnings': audit['warnings']}


WARN_SCHEMA = 'warn-notice-matching-warnlive-v1'
WARN_EXTRA_FIELDS = ['dedupe_key', 'notice_date_precision', 'notice_date_basis',
                     'effective_date_precision', 'effective_date_basis',
                     'worker_count_scope', 'scope_unknown', 'adoption_exclusions', 'raw_json']
WARN_PAIR_FIELDS = [f.replace('layoffdata', 'warn_live') for f in CANDIDATE_FIELDS] + [
    'dedupe_key', 'notice_date_precision', 'notice_date_basis',
    'effective_date_precision', 'effective_date_basis', 'worker_count_scope',
    'scope_unknown', 'effective_date', 'accepted', 'tier', 'adoption_exclusions', 'build_id']
WARN_RULES = {
    'primary_key': ['state', 'notice_date', 'positive_workers'],
    'multiplicity': 'All complete positive-worker triples, before any acceptance guards',
    'secondary': 'Both independent full-day effective dates present and exactly equal',
    'precision': 'ISO day only; empty precision is legacy day; explicit precision must be day',
    'excluded': ['known_role_exclusion', 'state_file_mismatch', 'outside_cohort',
                 'chronology_anomaly', 'notice_period_contradiction', 'imputed_dates',
                 'effective_derived_from_notice', 'amendments', 'noncurrent_version', 'explicit_multisite'],
    'scope': 'Unknown allowed and flagged; no establishment-unit verification',
    'labels': 'Reference codes never select or disambiguate pairs',
}


def warn_day(raw, precision, basis, effective=False):
    """Accept ISO calendar days only, with no timestamp conversion or imputation."""
    value = str(raw or '').strip()
    parsed, status = parse_date(value)
    if status == 'valid' and not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        status = 'invalid'
    if precision.strip().lower() not in {'', 'day'}:
        status = 'insufficient_precision'
    basis = basis.strip().lower()
    if any(token in basis for token in ('imput', 'infer', 'assum', 'default')) or (effective and 'notice' in basis):
        status = 'unsupported_basis'
    return (parsed if status == 'valid' else ''), status


def read_warn_live(path, start, end):
    """Read all frozen CSV/gzip rows and retain raw evidence separately from keys."""
    before = digest(path)
    opener = gzip.open if path.suffix == '.gz' else open
    rows, raw_rows = [], {}
    with opener(path, 'rt', encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not {
                'state', 'employees_affected', 'notice_date', 'effective_date', 'dedupe_key'}.issubset(fields):
            raise ValueError(f'Invalid or missing warn-live columns: {path}')
        if {'pair_id', 'kl_row_id', 'build_id', 'warn_live_row_id'} & set(fields):
            raise ValueError('warn-live input contains reserved matching identity columns')
        for ordinal, raw in enumerate(reader, 1):
            if None in raw or any(v is None for v in raw.values()):
                raise ValueError(f'Malformed CSV row {ordinal}: {path}')
            row = {f: '' for f in SOURCE_FIELDS + WARN_EXTRA_FIELDS}
            row_id = snapshot_row_id('warn_live', path.name, before, ordinal)
            state, ss = parse_state(raw['state'])
            notice, ns = warn_day(raw['notice_date'], raw.get('notice_date_precision', ''),
                                  raw.get('notice_date_basis', ''))
            effective, es = warn_day(raw['effective_date'], raw.get('effective_date_precision', ''),
                                     raw.get('effective_date_basis', ''), effective=True)
            workers, ws = parse_workers(raw['employees_affected'])
            # Precision/basis restrictions are acceptance guards, not graph filters.
            graph_notice, graph_ns = parse_date(raw['notice_date'])
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw['notice_date'].strip()):
                graph_ns = 'invalid'
            notice = graph_notice if graph_ns == 'valid' else ''
            complete = ss == graph_ns == ws == 'valid' and workers != '0'
            cohort = 'unknown' if not notice else 'selected' if start <= notice <= end else 'outside'
            scope = raw.get('worker_count_scope', '').strip().lower()
            unknown_scope = scope in {'', 'unknown', 'unspecified'}
            exclusions = []
            if not complete:
                exclusions.append('incomplete_or_nonpositive_key')
            if ns != 'valid':
                exclusions.append('notice_' + ns)
            if cohort != 'selected':
                exclusions.append('cohort_' + cohort)
            if es != 'valid':
                exclusions.append('effective_' + es)
            chronology = bool(notice and effective and effective < notice)
            if chronology:
                exclusions.append('chronology_anomaly')
            if any(raw.get(f, '').strip().lower() in {'1', 'true', 'yes'}
                   for f in ('is_amendment', 'is_amended', 'is_update', 'is_version')):
                exclusions.append('amendment_or_version')
            if raw.get('current_version', '').strip().lower() in {'0', 'false', 'no'}:
                exclusions.append('noncurrent_version')
            version = raw.get('current_version', '').strip()
            if re.fullmatch(r'[+]?\d+', version) and int(version) > 1:
                exclusions.append('unresolved_version')
            if (scope in {'workforce_region', 'itemized_sites'}
                    or re.search(r'multi|statewide|company|enterprise|regional|aggregate|all.?sites', scope)):
                exclusions.append('explicit_multisite_scope')
            row.update(row_id=row_id, namespace='warn_live', relative_path=path.name,
                       source_sha256=before, row_ordinal=ordinal, state_raw=raw['state'],
                       state=state, state_status=ss, state_file_mismatch=False,
                       notice_date_raw=raw['notice_date'], notice_date=notice, notice_date_status=ns,
                       workers_raw=raw['employees_affected'], workers=workers, workers_status=ws,
                       zero_workers=workers == '0', effective_date_raw=raw['effective_date'],
                       effective_date=effective, effective_date_status=es,
                       year_notice_contradiction=False, notice_month_contradiction=False,
                       chronology_anomaly=chronology, cohort_status=cohort, in_cohort=cohort == 'selected',
                       date_role_status='unaudited', complete_key=complete, match_eligible=complete,
                       exclusions=';'.join(exclusions), adoption_exclusions=';'.join(exclusions),
                       company=raw.get('employer_name', ''), city=raw.get('affected_site_city', ''),
                       county=raw.get('county_name', ''), year_in_requested_range=False,
                       requested_year_without_exact_notice_day=False, scope_unknown=unknown_scope,
                       raw_json=json.dumps(raw, sort_keys=True))
            for field in WARN_EXTRA_FIELDS[:6]:
                row[field] = raw.get(field, '')
            rows.append(row)
            raw_rows[row_id] = raw
    if digest(path) != before:
        raise ValueError(f'Source changed during read: {path}')
    with opener(path, 'rt', encoding='utf-8-sig', newline='') as stream:
        physical_lines = sum(1 for _ in stream)
    return rows, raw_rows, {'namespace': 'warn_live', 'path': str(path),
        'relative_path': path.name, 'sha256': before, 'parsed_rows': len(rows),
        'physical_lines': physical_lines, 'columns': fields}


def build_warn_live_bundle(kl_dir, warn_live, output, start, end, argv, full_history):
    """Freeze exact-date adopted correspondences without exposing K&L codes to notices."""
    requested = project.path(output)
    if requested.exists() or requested.is_symlink():
        raise FileExistsError(requested)
    kl_dir, warn_live, output = map(resolve, (kl_dir, warn_live, output))
    start, ss = parse_date(start)
    end, es = parse_date(end)
    if ss != 'valid' or es != 'valid' or start > end:
        raise ValueError('Date bounds must be full valid days in ascending order')
    paths = sorted(kl_dir.glob('*/WARN_*_clean_NAICS.csv'))
    if not paths:
        raise ValueError('No K&L */WARN_*_clean_NAICS.csv sources')
    rows, references, inputs, states = [], [], [], []
    for path in paths:
        match = re.fullmatch(r'WARN_([A-Za-z]{2})_clean_NAICS.csv', path.name)
        state, status = parse_state(match[1] if match else '')
        if status != 'valid' or parse_state(path.parent.name)[0] != state:
            raise ValueError(f'Inconsistent K&L file/directory state: {path}')
        source, refs, metadata = read_snapshot(path, 'kl', path.relative_to(kl_dir).as_posix(), state, start, end)
        rows.extend(source)
        references.extend(refs)
        inputs.append(metadata)
        states.append(state)
    source, raw_rows, metadata = read_warn_live(warn_live, start, end)
    rows.extend(source)
    inputs.append(metadata)
    if len({r['row_id'] for r in rows}) != len(rows):
        raise ValueError('Snapshot row ID collision')
    # Reuse the old exact graph machinery with a temporary namespace alias only.
    # Multiplicity includes rows that later fail precision/role/update/scope guards.
    for row in rows:
        row['match_eligible'] = row['complete_key'] and row['workers'] != '0'
    graph_rows = [dict(r, namespace='layoffdata' if r['namespace'] == 'warn_live' else 'kl',
                       match_eligible=r['match_eligible']) for r in rows]
    candidates = make_candidates(graph_rows)
    config = {'schema': WARN_SCHEMA, 'rules': WARN_RULES, 'date_bounds': [start, end],
              'full_history': full_history}
    config_hash = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    code_hashes = {name: digest(path) for name, path in (
        ('notice_matching.py', Path(__file__)),
        ('build_match_candidates.py', project.path('code', 'build', 'classify', 'build_match_candidates.py')))}
    build_id = hashlib.sha256(json.dumps([config_hash, inputs, code_hashes], sort_keys=True).encode()).hexdigest()
    by_id = {r['row_id']: r for r in rows}
    edges, adopted, notices = [], [], []
    notice_fields = [f for f in metadata['columns'] if not re.search(r'naics|sic|industry|ces.*code', f, re.I)]
    notice_fields += ['pair_id', 'kl_row_id', 'warn_live_row_id', 'build_id']
    for candidate in candidates:
        left, right = by_id[candidate['kl_row_id']], by_id[candidate['layoffdata_row_id']]
        reasons = candidate['diagnostic_exclusions'].split(';') if candidate['diagnostic_exclusions'] else []
        reasons += [s for r in (left, right) for s in r['exclusions'].split(';') if s]
        if candidate['effective_comparison'] != 'agree':
            reasons.append('effective_exact_agreement_required')
        if candidate['chronology_anomaly']:
            reasons.append('chronology_anomaly')
        accepted = not reasons
        edge = {k.replace('layoffdata', 'warn_live'): v for k, v in candidate.items()}
        edge.update({f: right[f] for f in WARN_PAIR_FIELDS if f in WARN_EXTRA_FIELDS and f != 'raw_json'})
        edge.update(effective_date=right['effective_date'], accepted=accepted,
                    tier='corroborated_exact_dates' if accepted else '',
                    adoption_exclusions=';'.join(sorted(set(reasons))), build_id=build_id)
        edges.append(edge)
        if accepted:
            adopted.append(edge)
            notice = {f: raw_rows[right['row_id']][f] for f in notice_fields[:-4]}
            notice.update(pair_id=edge['pair_id'], kl_row_id=left['row_id'],
                          warn_live_row_id=right['row_id'], build_id=build_id)
            notices.append(notice)
    if len({e['pair_id'] for e in edges}) != len(edges):
        raise ValueError('Candidate pair ID collision')
    audit = summarize(graph_rows, candidates, references, states, start, end)
    audit.update(schema=WARN_SCHEMA, interpretation='Exact-date corroborated pairs; K&L ground-truth references kept separate. Unknown scope is not site-unit verification.',
                 graph_policy='Saved match_eligible denotes complete positive-worker triple eligibility only. All role/cohort/precision/update/scope guards apply after global multiplicities.',
                 diagnostic_policy=WARN_RULES, effective_signed_diff_definition='warn-live effective day minus K&L layoff_begin day',
                 accepted_pairs=len(adopted), adoption_exclusions=dict(Counter(
                     s for e in edges for s in e['adoption_exclusions'].split(';') if s)), build_id=build_id)
    for counts in [audit['source_counts'], *(b['source_counts'] for b in audit['state_month_coverage'])]:
        counts['warn_live'] = counts.pop('layoffdata')
    groups = defaultdict(Counter)
    for r in graph_rows:
        if r['match_eligible']:
            groups[(r['state'], r['notice_date'], r['workers'])][r['namespace']] += 1
    audit['duplicate_key_groups'] = [dict(state=k[0], notice_date=k[1], workers=k[2],
        kl_multiplicity=c['kl'], warn_live_multiplicity=c['layoffdata'])
        for k, c in sorted(groups.items()) if max(c.values()) > 1]
    audit['duplicate_dedupe_keys'] = {k: n for k, n in Counter(
        r['dedupe_key'] for r in source if r['dedupe_key']).items() if n > 1}
    audit['state_year_coverage'] = [dict(namespace=n, state=s, year=y, rows=count)
        for (n, s, y), count in sorted(Counter((r['namespace'], r['state'] or 'UNKNOWN',
            r['notice_date'][:4] or 'UNKNOWN') for r in rows).items())]
    audit['field_coverage'] = {f: sum(bool(r.get(f, '').strip()) for r in raw_rows.values())
                               for f in metadata['columns']}
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.' + output.name + '-', dir=output.parent))
    try:
        tables = {'source_rows.csv': (rows, SOURCE_FIELDS + WARN_EXTRA_FIELDS),
                  'candidates.csv': (edges, WARN_PAIR_FIELDS), 'references.csv': (references, REFERENCE_FIELDS),
                  'adopted_pairs.csv': (adopted, WARN_PAIR_FIELDS), 'adopted_notices.csv': (notices, notice_fields)}
        for name, (records, fields) in tables.items():
            write_csv(staging / name, [{f: r.get(f, '') for f in fields} for r in records], fields)
        (staging / 'audit.json').write_text(json.dumps(audit, indent=2) + '\n', encoding='utf-8')
        manifest = dict(schema=WARN_SCHEMA, build_id=build_id, argv=list(argv or []), code_commit=code_commit(),
            code_sha256=code_hashes, inputs=inputs, namespace_roots={'kl': str(kl_dir), 'warn_live': str(warn_live.parent)},
            config=config, config_sha256=config_hash, date_bounds=[start, end], full_history=full_history,
            output_sha256={p.name: digest(p) for p in sorted(staging.iterdir())},
            output_rows={n: len(t[0]) for n, t in tables.items()}, csv_schema={n: t[1] for n, t in tables.items()})
        (staging / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
        for item in inputs:
            if digest(Path(item['path'])) != item['sha256']:
                raise ValueError(f"Source changed before publication: {item['path']}")
        publish_new_directory(staging, output)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return dict(output=str(output), source_rows=len(rows), candidate_edges=len(edges),
                adopted_pairs=len(adopted), build_id=build_id, warnings=audit['warnings'])
