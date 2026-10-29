"""Check EXP-036 universe rules, placebo permutations, subpanel timing and component cells.

Inputs: synthetic notice frames. Outputs: unittest assertions. No network, paid
calls or API keys.
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
import numpy as np
import pandas as pd
import forecast_pipeline as pipeline
import forecast_sources
import warn_components as components
import warn_signals
from vacancies import GROUPS
from warn_history import prepare_notices

STATES = ['IL', 'WI']


def fixture():
    dates = pd.date_range('1996-07-01', periods=48, freq='MS'); rows = []; rng = np.random.default_rng(0)
    for state in STATES:
        for date in dates:
            for k in range(2):
                rows.append(dict(state=state, dedupe_key=f'{state}{date.date()}{k}', notification_reference_date=date,
                                 notice_date=date, effective_date=date, employees_affected=int(rng.integers(10, 200)), is_amendment=0,
                                 notification_reference_date_basis='notice_date', worker_count_scope='site',
                                 layoff_type=['closure', 'mass_layoff'][int(rng.integers(0, 2))],
                                 employer_key=f'E{int(rng.integers(0, 30))}', headline_excluded=''))
    notices = prepare_notices(pd.DataFrame(rows)); frame = notices.reset_index(drop=True).copy()
    frame['date'] = frame.notification_reference_date; frame['reference_date'] = frame.date
    frame['date_role_missing'] = False; frame['unresolved_scope'] = False; frame['valid_class'] = True
    share = rng.uniform(0, 1, len(frame))
    frame['Aggregate'] = frame.workers.astype(float); frame['TotalWARN'] = frame.Aggregate; frame['excluded_mass'] = 0.
    for col in warn_signals.CES_CODES:
        frame[col] = frame.Aggregate / len(warn_signals.CES_CODES)
    frame['Tradable'] = frame.Aggregate * share; frame['Nontradable'] = frame.Aggregate - frame.Tradable
    for col in GROUPS:
        frame[col] = frame.Aggregate / len(GROUPS)
    employment = pd.DataFrame([dict(state=s, date=d, sector=c, employment_thousands=100.) for s in STATES for d in dates
                               for c in [*warn_signals.CES_CODES, 'Aggregate', 'Tradable', 'Nontradable', 'TotalWARN', 'excluded_mass']])
    return notices.reset_index(drop=True), frame, employment


class UniverseTests(unittest.TestCase):
    def test_rules(self):
        x = pd.DataFrame(dict(headline_excluded=['', 'non_warn', 'amendment', 'rescinded;amendment', 'non_warn;averted', 'averted']))
        self.assertEqual(components.universe_mask(x, 'amendment').tolist(), [True] * 6)
        self.assertEqual(components.universe_mask(x, 'non_warn').tolist(), [True, False, True, True, False, True])
        self.assertEqual(components.universe_mask(x, 'headline').tolist(), [True, False, True, False, False, False])


class PlaceboTests(unittest.TestCase):
    def setUp(self):
        self.notices, self.frame, self.employment = fixture()

    def test_tradable_permutation_preserves_block_values_and_bounds(self):
        t, _ = components.placebo_assignments(self.frame, 3, 7)
        again, _ = components.placebo_assignments(self.frame, 3, 7)
        np.testing.assert_array_equal(t, again)
        self.assertFalse(np.allclose(t[:, 0], t[:, 1]))
        self.assertTrue((t <= self.frame.Aggregate.to_numpy()[:, None] + 1e-9).all() and (t >= 0).all())
        units = components._units(self.frame)
        share = self.frame.Tradable / self.frame.Aggregate
        real = (share * self.frame.Aggregate).groupby([units.state, units.year, units.key]).sum() / self.frame.Aggregate.groupby([units.state, units.year, units.key]).sum()
        fake_share = pd.Series(t[:, 0] / self.frame.Aggregate.to_numpy(), index=self.frame.index)
        fake = fake_share.groupby([units.state, units.year, units.key]).first()
        for block, values in real.groupby(level=[0, 1]):
            np.testing.assert_allclose(np.sort(values.to_numpy()), np.sort(fake.loc[block].to_numpy()))

    def test_accounting_reports_each_draw(self):
        t, c = components.placebo_assignments(self.frame, 3, 7)
        table = components.placebo_accounting(self.frame, t, c)
        self.assertEqual(table.draw.tolist(), [1, 2, 3])
        self.assertTrue(table.t_pass.all())
        broken = t.copy(); broken[:, 0] = 0
        self.assertFalse(components.placebo_accounting(self.frame, broken, c).t_pass.iloc[0])

    def test_closure_permutation_keeps_unknown_missing(self):
        frame = self.frame.copy(); frame.loc[:9, 'layoff_type'] = 'unknown'
        _, c = components.placebo_assignments(frame, 2, 7)
        self.assertTrue(np.isnan(c[:10]).all())
        typed = frame.layoff_type.isin(components.TYPED).to_numpy()
        self.assertTrue(np.isfinite(c[typed]).all())
        self.assertTrue((c[typed] <= frame.workers.to_numpy()[typed][:, None] + 1e-9).all())


class SubpanelTests(unittest.TestCase):
    def test_uses_previous_complete_years_only(self):
        notices, _, _ = fixture()
        end = pd.Timestamp('1999-06-01')
        first, _ = components.labelled_states(notices, STATES, end)
        later = notices.copy(); later.loc[later.notification_reference_date > end, 'layoff_type'] = 'unknown'
        self.assertEqual(components.labelled_states(later, STATES, end)[0], first)
        self.assertEqual(first, STATES)
        early = notices.copy(); early.loc[early.state.eq('IL') & early.notification_reference_date.dt.year.eq(1997), 'layoff_type'] = 'unknown'
        self.assertEqual(components.labelled_states(early, STATES, end)[0], ['WI'])


class ComponentCellTests(unittest.TestCase):
    def test_no_lookahead_and_accounting(self):
        notices, frame, employment = fixture()
        t, c = components.placebo_assignments(frame, 2, 5)
        origin = pd.Timestamp('1999-07-01'); limits = {'assertions': []}
        sources = (notices, frame, employment, limits, dict(pseudo_t=t, pseudo_c=c))
        rates, _, _, first = forecast_sources.rebuild_origin(sources, origin, with_components=True)
        future = (frame.date >= origin).to_numpy()
        changed = frame.copy(); changed.loc[future, ['Tradable', 'Aggregate', 'TotalWARN']] = 1e9
        t2, c2 = t.copy(), c.copy(); t2[future] = 1e9; c2[future] = 1e9
        _, _, _, second = forecast_sources.rebuild_origin((notices, changed, employment, limits, dict(pseudo_t=t2, pseudo_c=c2)), origin, with_components=True)
        for key in ('Trad', 'NT', 'Sub', 'Close'):
            pd.testing.assert_series_equal(first['panels'][key], second['panels'][key])
        for key in ('PT', 'PC'):
            np.testing.assert_array_equal(first['panels'][key], second['panels'][key])
        agg = rates[rates.sector == 'Aggregate'].set_index(['state', 'date']).workers
        both = first['panels']['Trad'].notna()
        np.testing.assert_allclose((first['panels']['Trad'] + first['panels']['NT'])[both], agg[both])
        ok = ~np.isnan(first['panels']['PT'][:, 0])
        self.assertTrue((first['panels']['PT'][ok] <= agg.to_numpy()[ok][:, None] + 1e-6).all())
        sub = first['panels']['Sub'].notna()
        self.assertTrue((first['panels']['Close'][sub] <= first['panels']['Sub'][sub] + 1e-9).all())


class ComponentModelTests(unittest.TestCase):
    def test_nesting_and_unchanged_controls(self):
        original = pipeline.model_columns('ragged', True)
        models = pipeline.model_columns('ragged', True, component_draws=2)
        for key, value in original.items():
            self.assertEqual(models[key], value)
        for mode in ('Change', 'Level'):
            b = 'CountHat_' + mode
            self.assertTrue(set(models[b]) < set(models[b + '_T']))
            self.assertTrue(set(models[b + '_Sub']) < set(models[b + '_Sub_C']) < set(models[b + '_T_Sub_C']))
            self.assertTrue(set(models[b + '_T']) < set(models[b + '_T_Sub_C']))
        self.assertEqual(models['CountHat_Change_PT002'], models['CountHat_Change'] + ['PT002HatChange'])
        self.assertEqual(models['CountHat_Change_Sub_PC001'], models['CountHat_Change_Sub'] + ['PC001HatChange'])
        self.assertTrue(pipeline.is_placebo('CountHat_Change_Sub_PC001') and not pipeline.is_placebo('CountHat_Change_Sub_C'))
        with self.assertRaises(ValueError):
            pipeline.model_columns('ragged', False, component_draws=1)

