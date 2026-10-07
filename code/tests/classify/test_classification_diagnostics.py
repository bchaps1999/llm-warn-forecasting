"""Synthetic public benchmark diagnostics and employer-group resampling checks.

Python extends the evaluator tests. Inputs: tiny frozen rich bundles and keyed
predictions; outputs: temporary reports and analytical bootstrap assertions.
No full-source scoring, network, API keys or paid calls.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -p test_classification_diagnostics.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import hashlib
import json
import math
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np

import classification_data as data
import classification_diagnostics as diagnostics
import classification_validation as validation
import notice_evidence as evidence
import project


def score_row(ident, group, *, workers=1, correct=True, scored=True, infinite=False):
    return dict(id=ident, group=group, workers=workers, actual='23',
                predicted='23' if correct else 'unknown', status='completed' if scored else 'failure',
                probability_scored=scored, brier=.5 if scored else None,
                clipped_log_loss_eps_1e_15=-math.log(1e-15) if infinite else .25 if scored else None,
                log_loss=None if infinite or not scored else .25, log_loss_infinite=infinite)


class ClassificationDiagnosticsTest(unittest.TestCase):
    def test_group_multiplicity_matches_independent_resampling_and_infinity(self):
        rows = [score_row('a', 'A', workers=1),
                score_row('b', 'A', workers=3, correct=False, infinite=True),
                score_row('c', 'B', workers=9, correct=False, scored=False)]
        replicates = 2000; seed = 'EXP-018'
        result = diagnostics.bootstrap_rows(rows, replicates, seed)
        seed_integer = int.from_bytes(hashlib.sha256(seed.encode()).digest()[:16], 'big')
        draws = np.random.Generator(np.random.PCG64(seed_integer)).multinomial(2, [.5, .5], size=replicates)
        notice_accuracy = []; worker_accuracy = []; exact_loss = []
        for left, right in draws:
            expanded = rows[:2] * int(left) + rows[2:] * int(right)
            notice_accuracy.append(sum(r['actual'] == r['predicted'] for r in expanded) / len(expanded))
            worker_accuracy.append(sum(r['workers'] for r in expanded if r['actual'] == r['predicted'])
                                   / sum(r['workers'] for r in expanded))
            exact_loss.append(float('inf') if left else float('nan'))
        self.assertEqual(result['groups'], 2)
        self.assertEqual(result['intervals']['notice_accuracy'], diagnostics.percentile_interval(notice_accuracy))
        self.assertEqual(result['intervals']['worker_accuracy'], diagnostics.percentile_interval(worker_accuracy))
        self.assertEqual(result['intervals']['notice_log_loss'], diagnostics.percentile_interval(exact_loss))
        loss = result['intervals']['notice_log_loss']
        self.assertEqual(loss['infinity_fraction'], float((draws[:, 0] > 0).mean()))
        self.assertGreater(loss['undefined_fraction'], 0)
        self.assertTrue(loss['lower_infinite']); self.assertTrue(loss['upper_infinite'])
        self.assertIsNone(loss['lower'])
        self.assertEqual(result, diagnostics.bootstrap_rows(rows, replicates, seed))
        json.dumps(result, allow_nan=False)
        point = diagnostics.summarize_rows(rows)
        self.assertEqual(point['notice']['accuracy'], 1 / 3)
        self.assertEqual(point['worker']['accuracy'], 1 / 13)
        self.assertEqual(point['probability_coverage'], 2 / 3)
        self.assertEqual(point['notice']['probability_score_denominator'], 2)
        self.assertEqual(point['worker']['probability_score_denominator'], 4)

    def test_infinite_percentiles_are_not_finite_only_and_zero_workers(self):
        interval = diagnostics.percentile_interval([1] * 95 + [float('inf')] * 5)
        self.assertEqual(interval['lower'], 1)
        self.assertTrue(interval['upper_infinite'])
        self.assertEqual(interval['infinity_fraction'], .05)
        rows = [score_row('a', 'A', workers=0, infinite=True), score_row('b', 'A', workers=2)]
        result = diagnostics.bootstrap_rows(rows, 10, 'zero-workers')['intervals']
        self.assertEqual(result['notice_log_loss']['infinity_fraction'], 1)
        self.assertEqual(result['worker_log_loss']['infinity_fraction'], 0)
        self.assertEqual(result['worker_log_loss']['lower'], .25)
        for bad in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                diagnostics.bootstrap_rows(rows, bad, 'bad')
        self.assertEqual(diagnostics.bootstrap_rows([], 10, 'empty')['groups'], 0)

    def fixture(self, root, with_exposure=True):
        records = []; splits = []; exposures = []
        for ident, group, state in [('a', 'A', 'OH'), ('b', 'A', 'OH'), ('c', 'B', 'IA'), ('d', 'C', 'IA')]:
            facts = dict(employer='Employer ' + group, workers=10, state=state)
            if ident == 'a':
                facts.update(affected_site_address='100 Street', source_fields={'notice_versions.raw_extra:Industry': 'Construction'})
            packet = dict(id=ident, schema=evidence.RICH_SCHEMA, evidence={'notice': facts})
            reference = dict.fromkeys(data.REFERENCE_FIELDS, '')
            reference.update(id=ident, group=group, pool='kl_matched', naics='23', workers='10')
            records.append(dict(packet=packet, reference=reference))
            splits.append(dict(id=ident, group=group, split='benchmark'))
            exposures.append(dict(id=ident, group=group, prior_exposure_checked=True,
                                  prior_exposed_employer=group == 'A', prior_exposed_group=group == 'A'))
        bundle = root / 'bundle'
        validation.write_prepared(bundle, records, splits, [], 'fixture', evidence.RICH_SCHEMA,
                                  exposures=exposures if with_exposure else None)
        good = dict.fromkeys(data.NAICS_CODES, 0); good['23'] = 1
        wrong = dict.fromkeys(data.NAICS_CODES, 0); wrong['22'] = 1
        predictions = []
        for record, status, choice, vector in zip(records, ['completed', 'completed', 'failure'],
                                                 ['23', '22', 'unknown'], [good, wrong, {}]):
            packet = record['packet']
            predictions.append(dict(id=packet['id'], status=status, choice=choice,
                probabilities=json.dumps(vector), packet_hash=data.fingerprint(packet), run_fingerprint='fixture'))
        path = root / 'predictions.csv'; path.write_text(data.csv_text(predictions, data.PREDICTION_FIELDS))
        return bundle, path

    def test_strata_balance_failure_coverage_and_separate_exposure(self):
        with tempfile.TemporaryDirectory() as temp:
            bundle, predictions = self.fixture(Path(temp))
            report = data.evaluate(bundle, predictions)
            result = diagnostics.benchmark_diagnostics(report, bundle, 20, 'fixture')
            level = next(r for r in result['diagnostics'] if r['level'] == 'NAICS')
            self.assertEqual(level['metrics']['notice']['accuracy'], .25)
            self.assertEqual(level['metrics']['probability_scored_n'], 2)
            self.assertEqual(level['metrics']['probability_coverage'], .5)
            self.assertEqual(level['bootstrap']['groups'], 3)
            self.assertEqual(sum(r['n'] for r in level['confusion']), 4)
            balance = {r['category']: r for r in level['class_balance']}
            self.assertEqual(balance['23']['actual_n'], 4)
            self.assertEqual(balance['unknown']['predicted_n'], 2)
            self.assertEqual(balance['unknown']['predicted_worker_share'], .5)
            strata = {(r['field'], r['value']): r['metrics'] for r in level['strata']}
            self.assertEqual(strata['prior_exposure', 'exposed']['n'], 2)
            self.assertEqual(strata['prior_exposure', 'not_observed']['n'], 2)
            self.assertEqual(strata['source_industry_present', True]['n'], 1)
            self.assertEqual(strata['street_site_address_present', True]['n'], 1)
            self.assertEqual(strata['state', 'IA']['failures'], 1)
            self.assertEqual(strata['state', 'IA']['missing_predictions'], 1)
            self.assertIsNone(strata['state', 'IA']['notice']['brier'])
            self.assertNotIn('prior_exposed', (bundle / 'packets.jsonl').read_text())
            json.dumps(result, allow_nan=False)
        with tempfile.TemporaryDirectory() as temp:
            bundle, predictions = self.fixture(Path(temp), with_exposure=False)
            result = diagnostics.benchmark_diagnostics(data.evaluate(bundle, predictions), bundle, 5, 'fixture')
            self.assertTrue(all(s['value'] == 'unchecked' for r in result['diagnostics']
                                for s in r['strata'] if s['field'] == 'prior_exposure'))

    def test_optional_cli_preserves_default_report_and_frozen_exposure_hashes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); bundle, predictions = self.fixture(root)
            script = project.path('code', 'build', 'classify', 'evaluate_classification.py')
            command = [sys.executable, str(script), '--bundle', str(bundle), '--predictions', str(predictions)]
            default = root / 'default.json'; enriched = root / 'enriched.json'
            result = subprocess.run([*command, '--output', str(default)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(default.read_text()), data.evaluate(bundle, predictions))
            result = subprocess.run([*command, '--output', str(enriched), '--diagnostics',
                '--bootstrap-replicates', '10', '--bootstrap-seed', 'fixture'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('benchmark_diagnostics', json.loads(enriched.read_text()))
            result = subprocess.run([*command, '--output', str(root / 'bad.json'), '--diagnostics',
                '--bootstrap-replicates', '0'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            report = data.evaluate(bundle, predictions)
            (bundle / 'exposure.csv').write_text('tampered')
            with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                diagnostics.benchmark_diagnostics(report, bundle, 10, 'fixture')


if __name__ == '__main__':
    unittest.main()
