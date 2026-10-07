"""Freeze masked packets, separated references and deterministic grouped splits.

Python extends the existing classifier. Inputs: CSV/CSV.gz warn-live, cleaned,
restored K&L or exposed sparse saved test predictions. Outputs: a NEW prepared
bundle with hashes, packets.jsonl, references.csv, splits.csv and metadata.json.
Sparse historical predictions stay explicitly exposed, with no reliable notice
link. No network, keys or paid calls.
Usage: .venv/bin/python code/build/classify/prepare_classification.py --source ADAPTER CSV ID_COLUMN --output BUNDLE
Use '-' as ID_COLUMN for adapter default; repeat --source for multiple inputs.
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import json
import classification_data as data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', nargs=3, action='append', required=True,
                        metavar=('ADAPTER', 'CSV', 'ID_COLUMN'))
    parser.add_argument('--output', required=True)
    parser.add_argument('--seed', default='EXP-009')
    args = parser.parse_args()
    sources = [(adapter, data.resolve(path), '' if column == '-' else column)
               for adapter, path, column in args.source]
    print(json.dumps(data.prepare(sources, data.resolve(args.output), args.seed), indent=2))


if __name__ == '__main__':
    main()
