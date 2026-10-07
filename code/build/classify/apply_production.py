"""Classify all frozen production notices with a durable single-attempt journal.

Python extends the existing request/parser/HTTP code. Inputs: rich prepared bundle,
explicit project/local budgets, optional verified reuse run/bundle or replay.
Outputs: SQLite WAL journal, periodic atomic predictions/receipts and summary.
Default dry run makes no network calls. Explicit --execute without --replay makes
PAID OpenRouter calls using OPENROUTER_API_KEY via the existing transport. Eight
HTTP workers maximum; one locked coordinator durably reserves before sending.
Unknown/ambiguous attempts retain reservations and are never automatically resent.
All notices are selected; labels stay outside requests. --max-requests is a total
new-attempt pacing ceiling that may increase on resume without changing identity.
Usage: .venv/bin/python code/build/classify/apply_production.py --bundle BUNDLE --output RUN [--execute --max-requests 100 --workers 8 --budget-usd 9.5 --project-budget-usd 10 --prior-spend-usd .172146246 --max-call-usd .0015]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import json
import classification_data as data
import classification_journal as journal
import llm_classify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--budget-usd', default='9.5')
    parser.add_argument('--project-budget-usd', default='10')
    parser.add_argument('--prior-spend-usd', default='.172146246')
    parser.add_argument('--max-call-usd', default='.0015')
    parser.add_argument('--max-requests', type=int, default=100)
    parser.add_argument('--model', default='typesafe/jev-1.13')
    parser.add_argument('--served-model', help='Exact expected provider version, frozen alongside request alias')
    parser.add_argument('--failure-threshold', type=int, default=10)
    parser.add_argument('--reset-rate-limit', action='store_true', help='Explicitly clear only a rate-limit halt after cooldown; pending notices only')
    parser.add_argument('--prompt-profile', choices=llm_classify.PROMPT_PROFILES, default='labels')
    parser.add_argument('--max-tokens', type=int, default=1200)
    parser.add_argument('--max-request-bytes', type=int, default=24000)
    parser.add_argument('--reuse-run')
    parser.add_argument('--reuse-bundle')
    parser.add_argument('--replay')
    parser.add_argument('--project-ledger', help='Explicit offline/dry-run test ledger; live execution cannot override the fixed project ledger')
    args = parser.parse_args()
    if args.replay and not args.execute:
        parser.error('--replay requires --execute')
    result = journal.run_production(data.resolve(args.bundle), data.resolve(args.output), execute=args.execute,
        workers=args.workers, budget_usd=args.budget_usd, project_budget_usd=args.project_budget_usd,
        prior_spend_usd=args.prior_spend_usd, max_call_usd=args.max_call_usd,
        max_requests=args.max_requests, model=args.model, prompt_profile=args.prompt_profile,
        served_model=args.served_model, failure_threshold=args.failure_threshold, reset_rate_limit=args.reset_rate_limit,
        max_tokens=args.max_tokens, max_request_bytes=args.max_request_bytes,
        reuse_run=data.resolve(args.reuse_run) if args.reuse_run else None,
        reuse_bundle=data.resolve(args.reuse_bundle) if args.reuse_bundle else None,
        replay=data.resolve(args.replay) if args.replay else None,
        project_ledger_path=data.resolve(args.project_ledger) if args.project_ledger else None)
    print(json.dumps(result, indent=2))
    if result['status'] == 'halted':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
