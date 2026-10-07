"""Allocate notice workers to hard and expected monthly sector totals.

Python extends the existing classification pipeline. Inputs: frozen bundle,
keyed predictions and one explicit notice/received/effective date role. Outputs:
NEW sector_totals.csv, accounting.csv and provenance manifest. Missing dates,
states, workers and invalid predictions are counted, never inferred as zeros.
This descriptive build does not establish real-time availability or coverage.
No network, API keys or paid calls; historical aggregates remain separate.
"""

import math
import csv
import gzip
import hashlib
import io
import shutil
import tempfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import classification_data as data
from classification_scores import validate_distribution
from notice_matching import publish_new_directory


def aggregate(directory, prediction_path, output, date_field):
    """Publish into a fresh destination, with all missing worker mass explicit."""
    if date_field not in {'notice_date', 'received_date', 'effective_date'}:
        raise ValueError('Choose one explicit date role')
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    packets, _, _, metadata = data.load_bundle(directory, include_references=False)
    snapshot = Path(prediction_path).read_bytes()
    prediction_hash = hashlib.sha256(snapshot).hexdigest()
    decoded = gzip.decompress(snapshot) if str(prediction_path).endswith('.gz') else snapshot
    reader = csv.DictReader(io.StringIO(decoded.decode('utf-8-sig'), newline=''))
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError('Prediction CSV requires unique columns')
    parsed = list(reader)
    if any(None in row or any(v is None for v in row.values()) for row in parsed):
        raise ValueError('Malformed prediction CSV')
    predictions = data.unique(parsed)
    packet_map = data.unique(packets)
    if set(predictions) - set(packet_map):
        raise ValueError('Prediction outside bundle')
    run_ids = {p.get('run_fingerprint') for p in predictions.values() if p.get('run_fingerprint')}
    if len(run_ids) > 1:
        raise ValueError('Mixed prediction runs')
    totals = defaultdict(lambda: dict.fromkeys(data.NAICS_CODES, 0.))
    hard = defaultdict(lambda: dict.fromkeys(data.NAICS_CODES, 0.))
    accounts = defaultdict(lambda: Counter(rows=0, known_workers=0., allocated_workers=0.,
                                          unallocated_workers=0., missing_worker_rows=0))
    exclusions = Counter()
    numerical_normalizations = 0
    for packet in packets:
        facts = packet['evidence']['notice']
        prediction = predictions.get(packet['id'], {})
        if prediction and prediction.get('packet_hash') != data.fingerprint(packet):
            raise ValueError('Prediction packet hash mismatch')
        raw_date = facts.get(date_field)
        state = facts.get('state', '')
        month = date.fromisoformat(raw_date).strftime('%Y-%m') if raw_date else 'UNKNOWN'
        state = state or 'UNKNOWN'
        key = (state, month)
        account = accounts[key]
        account['rows'] += 1
        workers = facts.get('workers')
        if workers is None:
            account['missing_worker_rows'] += 1
            exclusions['missing_workers'] += 1
            continue
        if isinstance(workers, bool) or not math.isfinite(workers) or workers < 0:
            raise ValueError('Invalid workers')
        account['known_workers'] += workers
        reason = None
        if month == 'UNKNOWN' or state == 'UNKNOWN':
            reason = 'missing_date_or_state'
        elif prediction.get('status') != 'completed':
            reason = prediction.get('status', 'missing_prediction')
        elif prediction.get('prediction_contract') != 'probability':
            reason = 'non_probability_contract'
        else:
            try:
                probs = validate_distribution(prediction.get('probabilities'), data.NAICS_CODES,
                                              prediction.get('choice', ''))
            except ValueError:
                reason = 'invalid_probabilities'
        if reason:
            exclusions[reason] += 1
            account['unallocated_workers'] += workers
            continue
        mass = math.fsum(probs.values())
        if mass != 1:
            numerical_normalizations += 1
            probs = {code: probability / mass for code, probability in probs.items()}
        account['allocated_workers'] += workers
        for code, probability in probs.items():
            totals[key][code] += workers * probability
        hard[key][prediction['choice']] += workers
    rows, accounting = [], []
    for (state, month), account in sorted(accounts.items()):
        key = state, month
        allocated = account['allocated_workers']
        if not math.isclose(sum(totals[key].values()), allocated, abs_tol=1e-7, rel_tol=1e-10):
            raise ValueError('Expected worker allocation does not conserve mass')
        if not math.isclose(account['known_workers'], allocated + account['unallocated_workers']):
            raise ValueError('Accounting does not conserve mass')
        accounting.append(dict(state=state, month=month, date_field=date_field, **account))
        if month != 'UNKNOWN' and state != 'UNKNOWN':
            for code in data.NAICS_CODES:
                rows.append(dict(state=state, month=month, sector=code,
                                 expected_workers=totals[key][code], hard_workers=hard[key][code]))
    manifest = dict(bundle_hash=data.fingerprint(metadata), predictions_sha256=prediction_hash,
                    date_field=date_field, run_fingerprints=sorted(run_ids), exclusions=dict(exclusions),
                    probabilities_calibrated=False,
                    numerical_normalizations=numerical_normalizations,
                    numerical_policy='Normalize only vectors already valid within 1e-6 floating-point simplex tolerance before allocation.',
                    implementation_sha256=data.file_hash(__file__),
                    interpretation='Descriptive classification allocation; accounting zeros do not certify source coverage.')
    # Reuse the tested no-replace publisher; never expose an incomplete bundle.
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.' + output.name + '-', dir=output.parent))
    try:
        data.atomic_text(staging / 'sector_totals.csv', data.csv_text(rows,
                         ['state', 'month', 'sector', 'expected_workers', 'hard_workers']))
        data.atomic_text(staging / 'accounting.csv', data.csv_text(accounting,
                         ['state', 'month', 'date_field', 'rows', 'known_workers', 'allocated_workers',
                          'unallocated_workers', 'missing_worker_rows']))
        manifest['output_sha256'] = {p.name: data.file_hash(p) for p in staging.iterdir()}
        data.atomic_text(staging / 'manifest.json', data.canonical(manifest) + '\n')
        publish_new_directory(staging, output)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return manifest
