"""Recover confirmed credit declines or explicitly reviewed gateway failures once.

Python extends the existing classification pipeline. Inputs: finished production
run and original source bundle. Outputs: NEW local reservation, exact subset
bundles, per-notice receipts, lineage and complete merged predictions. Default
is offline preparation; --execute makes PAID OpenRouter calls using
OPENROUTER_API_KEY, retains original failure caps and enforces the project budget.
Refuses existing outputs and holds the fixed project/run locks throughout.
Usage: .venv/bin/python code/build/classify/recover_credit_declines.py --run RUN --bundle BUNDLE --output NEW_DIR [--execute]
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import classification_retry


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('run','bundle','output'): parser.add_argument('--'+name,required=True)
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--expected-failures',type=int,default=18)
    parser.add_argument('--gateway-failure-id',action='append',default=[],help='Explicitly reviewed HTTP502 notice ID; original cost cap retained')
    args=parser.parse_args()
    print(json.dumps(classification_retry.recover_declines(args.run,args.bundle,args.output,
        execute=args.execute,expected_failures=args.expected_failures,gateway_failure_ids=args.gateway_failure_id),indent=2))


if __name__=='__main__': main()
