"""Build separate probability-weighted and hard monthly sector worker totals.

Python extends existing classification. Inputs: frozen bundle, predictions CSV
and explicit date role. Outputs: NEW directory of sector totals, accounting and
manifest. Missing classification mass remains unallocated. No network/API keys
or paid calls. This does not certify source coverage or real-time availability.
Usage: .venv/bin/python code/build/classify/aggregate_classification.py --bundle BUNDLE --predictions CSV --date-field received_date --output NEW_DIR
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import classification_data as data
from classification_aggregation import aggregate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--predictions', required=True)
    parser.add_argument('--date-field', required=True, choices=['notice_date', 'received_date', 'effective_date'])
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(data.canonical(aggregate(data.resolve(args.bundle), data.resolve(args.predictions),
                                   data.resolve(args.output), args.date_field)))


if __name__ == '__main__':
    main()
