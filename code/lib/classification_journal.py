"""Coordinate single-attempt production classification with a durable cost journal.

Python extends the existing Jev request/parser/transport without changing serial
history. Inputs: frozen packets, explicit budgets and optional verified prior run
or replay. Outputs: SQLite WAL journal, periodic atomic prediction/receipt exports
and summary. Integer USD nanounits reserve BEFORE dispatch; known nonnegative costs
replace reservations, unknown usage retains the cap. One fcntl-locked coordinator
owns all SQLite writes, parsing and settlement; threads perform HTTP only.
Live campaigns also hold a fixed project-wide allocation lock/registration for
the entire run; a second destination cannot seed the same static prior spend.
Explicit live execute makes paid OpenRouter calls using OPENROUTER_API_KEY through
llm_classify.live_transport; request headers/secrets are never journaled. No
retries, reference inputs, employer-level reuse or automatic ambiguous resends.
"""

import fcntl
import json
import os
import sqlite3
import tempfile
import time
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from pathlib import Path

import classification_data as data
import llm_classify as llm
import project

NANOS = Decimal(1000000000)


def usd_nanos(value, *, allow_zero=False):
    """Finite Decimal to conservative integral USD nanounits; never binary rounding."""
    try:
        number = Decimal(str(value))
        if isinstance(value, bool) or not number.is_finite() or number < 0 or (number == 0 and not allow_zero):
            raise ValueError('USD amount must be positive and finite')
        return int((number * NANOS).to_integral_value(rounding=ROUND_CEILING))
    except (InvalidOperation, TypeError) as exc:
        raise ValueError('Invalid USD amount') from exc


def usd_text(value):
    return str(Decimal(value) / NANOS)


LEDGER_SCHEMA = 'warn-production-project-ledger-v2'


def ledger_campaigns(ledger):
    """Return (campaigns, closures) from a v1 single registration or a v2 ledger."""
    if ledger.get('schema') == 'warn-production-project-allocation-v1':
        return [ledger], []
    if ledger.get('schema') != LEDGER_SCHEMA:
        raise ValueError('Unknown project ledger schema')
    return list(ledger['campaigns']), list(ledger['closures'])


def open_campaign(ledger, identity):
    """Return one open campaign's registration; closed campaigns cannot change accounting."""
    campaigns, closures = ledger_campaigns(ledger)
    matches = [c for c in campaigns if c['identity'] == identity]
    if len(matches) != 1:
        raise ValueError('Campaign identity is not registered exactly once in the project ledger')
    if any(c['identity'] == identity for c in closures):
        raise ValueError('Campaign is closed; its accounting cannot change')
    return matches[0]


@contextmanager
def project_lock(path):
    """Hold the project-wide allocation lock without blocking."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Another coordinator owns the project production allocation') from exc
        yield


@contextmanager
def project_campaign(path, identity, destination, config):
    """Hold one project allocation/lock for the whole campaign, including resume.

    A new campaign may register only after every earlier campaign is closed, and
    its prior spend must equal the latest closed cumulative accounted total.
    """
    with project_lock(path):
        registration = dict(schema='warn-production-project-allocation-v1', identity=identity,
                            destination=str(destination), project_budget_nanos=config['project_budget_nanos'],
                            prior_nanos=config['prior_nanos'], budget_nanos=config['budget_nanos'])
        if not path.exists():
            data.atomic_text(path, data.canonical(registration) + '\n')
            yield
            return
        campaigns, closures = ledger_campaigns(json.loads(path.read_text()))
        if registration in campaigns:
            if any(c['identity'] == identity for c in closures):
                raise ValueError('Campaign is closed; its allocation cannot resume')
            yield
            return
        closed = {c['identity'] for c in closures}
        if any(c['identity'] not in closed for c in campaigns):
            raise ValueError('Project campaign identity/destination differ from registered allocation')
        if any(c['destination'] == str(destination) for c in campaigns):
            raise ValueError('Destination already belongs to a registered campaign')
        if registration['prior_nanos'] != closures[-1]['cumulative_nanos']:
            raise ValueError('New campaign prior spend must equal the latest closed cumulative total')
        if registration['project_budget_nanos'] != closures[-1]['project_budget_nanos']:
            raise ValueError('Project ceiling differs from the closed ledger; record an authorization change first')
        if registration['prior_nanos'] + registration['budget_nanos'] > registration['project_budget_nanos']:
            raise ValueError('New campaign allocation exceeds the project ceiling')
        data.atomic_text(path, data.canonical(dict(schema=LEDGER_SCHEMA, campaigns=campaigns + [registration],
                                                   closures=closures)) + '\n')
        yield


def close_campaign(path, identity, cumulative_usd, evidence):
    """Append an explicit closure with the reconciled cumulative project total."""
    if not isinstance(evidence, str) or not evidence.strip():
        raise ValueError('Closure evidence is required')
    with project_lock(path):
        campaigns, closures = ledger_campaigns(json.loads(path.read_text()))
        campaign = [c for c in campaigns if c['identity'] == identity]
        if len(campaign) != 1 or any(c['identity'] == identity for c in closures):
            raise ValueError('Close exactly one registered, open campaign')
        cumulative = usd_nanos(cumulative_usd)
        if cumulative < campaign[0]['prior_nanos'] or cumulative > campaign[0]['project_budget_nanos']:
            raise ValueError('Closed total must lie between the campaign prior and the project ceiling')
        if closures and cumulative < closures[-1]['cumulative_nanos']:
            raise ValueError('Cumulative project spend cannot decrease')
        closure = dict(identity=identity, cumulative_nanos=cumulative,
                       project_budget_nanos=campaign[0]['project_budget_nanos'], evidence=evidence.strip())
        data.atomic_text(path, data.canonical(dict(schema=LEDGER_SCHEMA, campaigns=campaigns,
                                                   closures=closures + [closure])) + '\n')
        return closure


def prediction(packet, identity, status, result=None):
    """Use the existing CSV contract and operational probabilities verbatim."""
    result = result or {}
    row = dict.fromkeys(data.PREDICTION_FIELDS, '')
    row.update(id=packet['id'], status=status, choice=result.get('choice', 'unknown'),
               evidence_ids=data.canonical(result.get('evidence_ids', [])),
               confidence=result.get('confidence') if result.get('confidence') is not None else '',
               prediction_contract='probability', packet_hash=data.fingerprint(packet), run_fingerprint=identity)
    for key in ('probabilities', 'raw_probabilities'):
        if result.get(key) is not None:
            row[key] = data.canonical(result[key])
    for key in ('probability_transform', 'provider_choice', 'raw_probability_sum', 'rounding_policy',
                'provider_choice_is_raw_argmax', 'provider_choice_is_operational_argmax',
                'provider_choice_rounding_compatible'):
        row[key] = result.get(key, '')
    return row


class Journal:
    """Single coordinator ledger; caller holds the exclusive directory lock."""

    def __init__(self, destination, identity, config, packets):
        self.destination = destination
        self.db = sqlite3.connect(destination / 'journal.sqlite3')
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        self.db.execute('''CREATE TABLE IF NOT EXISTS jobs (
            ordinal INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, packet TEXT NOT NULL,
            packet_hash TEXT NOT NULL, request TEXT NOT NULL, request_hash TEXT NOT NULL,
            status TEXT NOT NULL, accounted INTEGER NOT NULL DEFAULT 0,
            prediction TEXT, receipt TEXT, response TEXT)''')
        self.db.execute('CREATE INDEX IF NOT EXISTS pending_jobs ON jobs(status, ordinal)')
        existing = self.get('identity')
        if existing and existing != identity:
            self.db.close()
            raise ValueError('Resume inputs/request/parser/settings differ from frozen run')
        if not existing:
            try:
                with self.db:
                    self.put('identity', identity)
                    self.put('config', config)
                    for key, value in (('local_nanos', 0), ('attempts', 0), ('halt', ''),
                                       ('cooldown_until', 0), ('rate_limits', 0), ('reused', 0)):
                        self.put(key, value)
                    self.put('consecutive_failures', 0)
                    for ordinal, packet in enumerate(packets):
                        req = llm.request(packet, config['backend'], config['model'], config['max_tokens'],
                                          'probability', config['prompt_profile'])
                        if len(data.canonical(req['body']).encode()) > config['max_request_bytes']:
                            raise ValueError('Request exceeds --max-request-bytes; no calls made')
                        self.db.execute('INSERT INTO jobs(ordinal,id,packet,packet_hash,request,request_hash,status) VALUES(?,?,?,?,?,?,?)',
                            (ordinal, packet['id'], data.canonical(packet), data.fingerprint(packet),
                             data.canonical(req), data.fingerprint(req), 'pending'))
            except BaseException:
                self.db.close()
                raise
        self.config = self.get('config')
        self.identity = identity

    def get(self, key):
        row = self.db.execute('SELECT value FROM meta WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key, value):
        self.db.execute('INSERT OR REPLACE INTO meta VALUES(?,?)', (key, data.canonical(value)))

    def reserve(self):
        """Atomic admission under both ceilings, then durable dispatched marker."""
        with self.db:
            if self.get('halt') or self.get('cooldown_until') > time.time():
                return None
            cap = self.config['max_call_nanos']; used = self.get('local_nanos')
            if (used + cap > self.config['budget_nanos'] or
                    self.config['prior_nanos'] + used + cap > self.config['project_budget_nanos']):
                return None
            job = self.db.execute("SELECT * FROM jobs WHERE status='pending' ORDER BY ordinal LIMIT 1").fetchone()
            if not job:
                return None
            receipt = dict(id=job['id'], attempt=1, status='reserved', reserved_usd=usd_text(cap),
                           reported_cost_usd=None, usage=None, served_model=None, error=None,
                           packet_hash=job['packet_hash'], request_hash=job['request_hash'],
                           run_fingerprint=self.identity)
            self.db.execute("UPDATE jobs SET status='reserved', accounted=?,receipt=? WHERE id=?",
                            (cap, data.canonical(receipt), job['id']))
            self.put('local_nanos', used + cap)
            self.put('attempts', self.get('attempts') + 1)
        with self.db:
            self.db.execute("UPDATE jobs SET status='dispatched' WHERE id=?", (job['id'],))
        return dict(job)

    def recover(self):
        """Ambiguous reserved/dispatched attempts retain charge and are never resent."""
        with self.db:
            for job in self.db.execute("SELECT * FROM jobs WHERE status IN ('reserved','dispatched')").fetchall():
                receipt = json.loads(job['receipt']); receipt.update(status='unresolved', error='interrupted_unknown_usage')
                pred = prediction(json.loads(job['packet']), self.identity, 'failure')
                self.db.execute("UPDATE jobs SET status='unresolved',prediction=?,receipt=? WHERE id=?",
                                (data.canonical(pred), data.canonical(receipt), job['id']))

    def finish(self, job, event=None, error=None):
        """Raw response, parsed prediction, receipt and cost settle in one transaction."""
        packet = json.loads(job['packet']); response = None; result = None; known = None
        receipt = dict(id=job['id'], attempt=1, packet_hash=job['packet_hash'], request_hash=job['request_hash'],
                       run_fingerprint=self.identity, reserved_usd=usd_text(self.config['max_call_nanos']),
                       reported_cost_usd=None, usage=None, served_model=None, error=error)
        status = 'failure'; halt = ''; http_status = event.get('http_status') if isinstance(event, dict) else None
        try:
            if error:
                raise RuntimeError('Transport failure')
            response = event.get('response', {})
            if isinstance(response, str):
                response = llm.strict_json(response)
            if not isinstance(response, dict):
                raise ValueError('Invalid response object')
            receipt.update(usage=response.get('usage'), served_model=response.get('model'))
            cost = (response.get('usage') or {}).get('cost') if isinstance(response.get('usage'), dict) else None
            if cost is not None:
                try:
                    known = usd_nanos(cost, allow_zero=True)
                    receipt['reported_cost_usd'] = str(cost)
                except ValueError:
                    receipt['usage_error'] = 'negative_or_nonfinite_cost'
            if known is not None and known > self.config['max_call_nanos']:
                halt = 'reported_cost_exceeds_cap'
            actual_model = response.get('model')
            if ((http_status == 200 and (not isinstance(actual_model, str) or not actual_model.strip()))
                    or (actual_model and actual_model not in {self.config['model'], self.config['served_model']})):
                halt = 'served_model_mismatch'
            if http_status != 200 or halt:
                raise RuntimeError('HTTP or admission failure')
            status = 'invalid_response'
            result = llm.parse_response(response, packet, self.config['backend'], 'probability')
            status = 'completed'
        except Exception as exc:
            receipt['error'] = error or type(exc).__name__  # No credential-bearing exception strings.
        if http_status in (401, 403):
            halt = 'authentication_failure'
        receipt.update(status=status, cost_status='known' if known is not None else 'unknown_cap_retained')
        pred = prediction(packet, self.identity, status, result)
        with self.db:
            current = self.db.execute('SELECT status,accounted FROM jobs WHERE id=?', (job['id'],)).fetchone()
            if current['status'] != 'dispatched':
                raise ValueError('Attempt is not dispatched')
            charge = known if known is not None else current['accounted']
            self.put('local_nanos', self.get('local_nanos') + charge - current['accounted'])
            failures = 0 if status == 'completed' else self.get('consecutive_failures') + 1
            self.put('consecutive_failures', failures)
            if failures >= self.config['failure_threshold'] and not halt:
                halt = 'consecutive_failure_threshold'
            if http_status == 429:
                count = self.get('rate_limits') + 1; self.put('rate_limits', count)
                self.put('cooldown_until', time.time() + self.config['cooldown_seconds'])
                if count >= self.config['rate_limit_threshold']:
                    halt = 'rate_limit_threshold'
            if halt:
                existing_halt = self.get('halt')
                # A later rate-limit response cannot downgrade a permanent halt.
                if not existing_halt or (existing_halt == 'rate_limit_threshold' and halt != existing_halt):
                    self.put('halt', halt)
            self.db.execute('UPDATE jobs SET status=?,accounted=?,prediction=?,receipt=?,response=? WHERE id=?',
                (status, charge, data.canonical(pred), data.canonical(receipt),
                 data.canonical(event) if event is not None else None, job['id']))
        return status

    def export(self, name, fields=None):
        """Stream an atomic snapshot; SQLite remains authoritative between snapshots."""
        import csv
        fd, temporary = tempfile.mkstemp(dir=self.destination, prefix='.' + name)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8', newline='') as stream:
                if fields:
                    writer = csv.DictWriter(stream, fieldnames=fields); writer.writeheader()
                column = 'prediction' if fields else 'receipt'
                for row in self.db.execute(f'SELECT {column} FROM jobs WHERE {column} IS NOT NULL ORDER BY ordinal'):
                    if fields:
                        writer.writerow(json.loads(row[0]))
                    else:
                        stream.write(row[0] + '\n')
                stream.flush(); os.fsync(stream.fileno())
            os.replace(temporary, self.destination / name)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def snapshots(self):
        self.export('predictions.csv', data.PREDICTION_FIELDS)
        self.export('receipts.jsonl')

    def summary(self, max_requests=None):
        counts = dict(self.db.execute('SELECT status,count(*) FROM jobs GROUP BY status').fetchall())
        halt = self.get('halt')
        if not halt and self.get('cooldown_until') > time.time():
            halt = 'rate_limit_cooldown'
        used = self.get('local_nanos')
        pause = ''
        if counts.get('pending') and not halt:
            if max_requests is not None and self.get('attempts') >= max_requests:
                pause = 'request_cap'
            elif used + self.config['max_call_nanos'] > self.config['budget_nanos']:
                pause = 'local_budget_cap'
            elif self.config['prior_nanos'] + used + self.config['max_call_nanos'] > self.config['project_budget_nanos']:
                pause = 'project_budget_cap'
        return dict(mode=self.config['mode'], status='halted' if halt else 'paused' if counts.get('pending') else 'complete',
            halt_reason=halt, pause_reason=pause, run_fingerprint=self.identity, counts=counts, attempts=self.get('attempts'),
            reused=self.get('reused'), local_accounted_usd=usd_text(used),
            project_accounted_usd=usd_text(self.config['prior_nanos'] + used),
            unknown_usage_n=self.db.execute("SELECT count(*) FROM jobs WHERE accounted>0 AND (response IS NULL OR json_extract(receipt,'$.cost_status')='unknown_cap_retained')").fetchone()[0])


def verify_reuse(run, bundle, config, requests):
    """Verify exact prior bundle/config/request/response/usage/prediction lineage."""
    state = json.loads((run / 'checkpoint.json').read_text())
    packets, _, splits, metadata = data.load_bundle(bundle, include_references=False)
    split_map = data.unique(splits); old = state['config']
    packets = [p for p in packets if 'all' in old['splits'] or split_map[p['id']]['split'] in old['splits']]
    if old['mode'] != 'execute':
        raise ValueError('Reuse requires a previously accounted executed run')
    if data.fingerprint(dict(bundle=metadata, packets=packets, config=old)) != state['run_fingerprint']:
        raise ValueError('Reuse run/bundle fingerprint mismatch')
    for key in ('backend', 'model', 'contract', 'prompt_profile', 'max_tokens', 'task', 'taxonomy'):
        if old[key] != config[key]:
            raise ValueError('Reuse request config mismatch')
    if (old['implementation_sha256'] != config['llm_sha256']
            or old['scores_implementation_sha256'] != config['scores_sha256']):
        raise ValueError('Reuse request/parser implementation mismatch')
    lineage = dict(run=str(run), run_fingerprint=state['run_fingerprint'],
                   checkpoint_sha256=data.file_hash(run / 'checkpoint.json'),
                   predictions_sha256=data.file_hash(run / 'predictions.csv'))
    if (lineage['checkpoint_sha256'] != config['reuse_checkpoint_sha256']
            or lineage['predictions_sha256'] != config['reuse_predictions_sha256']):
        raise ValueError('Reuse source changed during verification')
    supplied = data.unique(data.read_csv(run / 'predictions.csv'))
    receipts = {r['id']: r for r in state['receipts'] if r['status'] == 'completed'}
    packet_map = data.unique(packets); verified = {}
    for ident, target in requests.items():
        if ident not in supplied:
            continue
        source = packet_map[ident]; receipt = receipts.get(ident)
        if not receipt or supplied[ident]['status'] != 'completed':
            continue
        req = llm.request(source, config['backend'], config['model'], config['max_tokens'], 'probability', config['prompt_profile'])
        if (receipt['packet_hash'] != data.fingerprint(source)
                or receipt['request_hash'] != data.fingerprint(req)
                or receipt['run_fingerprint'] != state['run_fingerprint']):
            raise ValueError('Reuse packet/request hash mismatch')
        if receipt['packet_hash'] != target['packet_hash'] or receipt['request_hash'] != target['request_hash']:
            continue  # Legitimately changed production evidence is classified again.
        event = receipt['response']; raw = event['response']
        raw = llm.strict_json(raw) if isinstance(raw, str) else raw
        usage = raw.get('usage') or {}; cost = usage.get('cost')
        if (event['http_status'] != 200 or receipt['usage'] != raw.get('usage')
                or receipt['served_model'] != raw.get('model')
                or usd_nanos(cost, allow_zero=True) != usd_nanos(receipt['reported_cost_usd'], allow_zero=True)
                or not isinstance(raw.get('model'), str) or not raw['model'].strip()
                or raw['model'] not in {config['model'], config['served_model']}):
            raise ValueError('Reuse response/usage mismatch')
        parsed = llm.parse_response(raw, source, config['backend'], 'probability')
        expected = prediction(source, state['run_fingerprint'], 'completed', parsed)
        # CSV normalization mirrors the serial writer's scalar string conversion.
        if any(str(expected[k]) != supplied[ident].get(k, '') for k in data.PREDICTION_FIELDS):
            raise ValueError('Reuse reparsed prediction mismatch')
        if state['predictions'][ident] != expected:
            raise ValueError('Reuse checkpoint prediction mismatch')
        verified[ident] = dict(result=parsed, event=event, receipt=receipt,
                              lineage=lineage)
    if (data.file_hash(run / 'checkpoint.json') != lineage['checkpoint_sha256']
            or data.file_hash(run / 'predictions.csv') != lineage['predictions_sha256']):
        raise ValueError('Reuse source changed during verification')
    return verified


def run_production(bundle, destination, *, execute=False, workers=8, budget_usd='9.5',
                   project_budget_usd='10', prior_spend_usd='.172146246', max_call_usd='.0015',
                   max_requests=100, backend='jev', model='typesafe/jev-1.13', prompt_profile='labels',
                   max_tokens=1200, max_request_bytes=24000, replay=None, transport=None,
                   reuse_run=None, reuse_bundle=None, export_every=500, cooldown_seconds=30, rate_limit_threshold=3,
                   served_model=None, failure_threshold=10, reset_rate_limit=False, project_ledger_path=None):
    """Pacing limits may increase on resume; frozen request/accounting identity may not."""
    if any(type(v) is not int or v <= 0 for v in (workers, max_requests, max_tokens, max_request_bytes, export_every, rate_limit_threshold, failure_threshold)):
        raise ValueError('Limits must be positive integers')
    if workers > 8 or cooldown_seconds < 0:
        raise ValueError('At most eight HTTP workers; nonnegative cooldown')
    if bool(reuse_run) != bool(reuse_bundle) or (replay and transport):
        raise ValueError('Reuse requires both run and bundle; use replay or transport')
    bundle, destination = data.resolve(bundle), data.resolve(destination)
    fixed_ledger = project.output('tables', 'classification', '.production_budget.json').resolve()
    ledger = data.resolve(project_ledger_path) if project_ledger_path is not None else fixed_ledger
    if execute and not replay and transport is None and ledger != fixed_ledger:
        raise ValueError('Live execution requires the fixed project-wide budget ledger')
    packets, _, _, metadata = data.load_bundle(bundle, include_references=False)
    config = dict(backend=backend, model=model, served_model=served_model or model, contract='probability', prompt_profile=prompt_profile,
        max_tokens=max_tokens, max_request_bytes=max_request_bytes, task=llm.PROBABILITY_TASK,
        taxonomy=llm.criteria('probability', prompt_profile), mode='replay' if replay else 'execute',
        budget_nanos=usd_nanos(budget_usd), project_budget_nanos=usd_nanos(project_budget_usd),
        prior_nanos=usd_nanos(prior_spend_usd, allow_zero=True), max_call_nanos=usd_nanos(max_call_usd),
        cooldown_seconds=cooldown_seconds, rate_limit_threshold=rate_limit_threshold, failure_threshold=failure_threshold,
        llm_sha256=data.file_hash(llm.__file__), scores_sha256=data.file_hash(llm.scores.__file__),
        journal_sha256=data.file_hash(__file__), replay_sha256=data.file_hash(data.resolve(replay)) if replay else None,
        reuse_checkpoint_sha256=data.file_hash(data.resolve(reuse_run) / 'checkpoint.json') if reuse_run else None,
        reuse_predictions_sha256=data.file_hash(data.resolve(reuse_run) / 'predictions.csv') if reuse_run else None,
        reuse_bundle_sha256=data.file_hash(data.resolve(reuse_bundle) / 'metadata.json') if reuse_bundle else None)
    if config['prior_nanos'] >= config['project_budget_nanos'] or config['max_call_nanos'] > config['budget_nanos']:
        raise ValueError('Prior spend exhausts ceiling or call cap exceeds local budget')
    identity = data.fingerprint(dict(bundle=metadata, config=config))
    destination.mkdir(parents=True, exist_ok=True)
    with project_campaign(ledger, identity, destination, config), (destination / '.production.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError('Another production coordinator owns this directory') from exc
        if not (destination / 'journal.sqlite3').exists() and any(p.name != '.production.lock' for p in destination.iterdir()):
            raise ValueError('New production run requires an empty directory')
        journal = Journal(destination, identity, config, packets)
        try:
            if not execute:
                summary = dict(journal.summary(), mode='dry-run', packets=len(packets), network_calls=0, config=config)
                data.atomic_text(destination / 'summary.json', data.canonical(summary) + '\n')
                return summary
            journal.recover()
            if reset_rate_limit:
                if journal.get('halt') != 'rate_limit_threshold' or journal.get('cooldown_until') > time.time():
                    raise ValueError('Explicit rate-limit reset requires a rate-limit halt and expired cooldown')
                with journal.db:
                    journal.put('halt', ''); journal.put('rate_limits', 0)
                    journal.put('consecutive_failures', 0)
            if reuse_run and not journal.get('reuse_checked'):
                targets = {r['id']: dict(r) for r in journal.db.execute('SELECT id,packet_hash,request_hash FROM jobs')}
                reused = verify_reuse(data.resolve(reuse_run), data.resolve(reuse_bundle), config, targets)
                total = sum(usd_nanos(v['receipt']['reported_cost_usd'], allow_zero=True) for v in reused.values())
                if total > config['prior_nanos']:
                    raise ValueError('Reuse known cost exceeds accounted prior spend')
                with journal.db:
                    for ident, item in reused.items():
                        receipt = dict(id=ident, status='reused', new_charge_usd='0', lineage=item['lineage'],
                                       prior_receipt=item['receipt'])
                        packet = json.loads(journal.db.execute('SELECT packet FROM jobs WHERE id=?', (ident,)).fetchone()[0])
                        journal.db.execute("UPDATE jobs SET status='reused',prediction=?,receipt=?,response=? WHERE id=? AND status='pending'",
                            (data.canonical(prediction(packet, identity, 'completed', item['result'])),
                             data.canonical(receipt), data.canonical(item['event']), ident))
                    journal.put('reused', len(reused)); journal.put('reuse_checked', True)
            sender = llm.replay_transport(json.loads(data.resolve(replay).read_text())) if replay else transport
            completed = 0
            with ThreadPoolExecutor(max_workers=workers) as pool:
                active = {}
                while True:
                    while len(active) < workers and journal.get('attempts') < max_requests:
                        job = journal.reserve()
                        if job is None:
                            break
                        req = json.loads(job['request'])
                        future = pool.submit(sender, req, job['id'], 1) if sender else pool.submit(llm.live_transport, req)
                        active[future] = job
                    if not active:
                        break
                    done, _ = wait(active, return_when=FIRST_COMPLETED)
                    for future in done:
                        job = active.pop(future)
                        try:
                            event = future.result(); error = None
                        except Exception as exc:
                            event = None; error = type(exc).__name__
                        journal.finish(job, event, error)
                        completed += 1
                        if completed % export_every == 0:
                            journal.snapshots()
            journal.snapshots()
            summary = journal.summary(max_requests)
            data.atomic_text(destination / 'summary.json', data.canonical(summary) + '\n')
            return summary
        finally:
            journal.db.close()
