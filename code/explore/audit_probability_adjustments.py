"""Audit offline uniform-mixture sensitivity on frozen evaluation reports.

Python reuses the existing classification scorer. Inputs: repeatable frozen score
reports, epsilons and evaluation splits. Output: NEW JSON
report with baseline provenance, proper scores and keyed per-row deltas.
No network, API keys or paid calls; no fitted calibration or epsilon selection.
Usage: .venv/bin/python code/explore/audit_probability_adjustments.py --scores REPORT --output NEWREPORT [--scores REPORT --epsilon 0.01 --split benchmark]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import hashlib
import json
import os
import tempfile

import classification_data as data
from probability_sensitivity import DEFAULT_EPSILONS, sensitivity_report


def score_snapshot(path, selected, epsilons):
    """Read/hash frozen report bytes once, then restrict existing eligible scores."""
    snapshot = path.read_bytes()
    baseline = json.loads(snapshot)
    source_splits = list(baseline['splits'])
    if set(selected) - set(source_splits):
        raise ValueError('Requested split is absent from frozen score report')
    # Baseline exclusions are aggregate counts with no split keys: preserve them
    # in the source baseline, and avoid implying they describe a filtered subset.
    source_excluded = baseline.pop('excluded', {})
    for field in ('metrics', 'worker_shares', 'probability_metrics',
                  'expected_worker_shares', 'per_row_scores'):
        if field in baseline:
            baseline[field] = [r for r in baseline[field] if r['split'] in selected]
    baseline['splits'] = list(selected)
    baseline['excluded'] = source_excluded if set(selected) == set(source_splits) else {}
    report = sensitivity_report(baseline, epsilons)
    report.update(source_scores_path=str(path),
                  source_scores_sha256=hashlib.sha256(snapshot).hexdigest(),
                  source_excluded=source_excluded,
                  source_excluded_splits=source_splits)
    return report


def publish_new(output, text):
    """Flush a temporary report, then atomically link without replacing output."""
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.' + output.name, dir=output.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='') as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, output)
    finally:
        os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scores', required=True, action='append')
    parser.add_argument('--epsilon', type=float, action='append')
    parser.add_argument('--split', action='append', choices=['benchmark', 'test', 'calibration'])
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = data.resolve(args.output)
    if output.exists():
        raise FileExistsError(output)
    selected = args.split or ['benchmark']
    paths = [data.resolve(p) for p in args.scores]
    if len(set(paths)) != len(paths):
        raise ValueError('Duplicate input paths')
    reports = []
    epsilons = args.epsilon if args.epsilon is not None else DEFAULT_EPSILONS
    for path in paths:
        report = score_snapshot(path, selected, epsilons)
        reports.append(report)
    result = dict(reports=reports, selected_epsilon=None,
                  production_adoption=False, probabilities_calibrated=False)
    publish_new(output, data.canonical(result) + '\n')
    print(data.canonical(dict(output=str(output), input_files=len(reports))))


if __name__ == '__main__':
    main()
