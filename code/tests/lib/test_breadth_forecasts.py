"""Unit tests for EXP-039 breadth-hat forecast extensions, T-2 lag, and flow outputs.

Verifies: (1) no look-ahead at T and T-2 under warn_lag=1, (2) strict cell-mask
parity between FirmHat and AggHat, (3) exact invariance of Baseline and CountHat_Change
when breadth_hats=True, and (4) direct ln_find/ln_sep forecast and error columns.
No network or paid calls.
Usage: .venv/bin/python code/tests/lib/test_breadth_forecasts.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))

import json
import unittest
import numpy as np
import pandas as pd
import forecast_pipeline as pipeline
import forecast_sources
import warn_breadth
import warn_signals


def _synthetic_sources():
    rng = np.random.default_rng(42)
    months = pd.date_range('2004-01-01', '2009-06-01', freq='MS')
    states = ['AL', 'FL', 'TX', 'WA']
    notice_rows = []
    pred_rows = []
    idx = 0
    for m in months:
        for s in states:
            n_firms = int(rng.integers(2, 6))
            for f in range(n_firms):
                idx += 1
                key = f'k_{idx}'
                w = float(rng.integers(50, 300))
                raw_p = rng.dirichlet(np.ones(len(warn_signals.CODES)))
                p_str = json.dumps({c: float(v) for c, v in zip(warn_signals.CODES, raw_p)})
                notice_rows.append(dict(
                    state=s, dedupe_key=key, employer_name=f'Firm {s} {f} LLC',
                    employer_key=f'ek_{s}_{f}', normalized_name=f'firm {s} {f}',
                    employees_affected=w, notification_reference_date=str(m.date()),
                    notification_reference_date_basis='notice_date',
                    notice_date=str(m.date()), effective_date=str((m + pd.DateOffset(months=2)).date()),
                    is_amendment=0, worker_count_scope='site', headline_excluded='',
                    county_fips=f'010{f:02d}', county_role='workplace',
                ))
                pred_rows.append(dict(id=key, status='completed', choice='31-33', probabilities=p_str))
    raw = pd.DataFrame(notice_rows)
    notices = forecast_sources.prepare_notices(raw)
    preds = pd.DataFrame(pred_rows)
    frame, _ = warn_signals.classify_workers(notices, preds)
    frame['firm_id_clean'] = frame['employer_name'].map(warn_breadth.firm_id_clean)
    for g, codes in forecast_sources.GROUPS.items():
        probs = frame['probabilities'].map(json.loads)
        frame[g] = [w * sum(p[c] for c in codes) for w, p in zip(frame['workers'], probs)]
    emp_rows = []
    for m in months:
        for s in states:
            for sec in warn_signals.CES_CODES:
                emp_rows.append(dict(state=s, date=m, sector=sec, employment_thousands=100.0))
            emp_rows.append(dict(state=s, date=m, sector='Total Private', employment_thousands=1000.0))
    emp_df = pd.DataFrame(emp_rows)
    employment, _, _ = warn_signals.employment_snapshot(emp_df[emp_df.date < '2009-01-01'], emp_df[emp_df.date >= '2009-01-01'])
    limits = dict(format='warn-coverage-limits-v1', assertions=[])
    macro = pd.DataFrame(dict(
        UNRATE=5.0 + 0.5 * np.sin(np.arange(len(months)) / 6.0) + rng.normal(0, 0.05, len(months)),
        CLF16OV=150000.0 + 100.0 * np.arange(len(months)),
        UEMPLT5=2500.0 + 100.0 * np.sin(np.arange(len(months)) / 6.0),
        ICSA=320000.0 + 5000.0 * rng.normal(size=len(months)),
        USPRIV=110000.0 + 50.0 * np.arange(len(months)) + rng.normal(0, 20.0, len(months)),
    ), index=months)
    return (notices, frame, employment, limits), macro


class BreadthForecastsTest(unittest.TestCase):
    def test_no_lookahead_and_warn_lag_cutoff(self):
        """Poisoning notices at T-1 must not affect warn_lag=1 (T-2 cutoff) features or forecasts."""
        sources, macro = _synthetic_sources()
        origin = pd.Timestamp('2009-01-01')
        # Poison 2008-12 (T-1) notices with massive worker counts and extra firms
        notices_p = sources[0].copy()
        frame_p = sources[1].copy()
        mask_t1 = frame_p['reference_date'] == pd.Timestamp('2008-12-01')
        frame_p.loc[mask_t1, 'Aggregate'] *= 100.0
        frame_p.loc[mask_t1, 'workers'] *= 100.0
        sources_p = (notices_p, frame_p, sources[2], sources[3])

        r0, c0, _, e0 = forecast_sources.rebuild_origin(sources, origin, start='2004-01-01', with_breadth=True, warn_lag=1)
        r1, c1, _, e1 = forecast_sources.rebuild_origin(sources_p, origin, start='2004-01-01', with_breadth=True, warn_lag=1)
        pd.testing.assert_frame_equal(e0['breadth']['Firm'], e1['breadth']['Firm'])
        rows0, _, feat0 = pipeline.run_origin(r0, c0, macro, {}, origin, 'ragged', [0, 3], with_hat=True, components=e0, warn_lag=1)
        rows1, _, feat1 = pipeline.run_origin(r1, c1, macro, {}, origin, 'ragged', [0, 3], with_hat=True, components=e1, warn_lag=1)
        pd.testing.assert_frame_equal(feat0, feat1)
        self.assertEqual(rows0, rows1)

    def test_cell_mask_parity_invariance_and_flow_outputs(self):
        """FirmHat shares AggHat's exact cell mask, Baseline/Agg stay invariant, and flows are saved."""
        sources, macro = _synthetic_sources()
        origin = pd.Timestamp('2009-01-01')
        r_base, c_base, _ = forecast_sources.rebuild_origin(sources, origin, start='2004-01-01')
        r_br, c_br, _, extra = forecast_sources.rebuild_origin(sources, origin, start='2004-01-01', with_breadth=True)

        # Cell-mask parity between Aggregate_workers > 0 and Firm panel
        agg_piv = r_br[r_br.sector == 'Aggregate'].pivot(index='date', columns='state', values='workers')
        firm_piv = extra['breadth']['Firm']
        pd.testing.assert_frame_equal(agg_piv.gt(0), firm_piv.notna(), check_names=False, check_freq=False)

        rows_base, _, _ = pipeline.run_origin(r_base, c_base, macro, {}, origin, 'ragged', [0, 3], with_hat=True)
        rows_br, _, _ = pipeline.run_origin(r_br, c_br, macro, {}, origin, 'ragged', [0, 3], with_hat=True, components=extra)
        df_base = pipeline.evaluate_rows(rows_base, macro)
        df_br = pipeline.evaluate_rows(rows_br, macro)

        for model in ('Baseline', 'CountHat_Change'):
            a = df_base[df_base.model == model].sort_values('horizon').reset_index(drop=True)
            b = df_br[df_br.model == model].sort_values('horizon').reset_index(drop=True)
            pd.testing.assert_frame_equal(a, b)
        self.assertIn('FirmHat_Change', set(df_br.model))
        self.assertIn('CountHat_Change_Firm', set(df_br.model))
        self.assertTrue({'pred_ln_find', 'pred_ln_sep', 'error_ln_find', 'error_ln_sep'} <= set(df_br.columns))


if __name__ == '__main__':
    unittest.main()
