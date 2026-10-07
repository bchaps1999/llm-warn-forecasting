"""Audit and clear a credit-only production halt after funding is restored.

Inputs: existing RUN, explicit human --funding-restored assertion and --reason.
Outputs: one durable SQLite recovery event and cleared halt/failure counter;
jobs, receipts, raw responses, reservations and charges are preserved. Python
extends the frozen production SQLite workflow without altering its runner.
Makes one free NETWORK GET to OpenRouter /api/v1/credits using OPENROUTER_API_KEY
from environment/.env; requires HTTP200 and a finite positive Decimal balance.
No PAID/model calls, retries or model sends. The project budget registry path
is fixed; original runner resumes only pending notices. Key/headers are never
persisted; the verified balance and result timestamp enter the recovery event.
Usage: .venv/bin/python code/build/classify/clear_credit_halt.py --run RUN --funding-restored --reason TEXT
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))

import argparse
import json
import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import requests
from dotenv import load_dotenv
import classification_recovery
import project


def checked_balance(key):
    """Free provider GET only; strict numeric JSON and Decimal subtraction."""
    if not isinstance(key, str) or not key.strip():
        raise ValueError('OPENROUTER_API_KEY is required for the credit check')
    try:
        response = requests.get('https://openrouter.ai/api/v1/credits',
                                headers={'Authorization': 'Bearer ' + key},
                                timeout=30, allow_redirects=False)
    except requests.RequestException:
        raise ValueError('Provider credit check unavailable; halt preserved') from None
    if response.status_code != 200:
        raise ValueError('Provider credit check requires HTTP200; halt preserved')
    try:
        result = json.loads(response.text, parse_float=Decimal, parse_int=Decimal)
        fields = result['data']
        credits, usage = fields['total_credits'], fields['total_usage']
        if any(not isinstance(value, Decimal) or not value.is_finite() or value < 0
               for value in (credits, usage)):
            raise ValueError('Invalid credit totals')
        available = credits - usage
        if not available.is_finite() or available <= 0:
            raise ValueError('Nonpositive balance')
    except (ValueError, TypeError, KeyError, InvalidOperation):
        raise ValueError('Provider credit check requires finite numeric totals and positive balance; halt preserved') from None
    return available, datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--funding-restored', action='store_true', required=True)
    parser.add_argument('--reason', required=True)
    args = parser.parse_args()
    load_dotenv(project.path('.env'))
    balance, checked_at = checked_balance(os.environ.get('OPENROUTER_API_KEY'))
    result = classification_recovery.clear_credit_halt(args.run, funding_restored=args.funding_restored,
        reason=args.reason, verified_balance_usd=balance, verified_balance_checked_at=checked_at)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
