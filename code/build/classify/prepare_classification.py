"""Freeze masked packets, separated references and deterministic grouped splits.

Python extends the existing classifier. Inputs: CSV/CSV.gz warn-live, cleaned,
restored K&L or exposed sparse saved test predictions. Outputs: a NEW prepared
bundle with hashes, packets.jsonl, references.csv, splits.csv and metadata.json.
Sparse historical predictions stay explicitly exposed, with no reliable notice
link. --matched-bundle freezes full rich, all labelled benchmark rows and paired
samples using audited K&L/warn-live matches and optional aligned raw evidence.
--sampling-policy new-test (default) excludes prior employers; all-labelled
samples across partitions and flags prior exposure outside model evidence.
--source warn-live CSV - with --raw-evidence freezes every export notice using
the identical rich evidence adapter, with unlabelled references; no match filter.
No network, keys or paid calls.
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
    parser.add_argument('--sampling-policy', choices=('new-test', 'all-labelled'), default='new-test')
    args = parser.parse_args()
    if args.matched_bundle:
        if args.sampling_policy == 'new-test' and not args.exclude_bundle:
            parser.error('--matched-bundle requires --exclude-bundle for prior exposure')
        result = validation.prepare_matched(data.resolve(args.matched_bundle), data.resolve(args.output),
            raw_evidence=data.resolve(args.raw_evidence) if args.raw_evidence else None,
            exclude_bundles=[data.resolve(p) for p in args.exclude_bundle],
            sample_size=args.sample_size, seed=args.seed, sampling_policy=args.sampling_policy)
        print(json.dumps(result, indent=2))
        return
    if args.exclude_bundle or args.sampling_policy != 'new-test':
        parser.error('Exclusions/sampling policy require --matched-bundle')
    sources = [(adapter, data.resolve(path), '' if column == '-' else column)
               for adapter, path, column in args.source]
    if args.raw_evidence:
        if len(sources) != 1 or sources[0][0] != 'warn-live' or sources[0][2] not in {'', 'dedupe_key'}:
            parser.error('Production raw evidence requires one --source warn-live CSV - (or dedupe_key)')
        print(json.dumps(validation.prepare_warn_live(sources[0][1], data.resolve(args.output),
            raw_evidence=data.resolve(args.raw_evidence), seed=args.seed), indent=2))
        return
    print(json.dumps(data.prepare(sources, data.resolve(args.output), args.seed), indent=2))


if __name__ == '__main__':
    main()
