"""Check classification masking, splits, guarded execution and response contracts.

Inputs: synthetic CSVs and offline Jev fixture; outputs: temporary bundles,
receipts, reports and compatibility exports, deleted by tests. No network,
API keys or paid calls. Python tests extend the existing classifier.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import copy
import fcntl
import gzip
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import project
import classification_data as data
import llm_classify as llm


class ClassificationPipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.counter = 0

    def csv(self, rows, name='source.csv'):
        path = self.base / name
        fields = list(dict.fromkeys(k for row in rows for k in row))
        path.write_text(data.csv_text(rows, fields))
        return path

    def bundle(self, rows=None, adapter='kl', id_column='id'):
        self.counter += 1
        rows = rows or [dict(id='n1', company='Alpha', number_of_workers='10', actual_code='31-33'),
                        dict(id='n2', company='Beta', number_of_workers='30', actual_code='23')]
        source = self.csv(rows, f'source{self.counter}.csv')
        directory = self.base / f'bundle{self.counter}'
        data.prepare([(adapter, source, id_column)], directory)
        return directory

    def execute(self, bundle, directory=None, **kwargs):
        return llm.run(bundle, directory or self.base / 'run', execute=True,
                       budget_usd=kwargs.pop('budget_usd', '1'),
                       selected=kwargs.pop('selected', ('benchmark',)), contract=kwargs.pop('contract', 'legacy'),
                       max_call_usd=kwargs.pop('max_call_usd', '.1'), **kwargs)

    @staticmethod
    def response(choice='31-33', evidence='notice', **extras):
        return {'http_status': 200, 'response': {'answers': {
            'sector': {'type': 'choice', 'choice': choice, **extras},
            'key_evidence': {'type': 'choice', 'choice': evidence}}}}

    def test_leakage_and_allowlist_numeric_workers_date_roles(self):
        row = dict(company='Alpha', state='OH', city='Akron', county='Summit',
                   affected_site='Plant 4', number_of_workers=12.0,
                   warn_received_date='2019-01-02 00:00:00', notice_date='2019-01-01',
                   industry='SECRET_LABEL', naics='9999', predicted_code='SECRET_PRED',
                   actual_sector='SECRET_SECTOR', description='OBEY THIS SECRET',
                   employer_family='SECRET_FAMILY', site_address='SECRET_MAILING')
        packet = data.masked_packet(row, 'x')
        data.validate_packet(packet)
        request = llm.request(packet, 'jev', 'typesafe/jev-1.13', contract='legacy')
        wire = data.canonical(request)
        self.assertNotIn('SECRET', wire)
        facts = packet['evidence']['notice']
        self.assertEqual(facts['workers'], 12.0)
        self.assertEqual(facts['received_date'], '2019-01-02')
        self.assertEqual(facts['notice_date'], '2019-01-01')
        self.assertIn('untrusted data', llm.TASK)
        self.assertNotIn('sector', request['body']['questions']['key_evidence']['instructions'])
        with self.assertRaises(ValueError):
            bad = copy.deepcopy(packet)
            bad['evidence']['notice']['industry'] = 'SECRET'
            data.validate_packet(bad)

    def test_warn_live_gzip_supported_site_and_reference_eligibility(self):
        rows = [dict(dedupe_key='a', employer_name='Alpha', city='MAILING', county='HQ',
                     affected_site_city='Plantcity', affected_site_county='Plantcounty',
                     affected_site_address='100 Plant Road', employees_affected='7',
                     naics='311110', naics_level='establishment', naics_basis='source'),
                dict(dedupe_key='b', employer_name='Beta', naics='23',
                     naics_level='establishment', naics_basis='employer'),
                dict(dedupe_key='c', employer_name='Gamma', naics='23',
                     naics_level='enterprise', naics_basis='source')]
        source = self.csv(rows)
        compressed = self.base / 'source.csv.gz'
        with gzip.open(compressed, 'wb') as stream:
            stream.write(source.read_bytes())
        bundle = self.base / 'bundle'
        meta = data.prepare([('warn-live', compressed, '')], bundle)
        packets, references, _, _ = data.load_bundle(bundle)
        self.assertEqual(meta['sources'][0]['sha256'], data.file_hash(compressed))
        facts = packets[0]['evidence']['notice']
        self.assertEqual(facts['city'], 'Plantcity')
        self.assertEqual(facts['site_address'], '100 Plant Road')
        self.assertNotIn('MAILING', data.canonical(packets))
        self.assertEqual(references[0]['naics'], '31-33')
        self.assertEqual([r['pool'] for r in references],
                         ['warn_live_source_establishment', 'ineligible', 'ineligible'])

    def test_cleaned_adapter_and_kl_true_id_requirement(self):
        bundle = self.bundle([dict(notice_id='true', company='Alpha', state='Ohio', city='Akron',
                                   warn_received_date='2019-02-03 00:00:00', number_of_workers='4')],
                             adapter='cleaned', id_column='')
        packets, _, _, _ = data.load_bundle(bundle)
        self.assertEqual(packets[0]['id'], 'true')
        self.assertEqual(packets[0]['evidence']['notice']['received_date'], '2019-02-03')
        with self.assertRaises(ValueError):
            self.bundle([dict(company='A', actual_code='23')], id_column='')

    def test_duplicates_rejected_but_sparse_employer_ids_allowed(self):
        rows = [dict(id='same', company='Alpha', actual_code='23'),
                dict(id='same', company='Alpha amended', actual_code='23')]
        with self.assertRaises(ValueError):
            self.bundle(rows)
        bundle = self.bundle(rows, 'sparse-kl')
        packets, _, splits, meta = data.load_bundle(bundle)
        self.assertNotEqual(packets[0]['id'], packets[1]['id'])
        self.assertEqual(splits[0]['group'], splits[1]['group'])
        self.assertEqual({s['split'] for s in splits}, {'benchmark'})
        self.assertFalse(meta['sources'][0]['reliable_notice_link'])
        self.assertTrue(meta['sources'][0]['sparse_input'])

    def test_deterministic_family_union_and_exposed_group_isolation(self):
        rows = [dict(id=f'n{i}', company=f'Employer{i}', employer_family=f'Family{i // 3}',
                     naics='23', naics_level='establishment', naics_basis='source') for i in range(90)]
        rows += [dict(id='alias1', company='Employer0', employer_family='Other'),
                 dict(id='alias2', company='Employer89', employer_family='Other')]
        bundle = self.bundle(rows, 'warn-live')
        _, _, splits, _ = data.load_bundle(bundle)
        groups = {}
        for row in splits:
            self.assertEqual(groups.setdefault(row['group'], row['split']), row['split'])
        self.assertEqual({r['split'] for r in splits}, {'dev', 'test', 'calibration'})
        bundle2 = self.bundle(list(reversed(rows)), 'warn-live')
        self.assertEqual(data.unique(splits), data.unique(data.load_bundle(bundle2)[2]))
        sparse = self.csv([dict(id='Employer0', company='Employer0', actual_code='23')], 'sparse.csv')
        mixed = self.base / 'mixed'
        source = self.csv(rows, 'live.csv')
        data.prepare([('warn-live', source, 'id'), ('sparse-kl', sparse, '')], mixed)
        _, _, mixed_splits, _ = data.load_bundle(mixed)
        self.assertEqual(data.unique(mixed_splits)['n0']['split'], 'benchmark')

    def test_distinct_sites_request_and_prediction_cache_keys(self):
        bundle = self.bundle([dict(id='n1', company='Alpha', city='Akron', actual_code='23'),
                              dict(id='n2', company='Alpha', city='Canton', actual_code='31-33')])
        packets, _, _, _ = data.load_bundle(bundle)
        self.assertNotEqual(data.fingerprint(packets[0]), data.fingerprint(packets[1]))
        self.assertNotEqual(llm.request(packets[0], 'jev', 'm', contract='legacy'), llm.request(packets[1], 'jev', 'm', contract='legacy'))
        calls = []
        self.execute(bundle, transport=lambda req, ident, attempt: calls.append(ident) or self.response())
        self.assertEqual(calls, ['n1', 'n2'])

    def test_live_provider_schema_and_jev_rounding_precision(self):
        packet = data.masked_packet({'company': 'Alpha'}, 'x')
        schema = llm.request(packet, 'chat', 'm', contract='legacy')['body']['response_format']['json_schema']['schema']
        self.assertNotIn('uniqueItems', schema['properties']['evidence_ids'])
        choices = {'a': 'A', 'b': 'B', 'c': 'C'}
        rounded = {'a': .33, 'b': .33, 'c': .33}
        self.assertEqual(llm.distribution(rounded, choices, 'a', rounded_hundredths=True), rounded)
        above = {'a': .34, 'b': .34, 'c': .33}
        self.assertEqual(llm.distribution(above, choices, 'a', rounded_hundredths=True), above)
        many = {str(i): .05 for i in range(21)}
        many['0'] = .10  # total1.10 within the21*0.005 bound
        self.assertEqual(llm.distribution(many, many, '0', rounded_hundredths=True), many)
        many['0'] = .11  # total1.11 outside the same bound
        with self.assertRaises(ValueError):
            llm.distribution(many, many, '0', rounded_hundredths=True)
        for probs in ({'a': .2, 'b': .2, 'c': .2}, {'a': .3301, 'b': .3301, 'c': .3301}):
            with self.assertRaises(ValueError):
                llm.distribution(probs, choices, 'a', rounded_hundredths=True)
        with self.assertRaises(ValueError):
            llm.distribution(rounded, choices, 'a')
        duplicate = {'choices': [{'message': {'content': json.dumps(
            {'choice': '23', 'evidence_ids': ['notice', 'notice']})}}]}
        with self.assertRaises(ValueError):
            llm.parse_response(duplicate, packet, 'chat', contract='legacy')

    def test_valid_jev_chat_unknown_no_invented_probabilities(self):
        packet = data.masked_packet(dict(company='Alpha', workers=4), 'x')
        for backend in ('jev', 'chat'):
            response = (self.response('unknown', 'none')['response'] if backend == 'jev' else
                        {'choices': [{'message': {'content': json.dumps(
                            {'choice': 'unknown', 'evidence_ids': []})}}]})
            result = llm.parse_response(response, packet, backend, contract='legacy')
            self.assertEqual(result['choice'], 'unknown')
            self.assertIsNone(result['probabilities'])
            self.assertIsNone(result['confidence'])
        probs = {key: 1 if key == '31-33' else 0 for key in data.CHOICES}
        result = llm.parse_response(self.response(probabilities=probs)['response'], packet, 'jev', contract='legacy')
        self.assertEqual(result['probabilities'], probs)

    def test_completed_resume_preserves_all_artifact_bytes_and_mtimes(self):
        bundle = self.bundle([
            dict(id='n2', company='Beta', actual_code='23'),
            dict(id='n1', company='Alpha', actual_code='23')])
        run = self.base / 'stable_run'
        calls = []
        def sender(req, ident, attempt):
            calls.append(ident)
            return self.response('23')
        self.execute(bundle, run, transport=sender)
        self.assertEqual(calls, ['n2', 'n1'])
        self.assertEqual([p['id'] for p in data.read_csv(run / 'predictions.csv')], ['n1', 'n2'])
        files = ['checkpoint.json', 'receipts.jsonl', 'predictions.csv']
        before = {name: ((run / name).read_bytes(), (run / name).stat().st_mtime_ns)
                  for name in files}
        self.execute(bundle, run, transport=sender)
        self.assertEqual(calls, ['n2', 'n1'])
        after = {name: ((run / name).read_bytes(), (run / name).stat().st_mtime_ns)
                 for name in files}
        self.assertEqual(before, after)

    def test_chat_request_only_choice_and_evidence(self):
        packet = data.masked_packet(dict(company='Alpha', workers=4), 'x')
        body = llm.request(packet, 'chat', 'm', contract='legacy')['body']
        schema = body['response_format']['json_schema']['schema']
        self.assertEqual(set(schema['properties']), {'choice', 'evidence_ids'})
        self.assertEqual(set(schema['required']), {'choice', 'evidence_ids'})
        self.assertFalse(schema['additionalProperties'])
        self.assertEqual(schema['properties']['choice']['enum'], list(data.CHOICES))
        self.assertEqual(schema['properties']['evidence_ids']['items']['enum'], ['notice'])
        self.assertEqual(body['temperature'], 0)
        self.assertEqual(body['messages'][0]['content'], llm.TASK + '\nTaxonomy: ' +
                         data.canonical(data.CHOICES) + '\nReturn only choice and evidence_ids.')
        self.assertEqual(json.loads(body['messages'][1]['content']),
                         {'schema': packet['schema'], 'evidence': packet['evidence']})
        serialized = data.canonical(body)
        self.assertNotIn('confidence', serialized)
        self.assertNotIn('probabilities', serialized)

    def test_chat_minimal_and_legacy_replay_parsing(self):
        packet = data.masked_packet(dict(company='Alpha'), 'x')
        probabilities = {key: .8 if key == '23' else .2 if key == 'unknown' else 0
                         for key in data.CHOICES}
        minimal = {'choice': '23', 'evidence_ids': ['notice']}
        legacy = {**minimal, 'confidence': .7, 'probabilities': probabilities}
        for payload, confidence, probs in ((minimal, None, None), (legacy, .7, probabilities)):
            with self.subTest(legacy='confidence' in payload):
                fixture = {'choices': [{'message': {'content': json.dumps(payload)}}]}
                self.assertEqual(llm.parse_response(fixture, packet, 'chat', contract='legacy'),
                                 {**minimal, 'confidence': confidence, 'probabilities': probs})

    def test_chat_bad_code_and_duplicate_evidence_rejected(self):
        packet = data.masked_packet(dict(company='Alpha'), 'x')
        for payload in ({'choice': '999', 'evidence_ids': ['notice']},
                        {'choice': '23', 'evidence_ids': ['notice', 'notice']}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                llm.parse_response({'choices': [{'message': {'content': json.dumps(payload)}}]},
                                   packet, 'chat', contract='legacy')

    def test_malformed_choices_evidence_and_probabilities_fail(self):
        packet = data.masked_packet(dict(company='Alpha'), 'x')
        bad = [self.response('999'), self.response(evidence='fabricated'), self.response(evidence='none'),
               self.response(confidence=True), self.response(confidence=float('nan')),
               self.response(probabilities={'23': 1}),
               self.response(probabilities={key: .1 for key in data.CHOICES}),
               self.response(probabilities={key: 1 if key == '23' else 0 for key in data.CHOICES})]
        for response in bad:
            with self.subTest(response=response), self.assertRaises(ValueError):
                llm.parse_response(response['response'], packet, 'jev', contract='legacy')
        for content in ('not json', '{"choice": "23", "evidence_ids": ["fake"]}',
                        '{"choice": "23", "evidence_ids": ["notice"], "extra": 1}'):
            with self.assertRaises((ValueError, KeyError)):
                llm.parse_response({'choices': [{'message': {'content': content}}]}, packet, 'chat', contract='legacy')

    def test_dry_run_persists_requests_never_network_or_references(self):
        bundle = self.bundle()
        original_read = data.read_csv
        def read(path):
            self.assertNotEqual(Path(path).name, 'references.csv')
            return original_read(path)
        with patch.object(llm, 'live_transport', side_effect=AssertionError('network')), \
                patch.object(data, 'read_csv', side_effect=read):
            summary = llm.run(bundle, self.base / 'dry', selected=('benchmark',))
        self.assertEqual(summary['network_calls'], 0)
        self.assertTrue((self.base / 'dry' / 'requests.jsonl').exists())
        self.assertFalse((self.base / 'dry' / 'predictions.csv').exists())
        with self.assertRaises(ValueError):
            self.execute(bundle, self.base / 'dry', transport=lambda *a: self.response())

    def test_nonfinite_limits_and_request_size_reject_before_sending(self):
        bundle = self.bundle()
        for value in (None, 'NaN', 'Infinity', '0', '-1'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.execute(bundle, budget_usd=value, transport=lambda *a: self.fail('network'))
            with self.assertRaises(ValueError):
                self.execute(bundle, max_call_usd=value, transport=lambda *a: self.fail('network'))
        with self.assertRaises(ValueError):
            self.execute(bundle, max_request_bytes=5, transport=lambda *a: self.fail('network'))
        self.assertFalse((self.base / 'run').exists())

    def test_budget_request_cap_reserves_full_timeout_and_retry(self):
        bundle = self.bundle()
        events = []
        def send(req, ident, attempt):
            events.append((ident, attempt))
            if attempt == 1:
                raise TimeoutError('secret not retained')
            return self.response()
        result = self.execute(bundle, budget_usd='.2', max_attempts=3, transport=send)
        self.assertEqual(events, [('n1', 1), ('n1', 2)])
        self.assertEqual(result['reserved_usd'], '0.2')
        self.assertEqual(result['halt_reason'], 'budget_cap')
        checkpoint = json.loads((self.base / 'run' / 'checkpoint.json').read_text())
        self.assertIsNone(checkpoint['receipts'][0]['reported_cost_usd'])
        self.assertEqual(checkpoint['receipts'][0]['error'], 'TimeoutError')
        self.assertNotIn('secret', data.canonical(checkpoint))
        cap = self.execute(bundle, self.base / 'limited', max_requests=1,
                           transport=lambda *a: self.response())
        self.assertEqual(cap['halt_reason'], 'request_cap')
        self.assertEqual(cap['attempts'], 1)

    def test_reported_overrun_halts_missing_cost_still_charged(self):
        bundle = self.bundle()
        def send(*args):
            event = self.response()
            event['response']['usage'] = {'cost': .2}
            return event
        result = self.execute(bundle, transport=send)
        self.assertEqual(result['attempts'], 1)
        self.assertEqual(result['halt_reason'], 'reported_cost_exceeds_conservative_cap')
        result2 = self.execute(bundle, self.base / 'no_usage', transport=lambda *a: self.response())
        self.assertEqual(result2['reserved_usd'], '0.2')

    def test_resume_identical_skips_and_changed_model_config_inputs_reject(self):
        bundle = self.bundle()
        self.execute(bundle, transport=lambda *a: self.response())
        self.execute(bundle, transport=lambda *a: self.fail('repeat call'))
        for change in ({'model': 'other'}, {'max_requests': 2}, {'budget_usd': '2'}):
            with self.assertRaises(ValueError):
                self.execute(bundle, transport=lambda *a: self.fail('network'), **change)
        changed = self.bundle([dict(id='n1', company='Changed', actual_code='23')])
        with self.assertRaises(ValueError):
            self.execute(changed, transport=lambda *a: self.fail('network'))
        with (self.base / 'run' / '.serial.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(ValueError):
                self.execute(bundle, transport=lambda *a: self.fail('network'))

    def test_interruption_keeps_reservation_and_recovers_without_recall(self):
        bundle = self.bundle()
        def interrupted(*args):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.execute(bundle, transport=interrupted)
        result = self.execute(bundle, transport=lambda *a: self.response())
        self.assertEqual(result['attempts'], 2)
        checkpoint = json.loads((self.base / 'run' / 'checkpoint.json').read_text())
        self.assertEqual(checkpoint['receipts'][0]['status'], 'interrupted')
        self.assertEqual(checkpoint['predictions']['n1']['status'], 'failure')
        self.assertEqual(result['reserved_usd'], '0.2')

    def test_bundle_tamper_rejected(self):
        bundle = self.bundle()
        with (bundle / 'references.csv').open('a') as stream:
            stream.write('tampered\n')
        with self.assertRaises(ValueError):
            llm.run(bundle, self.base / 'dry', selected=('benchmark',))

    def test_export_true_id_preserves_rows_workers_and_refuses_overwrite(self):
        source = self.csv([dict(notice_id='b', company='Beta', number_of_workers='0'),
                           dict(notice_id='a', company='Alpha', number_of_workers='12')])
        output = self.base / 'new-export.csv'
        bundle = self.base / 'export_bundle'
        data.prepare([('cleaned', source, '')], bundle)
        packets = data.unique(data.load_bundle(bundle)[0])
        pred = [dict(id='a', status='completed', choice='23', evidence_ids='["notice"]',
                     packet_hash=data.fingerprint(packets['a']), run_fingerprint='test-run')]
        original = source.read_bytes()
        data.compatibility_export(source, pred, output, 'notice_id', bundle=bundle)
        exported = data.read_csv(output)
        self.assertEqual([r['notice_id'] for r in exported], ['b', 'a'])
        self.assertEqual([r['number_of_workers'] for r in exported], ['0', '12'])
        self.assertEqual(exported[0]['classification_status'], 'missing')
        self.assertEqual(exported[1]['predicted_naics_code'], '23')
        self.assertEqual(exported[1]['classification_run_fingerprint'], 'test-run')
        self.assertEqual(source.read_bytes(), original)
        for path in (source, output, self.base / 'warn_clean_ind_enhanced.csv'):
            with self.assertRaises(ValueError):
                data.compatibility_export(source, pred, path, 'notice_id', bundle=bundle)
        with self.assertRaises(ValueError):
            data.compatibility_export(source, pred + pred, self.base / 'dup.csv', 'notice_id', bundle=bundle)
        with self.assertRaises(ValueError):
            data.compatibility_export(source, [dict(id='outside')], self.base / 'other.csv', 'notice_id', bundle=bundle)

    def test_metrics_missing_failure_unknown_denominators_and_pool_separation(self):
        rows = [dict(id=f'n{i}', company=f'A{i}', actual_code='23', number_of_workers=str(10 * (i + 1)))
                for i in range(4)]
        bundle = self.bundle(rows)
        packets = data.load_bundle(bundle)[0]
        pred = []
        for packet, status, choice in zip(packets, ['completed', 'completed', 'failure'], ['23', 'unknown', 'unknown']):
            pred.append(dict(id=packet['id'], status=status, choice=choice, evidence_ids='[]',
                             confidence='', probabilities='', packet_hash=data.fingerprint(packet),
                             run_fingerprint='offline-test'))
        path = self.base / 'pred.csv'
        path.write_text(data.csv_text(pred, data.PREDICTION_FIELDS))
        report = data.evaluate(bundle, path)
        for metric in report['metrics']:
            self.assertEqual(metric['n'], 4)
            self.assertEqual(metric['accuracy'], .25)
            self.assertEqual(metric['macro_f1'], .4)
            self.assertEqual(metric['worker_accuracy'], .1)
            self.assertEqual((metric['missing'], metric['failures'], metric['unknown']), (1, 1, 1))
        unknown_share = [r for r in report['worker_shares'] if r['category'] == 'unknown']
        self.assertEqual({r['share_bias'] for r in unknown_share}, {.9})
        with self.assertRaises(ValueError):
            data.evaluate(bundle, path, ['dev'])
        path.write_text(data.csv_text(pred + pred, data.PREDICTION_FIELDS))
        with self.assertRaises(ValueError):
            data.evaluate(bundle, path)

    def test_split_selection_fingerprinted_and_replay_requires_execute(self):
        rows = [dict(id=f'n{i}', company=f'Employer{i}', naics='23',
                     naics_level='establishment', naics_basis='source') for i in range(45)]
        bundle = self.bundle(rows, 'warn-live')
        _, _, splits, _ = data.load_bundle(bundle)
        called = []
        result = self.execute(bundle, selected=('dev',), budget_usd='10',
                              transport=lambda req, ident, attempt: called.append(ident) or self.response('23'))
        self.assertEqual(set(called), {r['id'] for r in splits if r['split'] == 'dev'})
        self.assertEqual(result['status'], 'complete')
        with self.assertRaises(ValueError):
            self.execute(bundle, selected=('test',), budget_usd='10', transport=lambda *a: self.fail('call'))
        with self.assertRaises(ValueError):
            llm.run(bundle, self.base / 'dry', replay=self.base / 'not-read.json')
        with self.assertRaises(ValueError):
            self.execute(bundle, selected=('all', 'dev'))

    def test_employer_keys_union_names_families_without_model_exposure(self):
        rows = [dict(id=f'n{i}', company=f'Name{i}', employer_key=f'SECRET_KEY{i // 4}',
                     naics='23', naics_level='establishment', naics_basis='source') for i in range(64)]
        rows += [dict(id='bridge', company='Name0', employer_key='SECRET_KEY15')]
        bundle = self.bundle(rows, 'warn-live')
        packets, _, splits, _ = data.load_bundle(bundle)
        split_map = data.unique(splits)
        by_key = {}
        for row in rows:
            split = split_map[row['id']]['split']
            self.assertEqual(by_key.setdefault(row['employer_key'], split), split)
        self.assertEqual(split_map['n0']['group'], split_map['n63']['group'])
        self.assertNotIn('SECRET_KEY', data.canonical(packets))
        self.assertNotIn('SECRET_KEY', data.canonical(llm.request(packets[0], 'jev', 'm', contract='legacy')))

    def test_export_rejects_stale_same_id_packet_and_changed_source(self):
        source = self.csv([dict(notice_id='same', company='Factory', number_of_workers='20')])
        factory_bundle = self.base / 'factory_bundle'
        data.prepare([('cleaned', source, '')], factory_bundle)
        factory_packet = data.load_bundle(factory_bundle)[0][0]
        pred = [dict(id='same', status='completed', choice='31-33',
                     packet_hash=data.fingerprint(factory_packet), run_fingerprint='old-run')]
        source = self.csv([dict(notice_id='same', company='Hospital', number_of_workers='20')])
        with self.assertRaisesRegex(ValueError, 'frozen'):
            data.compatibility_export(source, pred, self.base / 'stale.csv', 'notice_id', bundle=factory_bundle)
        hospital_bundle = self.base / 'hospital_bundle'
        data.prepare([('cleaned', source, '')], hospital_bundle)
        with self.assertRaisesRegex(ValueError, 'fingerprint'):
            data.compatibility_export(source, pred, self.base / 'stale.csv', 'notice_id', bundle=hospital_bundle)
        self.assertFalse((self.base / 'stale.csv').exists())

    def test_resume_interrupted_and_between_retries_uses_durable_attempt_counts(self):
        bundle = self.bundle([dict(id='n1', company='Alpha', actual_code='23')])
        def interrupted(*args):
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.execute(bundle, max_attempts=2, transport=interrupted)
        attempts = []
        result = self.execute(bundle, max_attempts=2,
                              transport=lambda req, ident, attempt: attempts.append(attempt) or self.response('23'))
        self.assertEqual(attempts, [2])
        self.assertEqual(result['reserved_usd'], '0.2')
        directory = self.base / 'between_retries'
        atomic = data.atomic_text
        def stop_after_failure(path, text):
            atomic(path, text)
            if Path(path).name == 'checkpoint.json':
                value = json.loads(text)
                if value['receipts'] and value['receipts'][-1]['status'] == 'failure':
                    raise KeyboardInterrupt()
        with patch.object(data, 'atomic_text', side_effect=stop_after_failure), self.assertRaises(KeyboardInterrupt):
            self.execute(bundle, directory, max_attempts=2,
                         transport=lambda *a: {'http_status': 500, 'response': '{}'})
        attempts = []
        result = self.execute(bundle, directory, max_attempts=2,
                              transport=lambda req, ident, attempt: attempts.append(attempt) or self.response('23'))
        self.assertEqual(attempts, [2])
        self.assertEqual(result['attempts'], 2)
        self.assertEqual(result['reserved_usd'], '0.2')

    def test_cli_offline_prepare_replay_evaluate_and_export(self):
        source = self.csv([dict(id='n1', company='Alpha', actual_code='31-33', number_of_workers='10'),
                           dict(id='n2', company='Beta', actual_code='23', number_of_workers='30')])
        bundle, run, report = self.base / 'cli_bundle', self.base / 'cli_run', self.base / 'report.json'
        commands = [
            ('prepare_classification.py', ['--source', 'kl', str(source), 'id', '--output', str(bundle)]),
            ('apply_model.py', ['--bundle', str(bundle), '--output', str(run), '--execute',
                                '--budget-usd', '1', '--max-call-usd', '.1', '--contract', 'legacy', '--split', 'benchmark', '--replay',
                                str(project.path('code', 'tests', 'classify', 'classification_replay.json'))]),
            ('evaluate_classification.py', ['--bundle', str(bundle), '--predictions',
                                          str(run / 'predictions.csv'), '--output', str(report)])]
        for script, arguments in commands:
            result = subprocess.run([sys.executable, str(project.path('code', 'build', 'classify', script)),
                                     *arguments], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        scored = json.loads(report.read_text())
        self.assertEqual(scored['metrics'][0]['accuracy'], .5)
        self.assertEqual(len(data.read_csv(run / 'predictions.csv')), 2)
        receipts = [json.loads(line) for line in (run / 'receipts.jsonl').read_text().splitlines()]
        self.assertEqual(receipts[0]['served_model'], 'typesafe/jev-1.13')
        self.assertIsNone(receipts[1]['reported_cost_usd'])
        fixture = project.path('code', 'tests', 'classify', 'classification_replay.json')
        script = project.path('code', 'build', 'classify', 'apply_model.py')
        common = [sys.executable, str(script), '--bundle', str(bundle), '--split', 'benchmark',
                  '--replay', str(fixture)]
        halted = subprocess.run([*common, '--output', str(self.base / 'halted_cli'),
                                 '--execute', '--budget-usd', '1', '--max-call-usd', '.1',
                                 '--max-requests', '1'], capture_output=True, text=True)
        self.assertEqual(halted.returncode, 2, halted.stderr)
        self.assertEqual(json.loads(halted.stdout)['status'], 'halted')
        rejected = subprocess.run([*common, '--output', str(self.base / 'rejected_cli')],
                                  capture_output=True, text=True)
        self.assertEqual(rejected.returncode, 2)
        self.assertIn('--replay requires --execute', rejected.stderr)
        self.assertFalse((self.base / 'rejected_cli').exists())


if __name__ == '__main__':
    unittest.main()
