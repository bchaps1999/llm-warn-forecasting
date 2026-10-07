"""Check analytical offline mixture scores, provenance and coverage invariants.

Python tests extend the existing classification scorer. Inputs: synthetic vectors
and temporary frozen score reports. Outputs: assertions and deleted temporary reports.
No network, API keys, paid calls or empirical runs.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -p test_probability_sensitivity.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile
import unittest

import classification_data as data
import project
from classification_scores import ROUNDING_POLICY, probability_report
from probability_sensitivity import sensitivity_report, uniform_mixture


class ProbabilitySensitivityTest(unittest.TestCase):
    def vector(self, **values):
        return {code: values.get(code, 0.0) for code in data.NAICS_CODES}

    def baseline(self, wrong_code='22'):
        actual = ['23', '23', '23', '23', '23']
        vectors = [self.vector(**{wrong_code: 1}), self.vector(**{'23': 1}), {},
                   self.vector(**{'23': 1}), None]
        predictions = [dict(id=str(i), status=status, choice=choice, probabilities=p,
                            raw_probabilities=data.canonical(p), rounding_policy=ROUNDING_POLICY)
                       for i, (p, status, choice) in enumerate(zip(
                           vectors, ['completed', 'completed', 'completed', 'failure', 'missing'],
                           [wrong_code, '23', '23', '23', None]))]
        baseline = dict(metrics=[dict(pool='kl_exposed', split='benchmark', level='NAICS',
                                      accuracy=0.2, worker_accuracy=0.1)],
                        per_row_scores=[], probability_metrics=[],
                        predictions_sha256='snapshot', bundle_hash='bundle',
                        splits=['benchmark'], excluded={'ineligible': 7})
        for level in ('NAICS', 'CES', 'TNT'):
            report = probability_report([data.grouping(c, level) for c in actual], predictions,
                                        [1, 3, 4, 5, 7], data.NAICS_CODES,
                                        {c: data.grouping(c, level) for c in data.NAICS_CODES})
            baseline['per_row_scores'].extend(dict(pool='kl_exposed', split='benchmark',
                                                   level=level, **row)
                                              for row in report.pop('per_row_scores'))
            report.pop('expected_worker_shares')
            report['missing_workers'] = 0
            baseline['probability_metrics'].append(dict(pool='kl_exposed', split='benchmark',
                                                       level=level, **report))
        return baseline

    def test_formula_zero_onehot_and_no_mutation(self):
        p = self.vector(**{'22': 1})
        original = deepcopy(p)
        self.assertEqual(uniform_mixture(p, data.NAICS_CODES, 0), original)
        q = uniform_mixture(p, data.NAICS_CODES, .1)
        self.assertEqual(p, original)
        self.assertAlmostEqual(q['22'], .905)
        self.assertAlmostEqual(q['23'], .005)
        score = probability_report(['23'], [dict(status='completed', choice='22', probabilities=q)],
                                   [1], data.NAICS_CODES)['unweighted']
        self.assertAlmostEqual(score['log_loss'], -math.log(.1 / 20))
        self.assertAlmostEqual(score['brier'], .905**2 + (.005 - 1)**2 + 18 * .005**2)

    def test_argmax_preserves_ties_and_labels_not_required(self):
        for p in (self.vector(**{'22': .5, '23': .5}),
                  dict.fromkeys(data.NAICS_CODES, .05), self.vector(**{'92': 1})):
            maxima = {c for c, v in p.items() if v == max(p.values())}
            for epsilon in (0, .01, .05, .1, .99):
                q = uniform_mixture(json.dumps(p), data.NAICS_CODES, epsilon)
                self.assertEqual({c for c, v in q.items() if v == max(q.values())}, maxima)

    def test_invalid_inputs(self):
        p = self.vector(**{'22': 1})
        for epsilon in (-.1, 1, 1.1, float('nan'), float('inf'), True, '.1', None):
            with self.subTest(epsilon=epsilon), self.assertRaises(ValueError):
                uniform_mixture(p, data.NAICS_CODES, epsilon)
        for bad in ({}, {**p, 'unknown': 0}, {**p, '22': .8},
                    {**p, '22': True}, {**p, '22': float('nan')}):
            with self.subTest(vector=bad), self.assertRaises(ValueError):
                uniform_mixture(bad, data.NAICS_CODES, .1)
        for codes in ([], ['22', '22']):
            with self.assertRaises(ValueError):
                uniform_mixture(p, codes, .1)

    def test_allrow_weighted_coverage_infinity_and_rounding_separation(self):
        baseline = self.baseline()
        frozen = deepcopy(baseline)
        result = sensitivity_report(baseline, [0, .1])
        self.assertEqual(baseline, frozen)
        self.assertEqual(result['baseline_report_sha256'], data.fingerprint(frozen))
        self.assertIsNone(result['selected_epsilon'])
        self.assertFalse(result['production_adoption'])
        for adjustment in result['adjustments']:
            self.assertEqual(adjustment['metrics'], baseline['metrics'])
            for report in adjustment['probability_metrics']:
                self.assertEqual(report['n'], 5)
                self.assertEqual(report['scored_n'], 2)
                self.assertEqual(report['total_workers'], 20)
                self.assertEqual(report['scored_workers'], 4)
                self.assertEqual(report['worker_coverage'], .2)
                self.assertEqual(report['invalid_probability_count'], 1)
                self.assertEqual(report['missing_probability_count'], 2)
                self.assertEqual(report['uncounted_probability_workers'], 16)
            for row in adjustment['per_row_scores']:
                self.assertEqual(row['probability_scored'], row['id'] in {'0', '1'})
                if row['probability_scored']:
                    self.assertFalse(row['rounding_log_loss_bounds']['available'])
                    self.assertEqual(row['raw_probabilities'], '')
                    self.assertEqual(row['rounding_policy'], '')
        raw, mixed = [a['probability_metrics'][0] for a in result['adjustments']]
        self.assertTrue(raw['unweighted']['log_loss_infinite'])
        wrong, right = -math.log(.005), -math.log(.905)
        self.assertAlmostEqual(mixed['unweighted']['log_loss'], (wrong + right) / 2)
        self.assertAlmostEqual(mixed['worker_weighted']['log_loss'], (wrong + 3 * right) / 4)
        details = [r for r in result['adjustments'][1]['per_row_scores'] if r['level'] == 'NAICS']
        self.assertEqual(details[0]['log_loss_delta_infinite'], 'negative')
        self.assertFalse(details[2]['probability_scored'])
        data.canonical(result)  # Infinity is represented without nonstandard JSON numbers.

    def test_grouped_argmax_may_change_while_naics_choice_does_not(self):
        baseline = self.baseline('51')
        result = sensitivity_report(baseline, [.99])
        self.assertTrue(result['adjustments'][0]['naics_argmax_sets_unchanged'])
        # Uniform NAICS mass assigns unequal probabilities to merged CES/TNT groups.
        row = next(r for r in result['adjustments'][0]['per_row_scores']
                   if r['id'] == '0' and r['level'] == 'TNT')
        before = next(r for r in baseline['per_row_scores'] if r['id'] == '0' and r['level'] == 'TNT')
        self.assertNotEqual(row['probability_argmax'], before['probability_argmax'])

    def test_cli_frozen_scores_snapshots_and_split_filters(self):
        baseline = self.baseline()
        baseline['splits'] = ['benchmark', 'test']
        for field in ('metrics', 'probability_metrics', 'per_row_scores'):
            baseline[field].extend(dict(deepcopy(row), split='test')
                                   for row in list(baseline[field]))
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            score_paths = [folder / 'baseline.json', folder / 'candidate.json']
            for path in score_paths:
                path.write_text(data.canonical(baseline) + '\n')
            output = folder / 'sensitivity.json'
            command = [str(project.path('.venv', 'bin', 'python')),
                       str(project.path('code', 'explore', 'audit_probability_adjustments.py')),
                       '--scores', str(score_paths[0]), '--scores', str(score_paths[1]),
                       '--epsilon', '.1', '--output', str(output)]
            completed = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(json.loads(score_paths[0].read_bytes()), baseline)
            result = json.loads(output.read_bytes())
            self.assertEqual(len(result['reports']), 2)
            for path, report in zip(score_paths, result['reports']):
                self.assertEqual(report['source_scores_sha256'],
                                 hashlib.sha256(path.read_bytes()).hexdigest())
                self.assertEqual(report['splits'], ['benchmark'])
                self.assertEqual(report['epsilons'], [.1])
                self.assertEqual(report['source_excluded'], {'ineligible': 7})
                self.assertEqual(report['source_excluded_splits'], ['benchmark', 'test'])
                self.assertEqual(report['baseline']['excluded'], {})
                self.assertTrue(all(row['split'] == 'benchmark'
                                    for row in report['adjustments'][0]['per_row_scores']))
            frozen = output.read_bytes()
            retry = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual(output.read_bytes(), frozen)
            default_command = list(command)
            index = default_command.index('--epsilon')
            del default_command[index:index + 2]
            default_output = folder / 'defaults.json'
            default_command[default_command.index(str(output))] = str(default_output)
            completed = subprocess.run(default_command, capture_output=True, text=True)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(json.loads(default_output.read_bytes())['reports'][0]['epsilons'],
                             [0, .01, .05, .1])
            # Use a fresh path so missing-split validation is tested before publication.
            command[command.index(str(output))] = str(folder / 'missing_split.json')
            rejected = subprocess.run(command + ['--split', 'calibration'],
                                      capture_output=True, text=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn('Requested split is absent', rejected.stderr)



if __name__ == '__main__':
    unittest.main()
