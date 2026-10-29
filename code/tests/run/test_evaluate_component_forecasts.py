"""Check EXP-036 placebo-rank evaluation, Holm adjustment and decision rules.

Inputs: synthetic forecast errors with real, benchmark and placebo models.
Outputs: unittest assertions. No network, paid calls or API keys.
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import importlib.util
import unittest
import numpy as np
import pandas as pd
import project

spec = importlib.util.spec_from_file_location('component_evaluation_test', project.path('code', 'run', 'evaluate_component_forecasts.py'))
evaluation = importlib.util.module_from_spec(spec); spec.loader.exec_module(evaluation)


def errors(draws=4, real_scale=0.5, missing_draw=None):
    rng = np.random.default_rng(3); rows = []
    origins = list(pd.date_range('2009-01-01', '2017-12-01', freq='MS')) + list(pd.date_range('2022-04-01', '2024-12-01', freq='MS'))
    for h in (3, 6):
        for origin in origins:
            target = origin + pd.DateOffset(months=h); truth = rng.normal(size=3)
            bench_error = rng.normal(size=3)
            models = {'CountHat_Change': 1.0, 'CountHat_Change_Sub': 1.0, 'CountHat_Change_T': real_scale, 'CountHat_Change_Sub_C': real_scale}
            models.update({f'CountHat_Change_PT{r:03d}': 1.0 for r in range(1, draws + 1)})
            models.update({f'CountHat_Change_Sub_PC{r:03d}': 1.0 for r in range(1, draws + 1)})
            for model, scale in models.items():
                if missing_draw and model.endswith(missing_draw) and origin == origins[5]:
                    continue
                noise = rng.normal(scale=.05, size=3) if scale == 1.0 and model not in ('CountHat_Change', 'CountHat_Change_Sub') else 0
                pred = truth - scale * bench_error - noise
                rows.append(dict(origin_date=origin, target_date=target, horizon=h, model=model,
                                 pred_ur=pred[0], act_ur=truth[0], pred_ur_var=pred[1], pred_d_uspriv=pred[2], act_d_uspriv=truth[2]))
    return pd.DataFrame(rows)


class ComponentEvaluationTests(unittest.TestCase):
    def test_clear_gain_beats_every_placebo_and_passes_rules(self):
        table = evaluation.evaluate(errors())
        primary = evaluation.primary_table(table)
        self.assertEqual(len(primary), 8)
        self.assertTrue((primary.placebo_p_cw == 1 / 5).all())
        self.assertTrue(np.allclose(primary.holm_placebo_p_cw, 1.0))
        self.assertFalse(primary.informative.any())

    def test_ranks_use_real_target_set_and_accounting_exclusion(self):
        table = evaluation.evaluate(errors(draws=4, missing_draw='PT002'))
        row = table[(table.component == 'T') & (table.period == 'historical') & (table.horizon == 3) & (table.outcome == 'ur_ssur')].iloc[0]
        self.assertEqual((row.placebo_draws, row.placebo_complete), (4, 3))
        accounting = pd.DataFrame(dict(draw=[1, 2, 3, 4], t_pass=[True, False, True, True], c_pass=[True] * 4))
        excluded = evaluation.evaluate(errors(), accounting)
        row = excluded[(excluded.component == 'T') & (excluded.period == 'historical') & (excluded.horizon == 3)].iloc[0]
        self.assertEqual(row.placebo_draws, 3)

    def test_holm_and_rules(self):
        np.testing.assert_allclose(evaluation.holm([.01, .04, .03]), [.03, .06, .06])
        # With 8 primary contrasts the smallest Holm-adjusted placebo p is 8/(R+1): R=100 cannot reach .05.
        few = evaluation.primary_table(evaluation.evaluate(errors(draws=100)))
        self.assertAlmostEqual(few.holm_placebo_p_cw.min(), 8 / 101)
        self.assertFalse(few.informative.any())
        primary = evaluation.primary_table(evaluation.evaluate(errors(draws=200)))
        self.assertTrue((primary.placebo_p_cw <= 1 / 201 + 1e-12).all())
        self.assertTrue(primary.informative.all())
        worse = evaluation.evaluate(errors(draws=200, real_scale=1.2))
        self.assertFalse(evaluation.primary_table(worse).informative.any())
