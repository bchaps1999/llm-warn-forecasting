"""Synthetic recovery and numerical guards for descriptive WARN factors.

Python extends the existing numerical tests. Inputs: generated monthly panels;
outputs: in-memory factor/residual checks only. No empirical builds, files,
network, API keys, paid calls or Git operations.
Usage: .venv/bin/python -m unittest discover -s code/tests/lib -p test_warn_factors.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import json
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import warn_factors as factors


def synthetic():
    rng = np.random.default_rng(2020); months = pd.date_range('2000-01-01', periods=180, freq='MS')
    latent = np.zeros(len(months))
    for i in range(1, len(months)):
        latent[i] = .65 * latent[i - 1] + rng.normal(scale=.7)
    season = .4 * np.sin(2 * np.pi * months.month.to_numpy() / 12)
    logged = 3 + season[:, None] + latent[:, None] * np.array([.3, .4, .5, .35])[None, :]
    logged += rng.normal(scale=.08, size=logged.shape)
    rates = pd.DataFrame(np.expm1(logged), index=months, columns=['A', 'B', 'C', 'D'])
    return rates, pd.Series(latent, index=months)


class WarnFactorsTest(unittest.TestCase):
    def test_factor_recovery_calendar_and_savable_parameters(self):
        rates, latent = synthetic()
        result = factors.fit_factor(rates, rates.mean(axis=1), tolerance=1e-5)
        self.assertGreater(result['factor'].corr(latent), .94)
        self.assertTrue(result['diagnostics']['converged'])
        self.assertLess(abs(result['diagnostics']['ar']), 1)
        self.assertGreater(result['diagnostics']['Q'], 0)
        history = np.asarray(result['diagnostics']['log_likelihood'])
        self.assertTrue((np.diff(history) >= -1e-8 * np.maximum(1, np.abs(history[:-1]))).all())
        self.assertTrue(all(update['objective_change'] <= 0 for update in result['diagnostics']['transition_updates']))
        self.assertEqual(result['diagnostics']['ar_bounds'], [-.999, .999])
        self.assertAlmostEqual(result['diagnostics']['Q'], 1-result['diagnostics']['ar']**2)
        np.testing.assert_allclose(result['calendar_effects'].mean(), 0, atol=1e-12)
        np.testing.assert_allclose(result['transformed'].mean(), 0, atol=1e-12)
        np.testing.assert_allclose(result['transformed'].std(ddof=0), 1, atol=1e-12)
        np.testing.assert_allclose(result['transformed'].groupby(rates.index.month).mean(), 0, atol=1e-12)
        self.assertTrue((result['loadings']['loading'] > 0).all())
        self.assertTrue(result['factor'].index.equals(rates.index))
        json.dumps(result['diagnostics'], allow_nan=False)
        self.assertIn('observed_std', result['loadings'])

    def test_missing_mask_genuine_zero_and_empty_calendar_month(self):
        rates, _ = synthetic(); rates.iloc[0, 0] = 0
        rates.iloc[20:35, 1] = np.nan; rates.iloc[60, :] = np.nan
        result = factors.fit_factor(rates, rates.mean(axis=1), tolerance=1e-5)
        self.assertTrue(result['observation_mask'].iloc[0, 0])
        self.assertTrue(np.isfinite(result['transformed'].iloc[0, 0]))
        self.assertTrue(result['transformed'].iloc[20:35, 1].isna().all())
        self.assertTrue(result['transformed'].iloc[60].isna().all())
        self.assertTrue(np.isfinite(result['factor'].iloc[60]))
        self.assertTrue(np.isfinite(result['factor']).all())  # Numba Kalman accepts a zero-measurement month.
        self.assertTrue(result['factor'].index.equals(rates.index))
        self.assertEqual(result['diagnostics']['entirely_missing_months'], 1)
        self.assertEqual(result['diagnostics']['missing_cells'], 19)
        self.assertTrue(all(update['transitions'] == len(rates) for update in result['diagnostics']['transition_updates']))
        history = np.asarray(result['diagnostics']['log_likelihood'])
        self.assertTrue((np.diff(history) >= -1e-8 * np.maximum(1, np.abs(history[:-1]))).all())

    def test_composition_partialling_and_unlogged_residual_factor(self):
        rates, latent = synthetic(); rng = np.random.default_rng(45)
        aggregate = pd.Series(rng.normal(size=len(rates)), index=rates.index)
        months = rates.index.month.to_numpy()
        shares = pd.DataFrame(.45 + .04 * np.sin(2 * np.pi * months[:, None] / 12)
            + .025 * aggregate.to_numpy()[:, None] + .04 * latent.to_numpy()[:, None]
            + rng.normal(scale=.006, size=rates.shape), index=rates.index, columns=rates.columns)
        shares.iloc[0, 0] = 0  # A genuine zero T share is not a missing total.
        shares.iloc[10, :] = np.nan; aggregate.iloc[40] = np.nan
        residuals = factors.composition_residuals(shares, aggregate)
        self.assertTrue(np.isfinite(residuals.iloc[0, 0]))
        self.assertTrue(residuals.iloc[10].isna().all()); self.assertTrue(residuals.iloc[40].isna().all())
        for state in residuals:
            valid = residuals[state].notna()
            self.assertAlmostEqual(float(residuals.loc[valid, state] @ aggregate.loc[valid]), 0, places=11)
            np.testing.assert_allclose(residuals[state].groupby(months).mean(), 0, atol=1e-12)
        result = factors.fit_factor(residuals, transform=False, tolerance=1e-5)
        self.assertGreater(result['factor'].corr(residuals.mean(axis=1)), .9)
        self.assertEqual(result['diagnostics']['transform'], 'observed_standardization_only')
        np.testing.assert_allclose(result['transformed'],
            (residuals - residuals.mean()) / residuals.std(ddof=0), equal_nan=True)
        json.dumps(residuals.attrs['diagnostics'], allow_nan=False)

    def test_candidate_stationarity_q_and_finite_guards(self):
        for ar, q, expected in [(1.001, 1, 'stationary'), (1, 1, 'stationary'),
                                 (.5, 0, 'positive'), (.5, -1, 'positive'), (.5, np.nan, 'Nonfinite')]:
            candidate = (np.array([[ar]]), np.array([[q]]), np.ones((4, 1)), np.eye(4))
            with self.subTest(ar=ar, q=q):
                with self.assertRaisesRegex(RuntimeError, expected):
                    factors._normalize(*candidate, 1e-4, np.zeros(4, dtype=int))

    def test_constrained_transition_moments_include_initial_state(self):
        F = np.array([[10., 2., 3.]])
        P = np.array([[[.1, .2, .3]]]); cov = np.array([[[.4, .5]]])
        a, q, details = factors._constrained_transition(F, P, cov, .5)
        self.assertEqual(details['transitions'], 2)
        self.assertAlmostEqual(details['S00'], 104.3)
        self.assertAlmostEqual(details['S11'], 13.5)
        self.assertAlmostEqual(details['S10'], 26.9)
        self.assertLess(details['objective_change'], 0)
        grid = np.linspace(-.999, .999, 10001)
        objectives = factors._transition_objective(grid, 2, 104.3, 13.5, 26.9)
        self.assertLessEqual(details['objective'], float(objectives.min()) + 1e-10)
        self.assertAlmostEqual(q[0, 0], 1-a[0, 0]**2)

    def test_constrained_transition_selects_both_boundaries(self):
        for sign in [-1, 1]:
            F = (10 * np.array([sign**t for t in range(11)], dtype=float))[None, :]
            a, q, details = factors._constrained_transition(F, np.zeros((1, 1, 11)), np.zeros((1, 1, 10)), 0.)
            self.assertEqual(a[0, 0], sign * .999)
            self.assertTrue(details['boundary'])
            self.assertLess(details['objective_change'], 0)
            self.assertGreater(q[0, 0], 0)

    def test_initial_ar_is_bounded_without_loading_rescaling(self):
        values = np.column_stack([np.arange(1., 21.), 2*np.arange(1., 21.)])
        observed = np.ones(values.shape, dtype=bool)
        a, q, loading, _, details = factors._initial(values, observed, 1e-4, np.zeros(2, dtype=int))
        self.assertGreater(details['initial_ols_ar'], .999)
        self.assertTrue(details['initial_ar_clipped'])
        self.assertEqual(a[0, 0], .999)
        self.assertEqual(q[0, 0], 1-a[0, 0]**2)
        _, _, vectors = np.linalg.svd(values, full_matrices=False)
        latent = values @ vectors[0]; latent /= latent.std()
        np.testing.assert_allclose(loading[:, 0], latent @ values / (latent @ latent))

    def test_no_failed_convergence_fallback_and_explicit_r_floor(self):
        rates, _ = synthetic()
        with self.assertRaisesRegex(RuntimeError, 'did not converge'):
            factors.fit_factor(rates, rates.mean(axis=1), max_iterations=1, tolerance=1e-14)
        floors = np.zeros(2, dtype=int)
        a, q, loading, r = factors._normalize(np.array([[.5]]), np.array([[2.]]),
            np.ones((2, 1)), np.diag([0., 1e-5]), 1e-4, floors)
        np.testing.assert_array_equal(floors, [1, 1])
        np.testing.assert_allclose(np.diag(r), 1e-4)
        self.assertAlmostEqual(q[0, 0] / (1 - a[0, 0] ** 2), 1)
        self.assertTrue(np.isfinite(loading).all())

    def test_invalid_calendar_constant_states_and_anchor(self):
        rates, _ = synthetic()
        with self.assertRaisesRegex(ValueError, 'Calendar gaps'):
            factors.fit_factor(rates.drop(rates.index[12]), rates.mean(axis=1).drop(rates.index[12]))
        constant = rates * 0
        with self.assertRaisesRegex(RuntimeError, 'at least two informative'):
            factors.fit_factor(constant, rates.mean(axis=1))
        with self.assertRaisesRegex(ValueError, 'explicit pooled'):
            factors.fit_factor(rates)
        with self.assertRaisesRegex(RuntimeError, 'constant or orthogonal'):
            factors.fit_factor(rates, pd.Series(1., index=rates.index), tolerance=1e-5)
        shares = rates / (rates + 100)
        with self.assertRaisesRegex(ValueError, 'unidentified'):
            factors.composition_residuals(shares, pd.Series(1., index=rates.index))

    def test_uninformative_states_are_reported_without_changing_source_universe(self):
        rates, _ = synthetic(); anchor = rates.mean(axis=1)
        baseline = factors.fit_factor(rates, anchor, tolerance=1e-5)
        expanded = rates.copy()
        expanded['SD'] = 0.; expanded['RI'] = 0.; expanded['AK'] = np.nan
        expanded['few'] = np.nan; expanded.loc[expanded.index[:2], 'few'] = [0., 1.]
        result = factors.fit_factor(expanded, anchor, tolerance=1e-5)
        pd.testing.assert_series_equal(result['factor'], baseline['factor'])
        self.assertEqual(result['diagnostics']['original_state_universe'], list(expanded.columns))
        self.assertEqual(result['diagnostics']['original_state_count'], 8)
        self.assertEqual(result['diagnostics']['informative_state_count'], 4)
        self.assertEqual(result['diagnostics']['excluded_states'], {
            'SD': 'constant_adjusted_values', 'RI': 'constant_adjusted_values',
            'AK': 'insufficient_observations', 'few': 'insufficient_observations'})
        self.assertEqual(list(result['loadings'].index), list(rates.columns))
        self.assertEqual(list(result['transformed'].columns), list(expanded.columns))
        self.assertTrue(result['transformed'][['SD', 'RI', 'AK', 'few']].isna().all().all())
        self.assertTrue(result['source_observation_mask']['SD'].all())
        self.assertFalse(result['source_observation_mask']['AK'].any())
        pd.testing.assert_frame_equal(expanded, rates.assign(SD=0., RI=0., AK=np.nan, few=expanded['few']))
        with self.assertRaisesRegex(RuntimeError, 'at least two informative'):
            factors.fit_factor(expanded[['A', 'SD', 'RI', 'AK']], anchor, tolerance=1e-5)

    def test_material_likelihood_decrease_rejected_before_convergence(self):
        rates, latent = synthetic(); length = len(rates)
        smoothed = np.r_[0., latent.to_numpy()][None, :]
        variance = np.ones((1, 1, length + 1)); covariance = np.zeros((1, 1, length))
        candidate = (np.array([[.5]]), np.array([[.75]]), np.ones((4, 1)), np.eye(4))
        for decrease, accepted in [(5e-7, True), (5e-5, False)]:
            # At LL=-100 the numerical allowance is 1e-6, while both changes
            # satisfy the looser convergence criterion. Material decline must
            # therefore be checked first, rather than declared convergence.
            output = [(smoothed, variance, covariance, -100.),
                      (smoothed, variance, covariance, -100. - decrease)]
            with self.subTest(decrease=decrease), \
                    patch.object(factors.dfm_em, 'maximize_func', return_value=candidate), \
                    patch.object(factors.dfm_em, 'kalman_func', side_effect=output):
                if accepted:
                    result = factors.fit_factor(rates, latent, tolerance=1e-5)
                    self.assertTrue(result['diagnostics']['converged'])
                    self.assertEqual(result['diagnostics']['likelihood_decrease_tolerance'], 1e-8)
                    self.assertEqual(result['diagnostics']['log_likelihood_decreases'], 1)
                else:
                    with self.assertRaisesRegex(RuntimeError, 'Material EM likelihood decrease'):
                        factors.fit_factor(rates, latent, tolerance=1e-5)


if __name__ == '__main__':
    unittest.main()
