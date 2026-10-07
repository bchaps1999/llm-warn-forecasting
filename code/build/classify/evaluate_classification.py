"""Score keyed predictions by explicit split and separate reference provenance.

Python extends the existing classifier. Inputs: frozen bundle and predictions
CSV (including exposed historical predictions). Outputs: NEW JSON report with
NAICS/CES/TNT accuracy, proper probability scores, reliability and expected
worker shares; missing,
failed and unknown rows remain in denominators. Development is never scored.
No network, API keys or paid calls. Default splits: benchmark and test.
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
    parser.add_argument('--predictions', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--split', action='append', choices=['benchmark', 'test', 'calibration'])
    args = parser.parse_args()
    output = data.resolve(args.output)
    if output.exists():
        raise FileExistsError(output)
    report = data.evaluate(data.resolve(args.bundle), data.resolve(args.predictions),
                           args.split or ('benchmark', 'test'))
    data.atomic_text(output, data.canonical(report) + '\n')
    print(data.canonical({'metrics': report['metrics'], 'excluded': report['excluded']}))


if __name__ == '__main__':
    main()
