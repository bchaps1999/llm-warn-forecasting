"""Freeze historical forecast source paths and register-based coverage limits (DEC-030).

Inputs: a frozen warn-live snapshot folder (warn_notices.csv.gz and
coverage/state_year.csv), complete notice predictions, the CES files used by
EXP-026/EXP-027 and the earlier coverage-limit file (containment check only).
Converts the register's known_source_gap rows on the notification-reference axis
into warn-coverage-limits-v1 assertions, verifies every earlier assertion's
state-years are covered, and writes coverage_limits.json and sources.json (paths
and SHA-256) into a NEW folder for run_forecasts.py --source-manifest.
No network access, API keys or paid model calls.
Usage: .venv/bin/python code/build/build_forecast_sources.py --snapshot DIR --predictions CSV --ces-early CSV --ces-history CSV --ces-refresh CSV --ces-supplement CSV --old-limits JSON --output NEW_DIR
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import pandas as pd
import project
import warn_signals as signals


def register_limits(state_year, evidence):
    """One assertion per register known-source-gap state-year on the notification axis."""
    gaps = state_year[(state_year.date_axis == 'notification_reference') & state_year.known_source_gap.eq('true')
                      & state_year.year.str.fullmatch(r'\d{4}')]
    assertions = [dict(state=r.state, start_year=int(r.year), end_year=int(r.year), status='register_known_source_gap',
                       year_basis='register_calendar_year', note=r.known_source_gap_basis or 'register known_source_gap',
                       evidence_path=str(evidence.relative_to(project.root())), evidence_sha256=signals.digest(evidence))
                  for r in gaps.sort_values(['state', 'year']).itertuples()]
    return dict(format='warn-coverage-limits-v1', assertions=assertions)


def uncovered(old, new):
    """Earlier asserted state-years not covered by the new assertions."""
    covered = {(a['state'], y) for a in new['assertions'] for y in range(a['start_year'], a['end_year'] + 1)}
    return sorted({(a['state'], y) for a in old['assertions'] for y in range(a['start_year'], a['end_year'] + 1)} - covered)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ('--snapshot', '--predictions', '--ces-early', '--ces-history', '--ces-refresh', '--ces-supplement',
                 '--old-limits', '--output'):
        parser.add_argument(name, required=True)
    args = parser.parse_args()
    out = project.path(args.output)
    if out.exists():
        raise FileExistsError('Source manifest output must be new')
    snapshot = project.path(args.snapshot)
    evidence = snapshot / 'coverage' / 'state_year.csv'
    limits = register_limits(pd.read_csv(evidence, dtype=str, keep_default_na=False), evidence)
    missing = uncovered(json.loads(project.path(args.old_limits).read_text()), limits)
    if missing:
        raise ValueError(f'Earlier coverage assertions not covered: {missing}')
    out.mkdir(parents=True)
    (out / 'coverage_limits.json').write_text(json.dumps(limits, indent=2) + '\n')
    paths = dict(notices=snapshot / 'warn_notices.csv.gz', predictions=project.path(args.predictions),
                 ces_early=project.path(args.ces_early), ces_history=project.path(args.ces_history),
                 ces_refresh=project.path(args.ces_refresh), ces_supplement=project.path(args.ces_supplement),
                 coverage_limits=out / 'coverage_limits.json')
    manifest = dict(sources={k: dict(path=str(p.relative_to(project.root())), sha256=signals.digest(p)) for k, p in paths.items()},
                    coverage_assertions=len(limits['assertions']),
                    states_with_gaps=sorted({a['state'] for a in limits['assertions']}),
                    earlier_limits=dict(path=args.old_limits, sha256=signals.digest(project.path(args.old_limits)), all_covered=True))
    (out / 'sources.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps({k: v for k, v in manifest.items() if k != 'sources'}, indent=2))


if __name__ == '__main__':
    main()
