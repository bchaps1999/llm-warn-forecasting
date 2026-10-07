"""Check common-component arithmetic, invariance, cutoffs and calendar masking.

Inputs: synthetic state counts/parameters and monthly forecast sources. Outputs:
unittest assertions. No network, paid calls or API keys.
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
import numpy as np
import pandas as pd
import forecast_pipeline
import warn_reconstruction
from var_model import fit_var,forecast_var


class ReconstructionTests(unittest.TestCase):
    def test_hand_calculation_sign_invariance_and_fixed_membership(self):
        f=pd.Series([0.,1.,np.nan,-1.],index=pd.date_range('2000-01-01',periods=4,freq='MS'))
        p=pd.DataFrame(dict(observed_mean=np.log([100.,200.]),observed_std=[2.,3.],loading=[.5,-.25]),index=['A','B'])
        result=warn_reconstruction.common_total(f,p)
        np.testing.assert_allclose(result.iloc[[0,1,3]],[300.,100*np.exp(1)+200*np.exp(-.75),100*np.exp(-1)+200*np.exp(.75)])
        self.assertTrue(np.isnan(result.iloc[2]))
        alternate=p.copy();alternate.loading*=-1
        pd.testing.assert_series_equal(result,warn_reconstruction.common_total(-f,alternate))

    def test_nonfinite_total_rejected(self):
        p=pd.DataFrame(dict(observed_mean=[1000.],observed_std=[1.],loading=[1.]),index=['A'])
        with self.assertRaisesRegex(ValueError,'Nonfinite'):warn_reconstruction.common_total(pd.Series([1.]),p)

    def test_affine_factor_rescaling_cannot_improve_ols_forecasts(self):
        rng=np.random.default_rng(8);x=pd.DataFrame(rng.normal(size=(160,3)),columns=['macro','payroll','factor'])
        y=x.copy();y.factor=17+13*x.factor
        a,_=fit_var(x);b,_=fit_var(y)
        first=forecast_var(a,x.to_numpy()[-2:],2,25);second=forecast_var(b,y.to_numpy()[-2:],2,25)
        np.testing.assert_allclose(first[:,:2],second[:,:2],atol=1e-10)

    def test_log_fit_zeros_missing_and_calendar_removed(self):
        rng=np.random.default_rng(9);dates=pd.date_range('2000-01-01',periods=84,freq='MS')
        counts=pd.DataFrame(np.exp(rng.normal(size=(84,2))*.4+np.array([4.,5.])),index=dates,columns=['A','B'])
        counts.iloc[5,0]=0.;counts.iloc[10,1]=np.nan
        factor,hat,diag=warn_reconstruction.fit_count_index(counts,counts.mean(axis=1))
        self.assertTrue(diag['converged']);self.assertEqual(diag['reconstruction']['zero_cells'],1)
        params=pd.DataFrame.from_dict(diag['reconstruction']['states'],orient='index')
        pd.testing.assert_series_equal(hat,warn_reconstruction.common_total(factor,params))
        expected=np.log(counts.where(counts>0));season=expected.groupby(expected.index.month).mean();season-=season.mean()
        adjusted=expected.to_numpy()-season.reindex(expected.index.month).to_numpy()
        np.testing.assert_allclose(params.observed_mean,np.nanmean(adjusted,axis=0))

    def test_future_poisoning_and_covid_difference_boundary(self):
        rng=np.random.default_rng(11);dates=pd.date_range('2010-01-01','2024-01-01',freq='MS');rows=[]
        for state in ['A','B']:
            for t,date in enumerate(dates):
                workers=100*np.exp(.3*np.sin(t/4)+rng.normal()*.2);share=.4+.1*np.sin(t/5)+rng.normal()*.02
                for sector,w in [('Aggregate',workers),('Tradable',workers*share)]:
                    rows.append(dict(panel='modern',state=state,date=date,sector=sector,workers=w,employment_thousands=100.))
        rates=pd.DataFrame(rows);origin=pd.Timestamp('2022-04-01')
        a,_=forecast_pipeline.fit_features(rates,pd.DataFrame(),origin,'modern',with_hat=True)
        rates.loc[rates.date>=origin,['workers','employment_thousands']]=1e9
        b,_=forecast_pipeline.fit_features(rates,pd.DataFrame(),origin,'modern',with_hat=True)
        pd.testing.assert_frame_equal(a,b)
        self.assertTrue(a.loc['2020':'2021','CountHat'].isna().all())
        self.assertTrue(np.isnan(a.loc['2022-01-01','CountHatChange']))
        self.assertTrue(np.isfinite(a.loc['2022-02-01','CountHatChange']))
        self.assertEqual(a.index.max(),pd.Timestamp('2022-03-01'))
