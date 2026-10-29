"""Select notices needing classification after a warn-live refresh (DEC-028).

Inputs: the prepared bundle that was classified before, a full prepared bundle
for the new export, and the new frozen export CSV.gz. A notice is selected when
it is new, or when its evidence packet changed beyond the volatile register
metadata in VOLATILE_FIELDS. Outputs (NEW folder): selection.csv (every notice,
with its decision and changed fields), notices_to_classify.csv.gz (export rows
of selected notices, ready for prepare_classification.py) and summary.json.
No network, API keys or paid calls.
Usage: .venv/bin/python code/build/classify/select_refresh_notices.py --old-bundle OLD --new-bundle NEW --notices EXPORT.csv.gz --output NEW_DIR
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import json

import pandas as pd

import classification_data as data
import project

# Register bookkeeping that changes with re-collection, not with the notice's activity evidence.
VOLATILE_FIELDS = frozenset({'current_version', 'is_amended', 'is_temporary', 'timing_qc', 'source_status',
                             'notification_reference_date', 'notification_reference_date_basis'})


def packets(bundle):
    """Map packet ID to its notice evidence."""
    with open(bundle / 'packets.jsonl') as stream:
        rows = [json.loads(line) for line in stream]
    return {r['id']: r['evidence']['notice'] for r in rows}


def changed_fields(old, new):
    """List changed top-level fields and changed source fields (prefixed 'source:')."""
    changed = set()
    for key in set(old) | set(new):
        if key == 'source_fields':
            a, b = old.get(key, {}), new.get(key, {})
            changed |= {'source:' + f for f in set(a) | set(b) if a.get(f) != b.get(f)}
        elif old.get(key) != new.get(key):
            changed.add(key)
    return sorted(changed)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--old-bundle', required=True)
    parser.add_argument('--new-bundle', required=True)
    parser.add_argument('--notices', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    out = project.path(args.output)
    if out.exists():
        raise FileExistsError('Selection output must be new')
    old, new = packets(project.path(args.old_bundle)), packets(project.path(args.new_bundle))
    if set(old) - set(new):
        raise ValueError('Earlier notices are missing from the new bundle')
    rows = []
    for key, evidence in new.items():
        if key not in old:
            rows.append(dict(id=key, decision='new', changed_fields=''))
            continue
        fields = changed_fields(old[key], evidence)
        substantive = [f for f in fields if f not in VOLATILE_FIELDS]
        decision = 'evidence_changed' if substantive else ('metadata_changed' if fields else 'unchanged')
        rows.append(dict(id=key, decision=decision, changed_fields=';'.join(fields)))
    selection = pd.DataFrame(rows)
    chosen = set(selection.id[selection.decision.isin(['new', 'evidence_changed'])])
    notices = pd.read_csv(project.path(args.notices), dtype=str, keep_default_na=False)
    if set(notices.dedupe_key) != set(new):
        raise ValueError('Export and new bundle cover different notices')
    out.mkdir(parents=True)
    selection.to_csv(out / 'selection.csv', index=False)
    notices[notices.dedupe_key.isin(chosen)].to_csv(out / 'notices_to_classify.csv.gz', index=False)
    summary = dict(old_bundle=args.old_bundle, new_bundle=args.new_bundle, notices=args.notices,
                   notices_sha256=data.file_hash(project.path(args.notices)),
                   volatile_fields=sorted(VOLATILE_FIELDS), decisions=selection.decision.value_counts().to_dict(),
                   selected=len(chosen))
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
