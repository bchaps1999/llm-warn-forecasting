"""Describe public benchmark strata and employer-group bootstrap stability.

Python extends the existing evaluator and NumPy scoring environment. Inputs:
verified prepared bundle and its existing per-row evaluation report; exposure
CSV stays outside model features. Outputs: descriptive accuracy/proper-score
coverage, confusion, class balance, strata and 95% percentile bootstrap intervals.
Resample whole employer groups with multiplicity, preserving all their notices.
These intervals describe sampling stability, not population generalization.
No files written, network, API keys or paid calls. Exact-loss infinities are kept.
"""

import hashlib
import math
from collections import defaultdict

import numpy as np

import classification_data as data
from classification_scores import LOG_LOSS_EPSILON
from notice_evidence import key_name
from sectors import FOUR_GROUP, GOODS_CODES, SERVICES_CODES


STRATA = ('state', 'source_industry_present', 'street_site_address_present', 'prior_exposure')
INTERPRETATION = 'Descriptive employer-group sampling stability of a public benchmark; not a generalization confidence interval or holdout claim.'


def summarize_rows(rows):
    """Keep failures in accuracy denominators and score only valid probabilities."""
    n = len(rows)
    workers = math.fsum(r['workers'] for r in rows)
    valid = [r for r in rows if r['probability_scored']]
    valid_workers = math.fsum(r['workers'] for r in valid)
    result = dict(n=n, workers=workers, groups=len({r['group'] for r in rows}),
                  failures=sum(r['status'] in {'failure', 'invalid_response'} for r in rows),
                  missing_predictions=sum(r['status'] == 'missing' for r in rows),
                  probability_scored_n=len(valid), probability_scored_workers=valid_workers,
                  probability_unscored_n=n - len(valid), probability_unscored_workers=workers - valid_workers,
                  probability_coverage=len(valid) / n if n else None,
                  worker_probability_coverage=valid_workers / workers if workers else None)
    for weighted, name in ((False, 'notice'), (True, 'worker')):
        weight = lambda r: r['workers'] if weighted else 1
        denominator = workers if weighted else n
        score_denominator = valid_workers if weighted else len(valid)
        positive = [r for r in valid if weight(r) > 0]
        infinite = any(r['log_loss_infinite'] for r in positive)
        result[name] = dict(accuracy=math.fsum(weight(r) for r in rows if r['actual'] == r['predicted'])
                           / denominator if denominator else None,
                           accuracy_denominator=denominator, probability_score_denominator=score_denominator,
                           log_loss_infinite=infinite,
                           log_loss=math.fsum(weight(r) * r['log_loss'] for r in positive)
                           / score_denominator if score_denominator and not infinite else None)
        for metric in ('brier', 'clipped_log_loss_eps_1e_15'):
            result[name][metric] = math.fsum(weight(r) * r[metric] for r in positive) / score_denominator if score_denominator else None
    return result


def percentile_interval(values):
    """Nearest-rank percentiles include +infinity; omit only undefined denominators."""
    values = np.asarray(values, dtype=float)
    defined = np.sort(values[~np.isnan(values)])
    result = dict(replicates=len(values), defined_replicates=len(defined),
                  undefined_fraction=float(np.isnan(values).mean()) if len(values) else None,
                  infinity_fraction=float(np.isposinf(values).mean()) if len(values) else None,
                  lower=None, upper=None, lower_infinite=False, upper_infinite=False)
    if len(defined):
        for name, probability in (('lower', .025), ('upper', .975)):
            endpoint = defined[max(0, math.ceil(probability * len(defined)) - 1)]
            result[name + '_infinite'] = bool(np.isposinf(endpoint))
            result[name] = float(endpoint) if np.isfinite(endpoint) else None
    return result


def bootstrap_rows(rows, replicates, seed):
    """Resample G groups G times, keeping row multiplicity and variable denominators."""
    if type(replicates) is not int or replicates <= 0:
        raise ValueError('Bootstrap replicates must be a positive integer')
    groups = defaultdict(list)
    for row in rows:
        groups[row['group']].append(row)
    names = sorted(groups)
    if not names:
        return dict(groups=0, replicates=replicates, seed=seed, intervals={})
    integer_seed = int.from_bytes(hashlib.sha256(str(seed).encode()).digest()[:16], 'big')
    rng = np.random.Generator(np.random.PCG64(integer_seed))
    # Each entry is the number of times a group is drawn in that replicate.
    draws = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=replicates)
    summaries = [summarize_rows(groups[name]) for name in names]
    intervals = {}
    for weighting in ('notice', 'worker'):
        point = [s[weighting] for s in summaries]
        for metric in ('accuracy', 'brier', 'clipped_log_loss_eps_1e_15', 'log_loss'):
            denominator_key = 'accuracy_denominator' if metric == 'accuracy' else 'probability_score_denominator'
            denominators = np.array([s[denominator_key] for s in point])
            numerators = np.array([(s[metric] or 0) * d for s, d in zip(point, denominators)])
            denominator = draws @ denominators
            values = np.full(replicates, np.nan)
            np.divide(draws @ numerators, denominator, out=values, where=denominator > 0)
            if metric == 'log_loss':
                infinite_groups = np.array([s['log_loss_infinite'] for s in point], dtype=int)
                values[(draws @ infinite_groups > 0) & (denominator > 0)] = np.inf
            intervals[weighting + '_' + metric] = percentile_interval(values)
    return dict(groups=len(names), replicates=replicates, seed=str(seed),
                resampling='G independent equal-probability group draws with replacement; every row retained per group draw',
                percentile_method='nearest rank at 0.025 and 0.975; infinities included; only undefined denominators omitted and counted',
                generator='NumPy PCG64; integer seed is first 16 SHA-256 bytes of UTF-8 seed, big endian',
                interpretation=INTERPRETATION, intervals=intervals)


def confusion_balance(rows):
    """Count hard predictions including failure/missing unknown mass, with workers."""
    cells = defaultdict(list)
    for row in rows:
        cells[(row['actual'], row['predicted'])].append(row)
    categories = sorted({r[k] for r in rows for k in ('actual', 'predicted')})
    total_workers = math.fsum(r['workers'] for r in rows)
    balance = []
    for category in categories:
        actual = [r for r in rows if r['actual'] == category]
        predicted = [r for r in rows if r['predicted'] == category]
        actual_workers = math.fsum(r['workers'] for r in actual)
        predicted_workers = math.fsum(r['workers'] for r in predicted)
        balance.append(dict(category=category, actual_n=len(actual), predicted_n=len(predicted),
            actual_share=len(actual) / len(rows) if rows else None,
            predicted_share=len(predicted) / len(rows) if rows else None,
            actual_workers=actual_workers, predicted_workers=predicted_workers,
            actual_worker_share=actual_workers / total_workers if total_workers else None,
            predicted_worker_share=predicted_workers / total_workers if total_workers else None))
    return dict(confusion=[dict(actual=a, predicted=p, n=len(subset),
                               workers=math.fsum(r['workers'] for r in subset))
                           for (a, p), subset in sorted(cells.items())], class_balance=balance)


def benchmark_diagnostics(report, bundle, replicates=2000, seed='EXP-018'):
    """Join verified frozen evidence/exposure to existing evaluator rows, never features."""
    if type(replicates) is not int or replicates <= 0:
        raise ValueError('Bootstrap replicates must be a positive integer')
    bundle = data.resolve(bundle)
    packets, _, splits, metadata = data.load_bundle(bundle)
    packet_map, split_map = data.unique(packets), data.unique(splits)
    if data.fingerprint(metadata) != report['bundle_hash']:
        raise ValueError('Evaluation report does not match bundle metadata')
    exposure = {}
    if 'exposure.csv' in metadata['files']:
        exposure = data.unique(data.read_csv(bundle / 'exposure.csv'))
        if exposure.keys() != packet_map.keys():
            raise ValueError('Exposure IDs do not match bundle')
        for ident, row in exposure.items():
            if row['group'] != split_map[ident]['group']:
                raise ValueError('Exposure group does not match bundle')
            for field in ('prior_exposure_checked', 'prior_exposed_group'):
                if row[field] not in {'True', 'False'}:
                    raise ValueError('Invalid exposure flag')
    enriched = []
    for score in report['per_row_scores']:
        ident = score['id']; notice = packet_map[ident]['evidence']['notice']
        prior = exposure.get(ident, {})
        prior_status = ('unchecked' if prior.get('prior_exposure_checked') != 'True' else
                        'exposed' if prior['prior_exposed_group'] == 'True' else 'not_observed')
        source = notice.get('source_fields', {})
        source_industry = any(key_name(k.split(':', 1)[-1]).startswith('industry')
                              and str(v).strip() for k, v in source.items())
        street_address = (any(str(notice.get(k, '')).strip() for k in ('site_address', 'affected_site_address'))
                          or any(key_name(k.split(':', 1)[-1]) in {'streetaddress', 'address'}
                                 and str(v).strip() for k, v in source.items()))
        predicted = data.grouping(score['choice'], score['level']) if score['status'] == 'completed' else 'unknown'
        enriched.append(dict(score, group=split_map[ident]['group'], predicted=predicted,
            state=notice.get('state', '') or 'unknown', source_industry_present=bool(source_industry),
            street_site_address_present=bool(street_address), prior_exposure=prior_status))
    pools = defaultdict(list)
    for row in enriched:
        pools[(row['pool'], row['split'], row['level'])].append(row)
    diagnostics = []
    for (pool, split, level), rows in sorted(pools.items()):
        strata = []
        for field in STRATA:
            for value in sorted({r[field] for r in rows}, key=str):
                subset = [r for r in rows if r[field] == value]
                strata.append(dict(field=field, value=value, metrics=summarize_rows(subset)))
        diagnostics.append(dict(pool=pool, split=split, level=level, metrics=summarize_rows(rows),
            strata=strata, bootstrap=bootstrap_rows(rows, replicates, seed), **confusion_balance(rows)))
    return dict(schema='warn-public-benchmark-diagnostics-v1', interpretation=INTERPRETATION,
        stratum_definitions=dict(state='Observed packet state, unknown if absent',
            source_industry_present='Nonempty admitted source field with normalized name starting industry',
            street_site_address_present='Nonempty site_address/affected_site_address or admitted Address/Street Address field; presence does not verify site role',
            prior_exposure='Checked employer-group exposure CSV: exposed or not_observed; unchecked if no checked prior information'),
        exposure_sha256=metadata['files'].get('exposure.csv'),
        diagnostics=diagnostics)


def partition_benchmark_diagnostics(report, bundle, replicates=2000, seed='EXP-018'):
    """Score Goods/Services (all 1,152 and private-CES 1,141) and 4-group partitions from saved NAICS rows.

    Uses the exact EXP-018 employer-group bootstrap (summarize_rows, bootstrap_rows, confusion_balance)
    and aggregates NAICS-2 probabilities by summing sector mass before argmax and proper scoring.
    """
    bundle = data.resolve(bundle)
    _, _, splits, metadata = data.load_bundle(bundle)
    if data.fingerprint(metadata) != report['bundle_hash']:
        raise ValueError('Evaluation report does not match bundle metadata')
    split_map = data.unique(splits)
    naics_rows = [r for r in report['per_row_scores'] if r['level'] == 'NAICS']
    if not naics_rows:
        raise ValueError('No NAICS per_row_scores in report')

    gs_all_map = {**{c: 'Goods' for c in GOODS_CODES + ['11']}, **{c: 'Services' for c in SERVICES_CODES + ['92']}}
    gs_priv_map = {**{c: 'Goods' for c in GOODS_CODES}, **{c: 'Services' for c in SERVICES_CODES}}
    four_priv_map = {c: grp for grp, codes in FOUR_GROUP.items() for c in codes}

    specs = [
        ('Goods_Services_all', gs_all_map, ('Goods', 'Services'), False),
        ('Goods_Services_private', gs_priv_map, ('Goods', 'Services'), True),
        ('Four_Group_private', four_priv_map, tuple(FOUR_GROUP.keys()), True),
    ]
    results = []
    for name, code_map, categories, private_only in specs:
        scored_rows = []
        excluded_actual = 0
        for r in naics_rows:
            actual_code = r['actual']
            if actual_code not in code_map:
                excluded_actual += 1
                continue
            actual_cat = code_map[actual_code]
            probs_naics = r.get('probabilities') or {}
            cat_probs = {cat: math.fsum(probs_naics.get(c, 0.0) for c, mapped in code_map.items() if mapped == cat)
                         for cat in categories}
            mass = math.fsum(cat_probs.values())
            if private_only and mass > 0:
                cat_probs = {cat: v / mass for cat, v in cat_probs.items()}
            predicted_cat = max(categories, key=lambda c: (cat_probs[c], -categories.index(c))) if r['status'] == 'completed' else 'unknown'
            p_actual = cat_probs[actual_cat]
            brier = math.fsum((cat_probs[c] - (1.0 if c == actual_cat else 0.0)) ** 2 for c in categories)
            ll_inf = p_actual <= 0.0
            ll = None if ll_inf else -math.log(p_actual)
            ll_clip = -math.log(max(p_actual, LOG_LOSS_EPSILON))
            scored_rows.append(dict(
                id=r['id'],
                group=split_map[r['id']]['group'],
                status=r['status'],
                workers=float(r['workers']),
                actual=actual_cat,
                predicted=predicted_cat,
                probability_scored=bool(r['probability_scored']) and (mass > 0 if private_only else True),
                brier=brier,
                log_loss=ll,
                log_loss_infinite=ll_inf,
                clipped_log_loss_eps_1e_15=ll_clip,
            ))
        results.append(dict(
            level=name,
            private_only=private_only,
            excluded_nonprivate_actual_n=excluded_actual,
            metrics=summarize_rows(scored_rows),
            bootstrap=bootstrap_rows(scored_rows, replicates, seed),
            **confusion_balance(scored_rows),
        ))
    return dict(
        schema='warn-partition-benchmark-v1',
        source_report_bundle_hash=report['bundle_hash'],
        source_predictions_sha256=report['predictions_sha256'],
        interpretation=INTERPRETATION,
        partitions=results,
    )
