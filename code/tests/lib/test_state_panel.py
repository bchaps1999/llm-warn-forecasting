"""Unit tests for two-way FE OLS with Driscoll-Kraay and two-way clustered SEs (EXP-038).

Verifies exact equivalence of coefficients and one-way state-clustered SEs against
statsmodels OLS with explicit dummy variables on synthetic unbalanced panel data,
plus Driscoll-Kraay calendar-gap lag handling and two-way clustered SE finiteness.
No network or paid calls.
Usage: .venv/bin/python -m unittest code/tests/lib/test_state_panel.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))

import unittest
import numpy as np
import pandas as pd
import statsmodels.api as sm
import state_panel


class StatePanelTest(unittest.TestCase):
    def _synthetic_panel(self):
        rng = np.random.default_rng(123)
        states = [f'S{i:02d}' for i in range(12)]
        months = pd.date_range('2010-01-01', '2012-12-01', freq='MS')
        rows = []
        s_fe = {s: rng.normal(0, 1.0) for s in states}
        t_fe = {m: rng.normal(0, 0.8) for m in months}
        for s in states:
            for m in months:
                if rng.random() < 0.08:
                    continue  # unbalanced panel
                x1 = rng.normal()
                x2 = rng.normal()
                y = s_fe[s] + t_fe[m] - 0.35 * x1 + 0.15 * x2 + rng.normal(0, 0.5)
                rows.append(dict(state=s, ym=m.strftime('%Y-%m'), date=m, y=y, x1=x1, x2=x2))
        return pd.DataFrame(rows)

    def test_matches_statsmodels_fe_and_cluster_se(self):
        df = self._synthetic_panel()
        res = state_panel.fit_twoway_fe(df, 'y', ['x1', 'x2'], 'state', 'ym', 'date', dk_lag=4)
        # Explicit dummy OLS in statsmodels
        dummies = pd.get_dummies(df[['state', 'ym']], drop_first=True, dtype=float)
        X = sm.add_constant(pd.concat([df[['x1', 'x2']], dummies], axis=1))
        fit = sm.OLS(df['y'], X).fit(cov_type='cluster', cov_kwds={'groups': df['state'], 'use_correction': True})
        for col in ('x1', 'x2'):
            row = res[res.term == col].iloc[0]
            self.assertAlmostEqual(row.coef, float(fit.params[col]), places=9)
            self.assertAlmostEqual(row.se_state, float(fit.bse[col]), places=6)
            self.assertTrue(np.isfinite(row.se_dk) and row.se_dk > 0)
            self.assertTrue(np.isfinite(row.se_tw) and row.se_tw > 0)

    def test_driscoll_kraay_does_not_span_calendar_gaps(self):
        """A 24-month COVID-like gap must break Bartlett lag pairing across the gap."""
        rng = np.random.default_rng(7)
        pre = pd.date_range('2019-07-01', '2019-12-01', freq='MS')
        post = pd.date_range('2022-01-01', '2022-06-01', freq='MS')
        times = np.repeat(np.concatenate([pre, post]), 5)
        X = rng.normal(size=(len(times), 1))
        resid = rng.normal(size=len(times))
        # Compare lag=6 on full vs sum of separate pre and post meats (should be identical!)
        m_full, T_full = state_panel.driscoll_kraay_meat(X, resid, times, max_lag=6)
        mask_pre = pd.to_datetime(times) < pd.Timestamp('2020-01-01')
        m_pre, _ = state_panel.driscoll_kraay_meat(X[mask_pre], resid[mask_pre], times[mask_pre], max_lag=6)
        m_post, _ = state_panel.driscoll_kraay_meat(X[~mask_pre], resid[~mask_pre], times[~mask_pre], max_lag=6)
        self.assertEqual(T_full, 12)
        np.testing.assert_allclose(m_full, m_pre + m_post, atol=1e-12)


if __name__ == '__main__':
    unittest.main()
