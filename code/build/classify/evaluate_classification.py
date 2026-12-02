"""Score keyed predictions by explicit split and separate reference provenance.

Python extends the existing classifier. Inputs: frozen bundle and predictions
CSV (including exposed historical predictions). Outputs: NEW JSON report with
NAICS/CES/TNT accuracy, proper probability scores, reliability and expected
worker shares; missing,
failed and unknown rows remain in denominators. Development is never scored.
No network, API keys or paid calls. Default splits: benchmark and test.
Optional diagnostics report strata, confusion/class balance and employer-group
bootstrap sampling stability for a public benchmark, not generalization intervals.
Usage: .venv/bin/python code/build/classify/evaluate_classification.py --bundle BUNDLE --predictions CSV --output REPORT [--split benchmark --split test]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import classification_data as data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--predictions')
    parser.add_argument('--partitions-from-report', help='Score Goods/Services and 4-group partitions from a saved scores JSON')
    parser.add_argument('--output', required=True)
    parser.add_argument('--split', action='append', choices=['benchmark', 'test', 'calibration'])
    parser.add_argument('--diagnostics', action='store_true')
    parser.add_argument('--bootstrap-replicates', type=int, default=2000)
    parser.add_argument('--bootstrap-seed', default='EXP-018')
    args = parser.parse_args()
    if args.diagnostics and args.bootstrap_replicates <= 0:
        parser.error('--bootstrap-replicates must be positive')
    output = data.resolve(args.output)
    if output.exists():
        raise FileExistsError(output)
    if args.partitions_from_report:
        import json
        from classification_diagnostics import partition_benchmark_diagnostics
        saved = json.loads(data.resolve(args.partitions_from_report).read_text())
        out_report = partition_benchmark_diagnostics(
            saved, data.resolve(args.bundle), args.bootstrap_replicates, args.bootstrap_seed)
        data.atomic_text(output, data.canonical(out_report) + '\n')
        print(data.canonical({p['level']: dict(n=p['metrics']['n'], notice_acc=p['metrics']['notice']['accuracy'], worker_acc=p['metrics']['worker']['accuracy']) for p in out_report['partitions']}))
        return
    if not args.predictions:
        parser.error('--predictions is required unless --partitions-from-report is set')
    report = data.evaluate(data.resolve(args.bundle), data.resolve(args.predictions),
                           args.split or ('benchmark', 'test'))
    if args.diagnostics:
        from classification_diagnostics import benchmark_diagnostics
        report['benchmark_diagnostics'] = benchmark_diagnostics(
            report, data.resolve(args.bundle), args.bootstrap_replicates, args.bootstrap_seed)
        report['employer_cluster_uncertainty'] = 'Descriptive group-bootstrap sampling stability; see benchmark_diagnostics; no generalization claim'
    data.atomic_text(output, data.canonical(report) + '\n')
    print(data.canonical({'metrics': report['metrics'], 'excluded': report['excluded']}))


if __name__ == '__main__':
    main()
