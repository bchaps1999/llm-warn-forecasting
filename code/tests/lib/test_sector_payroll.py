"""Unit tests for code/lib/sector_payroll.py (conservation, no-look-ahead, d_emp, bottom-up).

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
    for col, lvl in [('USMINE', 700.0), ('USCONS', 6500.0), ('MANEMP', 12800.0),
                     ('USTPU', 26000.0), ('USINFO', 2800.0), ('USFIRE', 8000.0),
                     ('USPBS', 18000.0), ('USEHS', 20000.0), ('USLAH', 14000.0), ('USSERV', 5200.0)]:
        ces[col] = lvl * np.exp(np.cumsum(rng.normal(0.001, 0.004, n)))
    ces['Goods'] = ces['USMINE'] + ces['USCONS'] + ces['MANEMP']
    ces['Services'] = ces[['USTPU', 'USINFO', 'USFIRE', 'USPBS', 'USEHS', 'USLAH', 'USSERV']].sum(axis=1)
    ces['USPRIV'] = ces['Goods'] + ces['Services']
    ces['Production and distribution'] = ces['Goods'] + 0.4 * ces['USTPU']
    ces['Information and business services'] = ces['USINFO'] + ces['USFIRE'] + ces['USPBS']
    ces['Consumer services'] = 0.6 * ces['USTPU'] + ces['USLAH'] + ces['USSERV']
    ces['Education and health'] = ces['USEHS']
    return macro, ces


def _synthetic_panels(start='1996-07-01', end='2008-12-01', seed=41, partitions=('two_way', 'four_group')):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(start, end, freq='MS')
    states = ['CA', 'NY', 'TX', 'IL', 'WA']
    factor = np.zeros(len(idx))
    for t in range(1, len(idx)):
        factor[t] = 0.7 * factor[t - 1] + rng.normal(0, 0.5)
    names = ['Aggregate'] + list(dict.fromkeys(s for _, s in sp.partition_sectors(partitions)))
    panels = {}
    for name in names:
        mat = np.exp(5.0 + 0.4 * factor[:, None] + rng.normal(0, 0.4, (len(idx), len(states))))
        panels[name] = pd.DataFrame(mat, index=idx, columns=states)
    return panels


class SectorPayrollTest(unittest.TestCase):
    def test_attach_sector_workers_conserves_all_three_partitions(self):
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
        out = sp.attach_sector_workers(frame, partitions=('two_way', 'four_group', 'ten_way'))
        np.testing.assert_allclose(out['Goods'] + out['Services'], out['Aggregate'], atol=1e-9)
        np.testing.assert_allclose(out[list(sp.TEN_WAY)].sum(axis=1), out['Aggregate'], atol=1e-9)

    def test_no_lookahead_d_emp_and_direct_parity(self):
        macro, ces = _synthetic_macro_and_ces()
        panels = _synthetic_panels(end='2008-12-01', partitions=('two_way',))
        origin = '2009-01-01'
        rows1, _ = sp.run_sector_origin(
            panels, macro, ces, origin, [0, 3, 6], window_months=120,
            partitions=('two_way',), target_mode='d_emp', include_direct=True, include_agg_own=False,
        )
        macro2 = macro.copy()
        ces2 = ces.copy()
        macro2.loc[origin:, :] = macro2.loc[origin:, :] * 3.5
        ces2.loc[origin:, :] = ces2.loc[origin:, :] * 0.25
        rows2, _ = sp.run_sector_origin(
            panels, macro2, ces2, origin, [0, 3, 6], window_months=120,
            partitions=('two_way',), target_mode='d_emp', include_direct=True, include_agg_own=False,
        )
        df1 = pd.DataFrame(rows1).sort_values(['partition', 'sector', 'model', 'horizon']).reset_index(drop=True)
        df2 = pd.DataFrame(rows2).sort_values(['partition', 'sector', 'model', 'horizon']).reset_index(drop=True)
        pd.testing.assert_frame_equal(df1, df2, check_exact=False, atol=1e-12)
        self.assertIn('direct', set(df1['partition']))

    def test_rejects_panel_with_origin_or_future_dates(self):
        macro, ces = _synthetic_macro_and_ces()
        panels = _synthetic_panels(end='2009-01-01', partitions=('two_way',))
        with self.assertRaises(ValueError):
            sp.run_sector_origin(panels, macro, ces, '2009-01-01', [0, 3], window_months=120, partitions=('two_way',))

    def test_holm_adjust_monotonic_and_bounded(self):
        adj = sp.holm_adjust([0.01, 0.04, 0.03, 0.20])
        np.testing.assert_allclose(adj, [0.04, 0.09, 0.09, 0.20], atol=1e-12)

    def test_bvar_minnesota_limits_and_no_lookahead(self):
        from var_model import fit_var, fit_bvar_minnesota
        rng = np.random.default_rng(99)
        idx = pd.date_range('2000-01-01', periods=100, freq='MS')
        df = pd.DataFrame(dict(
            ln_uic=np.cumsum(rng.normal(0, 0.05, 100)),
            target=rng.normal(100, 30, 100),
            AggHatChange=rng.normal(0, 10, 100),
        ), index=idx)
        c_ols, _ = fit_var(df, lags=2)
        c_loose, _ = fit_bvar_minnesota(df, lags=2, lam=1e6, prior_mean_lag1={'ln_uic': 1.0})
        np.testing.assert_allclose(c_loose, c_ols, atol=1e-6)
        c_tight, _ = fit_bvar_minnesota(df, lags=2, lam=1e-4, prior_mean_lag1={'ln_uic': 1.0})
        # Tight prior shrinks lag-1 own of ln_uic -> 1.0 and stationary vars -> 0.0
        self.assertAlmostEqual(c_tight[1, 0], 1.0, places=4)
        self.assertAlmostEqual(c_tight[2, 1], 0.0, places=4)
        self.assertAlmostEqual(c_tight[3, 2], 0.0, places=4)

        macro, ces = _synthetic_macro_and_ces()
        panels = _synthetic_panels(end='2008-12-01', partitions=('two_way',))
        rows1, _ = sp.run_sector_origin(
            panels, macro, ces, '2009-01-01', [0, 3, 6], window_months=120,
            partitions=('two_way',), target_mode='d_emp', include_direct=True,
            include_agg_own=False, include_benchmarks=True,
        )
        macro2 = macro.copy(); ces2 = ces.copy()
        macro2.loc['2009-01-01':, :] *= 2.5; ces2.loc['2009-01-01':, :] *= 0.4
        rows2, _ = sp.run_sector_origin(
            panels, macro2, ces2, '2009-01-01', [0, 3, 6], window_months=120,
            partitions=('two_way',), target_mode='d_emp', include_direct=True,
            include_agg_own=False, include_benchmarks=True,
        )
        df1 = pd.DataFrame(rows1).sort_values(['partition', 'sector', 'model', 'horizon']).reset_index(drop=True)
        df2 = pd.DataFrame(rows2).sort_values(['partition', 'sector', 'model', 'horizon']).reset_index(drop=True)
        pd.testing.assert_frame_equal(df1, df2, check_exact=False, atol=1e-12)
        self.assertTrue({'BVAR_Agg', 'ARUIC_Agg', 'Trailing12m'} <= set(df1['model']))

    def test_summarize_bottomup_preserves_nan_actuals_for_unobserved_targets(self):
        origins = pd.date_range('2022-04-01', periods=10, freq='MS')
        rows = []
        for idx, orig in enumerate(origins):
            obs = idx < 8  # Last 2 origins have unobserved future targets (NaN)
            for part, sectors in (('direct', ['USPRIV']), ('two_way', ['Goods', 'Services'])):
                for model in ('Agg', 'Own'):
                    if part == 'direct' and model == 'Own':
                        continue
                    for sec in sectors:
                        rows.append(dict(
                            partition=part, sector=sec, origin_date=orig,
                            target_date=orig + pd.DateOffset(months=3),
                            horizon=3, model=model,
                            pred_d_emp=100.0 if part == 'direct' else 50.0,
                            act_d_emp=(110.0 if part == 'direct' else 55.0) if obs else np.nan,
                        ))
        summary, bu_err = sp.summarize_bottomup(pd.DataFrame(rows))
        # Unobserved future rows must remain NaN, never 0.0
        unobs = bu_err[bu_err['origin_date'].isin(origins[8:])]
        self.assertTrue(unobs['act_d_uspriv'].isna().all())
        self.assertTrue(unobs['error'].isna().all())
        # Evaluated n must be 8 (observed only), never 10
        own_row = summary[(summary['period'] == 'recent_2022plus') & (summary['model'] == 'two_way_Own')].iloc[0]
        self.assertEqual(int(own_row['n']), 8)

    def test_warn_lag_enforces_cutoff_and_no_lookahead(self):
        macro, ces = _synthetic_macro_and_ces()
        panels_t1 = _synthetic_panels(end='2008-12-01', partitions=('two_way',))
        # warn_lag=1 at 2009-01 requires WARN cutoff <= 2008-11-01
        with self.assertRaises(ValueError):
            sp.run_sector_origin(panels_t1, macro, ces, '2009-01-01', [0, 3], window_months=120, partitions=('two_way',), warn_lag=1)
        panels_t2 = _synthetic_panels(end='2008-11-01', partitions=('two_way',))
        rows, diag = sp.run_sector_origin(
            panels_t2, macro, ces, '2009-01-01', [0, 3], window_months=120,
            partitions=('two_way',), target_mode='d_emp', include_direct=True, include_agg_own=False, warn_lag=1,
        )
        self.assertEqual(diag['warn_cutoff'], '2008-11-01')
        self.assertEqual(diag['warn_lag'], 1)
        self.assertGreater(len(rows), 0)


if __name__ == '__main__':
    unittest.main()
