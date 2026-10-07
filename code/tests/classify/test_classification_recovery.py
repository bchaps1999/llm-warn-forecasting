"""Check credit-halt clearance against temporary offline production journals.

Python extends the existing classification tests. Inputs: synthetic packets,
injected HTTP402 events and temporary project registrations. Outputs: assertions
on locks, rejection guards, durable audit events and unchanged jobs/accounting.
No live journals, network, API keys, paid calls or Git operations.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -p test_classification_recovery.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))

import fcntl
import importlib.util
import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import classification_data as data
import classification_journal as journal
import classification_recovery as recovery
import project


class ClassificationRecoveryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.run = self.root / 'run'; self.ledger = self.root / 'registry.json'
        source = self.root / 'source.csv'
        source.write_text('dedupe_key,employer_name,employees_affected\na,A,1\nb,B,2\nc,C,3\nd,D,4\n')
        bundle = self.root / 'bundle'; data.prepare([('warn-live', source, '')], bundle)
        event = dict(http_status=402, response=json.dumps(dict(error=dict(code=402,
            message='Insufficient credits. Add more credits.', metadata=dict(limit_source='openrouter_credits')))))
        result = journal.run_production(bundle, self.run, execute=True, workers=1, failure_threshold=2,
            max_requests=4, prior_spend_usd='0', project_ledger_path=self.ledger,
            transport=lambda *args: event)
        self.assertEqual(result['halt_reason'], 'consecutive_failure_threshold')
        self.assertEqual(result['counts'], {'failure': 2, 'pending': 2})

    def call(self, **kwargs):
        options = dict(funding_restored=True, reason='User confirmed account funding restored',
                       code_commit='a'*40, project_ledger_path=self.ledger,
                       verified_balance_usd=Decimal('1.25'), verified_balance_checked_at='2026-10-07T12:00:00+00:00')
        options.update(kwargs)
        return recovery.clear_credit_halt(self.run, **options)

    def snapshot(self):
        with closing(sqlite3.connect(self.run / 'journal.sqlite3')) as db:
            return (db.execute('SELECT * FROM jobs ORDER BY ordinal').fetchall(),
                    dict(db.execute('SELECT key,value FROM meta').fetchall()))

    def mutate(self, sql, args=()):
        with closing(sqlite3.connect(self.run / 'journal.sqlite3')) as db:
            with db:
                db.execute(sql, args)

    def meta(self, key, value):
        self.mutate('UPDATE meta SET value=? WHERE key=?', (json.dumps(value), key))

    def test_clearance_preserves_jobs_costs_caps_exports_and_records_event(self):
        before_jobs, before_meta = self.snapshot()
        files = {p.name: p.read_bytes() for p in self.run.iterdir()
                 if p.suffix in ('.json', '.csv', '.jsonl')}
        registry = self.ledger.read_bytes()
        event = self.call()
        after_jobs, after_meta = self.snapshot()
        self.assertEqual(before_jobs, after_jobs)
        self.assertEqual(json.loads(after_meta['halt']), '')
        self.assertEqual(json.loads(after_meta['consecutive_failures']), 0)
        for key, value in before_meta.items():
            if key not in ('halt', 'consecutive_failures'):
                self.assertEqual(value, after_meta[key])
        self.assertEqual(json.loads(after_meta['credit_recovery_events']), [event])
        self.assertEqual(event['code_commit'], 'a'*40)
        self.assertEqual(event['available_credit_usd'], '1.25')
        self.assertEqual(event['credit_checked_at'], '2026-10-07T12:00:00+00:00')
        self.assertEqual(event['failure_count'], 2)
        self.assertEqual(event['accounted_nanos_unchanged'], 3000000)
        self.assertTrue(event['caps_unchanged']); self.assertTrue(event['jobs_unchanged'])
        self.assertEqual((event['retries'], event['sends']), (0, 0))
        self.assertTrue(event['timestamp'].endswith('+00:00'))
        self.assertEqual(registry, self.ledger.read_bytes())
        self.assertEqual(files, {name: (self.run/name).read_bytes() for name in files})
        with self.assertRaisesRegex(ValueError, 'Only a consecutive'):
            self.call()  # No repeated/reset clearance while there is no credit halt.

    def test_explicit_funding_and_reason_required_without_mutation(self):
        before = self.snapshot()
        for assertion in (False, None, 1, 'true'):
            with self.subTest(assertion=assertion), self.assertRaisesRegex(ValueError, 'assertion'):
                self.call(funding_restored=assertion)
        with self.assertRaisesRegex(ValueError, 'reason'):
            self.call(reason='  ')
        self.assertEqual(before, self.snapshot())

    def test_audit_history_appended_and_original_runner_resumes_only_pending(self):
        previous = dict(reason='Previous audited credit recovery')
        self.mutate('INSERT INTO meta(key,value) VALUES(?,?)',
                    ('credit_recovery_events', json.dumps([previous])))
        failed = self.snapshot()[0][:2]
        event = self.call()
        self.assertEqual(json.loads(self.snapshot()[1]['credit_recovery_events']), [previous, event])
        sent = []
        probabilities = dict.fromkeys(data.NAICS_CODES, 0); probabilities['23'] = 1
        response = dict(http_status=200, response=dict(model='typesafe/jev-1.13', usage=dict(cost='0'),
            answers=dict(sector=dict(type='choice', choice='23', probabilities=probabilities),
                         key_evidence=dict(type='choice', choice='none'))))

        def transport(request, ident, attempt):
            sent.append(ident)
            return response

        journal.run_production(self.root/'bundle', self.run, execute=True, workers=1, failure_threshold=2,
            max_requests=4, prior_spend_usd='0', project_ledger_path=self.ledger, transport=transport)
        self.assertEqual(sent, ['c', 'd'])
        self.assertEqual(failed, self.snapshot()[0][:2])
        self.assertEqual(json.loads(self.snapshot()[1]['local_nanos']), 3000000)

    def test_library_requires_verified_positive_balance_and_timestamp(self):
        before = self.snapshot()
        for balance in (None, Decimal('0'), Decimal('-.01140759'), Decimal('NaN'),
                        Decimal('Infinity'), True, '1', 1.):
            with self.subTest(balance=balance), self.assertRaisesRegex(ValueError, 'Verified positive'):
                self.call(verified_balance_usd=balance)
        for timestamp in (None, '', 'invalid', '2026-10-07T12:00:00'):
            with self.subTest(timestamp=timestamp), self.assertRaisesRegex(ValueError, 'timestamp'):
                self.call(verified_balance_checked_at=timestamp)
        self.assertEqual(before, self.snapshot())

    def test_other_halts_rejected(self):
        for halt in ('authentication_failure', 'served_model_mismatch', 'reported_cost_exceeds_cap',
                     'rate_limit_threshold', ''):
            self.meta('halt', halt); before = self.snapshot()
            with self.subTest(halt=halt), self.assertRaisesRegex(ValueError, 'Only a consecutive'):
                self.call()
            self.assertEqual(before, self.snapshot())

    def test_every_failure_requires_credit_response_not_just_status_or_text(self):
        bad = [dict(http_status=500, response={'error': {'message': 'Insufficient credits'}}),
               dict(http_status=402, response={'error': {'message': 'Different payment failure'}}),
               dict(http_status=402, response={'metadata': {'message': 'Insufficient credits'}}),
               dict(http_status=402, response='malformed'), None]
        for event in bad:
            self.mutate("UPDATE jobs SET response=? WHERE id='a'", (json.dumps(event),))
            before = self.snapshot()
            with self.subTest(event=event), self.assertRaisesRegex(ValueError, 'All failed events'):
                self.call()
            self.assertEqual(before, self.snapshot())

    def test_actual_live_outer_response_json_string_without_clearance(self):
        response = json.dumps({'error': {'message': 'Insufficient credits. Add more credits.',
            'code': 402, 'metadata': {'limit_source': 'openrouter_credits'}}})
        event = dict(http_status=402, response=response)
        before = self.snapshot()
        self.assertTrue(recovery._credit_failure(json.dumps(event)))
        self.assertFalse(recovery._credit_failure(json.dumps(dict(event, http_status=401))))
        for metadata in ({}, {'limit_source':'api_key_limit'}):
            raw = json.dumps({'error': {'message':'Insufficient credits', 'metadata':metadata}})
            self.assertFalse(recovery._credit_failure(json.dumps(dict(http_status=402, response=raw))))
        self.assertEqual(before, self.snapshot())

    def test_compatible_nested_error_string_without_clearance(self):
        provider_text = json.dumps(dict(error=dict(message='Insufficient credits. Add more credits.',
            code=402, metadata=dict(provider_name='OpenRouter', limit_source='openrouter_credits'))))
        event = dict(http_status=402, response={'error': provider_text})
        before = self.snapshot()
        self.assertTrue(recovery._credit_failure(json.dumps(event)))
        self.assertFalse(recovery._credit_failure(json.dumps(dict(event, http_status=401))))
        for error in ('Insufficient credits', 'malformed JSON',
                      json.dumps({'message':'Insufficient credits'}),
                      json.dumps({'error':{'message':'Another payment error'}})):
            self.assertFalse(recovery._credit_failure(json.dumps(dict(http_status=402, response={'error':error}))))
        self.assertEqual(before, self.snapshot())

    def test_credit_limit_source_required_for_parsed_and_live_errors(self):
        before = self.snapshot()
        for source in ('openrouter_credits', 'api_key_limit', None):
            error = dict(message='Insufficient credits. Add more credits.', code=402)
            if source is not None:
                error['metadata'] = dict(limit_source=source)
            for wrapped in (False, True):
                response = {'error': json.dumps({'error':error})} if wrapped else {'error':error}
                event = dict(http_status=402, response=response)
                with self.subTest(source=source, wrapped=wrapped):
                    self.assertEqual(recovery._credit_failure(json.dumps(event)), source == 'openrouter_credits')
        for metadata in ({}, {'limit_source':None}, {'limit_source':'OPENROUTER_CREDITS'}, 'openrouter_credits'):
            error = dict(message='Insufficient credits', metadata=metadata)
            self.assertFalse(recovery._credit_failure(json.dumps(dict(http_status=402, response={'error':error}))))
        self.assertEqual(before, self.snapshot())

    def test_both_exclusive_nonblocking_locks(self):
        for path in (self.ledger.with_suffix('.lock'), self.run / '.production.lock'):
            before = self.snapshot()
            with path.open('rb') as stream:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                with self.assertRaisesRegex(ValueError, 'lock is held'):
                    self.call()
            self.assertEqual(before, self.snapshot())

    def test_registration_path_identity_and_budget_mismatches(self):
        registration = json.loads(self.ledger.read_text())
        for key, value in [('identity', 'wrong'), ('destination', str(self.root/'other')),
                           ('project_budget_nanos', 1), ('schema', 'unknown')]:
            self.ledger.write_text(json.dumps(dict(registration, **{key: value})))
            before = self.snapshot()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'Registered run'):
                self.call()
            self.assertEqual(before, self.snapshot())

    def test_schema_mismatch_rejected_and_missing_db_never_created(self):
        self.mutate('ALTER TABLE jobs ADD COLUMN unexpected TEXT')
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'schema mismatch'):
            self.call()
        self.assertEqual(before, self.snapshot())
        path = self.run / 'journal.sqlite3'; path.rename(self.run / 'moved.sqlite3')
        with self.assertRaises(sqlite3.OperationalError):
            self.call()
        self.assertFalse(path.exists())

    def test_ambiguous_jobs_and_inconsistent_accounting_rejected(self):
        for status in ('reserved', 'dispatched', 'unresolved', 'invalid_response'):
            self.mutate("UPDATE jobs SET status=? WHERE id='c'", (status,))
            before = self.snapshot()
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, 'Ambiguous'):
                self.call()
            self.assertEqual(before, self.snapshot())
        self.mutate("UPDATE jobs SET status='pending' WHERE id='c'")
        self.meta('local_nanos', 1); before = self.snapshot()
        with self.assertRaisesRegex(ValueError, 'accounting mismatch'):
            self.call()
        self.assertEqual(before, self.snapshot())

    def test_cli_requires_assertion_and_has_no_registry_override(self):
        script = project.path('code', 'build', 'classify', 'clear_credit_halt.py')
        command = [sys.executable, str(script), '--run', str(self.run), '--reason', 'funded']
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--funding-restored', result.stderr)
        spec = importlib.util.spec_from_file_location('credit_recovery_cli_test', script)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        with patch.object(sys, 'argv', [*command[1:], '--funding-restored']), \
                patch.object(module, 'load_dotenv'), \
                patch.dict(os.environ, {'OPENROUTER_API_KEY': 'mock-key'}), \
                patch.object(module, 'checked_balance', return_value=(Decimal('1.25'), '2026-10-07T12:00:00+00:00')), \
                patch.object(module.classification_recovery, 'clear_credit_halt', return_value={}) as clear:
            module.main()
        clear.assert_called_once_with(str(self.run), funding_restored=True, reason='funded',
            verified_balance_usd=Decimal('1.25'), verified_balance_checked_at='2026-10-07T12:00:00+00:00')

    def test_provider_check_strict_decimals_and_failures_never_clear(self):
        script = project.path('code', 'build', 'classify', 'clear_credit_halt.py')
        spec = importlib.util.spec_from_file_location('credit_check_cli_test', script)
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        good = SimpleNamespace(status_code=200, text='{"data":{"total_credits":0.3,"total_usage":0.1}}')
        with patch.object(module.requests, 'get', return_value=good) as get:
            balance, timestamp = module.checked_balance('mock-key')
        self.assertEqual(balance, Decimal('0.2'))
        self.assertTrue(timestamp.endswith('+00:00'))
        get.assert_called_once_with('https://openrouter.ai/api/v1/credits',
            headers={'Authorization': 'Bearer mock-key'}, timeout=30, allow_redirects=False)
        bad = [SimpleNamespace(status_code=403, text=''),
               SimpleNamespace(status_code=200, text='bad JSON')]
        for credits, usage in [(0, 0), (1, 1.01140759), ('1', 0), (True, 0),
                               (float('nan'), 0), (float('inf'), 0), (1, -1)]:
            bad.append(SimpleNamespace(status_code=200, text=json.dumps(dict(data=dict(total_credits=credits,total_usage=usage)))))
        before = self.snapshot()
        command = ['clear-credit', '--run', str(self.run), '--funding-restored', '--reason', 'funded']
        for response in bad:
            with self.subTest(response=response), patch.object(sys, 'argv', command), \
                    patch.object(module, 'load_dotenv'), patch.dict(os.environ, {'OPENROUTER_API_KEY':'mock-key'}), \
                    patch.object(module.requests, 'get', return_value=response), \
                    patch.object(module.classification_recovery, 'clear_credit_halt') as clear:
                with self.assertRaisesRegex(ValueError, 'Provider credit check'):
                    module.main()
                clear.assert_not_called()
        with patch.object(module.requests, 'get', side_effect=module.requests.Timeout('mock secret')):
            with self.assertRaisesRegex(ValueError, 'unavailable'):
                module.checked_balance('mock-key')
        with patch.object(module.requests, 'get') as get:
            with self.assertRaisesRegex(ValueError, 'API_KEY'):
                module.checked_balance(None)
            get.assert_not_called()
        self.assertEqual(before, self.snapshot())


if __name__ == '__main__':
    unittest.main()
