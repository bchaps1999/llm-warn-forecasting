"""Freeze matched validation or complete rich warn-live production packets.

Python extends the existing LLM preparation and grouped splits. Inputs: immutable
matching bundle, optional version-aligned raw evidence snapshot, prior exposure
bundles and a fixed label-blind seed/sample size/policy. Outputs: NEW full rich
bundle with historical partitions, all valid-reference rows as a public labelled
benchmark, paired sampled bundles, exposure CSVs and evidence provenance. The
default new-test policy excludes prior groups; all-labelled flags exposure and
samples across partitions. Labels and exposure never enter model packets.
No network, API keys or paid calls. No score/sector-based sampling or label repair.
Production inputs are frozen warn-live CSV/gzip and aligned raw evidence; all
dedupe-keyed rows remain, with unlabelled references and per-row provenance.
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
EXPOSURE_FIELDS = ['id', 'group', 'prior_exposure_checked', 'prior_exposed_employer', 'prior_exposed_group']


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


def rich_packet(row, extras):
    """Identical evidence construction for benchmark and production notice IDs."""
    raw, alignment = aligned_extra(row, extras)
    facts, provenance = evidence.rich_facts(row, raw)
    packet = dict(id=row['dedupe_key'], schema=evidence.RICH_SCHEMA, evidence={'notice': facts})
    data.validate_packet(packet)
    return packet, dict(raw_evidence_alignment=alignment, **provenance)


def prepare_warn_live(source, destination, *, raw_evidence, seed='EXP-019'):
    """Freeze every unique notice, no matching/analysis filter or employer reuse."""
    source, destination = data.resolve(source), data.resolve(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    digest = data.file_hash(source)
    rows = data.read_csv(source)
    if data.file_hash(source) != digest:
        raise ValueError('Source changed during read')
    data.unique(rows, 'dedupe_key')
    extras, extra_metadata = raw_snapshot(data.resolve(raw_evidence))
    records, provenance = [], []
    for ordinal, row in enumerate(rows, 1):
        packet, field_provenance = rich_packet(row, extras)
        facts = packet['evidence']['notice']
        reference = dict(id=packet['id'], source='warn-live', source_row=ordinal,
                         source_id=packet['id'], group='', pool='unlabelled', naics='',
                         naics_level='', naics_basis='', workers=facts.get('workers', ''))
        records.append(dict(packet=packet, reference=reference,
            employer_group=data.normalize_employer(facts['employer']),
            employer_key=row.get('employer_key', '').strip(), family='', exposed=False))
        provenance.append(dict(id=packet['id'], source_row=ordinal, **field_provenance))
    splits = data.grouped_splits(records, seed)
    coverage = Counter(k for r in records for k in r['packet']['evidence']['notice'])
    source_fields = Counter(k for r in records for k in r['packet']['evidence']['notice'].get('source_fields', {}))
    sources = [dict(adapter='warn-live', path=str(source), sha256=digest, rows=len(rows),
                    id_column='dedupe_key', exposed=False, sparse_input=False, reliable_notice_link=True),
               dict(adapter='aligned-raw-evidence', **extra_metadata)]
    summary = dict(split_rule='employer name/key union; hash 60/20/20; all notices retained; classify with split all',
        preparation='complete rich warn-live export; no K&L matching or analysis eligibility filter',
        reference_policy='All references unlabelled; exported industry/NAICS/SIC are never gold labels',
        raw_evidence_alignment=dict(Counter(p['raw_evidence_alignment'] for p in provenance)),
        field_coverage=dict(coverage), source_field_coverage=dict(source_fields),
        missing_fields={k: len(rows) - coverage[k] for k in (*evidence.FIELDS, 'employer', 'workers', 'source_fields')},
        unsupported_source_containers=dict(Counter(k for p in provenance for k in p['unsupported_source_containers'])),
        excluded_source_fields=dict(Counter(k for p in provenance for k in p['excluded_source_fields'])))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staging = Path(temp) / 'production'
        metadata = write_prepared(staging, records, splits, sources, seed, evidence.RICH_SCHEMA, summary)
        provenance_path = staging / 'evidence_provenance.jsonl'
        provenance_path.write_text(''.join(data.canonical(p) + '\n' for p in provenance))
        metadata['files'][provenance_path.name] = data.file_hash(provenance_path)
        (staging / 'metadata.json').write_text(data.canonical(metadata) + '\n')
        for frozen in sources:
            if data.file_hash(data.resolve(frozen['path'])) != frozen['sha256']:
                raise ValueError('Source changed before publication')
        matching.publish_new_directory(staging, destination)
    return metadata


def write_prepared(destination, records, splits, sources, seed, schema, extra_metadata=None, exposures=None):
    files = {
        'packets.jsonl': ''.join(data.canonical(r['packet']) + '\n' for r in records),
        'references.csv': data.csv_text([r['reference'] for r in records], data.REFERENCE_FIELDS),
        'splits.csv': data.csv_text(splits, ['id', 'group', 'split']),
    }
    if exposures is not None:
        files['exposure.csv'] = data.csv_text(exposures, EXPOSURE_FIELDS)
    metadata = dict(schema=schema, seed=seed, sources=sources, rows=len(records),
                    split_rule='employer name/key union; label-independent hash 60/20/20; public K&L references',
                    files={name: hashlib.sha256(text.encode()).hexdigest() for name, text in files.items()})
    metadata.update(extra_metadata or {})
    destination.mkdir()
    for name, text in files.items():
        (destination / name).write_text(text)
    (destination / 'metadata.json').write_text(data.canonical(metadata) + '\n')
    return metadata


def prepare_matched(matches, destination, *, raw_evidence=None, exclude_bundles=(), sample_size=100,
                    seed='EXP-016', sampling_policy='new-test'):
    """Select one valid-reference notice/group under an explicit exposure policy."""
    if destination.exists():
        raise FileExistsError(destination)
    if type(sample_size) is not int or sample_size <= 0:
        raise ValueError('Positive sample size required')
    if sampling_policy not in {'new-test', 'all-labelled'}:
        raise ValueError('Sampling policy must be new-test or all-labelled')
    if sampling_policy == 'new-test' and not exclude_bundles:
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
        packet, field_provenance = rich_packet(row, extras)
        statuses[field_provenance['raw_evidence_alignment']] += 1
        facts = packet['evidence']['notice']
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
                               **field_provenance))
    data.unique([r['packet'] for r in records])
    splits = data.grouped_splits(records, seed)
    split_map = data.unique(splits)
    prior_groups = {split_map[r['packet']['id']]['group'] for r in records if r['employer_group'] in prior_names}
    exposures = [dict(id=r['packet']['id'], group=split_map[r['packet']['id']]['group'],
                      prior_exposure_checked=bool(exclude_bundles),
                      prior_exposed_employer=r['employer_group'] in prior_names,
                      prior_exposed_group=split_map[r['packet']['id']]['group'] in prior_groups) for r in records]
    exposure_map = data.unique(exposures)
    labelled = [r for r in records if r['reference']['pool'] == 'kl_matched']
    labelled_ids = {r['packet']['id'] for r in labelled}
    benchmark_splits = [dict(s, split='benchmark') for s in splits
                        if s['id'] in labelled_ids]
    candidates = {}
    for record in records:
        ident = record['packet']['id']; split = split_map[ident]
        if record['reference']['pool'] != 'kl_matched':
            continue
        if sampling_policy == 'new-test' and (split['split'] != 'test' or split['group'] in prior_groups):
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
                   eligible_new_test_groups=len({s['group'] for s in splits if s['split'] == 'test'
                       and s['group'] not in prior_groups and s['id'] in labelled_ids}),
                   eligible_groups=len(candidates),
                   excluded_prior_groups=len(prior_groups) if sampling_policy == 'new-test' else 0,
                   sampling_policy=sampling_policy, prior_exposure_checked=bool(exclude_bundles),
                   prior_exposed_groups=len(prior_groups),
                   prior_exposed_rows=sum(e['prior_exposed_group'] for e in exposures),
                   selected_prior_exposed_rows=sum(exposure_map[i]['prior_exposed_group'] for i in selected_ids),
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
                   selection_rule=('test partition, exclude prior employer groups, one label-valid notice/group; fixed hash rank'
                       if sampling_policy == 'new-test' else
                       'all partitions, retain prior groups with exposure flags, one label-valid notice/group; fixed hash rank'),
                   generalization=('new pilot employers under public K&L benchmark; matched/source-information selection; retrospective evidence'
                       if sampling_policy == 'new-test' else
                       'public K&L benchmark with prior exposure flags; no holdout claim; matched/source-information selection; retrospective evidence'))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        staging = Path(temp) / 'validation'; staging.mkdir()
        exposure_metadata = dict(prior_exposure_checked=bool(exclude_bundles), prior_exposure_sources=prior_sources,
                                 exposure_rule='Prior employer names; propagate to current employer/key union groups. Flags are outside model evidence.')
        write_prepared(staging / 'full', records, splits, sources, seed, evidence.RICH_SCHEMA,
                       exposure_metadata, exposures)
        write_prepared(staging / 'labelled', labelled, benchmark_splits, sources, seed, evidence.RICH_SCHEMA,
                       dict(exposure_metadata, split_rule='All valid K&L references; benchmark split; no holdout claim',
                            interpretation='Public K&L benchmark; prior exposure flagged, not excluded; no holdout claim'),
                       [exposure_map[r['packet']['id']] for r in labelled])
        trial_splits = [s for s in splits if s['id'] in selected_ids]
        if sampling_policy == 'all-labelled':
            trial_splits = [dict(s, split='benchmark') for s in trial_splits]
        trial_metadata = dict(exposure_metadata, selection=summary)
        if sampling_policy == 'all-labelled':
            trial_metadata['split_rule'] = 'Sampled employer groups across all partitions; public benchmark; no holdout claim'
        trial_exposures = [exposure_map[r['packet']['id']] for r in selected]
        write_prepared(staging / 'trial_rich', selected, trial_splits, sources, seed, evidence.RICH_SCHEMA,
                       trial_metadata, trial_exposures)
        sparse = [dict(r, packet=data.masked_packet({'employer': r['packet']['evidence']['notice']['employer'],
                         'workers': r['packet']['evidence']['notice'].get('workers', '')}, r['packet']['id'])) for r in selected]
        write_prepared(staging / 'trial_sparse', sparse, trial_splits, sources, seed, data.SCHEMA,
                       trial_metadata, trial_exposures)
        (staging / 'evidence_provenance.jsonl').write_text(''.join(data.canonical(r) + '\n' for r in provenance))
        (staging / 'selection.json').write_text(data.canonical(summary) + '\n')
        matching.publish_new_directory(staging, destination)
    return summary
