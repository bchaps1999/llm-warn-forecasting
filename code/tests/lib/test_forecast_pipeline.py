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
import forecast_sources
import warn_signals
from warn_history import prepare_notices
from vacancies import GROUPS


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

    def test_exact_flow_identity(self):
        dates=pd.date_range('1996-01-01',periods=8,freq='MS')
        f=.4;s=.02;lf=100000.;u=[5000.]
        for _ in range(7):u.append((1-np.exp(-f-s))*s*lf/(f+s)+np.exp(-f-s)*u[-1])
        short=np.array(u[1:])-np.exp(-f)*np.array(u[:-1])
        macro=pd.DataFrame({'UNRATE':np.array(u)/lf*100,'CLF16OV':lf,'UEMPLT5':np.r_[np.nan,short]/1.1549,'ICSA':200000.,'USPRIV':np.arange(8)+100000.},index=dates)
        result=pipeline.macro_features(macro)
        np.testing.assert_allclose(np.exp(result.ln_find.iloc[1:]),f,atol=1e-10)
        np.testing.assert_allclose(np.exp(result.ln_sep.iloc[1:]),s,atol=1e-10)

    def test_rolling_calendar_window_and_roots(self):
        dates=pd.date_range('1990-01-01',periods=240,freq='MS');rng=np.random.default_rng(9)
        features=pd.DataFrame(rng.normal(size=(240,2)),index=dates,columns=['Aggregate','Composition'])
        macro=pd.DataFrame({'UNRATE':5.,'CLF16OV':100000.,'UEMPLT5':2000.,'ICSA':200000.,'USPRIV':100000.},index=dates)
        base=pd.DataFrame(rng.normal(scale=.01,size=(240,5)),index=dates,columns=pipeline.BASE)
        base['ln_find']+=np.log(.4);base['ln_sep']+=np.log(.02)
        with patch.object(pipeline,'fit_features',return_value=(features,{})),patch.object(pipeline,'macro_features',return_value=base):
            rows,diag,_=pipeline.run_origin(None,None,macro,{},dates[-1]+pd.offsets.MonthBegin(1),'modern',[0,24],window_months=137)
        self.assertEqual(diag['training_calendar_months'],137)
        self.assertEqual(diag['var_rows']['Aggregate'],135)
        self.assertEqual(diag['training_start'],str(dates[-137].date()))
        self.assertTrue(all(np.isfinite(x) for x in diag['var_spectral_radius'].values()))
        self.assertEqual(len(rows),6)

    def test_origin_support_does_not_use_future_activity(self):
        dates=pd.date_range('1996-07-01',periods=48,freq='MS');rows=[]
        for state in ['IL','WI']:
            for date in dates:
                # Quiet new-year January cannot be admitted by future February.
                if date==pd.Timestamp('1999-01-01'):continue
                rows.append(dict(state=state,dedupe_key=state+str(date.date()),notification_reference_date=date,
                    notice_date=date,effective_date=date,employees_affected=10,is_amendment=0,
                    notification_reference_date_basis='notice_date',worker_count_scope='site'))
        notices=prepare_notices(pd.DataFrame(rows));frame=notices.copy()
        frame['date']=frame.notification_reference_date;frame['reference_date']=frame['date']
        frame['date_role_missing']=False;frame['unresolved_scope']=False;frame['valid_class']=True
        frame['Aggregate']=10.;frame['TotalWARN']=10.;frame['excluded_mass']=0.
        for col in warn_signals.CES_CODES:frame[col]=1.
        frame['Tradable']=4.;frame['Nontradable']=6.
        for col in GROUPS:frame[col]=2.5
        employment=pd.DataFrame([dict(state=state,date=date,sector=sector,employment_thousands=100.)
            for state in ['IL','WI'] for date in dates for sector in [*warn_signals.CES_CODES,'Aggregate','Tradable','Nontradable','TotalWARN','excluded_mass']])
        limits={'assertions':[]};origin=pd.Timestamp('1999-02-01')
        first,cells,audit=forecast_sources.rebuild_origin((notices,frame,employment,limits),origin)
        self.assertTrue(first.loc[first.date==pd.Timestamp('1999-01-01'),'workers'].isna().all())
        future=frame.date>=origin;frame.loc[future,list(GROUPS)]=1e9
        employment.loc[employment.date>=origin,'employment_thousands']=1e9
        second,other,_=forecast_sources.rebuild_origin((notices,frame,employment,limits),origin)
        pd.testing.assert_frame_equal(first,second);pd.testing.assert_frame_equal(cells,other)
        self.assertEqual(audit['states'],['IL','WI'])


class HatSectorTests(unittest.TestCase):
    def test_exact_nesting_and_preserved_controls(self):
        original=pipeline.model_columns('ragged',True)
        extended=pipeline.model_columns('ragged',True,True)
        for model,columns in original.items():self.assertEqual(extended[model],columns)
        for mode in ('Level','Change'):
            name='CountHat_'+mode
            self.assertEqual(extended[name+'_TNT'],original[name]+['Composition'])
            self.assertEqual(extended[name+'_Four'],original[name]+['Group_0','Group_1','Group_2'])
        self.assertEqual(len(extended),len(original)+4)
        self.assertNotIn('CountHat_Change_Four',pipeline.model_columns('modern',True,True))
        with self.assertRaises(ValueError):pipeline.model_columns('ragged',False,True)


class CombinedAggregateTests(unittest.TestCase):
    def test_both_single_benchmarks_and_sector_model_are_nested(self):
        original=pipeline.model_columns('ragged',True,True)
        models=pipeline.model_columns('ragged',True,True,True)
        for key,value in original.items():self.assertEqual(models[key],value)
        for mode in ('Change','Level'):
            own='CountHat_'+mode;combined=own+'_KL'
            self.assertEqual(models[combined],models[own]+['KL_ArchivedWARN'])
            self.assertTrue(set(models['KL_ArchivedWARN'])<set(models[combined]))
            self.assertEqual(models[combined+'_Four'],models[combined]+['Group_0','Group_1','Group_2'])
        with self.assertRaises(ValueError):pipeline.model_columns('ragged',False,False,True)
