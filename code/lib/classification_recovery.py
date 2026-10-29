"""Clear only an audited production credit halt after explicit funding assertion.

Python extends the existing SQLite production journal. Inputs: an existing run,
fixed project allocation, human funding-restored assertion, verified positive
provider balance/check timestamp and reason. Outputs:
one transaction clearing halt/counter and appending a durable metadata event.
Jobs, responses, receipts, charges and caps are never updated. No network, API
keys, paid calls, retries or sends. Optional registry paths are for offline tests;
the CLI always uses the fixed project registry. Code commit is read locally.
"""

import fcntl
import json
import re
import sqlite3
import subprocess
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal

import classification_journal as journal
import project


@contextmanager
def _lock(path):
    # Existing files only: recovery must not create a new campaign or run.
    with path.open('rb') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f'Production lock is held: {path.name}') from exc
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def _schema(db):
    expected = {
        'meta': {'key': 'TEXT', 'value': 'TEXT'},
        'jobs': {'ordinal': 'INTEGER', 'id': 'TEXT', 'packet': 'TEXT',
                 'packet_hash': 'TEXT', 'request': 'TEXT', 'request_hash': 'TEXT',
                 'status': 'TEXT', 'accounted': 'INTEGER', 'prediction': 'TEXT',
                 'receipt': 'TEXT', 'response': 'TEXT'}}
    for table, columns in expected.items():
        found = db.execute(f'PRAGMA table_info({table})').fetchall()
        if {row[1]: row[2] for row in found} != columns:
            raise ValueError('Production journal schema mismatch')
        primary = [row[1] for row in found if row[5]]
        if primary != (['key'] if table == 'meta' else ['ordinal']):
            raise ValueError('Production journal schema mismatch')


def _meta(db, key):
    row = db.execute('SELECT value FROM meta WHERE key=?', (key,)).fetchone()
    if row is None:
        raise ValueError(f'Missing journal metadata: {key}')
    return json.loads(row[0])


def _put(db, key, value):
    db.execute('INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)',
               (key, json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)))


def _credit_failure(raw):
    try:
        event = json.loads(raw)
        if not isinstance(event, dict) or type(event.get('http_status')) is not int or event['http_status'] != 402:
            return False
        response = event.get('response')
        # Transport saves either the response text or a parsed replay object.
        if isinstance(response, str):
            response = json.loads(response)
        if not isinstance(response, dict):
            return False
        error = response.get('error')
        # Compatibility with a wrapper placing provider JSON in response.error.
        # Actual live response is the outer JSON string decoded above.
        # Require nested error.message; arbitrary text is not credit proof.
        if isinstance(error, str):
            envelope = json.loads(error)
            error = envelope.get('error') if isinstance(envelope, dict) else None
        message = error.get('message') if isinstance(error, dict) else None
        metadata = error.get('metadata') if isinstance(error, dict) else None
        return (isinstance(message, str) and 'insufficient credits' in message.casefold()
                and isinstance(metadata, dict) and metadata.get('limit_source') == 'openrouter_credits')
    except (ValueError, TypeError):
        return False


def clear_credit_halt(run, *, funding_restored=False, reason='', code_commit=None,
                      project_ledger_path=None, verified_balance_usd=None,
                      verified_balance_checked_at=None):
    """Offline clearance only; failed jobs stay failed and only pending can resume.

    Require all failed events to be HTTP402 with an Insufficient credits error
    and error.metadata.limit_source exactly openrouter_credits,
    no ambiguous/in-flight/schema failures, and a consecutive-failure halt.
    Both coordinator locks remain held through validation and FULL commit.
    Never infer funding from a provider call or retry a request.
    """
    if funding_restored is not True:
        raise ValueError('Explicit funding-restored assertion required')
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError('A nonempty recovery reason is required')
    if (not isinstance(verified_balance_usd, Decimal) or not verified_balance_usd.is_finite()
            or verified_balance_usd <= 0):
        raise ValueError('Verified positive provider balance is required')
    try:
        checked_at = datetime.fromisoformat(verified_balance_checked_at)
        if checked_at.tzinfo is None or checked_at.utcoffset() is None:
            raise ValueError('Timezone required')
    except (ValueError, TypeError):
        raise ValueError('Verified balance check timestamp is required') from None
    run = project.path(run).resolve()
    ledger = (project.path(project_ledger_path) if project_ledger_path is not None else
              project.output('tables', 'classification', '.production_budget.json')).resolve()
    if code_commit is None:
        code_commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=project.root(), text=True).strip()
    if not isinstance(code_commit, str) or not re.fullmatch(r'[0-9a-f]{40}', code_commit):
        raise ValueError('A full code commit SHA is required')
    with _lock(ledger.with_suffix('.lock')), _lock(run / '.production.lock'):
        registration = json.loads(ledger.read_text())
        db = sqlite3.connect((run / 'journal.sqlite3').as_uri() + '?mode=rw', uri=True, timeout=0)
        try:
            db.execute('PRAGMA synchronous=FULL')
            if db.execute('PRAGMA journal_mode').fetchone()[0] != 'wal':
                raise ValueError('Production journal schema requires WAL mode')
            db.execute('BEGIN IMMEDIATE')
            _schema(db)
            config = _meta(db, 'config'); identity = _meta(db, 'identity')
            if not isinstance(config, dict) or not isinstance(identity, str) or not identity:
                raise ValueError('Invalid frozen journal identity/config')
            budget_keys = ['project_budget_nanos', 'prior_nanos', 'budget_nanos', 'max_call_nanos']
            if any(type(config.get(k)) is not int or config[k] < 0 for k in budget_keys):
                raise ValueError('Invalid frozen accounting config')
            expected = dict(schema='warn-production-project-allocation-v1', identity=identity,
                            destination=str(run), **{k: config[k] for k in budget_keys[:3]})
            try:
                registered = journal.open_campaign(registration, identity)
            except ValueError as exc:
                raise ValueError(f'Registered run path/identity/accounting mismatch: {exc}') from None
            if registered != expected:
                raise ValueError('Registered run path/identity/accounting mismatch')
            if _meta(db, 'halt') != 'consecutive_failure_threshold':
                raise ValueError('Only a consecutive_failure_threshold credit halt may be cleared')
            consecutive = _meta(db, 'consecutive_failures'); threshold = config.get('failure_threshold')
            if type(threshold) is not int or threshold <= 0 or type(consecutive) is not int or consecutive < threshold:
                raise ValueError('Invalid consecutive failure counter/threshold')
            unknown = db.execute("SELECT count(*) FROM jobs WHERE status NOT IN ('pending','completed','reused','failure')").fetchone()[0]
            if unknown:
                raise ValueError('Ambiguous/in-flight/non-credit failure jobs prevent recovery')
            failure_count = 0
            for response, in db.execute("SELECT response FROM jobs WHERE status='failure'"):
                failure_count += 1
                if not _credit_failure(response):
                    raise ValueError('All failed events must be HTTP402 Insufficient credits')
            if failure_count < consecutive:
                raise ValueError('Failure count disagrees with consecutive counter')
            used = _meta(db, 'local_nanos')
            total, negative = db.execute('SELECT coalesce(sum(accounted),0),coalesce(sum(accounted<0),0) FROM jobs').fetchone()
            if type(used) is not int or used != total or negative:
                raise ValueError('Journal accounting mismatch')
            old_events = db.execute("SELECT value FROM meta WHERE key='credit_recovery_events'").fetchone()
            events = json.loads(old_events[0]) if old_events else []
            if not isinstance(events, list) or not all(isinstance(item, dict) for item in events):
                raise ValueError('Invalid credit recovery history')
            event = dict(timestamp=datetime.now(timezone.utc).isoformat(), reason=reason.strip(),
                         code_commit=code_commit, identity=identity, funding_restored=True,
                         available_credit_usd=str(verified_balance_usd),
                         credit_checked_at=checked_at.isoformat(),
                         failure_count=failure_count, previous_consecutive_failures=consecutive,
                         previous_halt='consecutive_failure_threshold', caps_unchanged=True,
                         caps={k: config[k] for k in budget_keys}, accounted_nanos_unchanged=used,
                         jobs_unchanged=True, retries=0, sends=0)
            _put(db, 'halt', ''); _put(db, 'consecutive_failures', 0)
            _put(db, 'credit_recovery_events', [*events, event])
            db.commit()
            return event
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()
