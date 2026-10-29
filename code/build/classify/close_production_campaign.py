"""Close a finished production campaign in the project budget ledger.

Appends a closure with the reconciled cumulative project total (known costs plus
retained unknown caps) to output/tables/classification/.production_budget.json.
A later campaign can register only with exactly that total as its prior spend.
Inputs: campaign identity, cumulative USD and an evidence path or note. Output:
the updated ledger. No network, API keys or paid calls.
Usage: .venv/bin/python code/build/classify/close_production_campaign.py --identity ID --cumulative-usd 5.162167566 --evidence PATH
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import json

import classification_journal as journal
import project


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--identity', required=True)
    parser.add_argument('--cumulative-usd', required=True)
    parser.add_argument('--evidence', required=True)
    args = parser.parse_args()
    ledger = project.output('tables', 'classification', '.production_budget.json')
    closure = journal.close_campaign(ledger, args.identity, args.cumulative_usd, args.evidence)
    print(json.dumps(closure, indent=2))


if __name__ == '__main__':
    main()
