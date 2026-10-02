"""Tests for code/lib/var_model.py: masked OLS VAR equals statsmodels on contiguous
data, the exclusion mask drops the right rows, and masked rows never enter the fit.

Inputs: synthetic data only. Usage: .venv/bin/python -m unittest code/tests/lib/test_var_model.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import unittest

import numpy as np
import pandas as pd
from statsmodels.tsa.api import VAR

from var_model import excluded_row_mask, fit_var, forecast_var


def simulated(n=200, k=3, seed=0):
    rng = np.random.default_rng(seed)
    A1 = np.array([[0.5, 0.1, 0.0], [0.0, 0.4, 0.1], [0.1, 0.0, 0.3]])[:k, :k]
    A2 = 0.2 * np.eye(k)
    y = np.zeros((n, k))
    for t in range(2, n):
        y[t] = 0.1 + A1 @ y[t - 1] + A2 @ y[t - 2] + rng.normal(size=k)
    idx = pd.date_range("2000-01-01", periods=n, freq="MS")
    return pd.DataFrame(y, index=idx, columns=[f"y{i}" for i in range(k)])


class TestVarModel(unittest.TestCase):
    def test_matches_statsmodels_on_contiguous_data(self):
        df = simulated()
        coefs, _ = fit_var(df, lags=2)
        ours = forecast_var(coefs, df.to_numpy()[-2:], 2, 12)
        res = VAR(df).fit(2)
        theirs = res.forecast(df.to_numpy()[-2:], steps=12)
        np.testing.assert_allclose(coefs, res.params.to_numpy(), atol=1e-10)
        np.testing.assert_allclose(ours, theirs, atol=1e-10)

    def test_mask_window(self):
        idx = pd.date_range("2019-10-01", "2022-06-01", freq="MS")
        ok = pd.Series(excluded_row_mask(idx, "2020-01-01", "2021-12-01", 3), index=idx)
        self.assertTrue(ok["2019-12-01"])
        self.assertFalse(ok["2020-01-01"])
        self.assertFalse(ok["2022-03-01"])
        self.assertTrue(ok["2022-04-01"])
        self.assertEqual(int((~ok).sum()), 27)

    def test_masked_rows_do_not_affect_fit(self):
        df = simulated()
        ok = excluded_row_mask(df.index, "2005-01-01", "2006-12-01", 3)
        corrupted = df.copy()
        corrupted.loc["2005-01-01":"2006-12-01"] = 1e6  # values in the window must not matter
        a, _ = fit_var(df, lags=2, row_ok=ok)
        b, _ = fit_var(corrupted, lags=2, row_ok=ok)
        np.testing.assert_allclose(a, b, atol=1e-10)

    def test_nan_rows_skipped(self):
        df = simulated()
        with_nan = df.copy()
        with_nan.iloc[50, 1] = np.nan
        coefs, _ = fit_var(with_nan, lags=2)
        self.assertTrue(np.isfinite(coefs).all())


if __name__ == "__main__":
    unittest.main()
