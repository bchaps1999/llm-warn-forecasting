"""Parity and numerical stability tests for the optimized 1-factor DFM Kalman/EM routines.

Inputs: synthetic missing-data panels with varied dimensions, all-missing months,
and extreme measurement scales. Outputs: unittest assertions verifying exact
agreement (<= 1e-12) between the O(T*N) Sylvester/Sherman-Morrison routines and
direct dense matrix Kalman/EM algebra. No files, network, or paid calls.
Usage: .venv/bin/python -m unittest discover -s code/tests/lib -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
import numpy as np
import dfm_em


def _dense_kalman_1f(s0, P0, ZZ, LL, RR, AA, QQ, WW):
    """Reference dense matrix implementation matching K&L's original formulas."""
    TT, NN = ZZ.shape
    s_pred = np.zeros((1, TT))
    s_filt = np.zeros((1, TT + 1))
    P_pred = np.zeros((1, 1, TT))
    P_filt = np.zeros((1, 1, TT + 1))
    Jmats = np.zeros((1, 1, TT))
    s_filt[:, 0] = s0[:, 0]
    P_filt[:, :, 0] = P0
    llike = 0.0
    for jjj in range(TT):
        mask = np.diag(WW[:, :, jjj]) == 1
        Ladj = LL[mask, 0:1]
        Radj = RR[np.ix_(mask, mask)]
        s_tt1 = AA @ s_filt[:, jjj:jjj + 1]
        s_pred[:, jjj] = s_tt1[:, 0]
        PAmat = P_filt[:, :, jjj] @ AA.T
        P_tt1 = AA @ PAmat + QQ
        P_pred[:, :, jjj] = P_tt1
        Jmats[:, :, jjj] = np.linalg.solve(P_tt1, PAmat.T).T
        H = P_tt1[0, 0] * (Ladj @ Ladj.T) + Radj
        sign, logdet = np.linalg.slogdet(H)
        assert sign > 0
        Hinv = np.linalg.inv(H) if H.size else np.zeros((0, 0))
        PLmat = P_tt1 @ Ladj.T
        K = PLmat @ Hinv
        vv = ZZ[jjj:jjj + 1, mask].T - Ladj * s_tt1[0, 0]
        s_filt[:, jjj + 1:jjj + 2] = s_tt1 + K @ vv
        P_filt[:, :, jjj + 1] = P_tt1 - K @ PLmat.T
        llike -= 0.5 * (logdet + float((vv.T @ Hinv @ vv)[0, 0]))
    s_smooth = np.zeros((1, TT + 1))
    P_smooth = np.zeros((1, 1, TT + 1))
    Pcov_smooth = np.zeros((1, 1, TT))
    s_smooth[:, TT:TT + 1] = s_filt[:, TT:TT + 1]
    P_smooth[:, :, TT] = P_filt[:, :, TT]
    Pcov_smooth[:, :, TT - 1] = (AA - K @ (Ladj @ AA)) @ P_filt[:, :, TT - 1]
    for jjj in range(TT - 1):
        kk = TT - jjj - 1
        J1, J2, P_tt = Jmats[:, :, kk], Jmats[:, :, kk - 1], P_filt[:, :, kk]
        s_smooth[:, kk:kk + 1] = s_filt[:, kk:kk + 1] + J1 @ (s_smooth[:, kk + 1:kk + 2] - s_pred[:, kk:kk + 1])
        P_smooth[:, :, kk] = P_tt + J1 @ (P_smooth[:, :, kk + 1] - P_pred[:, :, kk]) @ J1.T
        Pcov_smooth[:, :, kk - 1] = (P_tt + J1 @ (Pcov_smooth[:, :, kk] - AA @ P_tt)) @ J2.T
    J0, P_0 = Jmats[:, :, 0], P_filt[:, :, 0]
    s_smooth[:, 0:1] = s_filt[:, 0:1] + J0 @ (s_smooth[:, 1:2] - s_pred[:, 0:1])
    P_smooth[:, :, 0] = P_0 + J0 @ (P_smooth[:, :, 1] - P_pred[:, :, 0]) @ J0.T
    return s_smooth, P_smooth, Pcov_smooth, llike


class DfmEmParityTest(unittest.TestCase):
    def test_fast_1f_kalman_and_mstep_match_dense_reference(self):
        rng = np.random.default_rng(2026)
        TT, NN = 120, 35
        obs = rng.random((TT, NN)) > 0.25
        # Include an entirely missing month (COVID-style gap) and a single-state month.
        obs[40:44, :] = False
        obs[80, :] = False
        obs[80, 7] = True
        ZZ = np.where(obs, rng.normal(size=(TT, NN)), 0.0)
        WW = np.zeros((NN, NN, TT))
        for n in range(NN):
            WW[n, n, :] = obs[:, n].astype(float)
        LL = rng.uniform(0.2, 1.5, size=(NN, 1))
        RR = np.diag(rng.uniform(0.05, 1.2, size=NN))
        AA = np.array([[0.82]])
        QQ = np.array([[1.0 - 0.82 ** 2]])
        s0 = np.zeros((1, 1))
        P0 = np.ones((1, 1))

        ref_s, ref_P, ref_cov, ref_ll = _dense_kalman_1f(s0, P0, ZZ, LL, RR, AA, QQ, WW)
        fast_s, fast_P, fast_cov, fast_ll = dfm_em.kalman_func(s0, P0, ZZ, LL, RR, AA, QQ, WW)
        np.testing.assert_allclose(fast_s, ref_s, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(fast_P, ref_P, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(fast_cov, ref_cov, rtol=1e-12, atol=1e-12)
        self.assertAlmostEqual(fast_ll, ref_ll, places=11)

        # Direct M-step check against explicit matrix formulas.
        A1, Q1, L1, R1 = dfm_em.maximize_func(ZZ, WW, RR, fast_s, fast_P, fast_cov)
        A2, Q2, L2, R2 = dfm_em._maximize_1f(ZZ, obs, np.diag(RR), fast_s, fast_P, fast_cov)
        np.testing.assert_allclose(A1, A2, atol=1e-15)
        np.testing.assert_allclose(Q1, Q2, atol=1e-15)
        np.testing.assert_allclose(L1, L2, atol=1e-15)
        np.testing.assert_allclose(R1, R2, atol=1e-15)

    def test_large_N_small_R_does_not_underflow_logdet(self):
        rng = np.random.default_rng(7)
        TT, NN = 40, 200
        obs = np.ones((TT, NN), dtype=bool)
        ZZ = rng.normal(size=(TT, NN))
        LL = np.full(NN, 0.5)
        R_diag = np.full(NN, 1e-4)  # prod(R_diag) = 1e-800 would underflow float64!
        s, P, cov, ll = dfm_em._kalman_1f(0.0, 1.0, ZZ, LL, R_diag, 0.7, 0.51, obs)
        self.assertTrue(np.isfinite(ll))
        self.assertTrue(np.isfinite(s).all())
        self.assertTrue(np.isfinite(P).all())


if __name__ == '__main__':
    unittest.main()
