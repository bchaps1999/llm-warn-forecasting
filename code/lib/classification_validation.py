"""Freeze paired realistic/sparse validation from corroborated notice matches.

Python extends the existing LLM preparation and grouped splits. Inputs: immutable
matching bundle, optional version-aligned raw evidence snapshot, prior exposure
bundles and a fixed label-blind seed/sample size. Outputs: NEW full rich bundle,
paired test bundles, selection and evidence provenance. K&L labels are separate.
No network, API keys or paid calls. No score/sector-based sampling or label repair.
"""

import gzip
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path

import classification_data as data
import notice_evidence as evidence
import notice_matching as matching

CORE_FIELDS = ('state', 'employer_name', 'employees_affected', 'notice_date', 'effective_date', 'current_version')


def checked_files(directory):
    manifest = json.loads((directory / 'manifest.json').read_text())
    for name, digest in manifest['output_sha256'].items():
        if Path(name).name != name or data.file_hash(directory / name) != digest:
            raise ValueError('Matching bundle hash mismatch')
    if not all(name in manifest['output_sha256'] for name in ('adopted_pairs.csv', 'adopted_notices.csv', 'references.csv')):
        raise ValueError('Corroborated adoption files required')
    return manifest


def raw_snapshot(path):
    if path is None:
        return {}, None
    snapshot = path.read_bytes()
    raw = gzip.decompress(snapshot) if str(path).endswith('.gz') else snapshot
    payload = json.loads(raw)
    rows = data.unique(payload['records'], 'dedupe_key')
    return rows, dict(path=str(path), sha256=hashlib.sha256(snapshot).hexdigest(),
                      metadata=payload.get('metadata', {}), rows=len(rows))


def aligned_extra(row, extras):
    candidate = extras.get(row['dedupe_key'])
    if not candidate:
        return None, 'absent'
    left = {key: str(row.get(key) or '').strip() for key in CORE_FIELDS}
    right = {key: str(candidate['core_fields'].get(key) or '').strip() for key in CORE_FIELDS}
    if left != right:
        return None, 'core_or_version_conflict'
    return candidate.get('raw_extra'), 'aligned'


def write_prepared(destination, records, splits, sources, seed, schema, extra_metadata=None):
    files = {
        'packets.jsonl': ''.join(data.canonical(r['packet']) + '\n' for r in records),
        'references.csv': data.csv_text([r['reference'] for r in records], data.REFERENCE_FIELDS),
        'splits.csv': data.csv_text(splits, ['id', 'group', 'split']),
    }
    metadata = dict(schema=schema, seed=seed, sources=sources, rows=len(records),
                    split_rule='employer name/key union; label-independent hash 60/20/20; public K&L references',
                    files={name: hashlib.sha256(text.encode()).hexdigest() for name, text in files.items()},
                    **(extra_metadata or {}))
    destination.mkdir()
    for name, text in files.items():
        (destination / name).write_text(text)
    (destination / 'metadata.json').write_text(data.canonical(metadata) + '\n')
    return metadata


def prepare_matched(matches, destination, *, raw_evidence=None, exclude_bundles=(), sample_size=100, seed='EXP-016'):
    """Match decisions precede references; select one notice per new test group."""
    if destination.exists():
        raise FileExistsError(destination)
    if type(sample_size) is not int or sample_size <= 0:
        raise ValueError('Positive sample size required')
    if not exclude_bundles:
        raise ValueError('Prior exposure bundle required for new test-group validation')
    manifest = checked_files(matches)
    pairs = data.unique(data.read_csv(matches / 'adopted_pairs.csv'), 'pair_id')
    rows = data.unique(data.read_csv(matches / 'adopted_notices.csv'), 'pair_id')
    if pairs.keys() != rows.keys():
        raise ValueError('Adopted notice/pair mismatch')
    if len({p['kl_row_id'] for p in pairs.values()}) != len(pairs) or len({r['dedupe_key'] for r in rows.values()}) != len(rows):
        raise ValueError('Adopted pairs must be one-to-one')
    references = data.unique([r for r in data.read_csv(matches / 'references.csv')
                              if r['reference_field'] == 'naics_2digit'], 'kl_row_id')
    extras, extra_metadata = raw_snapshot(raw_evidence)
    prior_names, prior_sources = set(), []
    for path in exclude_bundles:
        packets, _, _, metadata = data.load_bundle(path, include_references=False)
        prior_names.update(data.normalize_employer(p['evidence']['notice']['employer']) for p in packets)
        prior_sources.append(dict(path=str(path), metadata_sha256=data.file_hash(path / 'metadata.json'), rows=len(packets)))
    records, provenance, statuses = [], [], Counter()
    for ident, row in sorted(rows.items()):
        pair = pairs[ident]
        if pair.get('accepted') not in {'True', 'true', '1'} or pair.get('tier') != 'corroborated_exact_dates':
            raise ValueError('Non-corroborated adoption')
        if pair['kl_row_id'] != row['kl_row_id'] or pair['dedupe_key'] != row['dedupe_key']:
            raise ValueError('Adopted identity disagreement')
        raw, alignment = aligned_extra(row, extras)
        statuses[alignment] += 1
        facts, field_provenance = evidence.rich_facts(row, raw)
        packet = dict(id=row['dedupe_key'], schema=evidence.RICH_SCHEMA, evidence={'notice': facts})
        data.validate_packet(packet)
        ref = references.get(pair['kl_row_id'], {})
        code = data.sector_code(ref.get('code', '')) if ref.get('code_status') == 'valid' else ''
        employer = data.normalize_employer(facts['employer'])
        reference = dict(id=packet['id'], source='kl_matched_warn_live', source_row=row.get('row_ordinal', ''),
                         source_id=pair['kl_row_id'], group='', pool='kl_matched' if code else 'unlabelled',
                         naics=code, naics_level='KL benchmark reference', naics_basis='K&L naics_2digit',
                         workers=facts.get('workers', ''))
        records.append(dict(packet=packet, reference=reference, employer_group=employer,
                            employer_key=row.get('employer_key', '').strip(), family='', exposed=False))
        provenance.append(dict(id=packet['id'], pair_id=ident, kl_row_id=pair['kl_row_id'], tier=pair['tier'],
                               raw_evidence_alignment=alignment, **field_provenance))
    data.unique([r['packet'] for r in records])
    splits = data.grouped_splits(records, seed)
    split_map = data.unique(splits)
    prior_groups = {split_map[r['packet']['id']]['group'] for r in records if r['employer_group'] in prior_names}
    candidates = {}
    for record in records:
        ident = record['packet']['id']; split = split_map[ident]
        if split['split'] != 'test' or split['group'] in prior_groups or record['reference']['pool'] != 'kl_matched':
            continue
        rank = data.fingerprint([seed, ident])
        if split['group'] not in candidates or rank < candidates[split['group']][0]:
            candidates[split['group']] = rank, record
    selected = [r for _, r in sorted(candidates.values(), key=lambda v: v[0])[:sample_size]]
    selected_ids = {r['packet']['id'] for r in selected}
    sources = [dict(adapter='corroborated-kl-warn-live', path=str(matches),
                    manifest_sha256=data.file_hash(matches / 'manifest.json'), matching_schema=manifest['schema'])]
    if extra_metadata:
        sources.append(dict(adapter='aligned-raw-evidence', **extra_metadata))
    summary = dict(full_rows=len(records), labelled_rows=sum(r['reference']['pool'] == 'kl_matched' for r in records),
                   partition_counts=dict(Counter(s['split'] for s in splits)),
                   eligible_new_test_groups=len(candidates), excluded_prior_groups=len(prior_groups),
                   prior_exposure_sources=prior_sources, requested_sample_size=sample_size, selected_n=len(selected),
                   raw_evidence_alignment=dict(statuses),
                   field_coverage=dict(Counter(k for r in records for k in r['packet']['evidence']['notice'])),
                   selected_field_coverage=dict(Counter(k for r in selected for k in r['packet']['evidence']['notice'])),
                   unsupported_source_containers=dict(Counter(k for p in provenance for k in p['unsupported_source_containers'])),
                   selected_states=dict(Counter(r['packet']['evidence']['notice'].get('state', '') for r in selected)),
                   selected_years=dict(Counter(r['packet']['evidence']['notice'].get('notice_date', '')[:4] for r in selected)),
                   selected_source_industry_n=sum(any(evidence.key_name(k.split(':',1)[1]).startswith('industry')
                       for k in r['packet']['evidence']['notice'].get('source_fields', {})) for r in selected),
                   seed=seed, labels_used_for_sampling='validity only; never sector value or prediction',
                   selection_rule='test partition, exclude prior employer groups, one label-valid notice/group; fixed hash rank',
                   generalization='new pilot employers under public K&L benchmark; matched/source-information selection; retrospective evidence')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staging = Path(temp) / 'validation'; staging.mkdir()
        write_prepared(staging / 'full', records, splits, sources, seed, evidence.RICH_SCHEMA)
        trial_splits = [s for s in splits if s['id'] in selected_ids]
        write_prepared(staging / 'trial_rich', selected, trial_splits, sources, seed, evidence.RICH_SCHEMA, {'selection': summary})
        sparse = [dict(r, packet=data.masked_packet({'employer': r['packet']['evidence']['notice']['employer'],
                         'workers': r['packet']['evidence']['notice'].get('workers', '')}, r['packet']['id'])) for r in selected]
        write_prepared(staging / 'trial_sparse', sparse, trial_splits, sources, seed, data.SCHEMA, {'selection': summary})
        (staging / 'evidence_provenance.jsonl').write_text(''.join(data.canonical(r) + '\n' for r in provenance))
        (staging / 'selection.json').write_text(data.canonical(summary) + '\n')
        matching.publish_new_directory(staging, destination)
    return summary
