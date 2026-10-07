"""Check forced probability contracts and analytical evaluation identities.

Python tests extend the existing classifier. Inputs: synthetic probabilities
and temporary bundles. Outputs: assertions; temporary files are deleted.
No network, API keys or paid calls.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -p test_classification_scores.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import json
import math
import tempfile
import unittest
from pathlib import Path

import classification_data as data
from classification_scores import (
    ROUNDING_POLICY, aggregate_probabilities, probability_report,
    provider_choice_rounding_compatible, rounding_log_loss_bounds, validate_distribution,
)


class ClassificationScoresTest(unittest.TestCase):
    def vector(self, **values):
        return {code: values.get(code, 0.0) for code in data.NAICS_CODES}

    def prediction(self, probabilities, choice='23', status='completed'):
        return dict(status=status, choice=choice, probabilities=probabilities)

    def report(self, vectors, actual=None, weights=None, mapping=None):
        return probability_report(actual or ['23'] * len(vectors),
                                  [self.prediction(p) for p in vectors],
                                  weights if weights is not None else [1] * len(vectors),
                                  data.NAICS_CODES, mapping)

    def test_perfect_and_bin_one(self):
        report = self.report([self.vector(**{'23': 1})], weights=[12])
        for scores in (report['unweighted'], report['worker_weighted']):
            self.assertEqual(scores['log_loss'], 0)
            self.assertEqual(scores['brier'], 0)
            self.assertEqual(scores['probability_argmax_accuracy'], 1)
        self.assertEqual(report['ece'], 0)
        self.assertEqual(report['reliability_bins'][9]['count'], 1)
        self.assertEqual(sum(b['count'] for b in report['reliability_bins']), 1)
        self.assertEqual(report['scored_workers'], 12)

    def test_uniform_and_zero_log_loss(self):
        uniform = dict.fromkeys(data.NAICS_CODES, 1 / 20)
        scores = self.report([uniform])['unweighted']
        self.assertAlmostEqual(scores['log_loss'], math.log(20))
        self.assertAlmostEqual(scores['brier'], .95)
        report = probability_report(['23'], [self.prediction(self.vector(**{'22': 1}), '22')],
                                    [2], data.NAICS_CODES)
        self.assertIsNone(report['unweighted']['log_loss'])
        self.assertTrue(report['unweighted']['log_loss_infinite'])
        self.assertAlmostEqual(report['unweighted']['clipped_log_loss_eps_1e_15'], -math.log(1e-15))
        self.assertEqual(report['zero_actual_probability_count'], 1)
        self.assertEqual(report['zero_actual_probability_workers'], 2)
        self.assertEqual(report['unweighted']['brier'], 2)

    def test_strict_validation(self):
        valid = self.vector(**{'23': 1})
        self.assertEqual(validate_distribution(json.dumps(valid), data.NAICS_CODES, '23'), valid)
        bad = [None, [], {}, {**valid, 'unknown': 0},
               {k: v for k, v in valid.items() if k != '92'},
               {**valid, '23': True}, {**valid, '23': float('nan')},
               {**valid, '23': float('inf')}, {**valid, '23': -1},
               {**valid, '23': 1.01}, {**valid, '23': '1'},
               {**valid, '23': .9}, {**valid, '23': 10 ** 1000}, '{"23":1,"23":0}']
        for value in bad:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_distribution(value, data.NAICS_CODES, '23')
        with self.assertRaises(ValueError):
            validate_distribution(valid, data.NAICS_CODES, '22')
        with self.assertRaises(ValueError):
            validate_distribution(valid, data.NAICS_CODES, [])
        validate_distribution(self.vector(**{'22': .5, '23': .5}), data.NAICS_CODES, '23')
        validate_distribution({**valid, '22': 5e-7}, data.NAICS_CODES, '23')

    def test_weights_and_expected_shares(self):
        vectors = [self.vector(**{'23': 1}), self.vector(**{'23': .5, '22': .5})]
        report = self.report(vectors, weights=[1, 3])
        self.assertAlmostEqual(report['unweighted']['log_loss'], math.log(2) / 2)
        self.assertAlmostEqual(report['worker_weighted']['log_loss'], 3 * math.log(2) / 4)
        self.assertAlmostEqual(report['worker_weighted']['brier'], .375)
        shares = {r['category']: r for r in report['expected_worker_shares']}
        self.assertEqual(shares['23']['expected_workers'], 2.5)
        self.assertEqual(shares['22']['expected_share_scored_workers'], .375)
        self.assertAlmostEqual(report['ece'], .25)
        self.assertAlmostEqual(report['worker_ece'], .375)
        zero = self.report(vectors, weights=[0, 0])
        self.assertIsNone(zero['worker_weighted']['brier'])
        for weights in ([1, -1], [1, float('nan')], [1, True]):
            with self.assertRaises(ValueError):
                self.report(vectors, weights=weights)
        with self.assertRaises(ValueError):
            self.report(vectors, weights=[1])
        zero_actual = probability_report(['23', '23'],
            [self.prediction(vectors[0]), self.prediction(self.vector(**{'22': 1}), '22')],
            [1, 0], data.NAICS_CODES)
        self.assertTrue(zero_actual['unweighted']['log_loss_infinite'])
        self.assertFalse(zero_actual['worker_weighted']['log_loss_infinite'])
        self.assertEqual(zero_actual['worker_weighted']['log_loss'], 0)

    def test_failures_missing_and_legacy_are_not_scored(self):
        valid = self.vector(**{'23': 1})
        predictions = [self.prediction(valid), self.prediction(valid, status='failure'),
                       {}, self.prediction({**valid, 'unknown': 0}), self.prediction(''),
                       self.prediction(valid, choice='22')]
        report = probability_report(['23'] * 6, predictions, [1, 2, 3, 4, 5, 6], data.NAICS_CODES)
        self.assertEqual((report['scored_n'], report['missing_probability_count'],
                          report['invalid_probability_count']), (1, 3, 2))
        self.assertEqual(report['probability_coverage'], 1 / 6)
        self.assertEqual(report['worker_coverage'], 1 / 21)
        self.assertEqual(report['uncounted_probability_workers'], 20)
        row = next(s for s in report['expected_worker_shares'] if s['category'] == '23')
        self.assertEqual(row['expected_share_scored_workers'], 1)
        self.assertEqual(row['expected_share_all_workers'], 1 / 21)
        empty = probability_report(['23'], [{}], [0], data.NAICS_CODES)
        self.assertIsNone(empty['unweighted']['brier'])
        self.assertIsNone(empty['ece'])

    def test_coarse_probability_sum_and_argmax(self):
        vector = self.vector(**{'23': .4, '42': .3, '44-45': .3})
        mapping = {code: data.grouping(code, 'CES') for code in data.NAICS_CODES}
        grouped = aggregate_probabilities(vector, mapping)
        self.assertEqual(grouped['Trade, Transportation, and Utilities'], .6)
        report = probability_report(['Trade, Transportation, and Utilities'],
                                   [self.prediction(vector)], [1], data.NAICS_CODES, mapping)
        self.assertAlmostEqual(report['unweighted']['log_loss'], -math.log(.6))
        self.assertAlmostEqual(report['unweighted']['brier'], .32)
        self.assertEqual(report['unweighted']['probability_argmax_accuracy'], 1)
        tnt = {code: data.grouping(code, 'TNT') for code in data.NAICS_CODES}
        self.assertEqual(aggregate_probabilities(vector, tnt)['NT'], 1)

    def bounds(self, raw, actual='23', mapping=None, policy=ROUNDING_POLICY):
        return rounding_log_loss_bounds(raw, data.NAICS_CODES, actual,
                                       mapping or {c: c for c in data.NAICS_CODES}, policy)

    def test_rounding_zero_one_and_closed_endpoints(self):
        raw = json.dumps(self.vector(**{'22': 1}))
        zero = self.bounds(raw)
        self.assertTrue(zero['available'])
        self.assertEqual(zero['actual_probability_lower'], 0)
        self.assertEqual(zero['actual_probability_upper'], .005)
        self.assertAlmostEqual(zero['log_loss_lower'], -math.log(.005))
        self.assertIsNone(zero['log_loss_upper'])
        self.assertTrue(zero['log_loss_upper_infinite'])
        one = self.bounds(raw, actual='22')
        self.assertEqual(one['actual_probability_lower'], .995)
        self.assertEqual(one['actual_probability_upper'], 1)
        self.assertEqual(one['log_loss_lower'], 0)
        self.assertAlmostEqual(one['log_loss_upper'], -math.log(.995))
        # Closed hundredth intervals permit the boundary simplex .005/.995.
        boundary = self.bounds(json.dumps(self.vector(**{'23': .01, '22': 1})))
        self.assertEqual(boundary['actual_probability_lower'], .005)
        self.assertEqual(boundary['actual_probability_upper'], .005)
        # All mass in the actual group has exact loss zero at both endpoints.
        all_group = self.bounds(raw, actual='all', mapping=dict.fromkeys(data.NAICS_CODES, 'all'))
        self.assertEqual(all_group['log_loss_lower'], 0)
        self.assertEqual(all_group['log_loss_upper'], 0)

    def test_rounding_requires_provenance_and_strict_raw_json(self):
        valid = self.vector(**{'23': 1})
        for policy in (None, '', 'hundredth', 'calibrated'):
            bounds = self.bounds(json.dumps(valid), policy=policy)
            self.assertFalse(bounds['available'])
            self.assertIsNone(bounds['log_loss_lower'])
            self.assertFalse(bounds['log_loss_upper_infinite'])
        malformed = [None, '', '[]', '{}', '{"23":1,"23":0}',
                     {**valid, 'extra': 0}, {k: v for k, v in valid.items() if k != '92'},
                     {**valid, '23': True}, {**valid, '23': '1'},
                     {**valid, '23': float('nan')}, {**valid, '23': float('inf')},
                     {**valid, '23': -1}, {**valid, '23': 1.01},
                     {**valid, '23': .999}, dict.fromkeys(data.NAICS_CODES, 0),
                     dict.fromkeys(data.NAICS_CODES, .06)]
        for raw in malformed:
            with self.subTest(raw=raw):
                bounds = self.bounds(raw)
                self.assertFalse(bounds['available'])
                self.assertIsNone(bounds['actual_probability_lower'])
                self.assertFalse(provider_choice_rounding_compatible(raw, data.NAICS_CODES, '23'))
        json.dumps(self.bounds(json.dumps(valid)), allow_nan=False)

    def test_rounding_hundredth_numerical_tolerance_preserves_raw_values(self):
        exact = self.vector(**{'23': .69, '22': .31})
        expected = self.bounds(exact)
        for value in (.6900000000000001, .6899999999999999,
                      .690000000001, .689999999999):
            raw = {**exact, '23': value}
            before = raw.copy()
            serialized = json.dumps(raw)
            with self.subTest(value=value):
                self.assertEqual(self.bounds(raw), expected)
                self.assertEqual(self.bounds(serialized), expected)
                self.assertTrue(provider_choice_rounding_compatible(raw, data.NAICS_CODES, '23'))
                self.assertEqual(raw, before)
                self.assertEqual(json.dumps(raw), serialized)
        for value in (.6900000000010001, .6899999999989999, .690001, .691):
            with self.subTest(value=value):
                raw = {**exact, '23': value}
                self.assertFalse(self.bounds(raw)['available'])
                self.assertFalse(self.bounds(json.dumps(raw))['available'])
                self.assertFalse(provider_choice_rounding_compatible(raw, data.NAICS_CODES, '23'))
        # Tolerance never relaxes the probability range at zero or one.
        for value in (-1e-16, 1.0000000000000002):
            self.assertFalse(self.bounds({**exact, '23': value})['available'])

    def test_rounding_group_joint_bounds_ces_and_tnt(self):
        raw = self.vector(**{'23': 1})
        for level in ('CES', 'TNT'):
            mapping = {code: data.grouping(code, level) for code in data.NAICS_CODES}
            actual = mapping['23']
            bounds = self.bounds(json.dumps(raw), actual=actual, mapping=mapping)
            self.assertEqual(bounds['actual_probability_lower'], .995)
            self.assertEqual(bounds['actual_probability_upper'], 1)
        # Summing individually tightened zero-sector uppers would yield .095,
        # whereas this group's joint upper is only the .005 left by sector 22.
        mapping = {code: 'outside' if code == '22' else 'inside' for code in data.NAICS_CODES}
        bounds = self.bounds(json.dumps(self.vector(**{'22': 1})), actual='inside', mapping=mapping)
        self.assertEqual(bounds['actual_probability_upper'], .005)
        individual_upper = sum(self.bounds(self.vector(**{'22': 1}), actual=code)
                               ['actual_probability_upper'] for code in data.NAICS_CODES if code != '22')
        self.assertAlmostEqual(individual_upper, .095)
        # A two-sector group sums mass; neither min nor max individual bounds works.
        mapping = {code: 'inside' if code in {'23', '22'} else 'outside'
                   for code in data.NAICS_CODES}
        bounds = self.bounds(self.vector(**{'23': .4, '22': .3, '42': .3}),
                             actual='inside', mapping=mapping)
        self.assertEqual(bounds['actual_probability_lower'], .69)
        self.assertEqual(bounds['actual_probability_upper'], .705)

    def test_provider_choice_full_simplex_maximum_feasibility(self):
        uniform = dict.fromkeys(data.NAICS_CODES, .05)
        self.assertTrue(provider_choice_rounding_compatible(json.dumps(uniform), data.NAICS_CODES, '23'))
        # Intervals touch at .045, but requiring every other sector <= .045
        # cannot attain simplex mass 1. Pairwise interval comparison is insufficient.
        low_choice = {**uniform, '23': .04}
        self.assertFalse(provider_choice_rounding_compatible(low_choice, data.NAICS_CODES, '23'))
        self.assertTrue(provider_choice_rounding_compatible(low_choice, data.NAICS_CODES, '22'))
        tied = self.vector(**{'23': .49, '22': .50})
        self.assertTrue(provider_choice_rounding_compatible(tied, data.NAICS_CODES, '23'))
        self.assertFalse(provider_choice_rounding_compatible(self.vector(**{'22': 1}),
                                                           data.NAICS_CODES, '23'))
        for choice in (None, [], 'unknown'):
            self.assertFalse(provider_choice_rounding_compatible(uniform, data.NAICS_CODES, choice))

    def test_rounding_means_coverage_and_operational_scores_unchanged(self):
        good = self.vector(**{'23': 1})
        zero = self.vector(**{'22': 1})
        predictions = [dict(self.prediction(good), raw_probabilities=json.dumps(good), rounding_policy=ROUNDING_POLICY),
                       dict(self.prediction(zero, '22'), raw_probabilities=json.dumps(zero), rounding_policy=ROUNDING_POLICY),
                       dict(self.prediction(good), raw_probabilities=json.dumps(good)),
                       dict(self.prediction(good, status='failure'), raw_probabilities=json.dumps(good), rounding_policy=ROUNDING_POLICY),
                       dict(self.prediction(good), raw_probabilities='{}', rounding_policy=ROUNDING_POLICY)]
        report = probability_report(['23'] * 5, predictions, [2, 0, 3, 4, 5], data.NAICS_CODES)
        bounds = report['rounding_log_loss_bounds']
        self.assertEqual(bounds['available_n'], 2)
        self.assertEqual(bounds['coverage'], 2 / 5)
        self.assertEqual(bounds['available_workers'], 2)
        self.assertEqual(bounds['worker_coverage'], 2 / 14)
        self.assertEqual(bounds['unavailable_workers'], 12)
        self.assertAlmostEqual(bounds['unweighted']['log_loss_lower'], -math.log(.005) / 2)
        self.assertTrue(bounds['unweighted']['log_loss_upper_infinite'])
        self.assertIsNone(bounds['unweighted']['log_loss_upper'])
        self.assertFalse(bounds['worker_weighted']['log_loss_upper_infinite'])
        self.assertAlmostEqual(bounds['worker_weighted']['log_loss_upper'], -math.log(.995))
        self.assertEqual(report['scored_n'], 4)
        self.assertEqual(report['worker_weighted']['log_loss'], 0)
        json.dumps(report, allow_nan=False)
        empty = probability_report(['23'], [predictions[2]], [0], data.NAICS_CODES)
        self.assertIsNone(empty['rounding_log_loss_bounds']['unweighted']['log_loss_lower'])
        positive_zero = probability_report(['23'], [predictions[1]], [1], data.NAICS_CODES)
        self.assertTrue(positive_zero['rounding_log_loss_bounds']['worker_weighted']['log_loss_upper_infinite'])
        weighted = probability_report(['23', '23'],
            [predictions[0], dict(self.prediction(self.vector(**{'23': .5, '22': .5})),
             raw_probabilities=json.dumps(self.vector(**{'23': .5, '22': .5})), rounding_policy=ROUNDING_POLICY)],
            [1, 3], data.NAICS_CODES)['rounding_log_loss_bounds']
        self.assertAlmostEqual(weighted['worker_weighted']['log_loss_lower'], -3 * math.log(.505) / 4)
        self.assertAlmostEqual(weighted['worker_weighted']['log_loss_upper'],
                               (-math.log(.995) - 3 * math.log(.495)) / 4)

    def test_invalid_operational_vector_excludes_raw_valid_rounding_bounds(self):
        good = self.vector(**{'23': 1})
        for operational in ({}, '', {**good, '23': .9}):
            prediction = dict(self.prediction(operational),
                              raw_probabilities=json.dumps(good), rounding_policy=ROUNDING_POLICY,
                              provider_choice_is_raw_argmax=True,
                              provider_choice_is_operational_argmax=False,
                              provider_choice_rounding_compatible=True)
            report = probability_report(['23'], [prediction], [7], data.NAICS_CODES)
            bounds = report['rounding_log_loss_bounds']
            self.assertEqual(bounds['available_n'], 0)
            self.assertEqual(bounds['available_workers'], 0)
            self.assertEqual(bounds['coverage'], 0)
            row = report['per_row_scores'][0]
            self.assertFalse(row['rounding_log_loss_bounds']['available'])
            self.assertIsNone(row['rounding_log_loss_bounds']['log_loss_lower'])
            self.assertIsNone(row['rounding_log_loss_bounds']['actual_probability_upper'])
            self.assertFalse(row['rounding_log_loss_bounds']['log_loss_upper_infinite'])
            for field in ('provider_choice_is_raw_argmax', 'provider_choice_is_operational_argmax',
                          'provider_choice_rounding_compatible'):
                self.assertEqual(row[field], prediction[field])

    def test_contract_metadata_and_per_row_recomputation(self):
        vectors = [self.vector(**{'23': .8, '22': .2}), self.vector(**{'23': .6, '22': .4})]
        predictions = [dict(self.prediction(vectors[0]), id='a', prediction_contract='probability',
                            raw_probabilities=json.dumps(vectors[0]), probability_transform='none',
                            provider_choice='23', raw_probability_sum='1'),
                       dict(self.prediction(vectors[1]), id='b'),
                       dict(self.prediction(vectors[0]), id='c', prediction_contract='hard')]
        report = probability_report(['23'] * 3, predictions, [2, 3, 9], data.NAICS_CODES)
        rows = [row for row in report['per_row_scores'] if row['probability_scored']]
        self.assertEqual([row['id'] for row in rows], ['a', 'b'])
        self.assertEqual(report['invalid_probability_count'], 1)
        self.assertEqual(report['invalid_probability_workers'], 9)
        self.assertEqual(rows[0]['raw_probability_sum'], '1')
        for name in ('log_loss', 'brier', 'clipped_log_loss_eps_1e_15'):
            self.assertAlmostEqual(report['unweighted'][name], sum(r[name] for r in rows) / 2)
            self.assertAlmostEqual(report['worker_weighted'][name],
                                   sum(r[name] * r['workers'] for r in rows) / 5)
        self.assertEqual(report['reliability_bins'][8]['count'], 1)
        self.assertEqual(report['reliability_bins'][6]['count'], 1)

    def test_evaluator_retains_hard_metrics_and_pool_split_keys(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / 'source.csv'
            rows = [dict(id=str(i), company=f'Employer{i}', actual_code='42', number_of_workers='10')
                    for i in range(4)]
            source.write_text(data.csv_text(rows, list(rows[0])))
            bundle = base / 'bundle'
            data.prepare([('kl', source, 'id')], bundle)
            packets = data.load_bundle(bundle)[0]
            vector = self.vector(**{'23': .4, '42': .3, '44-45': .3})
            predictions = []
            for packet, status, choice, probabilities in zip(packets,
                    ['completed', 'completed', 'failure'], ['23', '42', 'unknown'],
                    [json.dumps(vector), json.dumps({**self.vector(**{'42': 1}), 'unknown': 0}), '']):
                predictions.append(dict(id=packet['id'], status=status, choice=choice,
                                        evidence_ids='[]', confidence='', probabilities=probabilities,
                                        packet_hash=data.fingerprint(packet), run_fingerprint='test'))
            path = base / 'pred.csv'
            path.write_text(data.csv_text(predictions, data.PREDICTION_FIELDS))
            report = data.evaluate(bundle, path)
            for hard, probability in zip(report['metrics'], report['probability_metrics']):
                self.assertEqual(hard['accuracy'], .5 if hard['level'] == 'TNT' else .25)
                self.assertEqual(probability['n'], 4)
                self.assertEqual(probability['scored_n'], 1)
                self.assertEqual(probability['invalid_probability_count'], 1)
                self.assertEqual(probability['missing_probability_count'], 2)
                self.assertEqual(probability['uncounted_probability_workers'], 30)
                self.assertEqual((hard['pool'], hard['split'], hard['level']),
                                 (probability['pool'], probability['split'], probability['level']))
            ces = next(m for m in report['probability_metrics'] if m['level'] == 'CES')
            self.assertEqual(ces['unweighted']['probability_argmax_accuracy'], 1)
            self.assertAlmostEqual(sum(s['expected_workers'] for s in report['expected_worker_shares']
                                       if s['level'] == 'NAICS'), 10)
            self.assertEqual(len(report['per_row_scores']), 12)
            self.assertTrue(all(s['id'] is not None for s in report['per_row_scores']))
            self.assertEqual(ces['failure_workers'], 10)
            self.assertEqual(ces['missing_prediction_workers'], 10)
            self.assertEqual(ces['invalid_probability_workers'], 10)
            json.dumps(report, allow_nan=False)
            predictions[1]['run_fingerprint'] = 'other-run'
            path.write_text(data.csv_text(predictions, data.PREDICTION_FIELDS))
            with self.assertRaisesRegex(ValueError, 'Mixed prediction run'):
                data.evaluate(bundle, path)
            predictions[1]['run_fingerprint'] = ''
            path.write_text(data.csv_text(predictions, data.PREDICTION_FIELDS))
            self.assertEqual(data.evaluate(bundle, path)['run_fingerprint'], 'test')
            # Historical CSVs may lack every newly added optional column.
            old_fields = data.PREDICTION_FIELDS[:8]
            path.write_text(data.csv_text([{k: p[k] for k in old_fields} for p in predictions], old_fields))
            self.assertEqual(data.evaluate(bundle, path)['probability_metrics'][0]['scored_n'], 1)


if __name__ == '__main__':
    unittest.main()
