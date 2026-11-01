"""Check the paper builder's table functions, LaTeX writer and cited-number self-check.

Inputs: synthetic evaluation frames, classification scores and temporary CSV/JSON files.
Outputs: unittest assertions. No network, paid calls, API keys or project data.
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import importlib.util
import json
import tempfile
import unittest
import pandas as pd
import project

spec = importlib.util.spec_from_file_location('paper_builder_test', project.path('code', 'run', 'make_paper_figures.py'))
paper = importlib.util.module_from_spec(spec); spec.loader.exec_module(paper)


def evaluation_frame():
    rows = []
    for period, models in (('2008-2017', ('KL_ArchivedWARN', 'CountHat_Change', 'CountHat_Change_T')), ('2022+', ('CountHat_Change', 'CountHat_Change_T'))):
        for outcome in ('ur_ssur', 'd_uspriv'):
            for h in (1, 3, 6, 12):
                n = 108 if period == '2008-2017' else 50 - h
                for i, model in enumerate(models):
                    rows.append(dict(outcome=outcome, period=period, horizon=h, benchmark='Baseline', model=model, n=n,
                                     rmspe_bench=1.0, rmspe_model=0.9 - 0.01 * i, ratio=0.9 - 0.01 * i, cw_p=0.01 * (i + 1), dm_p=0.5))
                rows.append(dict(outcome=outcome, period=period, horizon=h, benchmark='CountHat_Change', model='CountHat_Change_T', n=n,
                                 rmspe_bench=0.9, rmspe_model=0.89, ratio=0.89 / 0.9, cw_p=0.02, dm_p=0.4))
    return pd.DataFrame(rows)


def absolute_frame():
    return pd.DataFrame([dict(period=p, horizon=h, outcome=o, n=51, rmspe_Baseline=2.0, rmspe_CountHat_Change=1.8, rmspe_persistence=2.5)
                         for p in ('historical', '2022+') for o in ('ur_ssur', 'd_uspriv') for h in (1, 3, 6, 12)])


def component_frame(evaluation):
    e = evaluation[evaluation.benchmark == 'CountHat_Change'].copy()
    e['period'] = e.period.replace({'2008-2017': 'historical'})
    return e.assign(component='T', placebo_draws=999, placebo_complete=999, placebo_p_cw=0.3, placebo_ratio_p05=0.95, placebo_ratio_median=0.99)


def scores():
    levels = []
    for level in ('NAICS', 'CES', 'TNT'):
        interval = dict(lower=0.6, upper=0.8)
        levels.append(dict(level=level, metrics=dict(n=10), bootstrap=dict(groups=7, replicates=20, intervals=dict(notice_accuracy=interval, worker_accuracy=interval)),
                           confusion=[dict(actual='T', predicted='T', n=3, workers=30.0), dict(actual='T', predicted='NT', n=1, workers=10.0),
                                      dict(actual='NT', predicted='T', n=2, workers=20.0), dict(actual='NT', predicted='NT', n=4, workers=40.0)],
                           class_balance=[dict(category='T', actual_n=4, predicted_n=5, actual_workers=40.0, actual_share=0.4, predicted_share=0.5,
                                               actual_worker_share=0.4, predicted_worker_share=0.5),
                                          dict(category='NT', actual_n=6, predicted_n=5, actual_workers=60.0, actual_share=0.6, predicted_share=0.5,
                                               actual_worker_share=0.6, predicted_worker_share=0.5)]))
    return dict(metrics=[dict(level=l, n=10, accuracy=0.7, worker_accuracy=0.72, macro_f1=0.6, workers=100.0) for l in ('NAICS', 'CES', 'TNT')],
                benchmark_diagnostics=dict(diagnostics=levels))


class SelectorTests(unittest.TestCase):
    def test_select_row_requires_unique_match(self):
        frame = pd.DataFrame(dict(a=[1, 1, 2], b=['x', 'y', 'x'], v=[1.0, 2.0, 3.0]))
        self.assertEqual(paper.select_row(frame, dict(a=1, b='y')).v, 2.0)
        with self.assertRaises(LookupError):
            paper.select_row(frame, dict(a=1))
        with self.assertRaises(LookupError):
            paper.select_row(frame, dict(a=3))

    def test_json_walk_matches_list_elements(self):
        data = dict(items=[dict(level='A', v=1), dict(level='B', v=2)])
        self.assertEqual(paper.json_walk(data, ['items', dict(match=dict(level='B')), 'v']), 2)
        with self.assertRaises(LookupError):
            paper.json_walk(data, ['items', dict(match=dict(level='C')), 'v'])


class SelfCheckTests(unittest.TestCase):
    def test_check_numbers_accepts_matches_and_flags_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv = pathlib.Path(tmp) / 'table.csv'
            pd.DataFrame(dict(key=['a', 'b'], value=[0.25, 4.0])).to_csv(csv, index=False)
            js = pathlib.Path(tmp) / 'scores.json'
            js.write_text(json.dumps(dict(levels=[dict(level='T', n=8)])))
            nums = paper.Numbers()
            nums.cite('a', 0.25, csv, paper.csv_sel(dict(key='a'), 'value'), paper.RATIO)
            nums.cite('n', 8, js, paper.json_sel('levels', dict(match=dict(level='T')), 'n'), paper.COUNT)
            nums.cite('ratio', 0.0625, csv, paper.ratio_sel(csv, paper.csv_sel(dict(key='a'), 'value'), csv, paper.csv_sel(dict(key='b'), 'value')), paper.RATIO)
            nums.cite('max', 4.0, csv, paper.agg_sel({}, 'value', 'max'), paper.RATIO)
            self.assertEqual(paper.check_numbers(nums.entries), [])
            nums.entries['a']['value'] = 0.26
            nums.entries['n']['selector'] = paper.json_sel('levels', dict(match=dict(level='X')), 'n')
            problems = paper.check_numbers(nums.entries)
            self.assertEqual(len(problems), 2)
            with self.assertRaises(KeyError):
                nums.cite('a', 0.25, csv, paper.csv_sel(dict(key='a'), 'value'), paper.RATIO)


class TableTests(unittest.TestCase):
    sources = dict(evaluation=pathlib.Path('/synthetic/evaluation.csv'), absolute=pathlib.Path('/synthetic/absolute.csv'),
                   component=pathlib.Path('/synthetic/component.csv'))

    def test_baseline_table_cites_every_cell(self):
        nums = paper.Numbers()
        table = paper.baseline_relative(evaluation_frame(), absolute_frame(), self.sources, nums, 'historical')
        self.assertEqual(len(table), 8)
        self.assertAlmostEqual(table['Persistence ratio'].iloc[0], 1.25)
        self.assertEqual(nums.entries['forecast.vs_baseline.historical.ur_ssur.h3.KL_ArchivedWARN.ratio']['value'], 0.9)
        recent = paper.baseline_relative(evaluation_frame(), absolute_frame(), self.sources, nums, '2022+')
        self.assertNotIn('KL_ArchivedWARN ratio', recent)
        self.assertEqual(recent[recent.h == 12].n.tolist(), [38, 38])

    def test_baseline_table_rejects_unequal_n(self):
        evaluation = evaluation_frame()
        evaluation.loc[(evaluation.model == 'CountHat_Change_T') & (evaluation.benchmark == 'Baseline'), 'n'] = 107
        with self.assertRaises(AssertionError):
            paper.baseline_relative(evaluation, absolute_frame(), self.sources, paper.Numbers(), 'historical')

    def test_own_hat_table_checks_evaluation_agreement(self):
        evaluation = evaluation_frame()
        component = component_frame(evaluation)
        table = paper.own_hat_relative(component, evaluation, self.sources, paper.Numbers(), 'historical')
        self.assertEqual(table['Placebo p'].unique().tolist(), [0.3])
        component.loc[component.index[0], 'cw_p'] = 0.5
        with self.assertRaises(AssertionError):
            paper.own_hat_relative(component, evaluation, self.sources, paper.Numbers(), 'historical')

    def test_classification_tables(self):
        nums = paper.Numbers()
        accuracy, confusion, classes = paper.classification_tables(scores(), pathlib.Path('/synthetic/scores.json'), nums)
        self.assertEqual(accuracy.Level.tolist(), list(paper.LEVELS.values()))
        self.assertEqual(confusion.set_index('Actual').loc['T', 'Predicted T'], 3)
        self.assertAlmostEqual(confusion.set_index('Actual').loc['NT', 'Row % NT'], 400 / 6)
        t = classes.set_index('Class').loc['T']
        self.assertAlmostEqual(t.Recall, 0.75)
        self.assertAlmostEqual(t.Precision, 0.6)
        broken = scores()
        broken['benchmark_diagnostics']['diagnostics'][2]['class_balance'][0]['actual_n'] = 5
        with self.assertRaises(AssertionError):
            paper.classification_tables(broken, pathlib.Path('/synthetic/scores.json'), paper.Numbers())

    def test_state_summary(self):
        states = pd.DataFrame(dict(origin=['2009-01-01', '2009-02-01', '2022-04-01'], period=['historical', 'historical', '2022+'],
                                   admitted_states=[19, 21, 41], hat_informative_states=[19, 20, 40], tradable_informative_states=[19, 20, 39]))
        summary = paper.state_summary(states, pathlib.Path('/synthetic/states.csv'), paper.Numbers())
        self.assertEqual(summary['Admitted median'].tolist(), [20.0, 41.0])
        self.assertEqual(summary['Origins'].tolist(), [2, 1])


class LatexTests(unittest.TestCase):
    def test_booktabs_fragment_rounds_and_escapes(self):
        frame = pd.DataFrame({'Name': ['A & B_1'], 'n': [1152], 'Ratio': [0.97702], 'Flag': [False]})
        tex = paper.latex_table(frame, dict(n=0, Ratio=3, Flag=0))
        self.assertIn(r'\toprule', tex)
        self.assertIn(r'A \& B\_1 & 1,152 & 0.977 & no \\', tex)
        self.assertTrue(tex.startswith(r'\begin{tabular}{lrrr}'))
