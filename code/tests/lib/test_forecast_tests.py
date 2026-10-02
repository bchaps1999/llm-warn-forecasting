"""Tests for code/lib/forecast_tests.py: sign convention (positive = model better),
hand-calculated DM/HLN and Clark-West statistics with h = 0 and h = 1.

Inputs: small fixed arrays. Usage: .venv/bin/python -m unittest code/tests/lib/test_forecast_tests.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import unittest

import numpy as np
from scipy import stats

from forecast_tests import dm_hln, clark_west

E_BENCH = np.array([1.0, -2.0, 1.5, -1.0, 2.0, -1.5, 1.0, 0.5, -2.5, 1.0, 1.5, -0.5])
E_MODEL = np.array([0.5, -1.0, 1.0, -1.2, 1.0, -0.5, 0.8, 0.2, -1.5, 0.9, 0.5, -0.4])


class TestForecastTests(unittest.TestCase):
    def test_sign_convention(self):
        s, p = dm_hln(E_BENCH, E_MODEL, 0)
        self.assertGreater(s, 0)
        self.assertLess(p, 0.5)
        s2, p2 = dm_hln(E_MODEL, E_BENCH, 0)
        self.assertAlmostEqual(s2, -s)
        self.assertAlmostEqual(p + p2, 1.0)

    def test_dm_hand_calculation_h0(self):
        d = E_BENCH ** 2 - E_MODEL ** 2
        T = len(d)
        stat = d.mean() / np.sqrt(np.mean((d - d.mean()) ** 2) / T)
        stat *= np.sqrt((T + 1 - 2 + 0) / T)  # HLN with one step
        s, p = dm_hln(E_BENCH, E_MODEL, 0)
        self.assertAlmostEqual(s, stat)
        self.assertAlmostEqual(p, 1 - stats.t.cdf(stat, T - 1))

    def test_dm_uses_h_lags(self):
        d = E_BENCH ** 2 - E_MODEL ** 2
        T, dc = len(d), d - d.mean()
        lrv = np.mean(dc * dc) + 2 * np.mean(dc[1:] * dc[:-1])
        stat = d.mean() / np.sqrt(lrv / T) * np.sqrt((T + 1 - 4 + 2 / T) / T)
        s, _ = dm_hln(E_BENCH, E_MODEL, 1)
        self.assertAlmostEqual(s, stat)

    def test_clark_west_hand_calculation_h1(self):
        actual = np.linspace(4, 5, len(E_BENCH))
        f_b, f_m = actual - E_BENCH, actual - E_MODEL
        f = E_BENCH ** 2 - (E_MODEL ** 2 - (f_b - f_m) ** 2)
        T, fc = len(f), f - f.mean()
        lrv = np.mean(fc * fc) + 2 * 0.5 * np.mean(fc[1:] * fc[:-1])
        stat = f.mean() / np.sqrt(lrv / T)
        s, p = clark_west(E_BENCH, E_MODEL, f_b, f_m, 1)
        self.assertAlmostEqual(s, stat)
        self.assertAlmostEqual(p, 1 - stats.norm.cdf(stat))

    def test_dm_bartlett_fallback(self):
        # Alternating differentials make the rectangular long-run variance negative
        e_b = np.array([2.0, 0.0] * 10) + np.linspace(0, 0.6, 20)
        e_m = np.array([0.0, 1.0] * 10)
        d = e_b ** 2 - e_m ** 2
        T, dc = len(d), d - d.mean()
        rect = np.mean(dc * dc) + 2 * np.mean(dc[1:] * dc[:-1])
        self.assertLessEqual(rect, 0)
        self.assertGreater(np.mean(dc * dc) + np.mean(dc[1:] * dc[:-1]), 0)
        bart = np.mean(dc * dc) + 2 * 0.5 * np.mean(dc[1:] * dc[:-1])
        expected = d.mean() / np.sqrt(bart / T) * np.sqrt((T + 1 - 4 + 2 / T) / T)
        s, _ = dm_hln(e_b, e_m, 1)
        self.assertAlmostEqual(s, expected)

    def test_short_sample_returns_nan(self):
        s, p = dm_hln(E_BENCH[:5], E_MODEL[:5], 0)
        self.assertTrue(np.isnan(s) and np.isnan(p))


if __name__ == "__main__":
    unittest.main()
