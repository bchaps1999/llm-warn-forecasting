"""Unit tests for code/lib/paper_bottomup.py table builders and number citations.

Usage: .venv/bin/python -m unittest discover -s code/tests/lib -p test_paper_bottomup.py -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import importlib.util
import tempfile
import unittest
import pandas as pd
import project
import paper_bottomup as bu

spec = importlib.util.spec_from_file_location('mpf', project.path('code', 'run', 'make_paper_figures.py'))
mpf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mpf)


class PaperBottomupTest(unittest.TestCase):
    def test_placebo_and_granularity_tables_self_check(self):
        helpers = dict(select_row=mpf.select_row, csv_sel=mpf.csv_sel,
                       json_walk=mpf.json_walk, json_sel=mpf.json_sel, ratio_sel=mpf.ratio_sel)
        with tempfile.TemporaryDirectory() as tmp:
            p_path = pathlib.Path(tmp) / 'placebo_summary.csv'
            rows = []
            for kind in ('OLS', 'BVAR'):
                for period in ('historical', 'late_2011_17', 'recent_2022plus'):
                    for h in (1, 3, 6, 9, 12):
                        rows.append(dict(kind=kind, benchmark='direct_Agg', period=period, horizon=h,
                                         n=108, r_complete=999, real_ratio=0.92, placebo_ratio_p05=0.95,
                                         placebo_ratio_p50=0.99, placebo_p_ratio=0.004, real_dm=3.5, placebo_p_dm=0.005))
            pd.DataFrame(rows).to_csv(p_path, index=False)

            s1_path = pathlib.Path(tmp) / 'stage1.csv'
            s1_rows = []
            for period in ('historical', 'late_2011_17', 'recent_2022plus'):
                for h in (1, 3, 6, 12):
                    for m, r in (('two_way_Own', 0.92), ('four_group_Own', 0.91), ('ten_way_Own', 0.95)):
                        s1_rows.append(dict(period=period, horizon=h, model=m, benchmark='direct_Agg', n=108, ratio_vs_direct_agg=r))
            pd.DataFrame(s1_rows).to_csv(s1_path, index=False)

            nums = mpf.Numbers()
            ptab = bu.placebo_table(pd.read_csv(p_path), p_path, nums, helpers, prefix='bu.placebo.two_way')
            gtab = bu.granularity_table(pd.read_csv(s1_path), s1_path, nums, helpers)
            self.assertEqual(len(ptab), 24)
            self.assertEqual(len(gtab), 12)
            self.assertEqual(mpf.check_numbers(nums.entries), [])

    def test_bottomup_vs_macro_figure_builds(self):
        rows = []
        for period in ('historical', 'late_2011_17'):
            for h in (0, 1, 3, 6, 12):
                for m, r in (('direct_Macro', 100.0), ('direct_Agg', 92.0), ('two_way_Macro', 96.0),
                             ('two_way_Agg', 93.0), ('two_way_Own', 85.0), ('direct_BVAR_Agg', 91.0), ('two_way_BVAR_Own', 84.0)):
                    rows.append(dict(period=period, horizon=h, model=m, benchmark='direct_Agg', rmspe_model=r))
        fig = bu.figure_bottomup_vs_macro(pd.DataFrame(rows))
        self.assertEqual(len(fig.axes), 2)
        bu.plt.close(fig)


if __name__ == '__main__':
    unittest.main()
