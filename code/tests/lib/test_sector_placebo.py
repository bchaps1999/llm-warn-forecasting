"""Unit tests for code/lib/sector_placebo.py (employer-block permutation and conservation).

Usage: .venv/bin/python -m unittest discover -s code/tests/lib -p test_sector_placebo.py -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
import numpy as np
import pandas as pd
import sector_placebo as spb


class SectorPlaceboTest(unittest.TestCase):
    def test_placebo_goods_assignments_conserves_aggregate_and_is_reproducible(self):
        frame = pd.DataFrame(dict(
            state=['CA', 'CA', 'CA', 'CA', 'NY', 'NY'],
            date=pd.to_datetime(['2010-01-01', '2010-02-01', '2010-03-01', '2010-04-01', '2010-01-01', '2010-02-01']),
            employer_key=['E1', 'E2', 'E3', 'E1', 'E4', 'E5'],
            dedupe_key=['d1', 'd2', 'd3', 'd4', 'd5', 'd6'],
            Aggregate=[100.0, 200.0, 150.0, 50.0, 300.0, 120.0],
            Goods=[90.0, 20.0, 75.0, 45.0, 10.0, 100.0],
            Services=[10.0, 180.0, 75.0, 5.0, 290.0, 20.0],
        ))
        pg1, ps1 = spb.placebo_goods_assignments(frame, draws=5, seed=41)
        pg2, ps2 = spb.placebo_goods_assignments(frame, draws=5, seed=41)
        np.testing.assert_array_equal(pg1, pg2)
        np.testing.assert_array_equal(ps1, ps2)
        np.testing.assert_allclose(pg1 + ps1, np.broadcast_to(frame['Aggregate'].to_numpy()[:, None], pg1.shape), atol=1e-9)
        self.assertTrue((pg1 >= 0).all() and (ps1 >= 0).all())
        # Same employer_key E1 in CA-2010 shares identical permuted Goods share in every draw
        s0 = pg1[0] / frame.loc[0, 'Aggregate']
        s3 = pg1[3] / frame.loc[3, 'Aggregate']
        np.testing.assert_allclose(s0, s3, atol=1e-12)

    def test_floating_point_goods_above_aggregate_never_yields_negative_services(self):
        # Regression for EXP-041 Bug 1: Goods slightly > Aggregate by 1e-14 must stay nonnegative
        frame = pd.DataFrame(dict(
            state=['CA', 'CA', 'CA'],
            date=pd.to_datetime(['2010-01-01', '2010-02-01', '2010-03-01']),
            employer_key=['E1', 'E2', 'E3'],
            dedupe_key=['d1', 'd2', 'd3'],
            Aggregate=[100.0, 200.0, 50.0],
            Goods=[100.0 + 1e-12, 0.0, 50.0 + 1e-13],
            Services=[0.0, 200.0, 0.0],
        ))
        pg, ps = spb.placebo_goods_assignments(frame, draws=10, seed=41)
        self.assertTrue((pg >= 0.0).all())
        self.assertTrue((ps >= 0.0).all())
        np.testing.assert_allclose(pg + ps, np.broadcast_to(frame['Aggregate'].to_numpy()[:, None], pg.shape), atol=1e-9)

    def test_four_group_placebo_conserves_aggregate_and_employer_blocks(self):
        frame = pd.DataFrame({
            'state': ['CA', 'CA', 'CA', 'CA'],
            'date': pd.to_datetime(['2010-01-01', '2010-02-01', '2010-03-01', '2010-04-01']),
            'employer_key': ['E1', 'E2', 'E3', 'E1'],
            'dedupe_key': ['d1', 'd2', 'd3', 'd4'],
            'Aggregate': [100.0, 200.0, 150.0, 50.0],
            'Production and distribution': [60.0, 20.0, 50.0, 30.0],
            'Information and business services': [20.0, 100.0, 30.0, 10.0],
            'Consumer services': [15.0, 50.0, 40.0, 7.5],
            'Education and health': [5.0, 30.0, 30.0, 2.5],
        })
        assigned = spb.placebo_partition_assignments(frame, draws=6, seed=41, partition='four_group')
        total = sum(assigned.values())
        np.testing.assert_allclose(total, np.broadcast_to(frame['Aggregate'].to_numpy()[:, None], total.shape), atol=1e-9)
        for mat in assigned.values():
            self.assertTrue((mat >= 0.0).all())
            np.testing.assert_allclose(mat[0] / 100.0, mat[3] / 50.0, atol=1e-12)

    def test_four_group_floating_point_overshoot_stays_nonnegative(self):
        # Regression: when running sum of first two groups exceeds Aggregate by 1e-15,
        # the third group must still clamp remaining mass >= 0.
        frame = pd.DataFrame({
            'state': ['CA', 'CA', 'CA'],
            'date': pd.to_datetime(['2010-01-01', '2010-02-01', '2010-03-01']),
            'employer_key': ['E1', 'E2', 'E3'],
            'dedupe_key': ['d1', 'd2', 'd3'],
            'Aggregate': [100.0, 29.0, 7.0],
            'Production and distribution': [50.0 + 1e-14, 14.5 + 1e-15, 7.0 + 1e-15],
            'Information and business services': [50.0 + 1e-14, 14.5 + 1e-15, 0.0],
            'Consumer services': [0.0, 0.0, 0.0],
            'Education and health': [0.0, 0.0, 0.0],
        })
        assigned = spb.placebo_partition_assignments(frame, draws=10, seed=41, partition='four_group')
        for mat in assigned.values():
            self.assertTrue((mat >= 0.0).all())
        total = sum(assigned.values())
        np.testing.assert_allclose(total, np.broadcast_to(frame['Aggregate'].to_numpy()[:, None], total.shape), atol=1e-9)


if __name__ == '__main__':
    unittest.main()
