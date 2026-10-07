"""Audit label-independent uniform mixtures of validated classification vectors.

Python reuses the existing classification scoring contract. Inputs: probabilities,
canonical codes, epsilon and immutable baseline evaluation reports. Outputs:
new vectors and descriptive sensitivity reports, retaining failed-row coverage.
No files, network, API keys, paid calls, fitted calibration or empirical priors.
"""

from collections import defaultdict
from copy import deepcopy
import math

import classification_data as data
from classification_scores import probability_report, validate_distribution

DEFAULT_EPSILONS = (0.0, 0.01, 0.05, 0.10)


def _epsilon(value):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not 0 <= value < 1 or not math.isfinite(value)):
        raise ValueError('Epsilon must be finite and satisfy 0 <= epsilon < 1')
    return float(value)


def uniform_mixture(probs, codes, epsilon):
    """Return (1-epsilon)*p + epsilon/K without changing or fitting raw p.

    Exact canonical keys and simplex validity follow validate_distribution,
    including its 1e-6 sum tolerance; no normalization is performed. The codes
    must be unique and nonempty. Labels are neither accepted nor consulted.
    """
    epsilon = _epsilon(epsilon)
    codes = tuple(codes)
    if not codes or len(set(codes)) != len(codes):
        raise ValueError('Canonical codes must be nonempty and unique')
    probabilities = validate_distribution(probs, codes)
    transformed = {code: (1 - epsilon) * probabilities[code] + epsilon / len(codes)
                   for code in codes}
    return validate_distribution(transformed, codes)


def _loss_delta(baseline, adjusted):
    """Represent extended-real loss differences with JSON-safe infinity flags."""
    before, after = baseline['log_loss_infinite'], adjusted['log_loss_infinite']
    if before or after:
        return dict(log_loss_delta=None,
                    log_loss_delta_infinite='undefined' if before and after else
                    'negative' if before else 'positive')
    return dict(log_loss_delta=adjusted['log_loss'] - baseline['log_loss'],
                log_loss_delta_infinite=False)


def sensitivity_report(base_evaluation, epsilons=DEFAULT_EPSILONS):
    """Rescore eligible keyed baseline rows only, leaving baseline untouched.

    All-row denominators are checked against the baseline at every epsilon.
    Provider/hard choices remain fixed; aggregated probability argmax may change.
    Infinite natural losses use the evaluator's null plus infinity-flag convention.
    """
    epsilons = tuple(_epsilon(e) for e in epsilons)
    if not epsilons or len(set(epsilons)) != len(epsilons):
        raise ValueError('Provide a nonempty set of distinct epsilons')
    baseline = deepcopy(base_evaluation)
    groups = defaultdict(list)
    baseline_rows = {}
    for row in baseline['per_row_scores']:
        key = (row['pool'], row['split'], row['level'], row['id'])
        if key in baseline_rows:
            raise ValueError('Duplicate keyed baseline score')
        baseline_rows[key] = row
        if row['level'] == 'NAICS':
            groups[(row['pool'], row['split'])].append(row)
    base_metrics = {(r['pool'], r['split'], r['level']): r
                    for r in baseline['probability_metrics']}
    adjustments = []
    coverage_fields = ('n', 'scored_n', 'probability_coverage', 'total_workers',
                       'scored_workers', 'worker_coverage', 'missing_probability_count',
                       'invalid_probability_count', 'missing_probability_workers',
                       'invalid_probability_workers', 'failures', 'failure_workers',
                       'missing_predictions', 'missing_prediction_workers',
                       'uncounted_probability_workers')
    for epsilon in epsilons:
        metrics, details, shares = [], [], []
        for (pool, split), rows in sorted(groups.items()):
            predictions = []
            for row in rows:
                prediction = dict(id=row['id'], status=row['status'], choice=row['choice'])
                if row['probability_scored']:
                    probs = validate_distribution(row['probabilities'], data.NAICS_CODES,
                                                  row['choice'])
                    transformed = uniform_mixture(probs, data.NAICS_CODES, epsilon)
                    validate_distribution(transformed, data.NAICS_CODES, row['choice'])
                    original_maxima = {c for c in probs if probs[c] == max(probs.values())}
                    new_maxima = {c for c in transformed if transformed[c] == max(transformed.values())}
                    if original_maxima != new_maxima:
                        raise ValueError('Numerical mixture changed the NAICS argmax set')
                    prediction.update(probabilities=transformed,
                                      raw_probabilities='', rounding_policy='',
                                      probability_transform='label_independent_uniform_mixture',
                                      prediction_contract='probability')
                elif row['probability_error'] != 'missing_or_unsuccessful':
                    # Keep completed invalid rows invalid, never synthesize a valid vector.
                    prediction['probabilities'] = {}
                predictions.append(prediction)
            for level in ('NAICS', 'CES', 'TNT'):
                mapping = {c: data.grouping(c, level) for c in data.NAICS_CODES}
                report = probability_report([data.grouping(r['actual'], level) for r in rows],
                                            predictions, [r['workers'] for r in rows],
                                            data.NAICS_CODES, mapping)
                original = base_metrics[(pool, split, level)]
                if any(report[f] != original[f] for f in coverage_fields):
                    raise ValueError('Sensitivity changed baseline coverage')
                report['missing_workers'] = original['missing_workers']
                for detail in report.pop('per_row_scores'):
                    before = baseline_rows[(pool, split, level, detail['id'])]
                    if detail['probability_scored'] != before['probability_scored']:
                        raise ValueError('Sensitivity changed scoring eligibility')
                    if detail['probability_scored']:
                        detail.update(_loss_delta(before, detail))
                        detail.update(brier_delta=detail['brier'] - before['brier'],
                                      clipped_log_loss_delta=detail['clipped_log_loss_eps_1e_15']
                                      - before['clipped_log_loss_eps_1e_15'],
                                      baseline_probabilities=deepcopy(before['probabilities']),
                                      hard_choice_unchanged=detail['choice'] == before['choice'])
                    else:
                        detail['probability_error'] = before['probability_error']
                    details.append(dict(pool=pool, split=split, level=level, **detail))
                shares.extend(dict(pool=pool, split=split, level=level, **share)
                              for share in report.pop('expected_worker_shares'))
                metrics.append(dict(pool=pool, split=split, level=level, **report))
        adjustments.append(dict(epsilon=epsilon, probability_metrics=metrics,
                                per_row_scores=details, expected_worker_shares=shares,
                                metrics=deepcopy(baseline['metrics']),
                                hard_choice_accuracy_unchanged=True,
                                naics_argmax_sets_unchanged=True))
    return dict(baseline=baseline, baseline_report_sha256=data.fingerprint(baseline),
                predictions_sha256=baseline['predictions_sha256'],
                bundle_hash=baseline['bundle_hash'], splits=baseline['splits'],
                epsilons=list(epsilons), adjustments=adjustments,
                transform='q_k = (1 - epsilon) * p_k + epsilon / 20',
                probabilities_calibrated=False, selected_epsilon=None,
                production_adoption=False,
                interpretation='Offline descriptive sensitivity only; no epsilon selection, '
                'fitted calibration or production adoption. Hard choices are fixed. '
                'CES/TNT probability argmax can change under sector aggregation.')
