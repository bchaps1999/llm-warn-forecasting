"""Combine earlier and refreshed notice predictions into one complete table (DEC-028).

Inputs: the earlier complete predictions CSV, the refresh run's predictions CSV,
the refresh selection folder (selection.csv) and the full prepared bundle for the
current export. Selected notices take the refresh prediction, whose packet hash
must equal the current packet; all other notices keep the earlier prediction and
its original packet hash and run fingerprint. Outputs (NEW folder):
predictions.csv covering every current notice and manifest.json with counts and
input hashes. No network, API keys or paid calls.
Usage: .venv/bin/python code/build/classify/combine_predictions.py --base PRED.csv --refresh PRED.csv --selection DIR --bundle BUNDLE --output NEW_DIR
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import json

import pandas as pd

import classification_data as data
import project


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ('--base', '--refresh', '--selection', '--bundle', '--output'):
        parser.add_argument(name, required=True)
    args = parser.parse_args()
    out = project.path(args.output)
    if out.exists():
        raise FileExistsError('Combined output must be new')
    base = pd.read_csv(project.path(args.base), dtype=str, keep_default_na=False)
    refresh = pd.read_csv(project.path(args.refresh), dtype=str, keep_default_na=False)
    selection = pd.read_csv(project.path(args.selection) / 'selection.csv', dtype=str, keep_default_na=False)
    with open(project.path(args.bundle) / 'packets.jsonl') as stream:
        current = {r['id']: data.fingerprint(r) for r in map(json.loads, stream)}
    chosen = set(selection.id[selection.decision.isin(['new', 'evidence_changed'])])
    if set(selection.id) != set(current) or set(refresh.id) != chosen:
        raise ValueError('Refresh predictions must cover exactly the selected current notices')
    if set(base.columns) != set(refresh.columns) or base.id.duplicated().any() or refresh.id.duplicated().any():
        raise ValueError('Prediction tables differ in schema or repeat IDs')
    refresh = refresh[base.columns]
    kept = base[base.id.isin(set(current) - chosen)]
    if set(kept.id) != set(current) - chosen:
        raise ValueError('Earlier predictions do not cover every retained notice')
    if (refresh.packet_hash != refresh.id.map(current)).any():
        raise ValueError('Refresh packet hashes differ from the current bundle')
    combined = pd.concat([kept, refresh], ignore_index=True)
    combined = combined.set_index('id').loc[list(current)].reset_index()[base.columns]
    out.mkdir(parents=True)
    combined.to_csv(out / 'predictions.csv', index=False)
    manifest = dict(rows=len(combined), kept_from_base=len(kept), from_refresh=len(refresh),
                    status=combined.status.value_counts().to_dict(),
                    inputs={k: data.file_hash(project.path(v)) for k, v in
                            dict(base=args.base, refresh=args.refresh,
                                 selection=str(pathlib.Path(args.selection) / 'selection.csv'),
                                 bundle=str(pathlib.Path(args.bundle) / 'metadata.json')).items()},
                    output_sha256=data.file_hash(out / 'predictions.csv'))
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
