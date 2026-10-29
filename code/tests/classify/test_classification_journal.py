"""Synthetic concurrent production journal, admission, interruption and reuse tests.

Python extends classification tests. Inputs: 100 tiny packets and fake/replayed
HTTP events; outputs: temporary SQLite WAL journals and atomic CSV exports.
No network, paid calls, real production builds or Git operations.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -p test_classification_journal.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import fcntl
import json
import sqlite3
import subprocess
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import classification_data as data
import classification_journal as journal
import llm_classify as llm
import project


def response(cost='.0001', *, status=200, model='typesafe/jev-1.13'):
    vector = dict.fromkeys(data.NAICS_CODES, 0); vector['23'] = 1
    raw = dict(model=model, answers=dict(sector=dict(type='choice', choice='23', probabilities=vector),
                                        key_evidence=dict(type='choice', choice='none')))
    if cost is not None:
        raw['usage'] = dict(cost=cost)
    return dict(http_status=status, response=raw)


class ClassificationJournalTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def bundle(self, n=100, name='bundle'):
        source = self.root / (name + '.csv')
        rows = [dict(dedupe_key=f'n{i}', employer_name='Same employer', employees_affected=str(i + 1)) for i in range(n)]
        source.write_text(data.csv_text(rows, list(rows[0])))
        bundle = self.root / name
        data.prepare([('warn-live', source, '')], bundle)
        return bundle

    def run_fake(self, bundle, name='run', **kwargs):
        return journal.run_production(bundle, self.root / name, execute=True, prior_spend_usd='0',
                                      transport=kwargs.pop('transport', lambda req, ident, attempt: response()),
                                      project_ledger_path=kwargs.pop('project_ledger_path', self.root / (name + '-ledger.json')), **kwargs)

    def db(self, name='run'):
        conn = sqlite3.connect(self.root / name / 'journal.sqlite3'); self.addCleanup(conn.close)
        conn.row_factory = sqlite3.Row
        return conn

    def test_100_concurrent_fake_rows_and_canary_resume_preserve_identity(self):
        bundle = self.bundle(); active = 0; peak = 0; sent = []; lock = threading.Lock()
        db_path = self.root / 'run' / 'journal.sqlite3'

        def send(req, ident, attempt):
            nonlocal active, peak
            with lock:
                active += 1; peak = max(peak, active); sent.append(ident)
            # Workers read only to prove admission was durably committed before transport.
            with closing(sqlite3.connect(db_path)) as reader:
                state = reader.execute('SELECT status,accounted FROM jobs WHERE id=?', (ident,)).fetchone()
                self.assertEqual(state, ('dispatched', 1500000))
            time.sleep(.003)
            with lock:
                active -= 1
            return response()

        first = self.run_fake(bundle, max_requests=40, transport=send, export_every=20)
        self.assertEqual(first['attempts'], 40); self.assertEqual(first['status'], 'paused')
        second = self.run_fake(bundle, max_requests=100, transport=send, export_every=20)
        self.assertEqual(second['run_fingerprint'], first['run_fingerprint'])
        self.assertEqual(second['attempts'], 100); self.assertEqual(second['status'], 'complete')
        self.assertEqual(second['local_accounted_usd'], '0.01')
        self.assertEqual(len(sent), len(set(sent)))
        self.assertGreater(peak, 1); self.assertLessEqual(peak, 8)
        self.assertEqual(len(data.read_csv(self.root / 'run' / 'predictions.csv')), 100)
        before = list(sent)
        self.run_fake(bundle, max_requests=200, transport=send)
        self.assertEqual(before, sent)
        with self.assertRaisesRegex(ValueError, 'differ'):
            self.run_fake(bundle, max_requests=200, model='other-model')

    def test_concurrent_local_and_project_caps_use_integer_reservations(self):
        bundle = self.bundle()
        result = self.run_fake(bundle, budget_usd='.006', max_requests=100,
                               transport=lambda *args: response('.0015'))
        self.assertEqual(result['attempts'], 4)
        self.assertEqual(result['local_accounted_usd'], '0.006')
        result = journal.run_production(bundle, self.root / 'global', execute=True,
            project_ledger_path=self.root / 'global-ledger.json', prior_spend_usd='.004',
            project_budget_usd='.01', budget_usd='1', max_call_usd='.0015', max_requests=100,
            transport=lambda *args: response('.0015'))
        self.assertEqual(result['attempts'], 4)
        self.assertEqual(result['project_accounted_usd'], '0.01')
        self.assertEqual(journal.usd_nanos('.172146246'), 172146246)
        self.assertEqual(journal.usd_nanos('0.0000000001'), 1)
        for value in ('NaN', 'Infinity', '-1', '0', True):
            with self.assertRaises(ValueError): journal.usd_nanos(value)

    def test_failure_usage_settles_known_unknown_holds_and_no_resend(self):
        bundle = self.bundle(4); sent = []
        events = {'n0': response('.0002', status=500), 'n1': response(None), 'n2': response('0')}

        def send(req, ident, attempt):
            sent.append(ident)
            if ident == 'n3': raise TimeoutError('secret authorization value must not be persisted')
            return events[ident]

        result = self.run_fake(bundle, transport=send)
        self.assertEqual(result['local_accounted_usd'], '0.0032')
        self.assertEqual(result['unknown_usage_n'], 2)
        receipt = self.db().execute("SELECT receipt FROM jobs WHERE id='n3'").fetchone()[0]
        self.assertNotIn('secret', receipt)
        preds = data.unique(data.read_csv(self.root / 'run' / 'predictions.csv'))
        self.assertEqual(preds['n0']['status'], 'failure')
        self.assertEqual(preds['n3']['status'], 'failure')
        self.run_fake(bundle, transport=send)
        self.assertEqual(len(sent), 4)

    def test_crash_after_reservation_is_unresolved_and_never_resent(self):
        bundle = self.bundle(4); sent = []
        def send(req, ident, attempt):
            sent.append(ident); return response()
        with patch.object(journal.Journal, 'finish', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt): self.run_fake(bundle, workers=2, transport=send)
        self.assertEqual(len(sent), 2)
        result = self.run_fake(bundle, workers=2, transport=send)
        self.assertEqual(result['counts']['unresolved'], 2)
        self.assertEqual(len(sent), 4); self.assertEqual(len(set(sent)), 4)
        self.assertEqual(result['local_accounted_usd'], '0.0032')
        unresolved = data.read_csv(self.root / 'run' / 'predictions.csv')[:2]
        self.assertTrue(all(p['status'] == 'failure' for p in unresolved))

    def test_halts_on_auth_overcharge_model_and_rate_limit(self):
        bundle = self.bundle(12)
        for name, event, reason in [('auth', response(status=401), 'authentication_failure'),
            ('charge', response('.002'), 'reported_cost_exceeds_cap'),
            ('model', response(model='other-model'), 'served_model_mismatch')]:
            result = self.run_fake(bundle, name, workers=1, transport=lambda *args: event)
            self.assertEqual(result['halt_reason'], reason)
            self.assertEqual(result['attempts'], 1)
        result = self.run_fake(bundle, '429', workers=1, transport=lambda *args: response(status=429), cooldown_seconds=60)
        self.assertEqual(result['halt_reason'], 'rate_limit_cooldown'); self.assertEqual(result['attempts'], 1)
        result = self.run_fake(bundle, '429-threshold', workers=1, transport=lambda *args: response(status=429), cooldown_seconds=0)
        self.assertEqual(result['halt_reason'], 'rate_limit_threshold'); self.assertEqual(result['attempts'], 3)

    def test_exclusive_lock_and_dry_run_replay_cli(self):
        bundle = self.bundle(100); destination = self.root / 'locked'; destination.mkdir()
        with (destination / '.production.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(ValueError, 'Another production'):
                self.run_fake(bundle, 'locked')
        fixtures = self.root / 'fixtures.json'
        fixtures.write_text(data.canonical({f'n{i}': [response()] for i in range(100)}))
        script = project.path('code', 'build', 'classify', 'apply_production.py')
        command = [sys.executable, str(script), '--bundle', str(bundle), '--output', str(self.root / 'cli'),
                   '--prior-spend-usd', '0', '--project-ledger', str(self.root / 'cli-ledger.json')]
        dry = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(dry.returncode, 0, dry.stderr)
        self.assertEqual(json.loads(dry.stdout)['network_calls'], 0)
        # Mode/fixture are frozen, so a separate replay directory is explicit.
        command[command.index(str(self.root / 'cli'))] = str(self.root / 'replay')
        command[command.index(str(self.root / 'cli-ledger.json'))] = str(self.root / 'replay-ledger.json')
        result = subprocess.run([*command, '--execute', '--replay', str(fixtures)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['attempts'], 100)

    def test_exact_serial_reuse_and_mismatch_rejection(self):
        bundle = self.bundle(3); prior = self.root / 'prior'
        llm.run(bundle, prior, execute=True, selected=('all',), budget_usd='1', max_call_usd='.0015',
                max_requests=3, transport=lambda *args: response())
        sent = []
        result = journal.run_production(bundle, self.root / 'reused', execute=True,
            project_ledger_path=self.root / 'reused-ledger.json',
            prior_spend_usd='.0003', reuse_run=prior, reuse_bundle=bundle,
            transport=lambda req, ident, attempt: sent.append(ident))
        self.assertEqual(result['reused'], 3); self.assertEqual(result['attempts'], 0)
        self.assertEqual(result['local_accounted_usd'], '0'); self.assertEqual(sent, [])
        state = json.loads((prior / 'checkpoint.json').read_text())
        state['receipts'][0]['request_hash'] = 'wrong'
        (prior / 'checkpoint.json').write_text(data.canonical(state))
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            journal.run_production(bundle, self.root / 'bad-reuse', execute=True,
            project_ledger_path=self.root / 'bad-reuse-ledger.json',
                prior_spend_usd='.0003', reuse_run=prior, reuse_bundle=bundle, transport=lambda *args: self.fail('No sends'))

    def test_pinned_served_version_zero_charge_and_changed_packet_reclassification(self):
        bundle = self.bundle(3); pinned = 'typesafe/jev-1.13-20260917'; prior = self.root / 'pinned-prior'
        llm.run(bundle, prior, execute=True, selected=('all',), budget_usd='1', max_call_usd='.0015',
                max_requests=3, max_tokens=1600, transport=lambda *args: response('0', model=pinned))
        rows = data.read_csv(self.root / 'bundle.csv'); rows[0]['employees_affected'] = '999'
        changed = self.root / 'changed.csv'; changed.write_text(data.csv_text(rows, list(rows[0])))
        new_bundle = self.root / 'changed-bundle'; data.prepare([('warn-live', changed, '')], new_bundle)
        sent = []
        def send(req, ident, attempt):
            sent.append(ident); return response('0', model=pinned)
        result = journal.run_production(new_bundle, self.root / 'pinned-reused', execute=True,
            project_ledger_path=self.root / 'pinned-reused-ledger.json',
            prior_spend_usd='0', reuse_run=prior, reuse_bundle=bundle,
            max_tokens=1600, served_model=pinned, transport=send)
        self.assertEqual(result['reused'], 2); self.assertEqual(sent, ['n0'])
        self.assertEqual(result['local_accounted_usd'], '0'); self.assertEqual(result['unknown_usage_n'], 0)
        bad = self.run_fake(bundle, 'unexpected-version', served_model=pinned, workers=1,
                            transport=lambda *args: response(model='typesafe/jev-1.13-20270101'))
        self.assertEqual(bad['halt_reason'], 'served_model_mismatch')
        with self.assertRaisesRegex(ValueError, 'config mismatch'):
            journal.run_production(new_bundle, self.root / 'wrong-tokens', execute=True,
            project_ledger_path=self.root / 'wrong-tokens-ledger.json',
                prior_spend_usd='0', reuse_run=prior, reuse_bundle=bundle,
                served_model=pinned, transport=lambda *args: self.fail('No sends'))

    def test_consecutive_failure_threshold_and_explicit_rate_limit_reset(self):
        bundle = self.bundle(12)
        halted = self.run_fake(bundle, 'systemic', workers=1, transport=lambda *args: response('0', status=500))
        self.assertEqual(halted['halt_reason'], 'consecutive_failure_threshold')
        self.assertEqual(halted['attempts'], 10)
        sent = []
        def fail_then_complete(req, ident, attempt):
            sent.append(ident)
            return response() if ident in {'n2', 'n5'} else response('0', status=500)
        result = self.run_fake(bundle, 'reset-counter', workers=1, failure_threshold=3, transport=fail_then_complete)
        self.assertEqual(result['attempts'], 9)
        limited = self.run_fake(bundle, 'rate-resume', workers=1, cooldown_seconds=0,
                                transport=lambda *args: response('0', status=429))
        self.assertEqual(limited['attempts'], 3)
        resumed_ids = []
        def resume(req, ident, attempt):
            resumed_ids.append(ident); return response()
        resumed = self.run_fake(bundle, 'rate-resume', workers=1, cooldown_seconds=0,
                                reset_rate_limit=True, transport=resume)
        self.assertEqual(resumed['status'], 'complete')
        self.assertFalse({'n0', 'n1', 'n2'} & set(resumed_ids))
        self.assertEqual(len(resumed_ids), 9)

    def test_later_rate_limits_cannot_downgrade_authentication_halt(self):
        bundle = self.bundle(8)
        def send(req, ident, attempt):
            if ident == 'n0':
                return response('0', status=401)
            time.sleep(.01)
            return response('0', status=429)
        result = self.run_fake(bundle, workers=4, cooldown_seconds=0, transport=send)
        self.assertEqual(result['halt_reason'], 'authentication_failure')
        self.assertEqual(result['attempts'], 4)
        with self.assertRaisesRegex(ValueError, 'rate-limit halt'):
            self.run_fake(bundle, workers=4, cooldown_seconds=0, reset_rate_limit=True, transport=send)

    def test_closed_campaign_allows_one_successor_at_exact_cumulative_prior(self):
        ledger = self.root / 'shared-project.json'
        first_bundle = self.bundle(3, 'first-bundle')
        first = self.run_fake(first_bundle, max_requests=3, project_ledger_path=ledger, budget_usd='1')
        def successor(name, prior, budget='1', **kwargs):
            return journal.run_production(self.bundle(2, name + '-bundle'), self.root / name, execute=True,
                                          prior_spend_usd=prior, budget_usd=budget, project_ledger_path=ledger,
                                          transport=lambda req, ident, attempt: response(), **kwargs)
        with self.assertRaisesRegex(ValueError, 'registered allocation'):
            successor('early', '.0003')
        with self.assertRaisesRegex(ValueError, 'Closure evidence'):
            journal.close_campaign(ledger, first['run_fingerprint'], '.0003', ' ')
        with self.assertRaisesRegex(ValueError, 'between the campaign prior'):
            journal.close_campaign(ledger, first['run_fingerprint'], '11', 'receipts')
        journal.close_campaign(ledger, first['run_fingerprint'], '.0003', 'receipts reconciled')
        with self.assertRaisesRegex(ValueError, 'open campaign'):
            journal.close_campaign(ledger, first['run_fingerprint'], '.0003', 'again')
        with self.assertRaisesRegex(ValueError, 'closed'):
            self.run_fake(first_bundle, max_requests=3, project_ledger_path=ledger, budget_usd='1')
        for i, prior in enumerate(('0', '.0002', '.0004')):
            with self.assertRaisesRegex(ValueError, 'latest closed cumulative'):
                successor(f'wrong-prior-{i}', prior)
        with self.assertRaisesRegex(ValueError, 'exceeds the project ceiling'):
            successor('too-big', '.0003', budget='9.9999999')
        with self.assertRaisesRegex(ValueError, 'Destination already belongs'):
            journal.run_production(self.bundle(2, 'reused-destination'), self.root / 'run', execute=True,
                                   prior_spend_usd='.0003', budget_usd='1', project_ledger_path=ledger,
                                   transport=lambda *args: self.fail('No sends'))
        second = successor('second', '.0003')
        self.assertEqual(second['attempts'], 2)
        with self.assertRaisesRegex(ValueError, 'registered allocation'):
            successor('third', '.0003')
        saved = json.loads(ledger.read_text())
        self.assertEqual(saved['schema'], journal.LEDGER_SCHEMA)
        self.assertEqual([c['identity'] for c in saved['campaigns']], [first['run_fingerprint'], second['run_fingerprint']])
        self.assertEqual(journal.open_campaign(saved, second['run_fingerprint'])['prior_nanos'], 300000)
        with self.assertRaisesRegex(ValueError, 'closed'):
            journal.open_campaign(saved, first['run_fingerprint'])

    def test_project_allocation_rejects_other_directory_and_live_override(self):
        bundle = self.bundle(3); ledger = self.root / 'shared-project.json'
        first = self.run_fake(bundle, max_requests=1, project_ledger_path=ledger)
        with self.assertRaisesRegex(ValueError, 'registered allocation'):
            self.run_fake(bundle, 'second-directory', project_ledger_path=ledger,
                          transport=lambda *args: self.fail('No duplicate allocation sends'))
        resumed = self.run_fake(bundle, max_requests=3, project_ledger_path=ledger)
        self.assertEqual(first['run_fingerprint'], resumed['run_fingerprint'])
        self.assertEqual(resumed['attempts'], 3)
        with ledger.with_suffix('.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(ValueError, 'project production allocation'):
                self.run_fake(bundle, project_ledger_path=ledger)
        with self.assertRaisesRegex(ValueError, 'fixed project-wide'):
            journal.run_production(bundle, self.root / 'live-override', execute=True,
                                   project_ledger_path=self.root / 'alternate.json')

    def test_missing_served_model_cannot_complete_or_reuse(self):
        bundle = self.bundle(1)
        result = self.run_fake(bundle, transport=lambda *args: response(model=None))
        self.assertEqual(result['halt_reason'], 'served_model_mismatch')
        self.assertEqual(result['counts']['failure'], 1)
        self.assertEqual(result['local_accounted_usd'], '0.0001')
        prior = self.root / 'missing-model-prior'
        llm.run(bundle, prior, execute=True, selected=('all',), budget_usd='1', max_call_usd='.0015',
                max_requests=1, transport=lambda *args: response(model=None))
        with self.assertRaisesRegex(ValueError, 'response/usage mismatch'):
            journal.run_production(bundle, self.root / 'missing-model-reuse', execute=True,
                reuse_run=prior, reuse_bundle=bundle, prior_spend_usd='.0001',
                project_ledger_path=self.root / 'missing-model-ledger.json',
                transport=lambda *args: self.fail('No unverifiable-model sends'))


if __name__ == '__main__':
    unittest.main()
