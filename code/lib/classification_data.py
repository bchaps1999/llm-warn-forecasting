"""Prepare masked classification packets, reference splits, exports and metrics.

Python extends the existing classifier. Inputs: explicit CSV sources or frozen
prepared bundles and keyed predictions. Outputs: immutable packet/reference
bundles, optional new compatibility CSVs, and separate provenance-pool metrics.
No network or secrets. Source labels never enter model-facing evidence.
"""

import csv
import hashlib
import gzip
import io
import json
import math
import os
import re
import tempfile
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import project
import notice_evidence
from classification_scores import probability_report
from sectors import get_ces_sector_from_label, TRADABLE_SECTORS, NONTRADABLE_SECTORS

SCHEMA = "warn-establishment-v1"
NAICS_CODES = dict(zip(
    ['11', '21', '22', '23', '31-33', '42', '44-45', '48-49', '51', '52',
     '53', '54', '55', '56', '61', '62', '71', '72', '81', '92'],
    ['Agriculture, Forestry, Fishing and Hunting',
     'Mining, Quarrying, and Oil and Gas Extraction', 'Utilities', 'Construction',
     'Manufacturing', 'Wholesale Trade', 'Retail Trade', 'Transportation and Warehousing',
     'Information', 'Finance and Insurance', 'Real Estate and Rental and Leasing',
     'Professional, Scientific, and Technical Services', 'Management of Companies and Enterprises',
     'Administrative and Support and Waste Management and Remediation Services',
     'Educational Services', 'Health Care and Social Assistance',
     'Arts, Entertainment, and Recreation', 'Accommodation and Food Services',
     'Other Services (except Public Administration)', 'Public Administration']))
CHOICES = {**NAICS_CODES, 'unknown': 'Insufficient evidence about the affected establishment activity.'}
# Deliberately no industry, codes, predictions, narrative, enterprise or mailing address.
ALIASES = {
    'employer': ('employer', 'employer_name', 'company'),
    'state': ('state',), 'city': ('city',), 'county': ('county',),
    'site': ('affected_site',), 'site_address': ('affected_site_address',),
    'notice_date': ('notice_date',),
    'received_date': ('received_date', 'warn_received_date'),
    'effective_date': ('effective_date', 'start_effective_date', 'layoff_date'),
    'workers': ('workers', 'number_of_workers', 'employees_affected'),
}
REFERENCE_FIELDS = ['id', 'source', 'source_row', 'source_id', 'group', 'pool',
                    'naics', 'naics_level', 'naics_basis', 'workers']
PREDICTION_FIELDS = ['id', 'status', 'choice', 'evidence_ids', 'confidence',
                     'probabilities', 'packet_hash', 'run_fingerprint',
                     'raw_probabilities', 'probability_transform', 'prediction_contract',
                     'provider_choice', 'raw_probability_sum', 'rounding_policy',
                     'provider_choice_is_raw_argmax', 'provider_choice_is_operational_argmax',
                     'provider_choice_rounding_compatible']


def resolve(value):
    """Resolve user paths through the project path helper (absolute paths allowed)."""
    return project.path(value).resolve()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def file_hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def atomic_text(path, text):
    """Replace one file atomically, flushing it before publication."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def csv_text(rows, fields):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='raise')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def read_csv(path):
    opener = gzip.open if str(path).endswith('.gz') else open
    with opener(path, 'rt', encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError('CSV requires unique column names')
        rows = list(reader)
    if any(None in row or any(v is None for v in row.values()) for row in rows):
        raise ValueError('Malformed CSV row')
    return rows


def unique(rows, key='id'):
    result = {}
    for row in rows:
        ident = row.get(key, '').strip()
        if not ident or ident in result:
            raise ValueError(f'Missing or duplicate {key}: {ident!r}')
        result[ident] = row
    return result


def first(row, keys):
    return next((str(row[k]).strip() for k in keys if row.get(k) is not None and str(row.get(k, '')).strip()), '')


def normalize_employer(value):
    return re.sub(r'[^a-z0-9]', '', value.casefold())


def sector_code(value):
    text = str(value).strip()
    if text in NAICS_CODES:
        return text
    if not re.fullmatch(r'\d{2,6}', text):
        return ''
    head = text[:2]
    return ({'31': '31-33', '32': '31-33', '33': '31-33',
             '44': '44-45', '45': '44-45', '48': '48-49', '49': '48-49'}
            .get(head, head if head in NAICS_CODES else ''))


def masked_packet(row, ident):
    facts = {}
    for field, keys in ALIASES.items():
        value = first(row, keys)
        if not value:
            continue
        if field == 'workers':
            number = float(value)
            if not math.isfinite(number) or number < 0:
                raise ValueError('Workers must be finite and nonnegative')
            value = number
        elif field.endswith('_date'):
            try:
                value = date.fromisoformat(value).isoformat()
            except ValueError:
                value = datetime.fromisoformat(value).date().isoformat()
        facts[field] = value
    if not facts.get('employer'):
        raise ValueError('Employer is required')
    return {'id': ident, 'schema': SCHEMA, 'evidence': {'notice': facts}}


def validate_packet(packet):
    if isinstance(packet, dict) and packet.get('schema') == notice_evidence.RICH_SCHEMA:
        if set(packet) != {'id', 'schema', 'evidence'} or not isinstance(packet['id'], str) or not packet['id'].strip():
            raise ValueError('Invalid rich packet schema')
        if not isinstance(packet['evidence'], dict) or set(packet['evidence']) != {'notice'}:
            raise ValueError('Unexpected rich evidence')
        notice_evidence.validate_facts(packet['evidence']['notice'])
        return
    if set(packet) != {'id', 'schema', 'evidence'} or packet['schema'] != SCHEMA:
        raise ValueError('Invalid packet schema')
    evidence = packet['evidence']
    if not isinstance(evidence, dict) or set(evidence) != {'notice'}:
        raise ValueError('Unexpected evidence')
    facts = evidence['notice']
    if not isinstance(facts, dict) or set(facts) - set(ALIASES):
        raise ValueError('Non-allowlisted packet fields')
    rebuilt = masked_packet({({'site': 'affected_site', 'site_address': 'affected_site_address'}.get(k, k)): v
                             for k, v in facts.items()}, packet['id'])
    if rebuilt != packet:
        raise ValueError('Invalid packet facts')


def grouped_splits(records, seed):
    """Union employer and supplied family links before hashing a group into a split."""
    parent = {}

    def find(key):
        parent.setdefault(key, key)
        if parent[key] != key:
            parent[key] = find(parent[key])
        return parent[key]

    for record in records:
        identity_keys = ['employer:' + record['employer_group']]
        if record['family']:
            identity_keys.append('family:' + record['family'])
        if record.get('employer_key'):
            identity_keys.append('key:' + record['employer_key'])
        for key in identity_keys[1:]:
            a, b = find(identity_keys[0]), find(key)
            parent[max(a, b)] = min(a, b)
    exposed = {find('employer:' + r['employer_group']) for r in records if r['exposed']}
    result = []
    for record in records:
        group = find('employer:' + record['employer_group'])
        value = int(fingerprint([seed, group])[:16], 16) / 2**64
        split = 'benchmark' if group in exposed else (
            'dev' if value < .6 else 'calibration' if value < .8 else 'test')
        record['reference']['group'] = group
        result.append({'id': record['packet']['id'], 'group': group, 'split': split})
    return result


def prepare(sources, destination, seed='EXP-009'):
    """Sources are (adapter, path, explicit_id_column); output must not exist."""
    destination = Path(destination)
    if destination.exists():
        raise FileExistsError(destination)
    records, manifests, historical = [], [], []
    for adapter, path, id_column in sources:
        if adapter not in {'warn-live', 'kl', 'saved-test', 'sparse-kl', 'cleaned'}:
            raise ValueError('Unknown CSV adapter')
        adapter = 'saved-test' if adapter == 'sparse-kl' else adapter
        path = Path(path)
        digest = file_hash(path)
        rows = read_csv(path)
        if file_hash(path) != digest:
            raise ValueError('Source changed during read')
        seen = set()
        manifests.append({'adapter': adapter, 'path': str(path.resolve()),
                          'sha256': digest, 'rows': len(rows), 'id_column': id_column,
                          'exposed': adapter in {'kl', 'saved-test'},
                          'sparse_input': adapter == 'saved-test',
                          'reliable_notice_link': adapter != 'saved-test'})
        for index, row in enumerate(rows, 1):
            source_id = first(row, (id_column,) if id_column else (('notice_id',) if adapter == 'cleaned' else ('dedupe_key',)))
            if adapter == 'saved-test':
                # Historical id is employer-level, NOT a notice key.
                source_id = row.get('id', '')
                ident = f'saved:{digest}:{index}'
            else:
                if not source_id or source_id in seen:
                    raise ValueError('True notice IDs required and must be unique')
                seen.add(source_id)
                ident = source_id
            model_row = dict(row)
            if adapter == 'warn-live':
                # Export-level geography can describe mailing/HQ locations.
                for field in ('city', 'county'):
                    model_row[field] = row.get('affected_site_' + field, '')
            if adapter == 'saved-test':
                # Historical export supports only employer and workers.
                model_row = {k: row[k] for k in ('company', 'number_of_workers') if k in row}
            packet = masked_packet(model_row, ident)
            code = sector_code(first(row, ('actual_code',) if adapter == 'saved-test'
                                     else ('naics', 'naics_code', 'actual_code')))
            eligible = adapter == 'kl' or adapter == 'saved-test' or (
                row.get('naics_level') == 'establishment' and row.get('naics_basis') == 'source')
            pool = ('kl_exposed_sparse' if adapter == 'saved-test' else 'kl_exposed'
                    if adapter == 'kl' else 'warn_live_source_establishment' if eligible
                    else 'ineligible')
            reference = dict(id=ident, source=adapter, source_row=index, source_id=source_id,
                             group='', pool=pool if code and adapter != 'cleaned' else 'unlabelled', naics=code,
                             naics_level=row.get('naics_level', ''),
                             naics_basis=row.get('naics_basis', ''),
                             workers=packet['evidence']['notice'].get('workers', ''))
            employer = normalize_employer(packet['evidence']['notice']['employer'])
            records.append({'packet': packet, 'reference': reference,
                            'employer_group': employer or normalize_employer(source_id),
                            'employer_key': row.get('employer_key', '').strip() if adapter == 'warn-live' else '',
                            'family': normalize_employer(source_id) if adapter == 'saved-test' else
                            normalize_employer(first(row, ('employer_family', 'family_id'))),
                            'exposed': adapter in {'kl', 'saved-test'}})
            if adapter == 'saved-test':
                predicted = sector_code(row.get('predicted_code', ''))
                historical.append(dict(id=ident, status='completed' if predicted else 'failure',
                                       choice=predicted or 'unknown', evidence_ids='[]', confidence='',
                                       probabilities='', packet_hash=fingerprint(packet),
                                       run_fingerprint='historical-exposed:' + digest))
    unique([r['packet'] for r in records])
    splits = grouped_splits(records, seed)
    contents = {
        'packets.jsonl': ''.join(canonical(r['packet']) + '\n' for r in records),
        'references.csv': csv_text([r['reference'] for r in records], REFERENCE_FIELDS),
        'splits.csv': csv_text(splits, ['id', 'group', 'split']),
    }
    if historical:
        contents['historical_predictions.csv'] = csv_text(historical, PREDICTION_FIELDS)
    metadata = {'schema': SCHEMA, 'seed': seed, 'sources': manifests, 'rows': len(records),
                'split_rule': 'employer name/key/family union; hash 60/20/20; exposed groups benchmark',
                'files': {name: hashlib.sha256(text.encode()).hexdigest()
                          for name, text in contents.items()}}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        bundle = Path(temporary) / 'bundle'
        bundle.mkdir()
        for name, text in contents.items():
            atomic_text(bundle / name, text)
        atomic_text(bundle / 'metadata.json', canonical(metadata) + '\n')
        bundle.rename(destination)
    return metadata


def load_bundle(directory, include_references=True):
    directory = Path(directory)
    metadata = json.loads((directory / 'metadata.json').read_text())
    if metadata['schema'] not in {SCHEMA, notice_evidence.RICH_SCHEMA}:
        raise ValueError('Bundle schema mismatch')
    for name, digest in metadata['files'].items():
        if Path(name).name != name or file_hash(directory / name) != digest:
            raise ValueError('Bundle hash mismatch')
    packets = [json.loads(line) for line in (directory / 'packets.jsonl').read_text().splitlines()]
    for packet in packets:
        if packet.get('schema') != metadata['schema']:
            raise ValueError('Packet/bundle schema mismatch')
        validate_packet(packet)
    references = read_csv(directory / 'references.csv') if include_references else []
    splits = read_csv(directory / 'splits.csv')
    if ((include_references and set(unique(packets)) != set(unique(references)))
            or set(unique(packets)) != set(unique(splits))):
        raise ValueError('Bundle IDs do not match')
    groups = {}
    for split in splits:
        if split['split'] not in {'dev', 'calibration', 'test', 'benchmark'}:
            raise ValueError('Invalid split')
        if groups.setdefault(split['group'], split['split']) != split['split']:
            raise ValueError('Group crosses splits')
    return packets, references, splits, metadata


def compatibility_export(source, predictions, destination, id_column='dedupe_key', *, bundle):
    """Join true IDs into a NEW CSV; never use historical employer IDs."""
    source, destination = Path(source), Path(destination)
    if destination.exists() or source.resolve() == destination.resolve() or 'enhanced' in destination.name:
        raise ValueError('Compatibility export must be new and cannot replace enhanced data')
    packets, _, _, metadata = load_bundle(bundle, include_references=False)
    source_digest = file_hash(source)
    if not any(s['sha256'] == source_digest and s['adapter'] != 'saved-test'
               for s in metadata['sources']):
        raise ValueError('Export source does not match a frozen reliable-ID bundle source')
    rows = read_csv(source)
    if file_hash(source) != source_digest:
        raise ValueError('Export source changed during read')
    ids, pred = unique(rows, id_column), unique(predictions)
    packet_map = unique(packets)
    if set(ids) - set(packet_map):
        raise ValueError('Export source IDs absent from bundle')
    for ident, prediction in pred.items():
        if ident not in packet_map or prediction.get('packet_hash') != fingerprint(packet_map[ident]):
            raise ValueError('Export prediction packet fingerprint mismatch')
        if not prediction.get('run_fingerprint'):
            raise ValueError('Export prediction requires run provenance')
        if prediction.get('status') not in {'completed', 'failure', 'invalid_response'}:
            raise ValueError('Invalid export prediction status')
        if prediction['status'] == 'completed' and prediction.get('choice') not in CHOICES:
            raise ValueError('Invalid export prediction choice')
    if set(pred) - set(ids):
        raise ValueError('Predictions have IDs absent from source')
    fields = list(rows[0]) if rows else []
    new_fields = ['classification_status', 'classification_choice', 'classification_unit',
                  'classification_evidence_ids', 'classification_version', 'classification_run_fingerprint',
                  'predicted_naics_code', 'predicted_naics_label']
    if set(new_fields) & set(fields):
        raise ValueError('Source already contains classification output columns')
    for row in rows:
        prediction = pred.get(row[id_column].strip(), {})
        choice = prediction.get('choice', 'unknown') if prediction.get('status') == 'completed' else 'unknown'
        row.update(classification_status=prediction.get('status', 'missing'),
                   classification_choice=choice, classification_unit='establishment',
                   classification_evidence_ids=prediction.get('evidence_ids', '[]'),
                   classification_version=SCHEMA,
                   classification_run_fingerprint=prediction.get('run_fingerprint', ''),
                   predicted_naics_code=choice if choice in NAICS_CODES else '',
                   predicted_naics_label=NAICS_CODES.get(choice, 'Unclassified'))
    atomic_text(destination, csv_text(rows, fields + new_fields))


def grouping(code, level):
    if code not in NAICS_CODES:
        return 'unknown'
    if level == 'NAICS':
        return code
    ces = get_ces_sector_from_label(NAICS_CODES[code])
    if level == 'CES':
        return ces
    return 'T' if ces in TRADABLE_SECTORS else 'NT' if ces in NONTRADABLE_SECTORS else 'unknown'


def evaluate(directory, prediction_path, selected=('benchmark', 'test')):
    """Retain all-row hard metrics; score valid forced vectors by pool and split."""
    if not selected or set(selected) - {'benchmark', 'test', 'calibration'}:
        raise ValueError('Evaluation excludes development; choose benchmark/test/calibration')
    packets, references, splits, metadata = load_bundle(directory)
    packet_map, predictions = unique(packets), unique(read_csv(prediction_path))
    if set(predictions) - set(packet_map):
        raise ValueError('Prediction IDs outside bundle')
    run_fingerprints = {p['run_fingerprint'] for p in predictions.values()
                        if p.get('run_fingerprint')}
    if len(run_fingerprints) > 1:
        raise ValueError('Mixed prediction run fingerprints')
    for ident, prediction in predictions.items():
        if prediction.get('packet_hash') != fingerprint(packet_map[ident]):
            raise ValueError('Prediction packet fingerprint mismatch')
        if prediction.get('status') not in {'completed', 'failure', 'invalid_response'}:
            raise ValueError('Invalid prediction status')
        if prediction['status'] == 'completed' and prediction.get('choice') not in CHOICES:
            raise ValueError('Invalid prediction choice')
    split_map = unique(splits)
    pools = defaultdict(list)
    excluded = defaultdict(int)
    for row in references:
        split = split_map[row['id']]['split']
        if split not in selected:
            continue
        if row['pool'] in {'ineligible', 'unlabelled'}:
            excluded[row['pool']] += 1
            continue
        pools[(row['pool'], split)].append(row)
    metrics, shares, probability_metrics, expected_shares, per_row_scores = [], [], [], [], []
    for (pool, split), rows in sorted(pools.items()):
        statuses = [predictions.get(r['id'], {}).get('status', 'missing') for r in rows]
        choices = [predictions.get(r['id'], {}).get('choice', 'unknown')
                   if s == 'completed' else 'unknown' for r, s in zip(rows, statuses)]
        weights = [float(r['workers']) if r['workers'] else 0 for r in rows]
        if any(not math.isfinite(w) or w < 0 for w in weights):
            raise ValueError('Invalid reference workers')
        for level in ('NAICS', 'CES', 'TNT'):
            actual = [grouping(r['naics'], level) for r in rows]
            predicted = [grouping(c, level) for c in choices]
            probability_metrics_row = probability_report(
                actual, [dict(predictions.get(r['id'], {}), id=r['id']) for r in rows], weights,
                NAICS_CODES, {code: grouping(code, level) for code in NAICS_CODES})
            probability_metrics_row['missing_workers'] = sum(not r['workers'] for r in rows)
            per_row_scores.extend(dict(pool=pool, split=split, level=level, **score)
                                  for score in probability_metrics_row.pop('per_row_scores'))
            expected_shares.extend(dict(pool=pool, split=split, level=level, **share)
                                   for share in probability_metrics_row.pop('expected_worker_shares'))
            probability_metrics.append(dict(pool=pool, split=split, level=level,
                                            **probability_metrics_row))
            classes = sorted((set(actual) | set(predicted)) - {'unknown'})
            f1s = []
            for category in classes:
                tp = sum(a == p == category for a, p in zip(actual, predicted))
                fp = sum(p == category and a != p for a, p in zip(actual, predicted))
                fn = sum(a == category and a != p for a, p in zip(actual, predicted))
                f1s.append(2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0)
            total_workers = sum(weights)
            metrics.append(dict(pool=pool, split=split, level=level, n=len(rows),
                                missing=statuses.count('missing'),
                                failures=sum(s in {'failure', 'invalid_response'} for s in statuses),
                                unknown=sum(c == 'unknown' and s == 'completed' for c, s in zip(choices, statuses)),
                                coverage=sum(p != 'unknown' for p in predicted) / len(rows),
                                accuracy=sum(a == p for a, p in zip(actual, predicted)) / len(rows),
                                macro_f1=sum(f1s) / len(f1s) if f1s else None,
                                workers=total_workers, missing_workers=sum(not r['workers'] for r in rows),
                                worker_accuracy=sum(w for a, p, w in zip(actual, predicted, weights) if a == p)
                                / total_workers if total_workers else None))
            for category in classes + ['unknown']:
                aw = sum(w for a, w in zip(actual, weights) if a == category)
                pw = sum(w for p, w in zip(predicted, weights) if p == category)
                shares.append(dict(pool=pool, split=split, level=level, category=category,
                                   actual_workers=aw, predicted_workers=pw,
                                   actual_share=aw / total_workers if total_workers else None,
                                   predicted_share=pw / total_workers if total_workers else None,
                                   share_bias=(pw - aw) / total_workers if total_workers else None))
    return {'metrics': metrics, 'worker_shares': shares,
            'probability_metrics': probability_metrics,
            'expected_worker_shares': expected_shares, 'per_row_scores': per_row_scores,
            'excluded': dict(excluded),
            'bundle_hash': fingerprint(metadata), 'predictions_sha256': file_hash(prediction_path),
            'splits': list(selected), 'probabilities_calibrated': False,
            'run_fingerprint': next(iter(run_fingerprints), None),
            'probability_diagnostics': 'Descriptive fixed 10-bin top-confidence reliability; no fitted calibration or class priors.',
            'employer_cluster_uncertainty': 'deferred'}
