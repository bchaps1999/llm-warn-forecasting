"""Freeze masked packets, separated references and deterministic grouped splits.

Python extends the existing classifier. Inputs: CSV/CSV.gz warn-live, cleaned,
restored K&L or exposed sparse saved test predictions. Outputs: a NEW prepared
bundle with hashes, packets.jsonl, references.csv, splits.csv and metadata.json.
Sparse historical predictions stay explicitly exposed, with no reliable notice
link. --matched-bundle freezes full rich and paired test bundles using audited
K&L/warn-live matches and optional version-aligned raw evidence. No network, keys or paid calls.
Usage: .venv/bin/python code/build/classify/prepare_classification.py --source ADAPTER CSV ID_COLUMN --output BUNDLE
Use '-' as ID_COLUMN for adapter default; repeat --source for multiple inputs.
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import json
import classification_data as data
import classification_validation as validation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--matched-bundle')
    inputs.add_argument('--source', nargs=3, action='append',
                        metavar=('ADAPTER', 'CSV', 'ID_COLUMN'))
    parser.add_argument('--output', required=True)
    parser.add_argument('--seed', default='EXP-009')
    parser.add_argument('--raw-evidence')
    parser.add_argument('--exclude-bundle', action='append', default=[])
    parser.add_argument('--sample-size', type=int, default=100)
    args = parser.parse_args()
    if args.matched_bundle:
        if not args.exclude_bundle:
            parser.error('--matched-bundle requires --exclude-bundle for prior exposure')
        result = validation.prepare_matched(data.resolve(args.matched_bundle), data.resolve(args.output),
            raw_evidence=data.resolve(args.raw_evidence) if args.raw_evidence else None,
            exclude_bundles=[data.resolve(p) for p in args.exclude_bundle],
            sample_size=args.sample_size, seed=args.seed)
        print(json.dumps(result, indent=2))
        return
    if args.raw_evidence or args.exclude_bundle:
        parser.error('Raw evidence/exclusions require --matched-bundle')
    sources = [(adapter, data.resolve(path), '' if column == '-' else column)
               for adapter, path, column in args.source]
    print(json.dumps(data.prepare(sources, data.resolve(args.output), args.seed), indent=2))


if __name__ == '__main__':
    main()
