"""Validate forced probabilities and compute descriptive classification scores.

Python extends the existing classification evaluator. Inputs: canonical codes,
category maps, labels, predictions and nonnegative worker weights. Outputs:
proper scores, fixed-bin reliability and expected worker shares. Pure functions;
no files, network, API keys, fitted calibration or empirical class priors.
"""

import json
import math

LOG_LOSS_EPSILON = 1e-15


def validate_distribution(value, allowed, choice=None):
    """Return a strict probability dict; raise ValueError for invalid outputs.

    JSON strings and dictionaries are accepted. Keys must exactly match codes;
    booleans, nonfinite values and legacy extra unknown mass are rejected.
    A supplied choice must attain the maximum (ties are valid).
    """
    probabilities, codes = value, tuple(allowed)

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate probability key')
            result[key] = value
        return result

    if isinstance(probabilities, str):
        try:
            probabilities = json.loads(probabilities, object_pairs_hook=unique_object)
        except (ValueError, TypeError) as exc:
            raise ValueError('Invalid probability JSON') from exc
    if not isinstance(probabilities, dict) or set(probabilities) != set(codes):
        raise ValueError('Probabilities require exact canonical keys')
    values = list(probabilities.values())
    if any(isinstance(p, bool) or not isinstance(p, (int, float)) or
           not 0 <= p <= 1 or not math.isfinite(p) for p in values):
        raise ValueError('Probabilities must be finite numbers in [0, 1]')
    if not values or abs(math.fsum(values) - 1) > 1e-6:
        raise ValueError('Probabilities must sum to one within 1e-6')
    if choice is not None and (choice not in codes or
                               probabilities[choice] != max(values)):
        raise ValueError('Choice must be a probability argmax')
    return {code: float(probabilities[code]) for code in codes}


def aggregate_probabilities(probabilities, category_map):
    """Sum canonical probability mass into the supplied exhaustive category map."""
    if set(probabilities) != set(category_map):
        raise ValueError('Category map must cover every probability key')
    result = dict.fromkeys(category_map.values(), 0.0)
    for code, probability in probabilities.items():
        result[category_map[code]] += probability
    return result


def probability_report(actual, predictions, weights, codes, category_map=None):
    """Score only completed, valid vectors; retain all-row coverage denominators.

    Labels are already mapped to the requested level. Missing/failed responses
    count as missing probabilities even if they carry a vector. Completed rows
    with malformed vectors count as invalid. Worker scores use valid-vector
    workers only; zero worker mass has undefined weighted scores.
    """
    codes = tuple(codes)
    category_map = category_map or {code: code for code in codes}
    if set(category_map) != set(codes):
        raise ValueError('Category map must cover canonical codes')
    if not (len(actual) == len(predictions) == len(weights)):
        raise ValueError('Labels, predictions and weights must have equal lengths')
    if any(isinstance(w, bool) or not isinstance(w, (int, float)) or
           not math.isfinite(w) or w < 0 for w in weights):
        raise ValueError('Weights must be finite and nonnegative')
    if any(label not in category_map.values() for label in actual):
        raise ValueError('Actual labels must belong to the category map')
    scored, per_row, missing, invalid = [], [], 0, 0
    for label, prediction, weight in zip(actual, predictions, weights):
        detail = dict(id=prediction.get('id'), actual=label, workers=weight,
                      status=prediction.get('status', 'missing'),
                      choice=prediction.get('choice'), probability_scored=False,
                      actual_probability=None, log_loss=None,
                      log_loss_infinite=False, clipped_log_loss_eps_1e_15=None,
                      brier=None, probability_argmax=None, probability_argmax_correct=None,
                      probabilities=None, probability_error=None)
        for field in ('raw_probabilities', 'probability_transform', 'prediction_contract',
                      'provider_choice', 'raw_probability_sum', 'run_fingerprint', 'packet_hash'):
            detail[field] = prediction.get(field, '')
        per_row.append(detail)
        raw = prediction.get('probabilities')
        if prediction.get('status') != 'completed' or raw is None or raw == '':
            missing += 1
            detail['probability_error'] = 'missing_or_unsuccessful'
            continue
        try:
            if prediction.get('prediction_contract') not in (None, '', 'probability'):
                raise ValueError('Probability scoring requires the probability contract')
            probabilities = validate_distribution(raw, codes, prediction.get('choice', ''))
        except ValueError as exc:
            invalid += 1
            detail['probability_error'] = str(exc)
            continue
        grouped = aggregate_probabilities(probabilities, category_map)
        top = max(grouped, key=grouped.get)
        scored.append((label, grouped, weight, top))
        detail.update(probability_scored=True, actual_probability=grouped[label],
                      log_loss=-math.log(grouped[label]) if grouped[label] else None,
                      log_loss_infinite=grouped[label] == 0,
                      clipped_log_loss_eps_1e_15=-math.log(max(grouped[label], LOG_LOSS_EPSILON)),
                      brier=math.fsum((p - (category == label)) ** 2
                                     for category, p in grouped.items()),
                      probability_argmax=top, probability_argmax_correct=top == label,
                      probabilities=grouped)
    n, scored_n = len(actual), len(scored)
    workers, scored_workers = math.fsum(weights), math.fsum(row[2] for row in scored)
    zero_count = sum(p[label] == 0 for label, p, _, _ in scored)

    def summary(weighted):
        denominator = scored_workers if weighted else scored_n
        if not denominator:
            return dict(log_loss=None, log_loss_infinite=False,
                        clipped_log_loss_eps_1e_15=None, brier=None,
                        probability_argmax_accuracy=None)
        positive = [(label, p, w if weighted else 1, top)
                    for label, p, w, top in scored if not weighted or w > 0]
        infinite = any(p[label] == 0 for label, p, _, _ in positive)
        return dict(
            log_loss=None if infinite else math.fsum(-w * math.log(p[label])
                                                      for label, p, w, _ in positive) / denominator,
            log_loss_infinite=infinite,
            clipped_log_loss_eps_1e_15=math.fsum(
                -w * math.log(max(p[label], LOG_LOSS_EPSILON))
                for label, p, w, _ in positive) / denominator,
            brier=math.fsum(w * math.fsum((value - (category == label)) ** 2
                                         for category, value in p.items())
                           for label, p, w, _ in positive) / denominator,
            probability_argmax_accuracy=math.fsum(w for label, _, w, top in positive
                                                  if label == top) / denominator)

    bins = []
    for index in range(10):
        members = [row for row in scored if min(9, int(max(row[1].values()) * 10)) == index]
        count = len(members)
        mass = math.fsum(row[2] for row in members)
        bins.append(dict(bin=index, lower=index / 10, upper=(index + 1) / 10,
                         upper_inclusive=index == 9, count=count, workers=mass,
                         confidence=math.fsum(max(p.values()) for _, p, _, _ in members) / count if count else None,
                         accuracy=sum(label == top for label, _, _, top in members) / count if count else None,
                         worker_confidence=math.fsum(w * max(p.values()) for _, p, w, _ in members) / mass if mass else None,
                         worker_accuracy=math.fsum(w for label, _, w, top in members if label == top) / mass if mass else None))
    expected = []
    for category in dict.fromkeys(category_map.values()):
        expected_workers = math.fsum(w * p[category] for _, p, w, _ in scored)
        actual_scored_workers = math.fsum(w for label, _, w, _ in scored if label == category)
        expected.append(dict(category=category, expected_workers=expected_workers,
                             actual_scored_workers=actual_scored_workers,
                             expected_share_scored_workers=expected_workers / scored_workers if scored_workers else None,
                             actual_share_scored_workers=actual_scored_workers / scored_workers if scored_workers else None,
                             expected_share_all_workers=expected_workers / workers if workers else None,
                             scored_workers=scored_workers, total_workers=workers,
                             uncounted_probability_workers=workers - scored_workers))
    return dict(n=n, scored_n=scored_n, probability_coverage=scored_n / n if n else None,
                total_workers=workers, scored_workers=scored_workers,
                worker_coverage=scored_workers / workers if workers else None,
                missing_probability_count=missing, invalid_probability_count=invalid,
                missing_probability_workers=math.fsum(row['workers'] for row in per_row
                    if row['probability_error'] == 'missing_or_unsuccessful'),
                invalid_probability_workers=math.fsum(row['workers'] for row in per_row
                    if row['probability_error'] and row['probability_error'] != 'missing_or_unsuccessful'),
                failures=sum(row['status'] in {'failure', 'invalid_response'} for row in per_row),
                failure_workers=math.fsum(row['workers'] for row in per_row
                    if row['status'] in {'failure', 'invalid_response'}),
                missing_predictions=sum(row['status'] == 'missing' for row in per_row),
                missing_prediction_workers=math.fsum(row['workers'] for row in per_row
                    if row['status'] == 'missing'),
                uncounted_probability_workers=workers - scored_workers,
                zero_actual_probability_count=zero_count,
                zero_actual_probability_workers=math.fsum(w for label, p, w, _ in scored if p[label] == 0),
                unweighted=summary(False), worker_weighted=summary(True),
                reliability_bins=bins,
                ece=math.fsum(b['count'] * abs(b['confidence'] - b['accuracy'])
                              for b in bins if b['count']) / scored_n if scored_n else None,
                worker_ece=math.fsum(b['workers'] * abs(b['worker_confidence'] - b['worker_accuracy'])
                                     for b in bins if b['workers']) / scored_workers if scored_workers else None,
                expected_worker_shares=expected, per_row_scores=per_row)
