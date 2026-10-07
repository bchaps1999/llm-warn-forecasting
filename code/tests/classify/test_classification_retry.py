"""Check exact manual credit recovery, accounting and immutable parent history.

Python extends classification tests. Inputs: temporary synthetic journals and
injected responses. Outputs: assertions on full merge, locks, budget and identity.
No network, paid calls, API keys or real production journal changes.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -p test_classification_retry.py -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch
import classification_data as data
import classification_journal as journal
import classification_retry as retry
import llm_classify as llm


class ClassificationRetryTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name);self.bundle=self.root/'bundle'
        source=self.root/'source.csv';source.write_text('dedupe_key,employer_name,employees_affected\na,A,1\nb,B,2\n')
        data.prepare([('warn-live',source,'')],self.bundle)
        self.run=self.root/'production';self.ledger=self.root/'registry.json'
        self.good=dict(http_status=200,response=dict(model='typesafe/jev-1.13-20260917',usage=dict(cost='0.00005'),
            answers=dict(sector=dict(type='choice',choice='23',probabilities={k:float(k=='23') for k in data.NAICS_CODES}),
                key_evidence=dict(type='choice',choice='none'))))
        bad=dict(http_status=402,response=json.dumps(dict(error=dict(message='Insufficient credits',metadata=dict(limit_source='openrouter_credits')))))
        journal.run_production(self.bundle,self.run,execute=True,workers=1,max_tokens=1600,max_requests=2,
            failure_threshold=10,served_model='typesafe/jev-1.13-20260917',prior_spend_usd='0',project_ledger_path=self.ledger,
            transport=lambda request,ident,attempt:bad if ident=='b' else self.good)

    def snapshot(self):
        with closing(sqlite3.connect(self.run/'journal.sqlite3')) as c:
            return c.execute('SELECT * FROM jobs ORDER BY ordinal').fetchall(),c.execute('SELECT * FROM meta ORDER BY key').fetchall()

    def call(self,**kwargs):
        options=dict(execute=True,expected_failures=1,project_ledger_path=self.ledger)
        options.update(kwargs)
        def runner(*args,**opts):
            if opts.get('execute'): opts['transport']=lambda *unused:self.good
            return llm.run(*args,**opts)
        return retry.recover_declines(self.run,self.bundle,self.root/'recovery',runner=runner,**options)

    def test_full_merge_preserves_parent_and_counts_old_plus_new_cost(self):
        before=self.snapshot();registration=self.ledger.read_bytes()
        result=self.call()
        self.assertEqual(self.snapshot(),before);self.assertEqual(self.ledger.read_bytes(),registration)
        self.assertEqual(result['rows'],2);self.assertEqual(result['recovered'],1)
        self.assertEqual(result['project_accounted_nanos'],1600000)
        rows=data.read_csv(self.root/'recovery'/'predictions.csv')
        self.assertEqual({r['id'] for r in rows},{'a','b'})
        self.assertTrue(all(r['status']=='completed' for r in rows))
        original=json.loads(before[0][0][-3])
        merged=data.unique(rows)['a']
        self.assertEqual(original['probabilities'],merged['probabilities'])
        self.assertEqual(original['run_fingerprint'],merged['run_fingerprint'])
        with self.assertRaises(FileExistsError):self.call()

    def test_dry_run_never_sends_or_merges(self):
        result=self.call(execute=False)
        self.assertEqual(result['model_calls'],0)
        self.assertFalse((self.root/'recovery'/'predictions.csv').exists())

    def test_response_model_mismatch_stops_without_merge(self):
        self.good['response']['model']='different'
        with self.assertRaisesRegex(ValueError,'served-model'):self.call()
        self.assertFalse((self.root/'recovery'/'predictions.csv').exists())
        self.assertTrue((self.root/'recovery'/'reservation.json').exists())

    def test_pending_parent_and_noncredit_failures_rejected(self):
        with closing(sqlite3.connect(self.run/'journal.sqlite3')) as c:
            with c:c.execute("UPDATE jobs SET status='pending' WHERE id='b'")
        with self.assertRaisesRegex(ValueError,'finish'):self.call()

    def test_exact_request_and_original_cap_required(self):
        with closing(sqlite3.connect(self.run/'journal.sqlite3')) as c:
            with c:c.execute("UPDATE jobs SET request_hash='wrong' WHERE id='b'")
        with self.assertRaisesRegex(ValueError,'identity'):self.call()

    def test_reparsed_vector_mismatch_rejected(self):
        def runner(*args,**opts):
            if opts.get('execute'):opts['transport']=lambda *unused:self.good
            result=llm.run(*args,**opts)
            if opts.get('execute'):
                p=args[1]/'checkpoint.json';cp=json.loads(p.read_text())
                cp['predictions']['b']['probabilities']='{}';p.write_text(json.dumps(cp))
            return result
        with self.assertRaisesRegex(ValueError,'prediction mismatch'):
            retry.recover_declines(self.run,self.bundle,self.root/'recovery',execute=True,
                expected_failures=1,project_ledger_path=self.ledger,runner=runner)

    def test_registration_prevents_new_directory_duplicate_after_success(self):
        self.call()
        with self.assertRaisesRegex(ValueError,'already registered'):
            retry.recover_declines(self.run,self.bundle,self.root/'other',execute=True,
                expected_failures=1,project_ledger_path=self.ledger)

    def test_null_usage_retains_new_cap(self):
        self.good['response']['usage']=None
        result=self.call()
        self.assertEqual(result['project_accounted_nanos'],3050000)

    def test_fingerprint_and_prediction_id_recomputed(self):
        for corruption in ('fingerprint','prediction_id'):
            with self.subTest(corruption=corruption):
                target=self.root/corruption
                def runner(*args,**opts):
                    if opts.get('execute'):opts['transport']=lambda *unused:self.good
                    result=llm.run(*args,**opts)
                    if opts.get('execute'):
                        p=args[1]/'checkpoint.json';cp=json.loads(p.read_text())
                        if corruption=='fingerprint':
                            cp['run_fingerprint']='wrong'
                            cp['predictions']['b']['run_fingerprint']='wrong'
                            cp['receipts'][0]['run_fingerprint']='wrong'
                        else:cp['predictions']['b']['id']='wrong'
                        p.write_text(json.dumps(cp))
                    return result
                with self.assertRaisesRegex(ValueError,'fingerprint|coverage'):
                    retry.recover_declines(self.run,self.bundle,target,execute=True,
                        expected_failures=1,project_ledger_path=self.ledger,runner=runner)
                # Independent mocked scenario; production registration unchanged.
                self.ledger.with_name(self.ledger.stem+'.credit_recovery.json').unlink()

    def test_noncredit_failure_rejected(self):
        with closing(sqlite3.connect(self.run/'journal.sqlite3')) as c:
            with c:c.execute("UPDATE jobs SET response=? WHERE id='b'",(json.dumps(dict(http_status=500,response={})),))
        with self.assertRaisesRegex(ValueError,'confirmed credit'):self.call()

    def test_insufficient_project_budget_rejected_before_reservation(self):
        with closing(sqlite3.connect(self.run/'journal.sqlite3')) as c:
            config=json.loads(c.execute("SELECT value FROM meta WHERE key='config'").fetchone()[0])
            config['project_budget_nanos']=2000000
            with c:c.execute("UPDATE meta SET value=? WHERE key='config'",(json.dumps(config),))
        registration=json.loads(self.ledger.read_text());registration['project_budget_nanos']=2000000
        self.ledger.write_text(json.dumps(registration))
        with self.assertRaisesRegex(ValueError,'budget insufficient'):self.call()
        self.assertFalse(self.ledger.with_name(self.ledger.stem+'.credit_recovery.json').exists())

    def test_explicit_reviewed_gateway_id_only(self):
        with closing(sqlite3.connect(self.run/'journal.sqlite3')) as c:
            with c:c.execute("UPDATE jobs SET response=? WHERE id='b'",(json.dumps(dict(http_status=502,response='<title>502 Bad Gateway</title>')),))
        with self.assertRaisesRegex(ValueError,'confirmed credit'):self.call()
        result=self.call(gateway_failure_ids=('b',))
        self.assertEqual(result['recovered'],1)
