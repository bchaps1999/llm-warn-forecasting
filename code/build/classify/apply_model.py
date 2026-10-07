"""Classify frozen packets with typed Jev, chat JSON or an offline replay.

Python extends the existing classifier. Inputs: prepared bundle, explicit model
and limits; optional replay fixtures; optional source CSV for true-ID export.
Outputs: NEW run directory with keyed predictions.csv, atomic checkpoint.json
and receipts.jsonl; optional NEW compatibility CSV preserves source rows/workers.
Optional --prompt-profile definitions adds neutral sector descriptions without
changing evidence or labels. New predictions require 20 sector probabilities without abstention; historical
legacy contracts are restricted to offline replay. Default dry run makes no network calls. Default split is dev; choose benchmark
explicitly for exposed K&L or --split all for a production pass. --execute without --replay makes PAID
OpenRouter requests, reads OPENROUTER_API_KEY from environment/.env and requires
--budget-usd and --max-call-usd. The latter must conservatively bound every
attempt's cost, including retries/timeouts; provider billing is not capped by it.
Usage: .venv/bin/python code/build/classify/apply_model.py --bundle BUNDLE --output RUN [--execute --budget-usd N --max-call-usd N]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import json
import classification_data as data
import llm_classify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--backend', choices=['jev', 'chat'], default='jev')
    parser.add_argument('--model')
    parser.add_argument('--contract', choices=['probability', 'legacy'], default='probability',
                        help='Default mandatory sector probabilities; legacy only for historical replay')
    parser.add_argument('--prompt-profile', choices=llm_classify.PROMPT_PROFILES, default='labels',
                        help='Fixed sector criteria text; definitions is exploratory')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--budget-usd')
    parser.add_argument('--max-call-usd')
    parser.add_argument('--max-requests', type=int, default=100)
    parser.add_argument('--max-request-bytes', type=int, default=24000)
    parser.add_argument('--max-tokens', type=int, default=1200)
    parser.add_argument('--max-attempts', type=int, default=1)
    parser.add_argument('--replay')
    parser.add_argument('--split', action='append',
                        choices=['dev', 'calibration', 'test', 'benchmark', 'all'],
                        help='Repeat to select splits; default dev, explicit all for production')
    parser.add_argument('--export-source')
    parser.add_argument('--export-id-column', choices=['notice_id', 'dedupe_key'], default='notice_id')
    parser.add_argument('--export-output')
    args = parser.parse_args()
    if args.replay and not args.execute:
        parser.error('--replay requires --execute')
    if args.backend == 'chat' and not args.model:
        parser.error('--model required for chat')
    if bool(args.export_source) != bool(args.export_output):
        parser.error('--export-source and --export-output must be supplied together')
    if args.export_source and not args.execute:
        parser.error('Compatibility export requires completed execution or replay')
    result = llm_classify.run(
        data.resolve(args.bundle), data.resolve(args.output), backend=args.backend,
        model=args.model or 'typesafe/jev-1.13', execute=args.execute,
        budget_usd=args.budget_usd, max_call_usd=args.max_call_usd,
        max_requests=args.max_requests, max_request_bytes=args.max_request_bytes,
        max_tokens=args.max_tokens, max_attempts=args.max_attempts,
        replay=data.resolve(args.replay) if args.replay else None,
        selected=args.split or ('dev',), contract=args.contract,
        prompt_profile=args.prompt_profile)
    if args.export_source:
        data.compatibility_export(data.resolve(args.export_source),
                                  data.read_csv(data.resolve(args.output) / 'predictions.csv'),
                                  data.resolve(args.export_output), args.export_id_column,
                                  bundle=data.resolve(args.bundle))
    print(json.dumps(result, indent=2))
    if result.get('status') == 'halted':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
