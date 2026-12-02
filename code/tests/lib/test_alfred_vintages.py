"""Unit tests for code/lib/alfred_vintages.py (origin vintage cutoffs and no-look-ahead).

Usage: .venv/bin/python -m unittest discover -s code/tests/lib -p test_alfred_vintages.py -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
import pandas as pd
import alfred_vintages as av


def _fake_vintage_table(base_val, rev_val, step=50.0, rev_step=80.0):
    return pd.DataFrame([
        # Initial print of 2008-11 released 2008-12-05, revised on 2009-02-06
        dict(date=pd.Timestamp('2008-11-01'), realtime_start=pd.Timestamp('2008-12-05'), realtime_end=pd.Timestamp('2009-02-05'), value=base_val),
        dict(date=pd.Timestamp('2008-11-01'), realtime_start=pd.Timestamp('2009-02-06'), realtime_end=pd.Timestamp('2262-04-11'), value=rev_val),
        # Initial print of 2008-12 released 2009-01-09, revised on 2009-02-06
        dict(date=pd.Timestamp('2008-12-01'), realtime_start=pd.Timestamp('2009-01-09'), realtime_end=pd.Timestamp('2009-02-05'), value=base_val - step),
        dict(date=pd.Timestamp('2008-12-01'), realtime_start=pd.Timestamp('2009-02-06'), realtime_end=pd.Timestamp('2262-04-11'), value=rev_val - rev_step),
        # Future observation 2009-01 released 2009-02-06
        dict(date=pd.Timestamp('2009-01-01'), realtime_start=pd.Timestamp('2009-02-06'), realtime_end=pd.Timestamp('2262-04-11'), value=rev_val - 2.0 * rev_step),
    ])


class AlfredVintagesTest(unittest.TestCase):
    def test_origin_vintage_excludes_future_revisions_and_observations(self):
        vintages = {
            'USPRIV': _fake_vintage_table(110000.0, 109500.0, step=50.0, rev_step=80.0),
            'USGOOD': _fake_vintage_table(20000.0, 19800.0, step=20.0, rev_step=30.0),
            'CES0800000001': _fake_vintage_table(90000.0, 89700.0, step=30.0, rev_step=50.0),
        }
        df_jan, as_of_jan = av.build_origin_ces_vintage(vintages, '2009-01-01')
        self.assertEqual(as_of_jan, pd.Timestamp('2009-01-09'))
        self.assertEqual(list(df_jan.index), [pd.Timestamp('2008-11-01'), pd.Timestamp('2008-12-01')])
        # Must use unrevised Jan-9 print, NOT Feb-6 revision
        self.assertEqual(df_jan.loc['2008-11-01', 'USPRIV'], 110000.0)
        self.assertEqual(df_jan.loc['2008-12-01', 'USPRIV'], 109950.0)

        # Mutating future Feb-6 revisions must not affect Jan-1 origin
        vintages2 = {k: v.copy() for k, v in vintages.items()}
        for df in vintages2.values():
            df.loc[df['realtime_start'] >= pd.Timestamp('2009-02-06'), 'value'] = 999999.0
        df_jan2, _ = av.build_origin_ces_vintage(vintages2, '2009-01-01')
        pd.testing.assert_frame_equal(df_jan, df_jan2)

        # Feb-1 origin uses the Feb-6 revised values and includes 2009-01
        df_feb, as_of_feb = av.build_origin_ces_vintage(vintages, '2009-02-01')
        self.assertEqual(as_of_feb, pd.Timestamp('2009-02-06'))
        self.assertEqual(df_feb.loc['2008-11-01', 'USPRIV'], 109500.0)
        self.assertEqual(df_feb.loc['2009-01-01', 'USPRIV'], 109340.0)

    def test_pre_2011_fallback_reconstructs_services_identically(self):
        vintages = {
            'USPRIV': _fake_vintage_table(110000.0, 109500.0, step=50.0, rev_step=80.0),
            'USGOOD': _fake_vintage_table(20000.0, 19800.0, step=20.0, rev_step=30.0),
            'CES0800000001': pd.DataFrame(columns=['date', 'realtime_start', 'realtime_end', 'value']),
        }
        df_jan, _ = av.build_origin_ces_vintage(vintages, '2009-01-01')
        self.assertEqual(df_jan.loc['2008-11-01', 'Services'], 90000.0)
        self.assertEqual(df_jan.loc['2008-12-01', 'Services'], 89970.0)


if __name__ == '__main__':
    unittest.main()
