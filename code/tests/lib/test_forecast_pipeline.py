"""Check origin cutoffs, masks, exact archived vintages and calendar HAC.

Inputs: synthetic monthly source frames and fake archived factors. Outputs:
unittest assertions. No network, paid calls or API keys.
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
from unittest.mock import patch
import pandas as pd
import numpy as np
import forecast_pipeline as pipeline
import forecast_tests
import warn_factors


class VintageTests(unittest.TestCase):
    def data(self):
        dates=pd.date_range('2018-01-01','2026-09-01',freq='MS');rows=[]
        for state in ['AL','FL']:
            for date in dates:
                for sector,w in [('Aggregate',100.),('Tradable',40.)]:rows.append(dict(panel='modern',state=state,date=date,sector=sector,workers=w,employment_thousands=100.))
        return pd.DataFrame(rows)

    def test_future_source_changes_do_not_change_inputs(self):
        rates=self.data();origin=pd.Timestamp('2022-04-01')
        first=pipeline.origin_inputs(rates,pd.DataFrame(),origin,'modern')
        rates.loc[rates.date>=origin,['workers','employment_thousands']]=999999
        second=pipeline.origin_inputs(rates,pd.DataFrame(),origin,'modern')
        for key in first:pd.testing.assert_equal(first[key],second[key]) if hasattr(pd.testing,'assert_equal') else self.assertTrue(first[key].equals(second[key]))
        self.assertEqual(first['aggregate_rate'].index.max(),pd.Timestamp('2022-03-01'))
        self.assertTrue(first['aggregate_rate'].loc['2020':'2021'].isna().all().all())
        self.assertEqual(first['tradable_share'].loc['2022-03-01'].iloc[0],.4)

    def test_exact_kl_column_and_no_later_substitution(self):
        dates=pd.date_range('2008-01-01',periods=3,freq='MS');x=pd.DataFrame({pd.Timestamp('2008-03-01'):[1.,2.,np.nan],pd.Timestamp('2008-04-01'):[999.,999.,999.]},index=dates)
        result=pipeline.kl_series(x,'2008-03-01',dates[:2]);np.testing.assert_array_equal(result.to_numpy(),[1.,2.])
        self.assertIsNone(pipeline.kl_series(x,'2008-02-01',dates))
        x.loc[dates[-1],pd.Timestamp('2008-03-01')]=3.
        with self.assertRaisesRegex(ValueError,'future'):pipeline.kl_series(x,'2008-03-01',dates)

    def test_calendar_hac_does_not_connect_gap(self):
        x=np.array([1.,2.,3.,4.]);dates=pd.to_datetime(['2019-11-01','2019-12-01','2022-01-01','2022-02-01'])
        centered=x-x.mean();expected=(centered[0]*centered[1]+centered[2]*centered[3])/4
        self.assertAlmostEqual(forecast_tests._autocov(x,1,dates),expected)
        self.assertNotEqual(forecast_tests._autocov(x,1,dates),forecast_tests._autocov(x,1))

    def test_stationary_composition_model_has_three_coordinates(self):
        m=pipeline.model_columns('long');self.assertEqual(len(m['Aggregate_Four']),9)
        self.assertTrue(set(m['Aggregate'])<set(m['Aggregate_Four']))
        self.assertNotIn('Aggregate_Four',pipeline.model_columns('modern'))

    def test_unidentified_origin_state_is_explicitly_masked(self):
        dates=pd.date_range('2006-01-01',periods=36,freq='MS')
        aggregate=pd.Series(np.sin(np.arange(36)),index=dates)
        shares=pd.DataFrame({'valid':.4+.1*aggregate,'missing':np.nan},index=dates)
        with self.assertRaisesRegex(ValueError,'unidentified'):
            warn_factors.composition_residuals(shares,aggregate)
        result=warn_factors.composition_residuals(shares,aggregate,exclude_unidentified=True)
        self.assertTrue(result['missing'].isna().all())
        self.assertEqual(result.attrs['diagnostics']['states']['missing']['excluded'],'unidentified_origin_regression')
        self.assertTrue(result['valid'].notna().all())
