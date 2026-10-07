"""Test descriptive composition identities with synthetic employment/layoff shifts.

Python extends the existing WARN analysis tests. Inputs: toy ten-sector panels.
Outputs: checks of growth invariance, pure-mix/intensity decomposition, shared
missingness, genuine zeros and fixed geography. No network, keys or paid calls.
Usage: .venv/bin/python -m unittest discover -s code/tests/lib -p test_warn_composition.py -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
import numpy as np
import pandas as pd
import warn_composition as c


class CompositionTests(unittest.TestCase):
    def distribution(self,tweight=.4,trate=1.):
        w=pd.Series([tweight/4 if s in c.TRADABLE else (1-tweight)/6 for s in c.SECTORS],index=c.SECTORS)
        r=pd.Series([trate if s in c.TRADABLE else 1. for s in c.SECTORS],index=c.SECTORS)
        return pd.DataFrame(dict(employment_weight=w,intensity=r))

    def cells(self):
        return pd.DataFrame([dict(state=state,date=pd.Timestamp(year,month,1),sector=s,
            workers=10*(2 if state=='B' else 1)*(2 if year==2022 else 1),
            employment_thousands=100*(2 if state=='B' else 1)*(2 if year==2022 else 1))
            for state in ('A','B') for year in (2006,2022) for month in (1,2) for s in c.SECTORS])

    def test_pure_employment_shift(self):
        d=c.decompose(self.distribution(),self.distribution(.2))
        self.assertAlmostEqual(d['change_pp'],-20)
        self.assertAlmostEqual(d['employment_mix_pp'],-20)
        self.assertAlmostEqual(d['within_sector_intensity_pp'],0)

    def test_pure_intensity_shift(self):
        d=c.decompose(self.distribution(),self.distribution(trate=.5))
        self.assertAlmostEqual(d['change_pp'],-15)
        self.assertAlmostEqual(d['employment_mix_pp'],0)
        self.assertAlmostEqual(d['within_sector_intensity_pp'],-15)

    def test_proportional_economy_growth_cancels_and_odds_identity(self):
        cells=c.matched_cells(self.cells());base=c.sector_totals(cells[cells.year==2006])
        annual,_=c.annual_tables(cells,base)
        self.assertTrue(np.allclose(annual.tradable_layoff_share,.4))
        self.assertTrue(np.allclose(annual.relative_tradable_layoff_intensity,1))
        _,d,_=c.period_tables(cells,'long');self.assertAlmostEqual(d['change_pp'],0)

    def test_partial_sector_missingness_is_rejected(self):
        x=self.cells();x.loc[0,'workers']=np.nan
        with self.assertRaisesRegex(ValueError,'inconsistent'):c.matched_cells(x)
        x=self.cells().iloc[1:]
        with self.assertRaisesRegex(ValueError,'Incomplete'):c.matched_cells(x)

    def test_missing_cell_excluded_but_zero_is_retained(self):
        x=self.cells();mask=(x.state=='A')&(x.date==pd.Timestamp('2006-01-01'))
        x.loc[mask,'workers']=np.nan;cells=c.matched_cells(x)
        self.assertEqual(len(cells),70)
        x.loc[mask,'workers']=0;cells=c.matched_cells(x)
        self.assertEqual(len(cells),80)
        self.assertEqual(cells.loc[mask,'workers'].sum(),0)

    def test_fixed_geography_does_not_drop_missing_states(self):
        x=self.cells();cells=c.matched_cells(x)
        annual,_=c.fixed_geography(x,cells,(2006,2010))
        self.assertTrue(np.allclose(annual.fixed_geography_share,.4))
        cells=cells[~((cells.state=='B')&(cells.year==2022))]
        annual,_=c.fixed_geography(x,cells,(2006,2010))
        row=annual[annual.year==2022].iloc[0]
        self.assertTrue(np.isnan(row.fixed_geography_share));self.assertEqual(row.unavailable_states,'B')

    def test_shapley_reconstructs_simultaneous_changes(self):
        d=c.decompose(self.distribution(),self.distribution(.2,.4))
        self.assertAlmostEqual(d['employment_mix_pp']+d['within_sector_intensity_pp'],d['change_pp'])


if __name__=='__main__':unittest.main()
