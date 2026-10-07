"""Build a standalone offline exact-key WARN correspondence candidate audit.

Python extends the existing classifier's tooling without classification integration.
Inputs: K&L state directory (default restored package) and explicit raw
LayoffData CSV, full-day date bounds.
Outputs: a NEW immutable directory of source rows, candidate edges, separated
references, audit and manifest. No network, API keys or paid model calls. Dates
accept US M/D/YYYY, ISO YYYY-MM-DD and K&L DmonYYYY; default cohort is 2019.
Usage: .venv/bin/python code/build/classify/build_match_candidates.py --kl-dir DIR --layoffdata CSV --output NEW_DIR [--start-date 2019-01-01 --end-date 2019-12-31]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import json
import project
from notice_matching import build_bundle


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kl-dir', default=str(project.data_raw(
        'kl_replication', 'Sections2_3', 'data', 'data_input',
        '2021m12update2', 'state_WARN')))
    parser.add_argument('--layoffdata', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--start-date', default='2019-01-01')
    parser.add_argument('--end-date', default='2019-12-31')
    args = parser.parse_args(argv)
    try:
        result = build_bundle(args.kl_dir, args.layoffdata, args.output,
                              args.start_date, args.end_date,
                              sys.argv if argv is None else [parser.prog, *argv])
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(2, f'{exc}\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
