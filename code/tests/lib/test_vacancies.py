"""Check conserved group totals, missing retail inputs and fixed code partition.

Inputs: synthetic employment/opening tables. Outputs: unittest assertions.
No files, network, API keys or paid calls.
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
import pandas as pd
import numpy as np
import vacancies
import warn_signals


class GroupTests(unittest.TestCase):
    def test_retail_transfer_conserves_total(self):
        x=pd.DataFrame({k:[100.] for k in warn_signals.CES_CODES})
        z=vacancies.grouped_totals(x,pd.Series([40.]))
        self.assertEqual(z.iloc[0].sum(),1000.)
        self.assertEqual(z['Production and distribution'].iloc[0],360.)
        self.assertEqual(z['Consumer services'].iloc[0],240.)

    def test_missing_retail_not_zero(self):
        x=pd.DataFrame({k:[100.] for k in warn_signals.CES_CODES})
        z=vacancies.grouped_totals(x,pd.Series([np.nan]))
        self.assertTrue(pd.isna(z['Production and distribution'].iloc[0]))
        self.assertTrue(pd.isna(z['Consumer services'].iloc[0]))

    def test_exact_nonoverlapping_code_partition(self):
        codes=[c for values in vacancies.GROUPS.values() for c in values]
        self.assertEqual(len(codes),len(set(codes)))
        self.assertEqual(set(codes),set(warn_signals.CODES)-{'11','92'})
