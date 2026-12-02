"""Unit tests for code/lib/sector_payroll.py (conservation, no-look-ahead, Gate 1 rules).

Usage: .venv/bin/python -m unittest discover -s code/tests/lib -p test_sector_payroll.py -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import json
import unittest
import numpy as np
import pandas as pd
import sector_payroll as sp


def _synthetic_macro_and_ces(start='1996-07-01', end='2012-06-01', seed=40):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq='MS')
    n = len(idx)
    macro = pd.DataFrame(dict(
        UNRATE=5.0 + np.cumsum(rng.normal(0, 0.05, n)).clip(-1.5, 4.0),
        UEMPLT5=2200.0 + np.cumsum(rng.normal(0, 20.0, n)).clip(-600, 1200),
        CLF16OV=150000.0 + np.linspace(0, 5000, n),
        USPRIV=110000.0 + np.cumsum(rng.normal(50, 80, n)),
        ICSA=320000.0 * np.exp(np.cumsum(rng.normal(0, 0.02, n)).clip(-0.4, 0.6)),
    ), index=idx)
    ces = pd.DataFrame(index=idx)
    base = {'Goods': 20000.0, 'Services': 90000.0,
            'Production and distribution': 32000.0,
            'Information and business services': 28000.0,
            'Consumer services': 30000.0,
            'Education and health': 20000.0}
    for sec, lvl in base.items():
        ces[sec] = lvl * np.exp(np.cumsum(rng.normal(0.001, 0.004, n)))
    return macro, ces


def _synthetic_panels(start='1996-07-01', end='2008-12-01', seed=41):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq='MS')
    states = ['CA', 'NY', 'TX', 'IL', 'WA']
    factor = np.zeros(len(idx))
    for t in range(1, len(idx)):
        factor[t] = 0.7 * factor[t - 1] + rng.normal(0, 0.5)
    panels = {}
    for name in ('Aggregate',) + sp.ALL_SECTORS:
        mat = np.exp(5.0 + 0.4 * factor[:, None] + rng.normal(0, 0.4, (len(idx), len(states))))
        panels[name] = pd.DataFrame(mat, index=idx, columns=states)
    return panels


class SectorPayrollTest(unittest.TestCase):
    def test_attach_sector_workers_conserves_aggregate(self):
        codes = sp.GOODS_CODES + sp.SERVICES_CODES
        p1 = {c: (0.2 if c == '31-33' else 0.8 / (len(codes) - 1)) for c in codes}
        p2 = {c: (0.5 if c == '23' else 0.5 / (len(codes) - 1)) for c in codes}
        p1['11'] = 0.0; p1['92'] = 0.0
        p2['11'] = 0.0; p2['92'] = 0.0
        frame = pd.DataFrame(dict(
            workers=[100.0, 250.0],
            valid_class=[True, True],
            Aggregate=[100.0, 250.0],
            probabilities=[json.dumps(p1), json.dumps(p2)],
        ))
        out = sp.attach_sector_workers(frame)
        np.testing.assert_allclose(out['Goods'] + out['Services'], out['Aggregate'], atol=1e-9)

    def test_no_lookahead_future_macro_and_ces_ignored(self):
        macro, ces = _synthetic_macro_and_ces()
        panels = _synthetic_panels(end='2008-12-01')
        origin = '2009-01-01'
        rows1, _ = sp.run_sector_origin(panels, macro, ces, origin, [0, 3, 6], window_months=120)
        # Poison macro and CES at and after origin
        macro2 = macro.copy()
        ces2 = ces.copy()
        macro2.loc[origin:, :] = macro2.loc[origin:, :] * 3.5
        ces2.loc[origin:, :] = ces2.loc[origin:, :] * 0.25
        rows2, _ = sp.run_sector_origin(panels, macro2, ces2, origin, [0, 3, 6], window_months=120)
        df1 = pd.DataFrame(rows1).sort_values(['sector', 'model', 'horizon']).reset_index(drop=True)
        df2 = pd.DataFrame(rows2).sort_values(['sector', 'model', 'horizon']).reset_index(drop=True)
        pd.testing.assert_frame_equal(df1, df2, check_exact=False, atol=1e-12)

    def test_rejects_panel_with_origin_or_future_dates(self):
        macro, ces = _synthetic_macro_and_ces()
        panels = _synthetic_panels(end='2009-01-01')
        with self.assertRaises(ValueError):
            sp.run_sector_origin(panels, macro, ces, '2009-01-01', [0, 3], window_months=120)

    def test_holm_adjust_monotonic_and_bounded(self):
        adj = sp.holm_adjust([0.01, 0.04, 0.03, 0.20])
        np.testing.assert_allclose(adj, [0.04, 0.09, 0.09, 0.20], atol=1e-12)


if __name__ == '__main__':
    unittest.main()
