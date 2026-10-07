"""Check forced sector probability contracts and expected-worker accounting.

Inputs: synthetic packets, responses and frozen temporary bundles. Outputs:
temporary predictions and monthly totals. No network, API keys or paid calls.
Python tests extend the existing classification pipeline.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import json
import hashlib
import math
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import classification_data as data
import llm_classify as llm
import classification_aggregation as allocation
from classification_aggregation import aggregate


class ProbabilityContractTest(unittest.TestCase):
    def packet(self):
        return data.masked_packet({'company': 'Alpha'}, 'n')

    def vector(self, value=.05):
        return dict.fromkeys(data.NAICS_CODES, value)

    def chat(self, probs, choice='11', evidence=None):
        return {'choices': [{'message': {'content': json.dumps(
            dict(choice=choice, evidence_ids=evidence or [], probabilities=probs))}}]}

    def jev(self, probs, choice='11'):
        return {'answers': {'sector': dict(type='choice', choice=choice, probabilities=probs),
                            'key_evidence': dict(type='choice', choice='none')}}

    def test_requests_force_twenty_sectors_and_probability_output(self):
        packet = self.packet()
        jev = llm.request(packet, 'jev', 'm')['body']
        self.assertEqual(set(jev['questions']['sector']['criteria']), set(data.NAICS_CODES))
        chat = llm.request(packet, 'chat', 'm')['body']
        schema = chat['response_format']['json_schema']['schema']
        self.assertIn('probabilities', schema['required'])
        self.assertNotIn('unknown', schema['properties']['choice']['enum'])
        self.assertNotIn('Use unknown', chat['messages'][0]['content'])

    def test_definition_profile_changes_only_ordered_criteria(self):
        packet = self.packet()
        original = llm.request(packet, 'jev', 'm')['body']
        defined = llm.request(packet, 'jev', 'm', prompt_profile='definitions')['body']
        self.assertEqual(original['state'], defined['state'])
        self.assertEqual(original['questions']['key_evidence'], defined['questions']['key_evidence'])
        self.assertEqual(original['questions']['sector']['instructions'], defined['questions']['sector']['instructions'])
        self.assertEqual(list(defined['questions']['sector']['criteria']), list(data.NAICS_CODES))
        for code, name in data.NAICS_CODES.items():
            self.assertTrue(defined['questions']['sector']['criteria'][code].startswith(name + '. '))
        self.assertEqual(llm.criteria(), data.NAICS_CODES)
        for contract, profile in [('legacy', 'definitions'), ('probability', 'missing')]:
            with self.assertRaises(ValueError):
                llm.request(packet, 'jev', 'm', contract=contract, prompt_profile=profile)

    def test_forced_choice_empty_evidence_and_deterministic_tie(self):
        parsed = llm.parse_response(self.chat(self.vector(), '92'), self.packet(), 'chat')
        self.assertEqual(parsed['choice'], '11')
        self.assertEqual(parsed['provider_choice'], '92')
        self.assertEqual(parsed['evidence_ids'], [])
        self.assertAlmostEqual(sum(parsed['probabilities'].values()), 1)
        with self.assertRaises(ValueError):
            llm.parse_response(self.chat(self.vector(), 'unknown'), self.packet(), 'chat')

    def test_chat_missing_invalid_and_duplicate_probabilities(self):
        for probs in (None, {**self.vector(), 'unknown': 0}, self.vector(.06),
                      {**self.vector(), '11': True}, {**self.vector(), '11': float('nan')}):
            with self.subTest(probs=probs), self.assertRaises(ValueError):
                llm.parse_response(self.chat(probs), self.packet(), 'chat')
        with self.assertRaises(ValueError):
            llm.parse_response(self.chat(self.vector(), choice=None), self.packet(), 'chat')
        content = json.dumps(dict(choice='11', evidence_ids=[], probabilities=self.vector()))
        content = content.replace('"11": 0.05', '"11": 0.05, "11": 0.05')
        with self.assertRaises(ValueError):
            llm.parse_response({'choices': [{'message': {'content': content}}]}, self.packet(), 'chat')

    def test_jev_projection_preserves_rounding_intervals_and_raw_values(self):
        raw = self.vector(.05)
        raw['11'] = .04
        result = llm.parse_response(self.jev(raw, '21'), self.packet(), 'jev')
        self.assertEqual(result['raw_probabilities'], raw)
        self.assertEqual(result['probability_transform'], 'jev_hundredth_interval_projection')
        self.assertAlmostEqual(sum(result['probabilities'].values()), 1)
        for key, value in result['probabilities'].items():
            self.assertLessEqual(abs(value - raw[key]), .005 + 1e-12)
        with self.assertRaises(ValueError):
            llm.parse_response(self.jev(self.vector(.06)), self.packet(), 'jev')
        with self.assertRaises(ValueError):
            llm.parse_response(self.jev(None), self.packet(), 'jev')

    def test_validator_dependency_change_rejects_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'source.csv'
            source.write_text(data.csv_text([dict(id='n', company='Alpha')], ['id', 'company']))
            bundle = root / 'bundle'
            data.prepare([('kl', source, 'id')], bundle)
            args = dict(execute=True, selected=('benchmark',), budget_usd='1', max_call_usd='.01',
                        transport=lambda *args: {'http_status': 200, 'response': self.jev(self.vector())})
            llm.run(bundle, root / 'run', **args)
            original = data.file_hash
            with patch.object(data, 'file_hash', side_effect=lambda p: 'changed' if str(p)==str(llm.scores.__file__) else original(p)):
                with self.assertRaisesRegex(ValueError, 'Resume inputs'):
                    llm.run(bundle, root / 'run', **args)

    def test_prompt_profile_is_frozen_in_run_identity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'source.csv'
            source.write_text(data.csv_text([dict(id='n', company='Alpha')], ['id', 'company']))
            bundle = root / 'bundle'
            data.prepare([('kl', source, 'id')], bundle)
            labels = llm.run(bundle, root / 'labels', selected=('benchmark',))
            definitions = llm.run(bundle, root / 'definitions', selected=('benchmark',), prompt_profile='definitions')
            self.assertNotEqual(labels['run_fingerprint'], definitions['run_fingerprint'])
            self.assertEqual(definitions['config']['taxonomy'], llm.criteria(prompt_profile='definitions'))
            args = dict(execute=True, selected=('benchmark',), budget_usd='1', max_call_usd='.01',
                        transport=lambda *args: {'http_status': 200, 'response': self.jev(self.vector())})
            llm.run(bundle, root / 'run', **args)
            with self.assertRaisesRegex(ValueError, 'Resume inputs'):
                llm.run(bundle, root / 'run', prompt_profile='definitions', **args)

    def test_provider_choice_disagreement_is_diagnostic_for_jev_only(self):
        raw = dict.fromkeys(data.NAICS_CODES, 0.)
        raw['11'], raw['81'], raw['23'] = .29, .30, .41
        result = llm.parse_response(self.jev(raw, '11'), self.packet(), 'jev')
        self.assertEqual(result['provider_choice'], '11')
        self.assertEqual(result['choice'], '23')
        self.assertFalse(result['provider_choice_is_raw_argmax'])
        self.assertFalse(result['provider_choice_rounding_compatible'])
        legacy = self.jev({**raw, 'unknown': 0}, '11')
        legacy['answers']['key_evidence']['choice'] = 'notice'
        with self.assertRaisesRegex(ValueError, 'Choice conflicts'):
            llm.parse_response(legacy, self.packet(), 'jev', contract='legacy')
        with self.assertRaises(ValueError):
            llm.parse_response(self.chat(raw, '11'), self.packet(), 'chat')

    def test_monthly_hard_expected_and_unallocated_workers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'input.csv'
            rows = [dict(id='a', company='Alpha', state='OH', received_date='2020-01-15', workers=10),
                    dict(id='b', company='Beta', state='OH', received_date='2020-01-16', workers=30),
                    dict(id='c', company='Gamma', state='OH', workers=5),
                    dict(id='d', company='Delta', state='OH', received_date='2020-01-17')]
            source.write_text(data.csv_text(rows, list(rows[0])))
            bundle = root / 'bundle'
            data.prepare([('kl', source, 'id')], bundle)
            packets, _, _, _ = data.load_bundle(bundle, include_references=False)
            predictions = []
            for packet in packets:
                ident = packet['id']
                row = dict(id=ident, status='completed' if ident=='a' else 'failure', choice='11',
                           probabilities=data.canonical(self.vector()), prediction_contract='probability',
                           packet_hash=data.fingerprint(packet), run_fingerprint='same')
                predictions.append(row)
            pred = root / 'pred.csv'
            pred.write_text(data.csv_text(predictions, list(predictions[0])))
            output = root / 'aggregate'
            saved_hash = hashlib.sha256(pred.read_bytes()).hexdigest()
            original_validator = allocation.validate_distribution
            def replace_during_processing(*args):
                result = original_validator(*args)
                pred.write_text('id,status\n')
                return result
            with patch.object(allocation, 'validate_distribution', side_effect=replace_during_processing):
                manifest = aggregate(bundle, pred, output, 'received_date')
            self.assertEqual(manifest['predictions_sha256'], saved_hash)
            self.assertNotEqual(manifest['predictions_sha256'], hashlib.sha256(pred.read_bytes()).hexdigest())
            totals = data.read_csv(output / 'sector_totals.csv')
            self.assertAlmostEqual(sum(float(r['expected_workers']) for r in totals), 10)
            self.assertEqual(sum(float(r['hard_workers']) for r in totals), 10)
            account = data.read_csv(output / 'accounting.csv')
            self.assertEqual(sum(float(r['known_workers']) for r in account), 45)
            self.assertEqual(sum(float(r['unallocated_workers']) for r in account), 35)
            self.assertEqual(sum(int(r['missing_worker_rows']) for r in account), 1)
            self.assertFalse(manifest['probabilities_calibrated'])
            with self.assertRaises(FileExistsError):
                aggregate(bundle, pred, output, 'received_date')


if __name__ == '__main__':
    unittest.main()
