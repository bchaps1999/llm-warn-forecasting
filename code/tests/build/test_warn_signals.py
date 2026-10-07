"""Check probability accounting, archive missingness and denominator partitions.

Python extends the build tests. Inputs: synthetic notices, predictions and CES.
Outputs: assertions; no files/network/paid calls.
Usage: .venv/bin/python -m unittest discover -s code/tests/build -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import json
import unittest
import numpy as np
import pandas as pd
import warn_signals as w


class SignalTests(unittest.TestCase):
    def data(self):
        d=pd.DataFrame([dict(dedupe_key='a',state='AL',notification_reference_date='2024-01-05',
            notification_reference_date_basis='notice_date',employees_affected=100,is_amendment=0)])
        p={c:0. for c in w.CODES};p['31-33']=.6;p['11']=.2;p['54']=.2
        return d,pd.DataFrame([dict(id='a',status='completed',choice='31-33',probabilities=json.dumps(p))])
    def test_mass_conservation_and_missing_cells(self):
        d,p=self.data();frame,audit=w.classify_workers(d,p)
        self.assertAlmostEqual(audit['included_worker_mass'],80)
        self.assertEqual(frame.TotalWARN.iloc[0],100)
        self.assertAlmostEqual(audit['excluded_sector_mass'],20)
        hard=w.hard_allocation(frame)
        self.assertEqual(hard.Aggregate.iloc[0],100)
        self.assertEqual(hard.Manufacturing.iloc[0],100)
        self.assertEqual(hard.excluded_mass.iloc[0],0)
        self.assertEqual(frame.Aggregate.iloc[0],80)
        employment=pd.DataFrame([dict(state='AL',date=pd.Timestamp(f'2024-{m:02d}-01'),sector=s,employment_thousands=1.) for m in (1,2) for s in ['TotalWARN','Aggregate',*w.CES_CODES,'Tradable','Nontradable','excluded_mass']])
        panel,_=w.monthly_panel(frame,employment,['AL'],dict(assertions=[]),'2024-01-01','2024-02-01')
        self.assertEqual(panel[(panel.date.dt.month==2)&(panel.sector=='Aggregate')].workers.iloc[0],0)
        limits=dict(assertions=[dict(state='AL',start_year=2024,end_year=2024)])
        masked,_=w.monthly_panel(frame,employment,['AL'],limits,'2024-01-01','2024-02-01')
        self.assertTrue(masked.workers.isna().all())
        d.loc[0,'employees_affected']=np.nan
        frame,_=w.classify_workers(d,p)
        missing,_=w.monthly_panel(frame,employment,['AL'],dict(assertions=[]),'2024-01-01','2024-02-01')
        self.assertTrue(missing[missing.date.dt.month==1].workers.isna().all())
    def test_missing_partition_is_not_sum_of_available_sectors(self):
        history=pd.DataFrame([dict(state='AL',date='2024-01-01',sector=s,employment_thousands=1.) for s in list(w.CES_CODES)[:-1]])
        recent=pd.DataFrame([dict(state='AL',date='2025-01-01',sector=s,employment_thousands=1.) for s in w.CES_CODES]+[dict(state='AL',date='2025-01-01',sector='Total Private',employment_thousands=10.)])
        employment,_,check=w.employment_snapshot(history,recent)
        self.assertTrue(np.isnan(employment[(employment.sector=='Aggregate')&(employment.date.dt.year==2024)].employment_thousands.iloc[0]))
        self.assertEqual(check[check.date.dt.year==2025].difference_thousands.iloc[0],0)
    def test_revision_scope_waterfall_and_common_support(self):
        d,p=self.data();extra=d.copy();extra['dedupe_key']='b';extra['is_amendment']=1
        d=pd.concat([d,extra],ignore_index=True);p=pd.concat([p,p.assign(id='b')],ignore_index=True)
        frame,_=w.classify_workers(d,p)
        emp=pd.DataFrame([dict(state='AL',date=pd.Timestamp('2024-01-01'),sector=s,employment_thousands=1.) for s in ['TotalWARN','Aggregate',*w.CES_CODES,'Tradable','Nontradable','excluded_mass']])
        panel,_=w.monthly_panel(frame,emp,['AL'],dict(assertions=[]),'2024-01-01','2024-01-01')
        self.assertTrue(panel.workers.isna().all())
        waterfall,rows=w.exclusion_waterfall(frame,panel,['AL'],'2024-01-01','2024-01-01')
        self.assertEqual(waterfall.rows.sum(),2)
        self.assertEqual(waterfall.known_workers.sum(),200)
        self.assertEqual(set(rows.exclusion),{'amendment','incomplete_revision_scope_cell'})
        frame['amendment']=False;frame['unresolved_scope']=True
        panel,_=w.monthly_panel(frame,emp,['AL'],dict(assertions=[]),'2024-01-01','2024-01-01')
        self.assertTrue(panel.workers.isna().all())
        frame['unresolved_scope']=False
        emp=emp[emp.sector!='Other Services']
        panel,_=w.monthly_panel(frame,emp,['AL'],dict(assertions=[]),'2024-01-01','2024-01-01')
        self.assertTrue(panel.workers.isna().all())
        self.assertTrue(panel.rate_per_10000.isna().all())
    def test_missing_notice_date_is_not_false_zero_in_sensitivity(self):
        d,p=self.data();d['notice_date']=np.nan
        frame,_=w.classify_workers(d,p,'notice_date')
        employment=pd.DataFrame([dict(state='AL',date=pd.Timestamp('2024-01-01'),sector=s,employment_thousands=1.) for s in ['TotalWARN','Aggregate',*w.CES_CODES,'Tradable','Nontradable','excluded_mass']])
        panel,_=w.monthly_panel(frame,employment,['AL'],dict(assertions=[]),'2024-01-01','2024-01-01')
        self.assertTrue(panel.workers.isna().all())
        self.assertTrue(panel.date_role_missing_rows.eq(1).all())
    def test_state_selection_does_not_depend_on_classification(self):
        d,_=self.data();other=d.copy();other['state']='NY';other['notification_reference_date']='2025-01-01'
        decisions=w.select_states(pd.concat([d,other]),dict(assertions=[]),2024,2025)
        self.assertFalse(decisions.selected.any())

    def test_state_requires_dated_worker_fields_but_zero_is_valid(self):
        d,_=self.data();d['employees_affected']=np.nan
        zero=d.copy();zero['state']='AK';zero['employees_affected']=0
        outside=d.copy();outside['state']='OK';outside['employees_affected']=1
        outside['notification_reference_date']='2023-01-01'
        decisions=w.select_states(pd.concat([d,zero,outside]),dict(assertions=[]),2024,2024).set_index('state')
        self.assertTrue(decisions.loc['AK','selected'])
        self.assertFalse(decisions.loc['AL','selected'])
        self.assertEqual(decisions.loc['AL','selection_exclusion'],'no_usable_dated_worker_counts')
        self.assertEqual(decisions.loc['AK','usable_dated_worker_records'],1)
        self.assertEqual(decisions.loc['OK','usable_dated_worker_records'],0)

    def test_invalid_worker_values_do_not_establish_source_support(self):
        d,_=self.data()
        for value in (-1,float('inf'),'invalid'):
            d['employees_affected']=value
            self.assertFalse(w.select_states(d,dict(assertions=[]),2024,2024).selected.any())


    def test_ragged_support_masks_entry_exit_and_missing_years(self):
        d,p=self.data()
        dates=['2023-03-01','2023-09-01','2025-04-01']
        notices=pd.concat([d.assign(dedupe_key=str(i),notification_reference_date=date) for i,date in enumerate(dates)],ignore_index=True)
        predictions=pd.concat([p.assign(id=str(i)) for i in range(3)],ignore_index=True)
        frame,_=w.classify_workers(notices,predictions)
        calendar=pd.date_range('2023-01-01','2025-12-01',freq='MS')
        employment=pd.DataFrame([dict(state='AL',date=date,sector=sector,employment_thousands=1.) for date in calendar for sector in ['TotalWARN','Aggregate',*w.CES_CODES,'Tradable','Nontradable','excluded_mass']])
        panel,_=w.monthly_panel(frame,employment,['AL'],dict(assertions=[]),calendar[0],calendar[-1],ragged=True)
        aggregate=panel[panel.sector=='Aggregate'].set_index('date')
        self.assertTrue(aggregate.loc['2024'].workers.isna().all())
        self.assertTrue(aggregate.loc[:'2023-02-01'].workers.isna().all())
        self.assertTrue(aggregate.loc['2025-05-01':].workers.isna().all())
        self.assertEqual(aggregate.loc['2023-04-01','workers'],0.)
        self.assertEqual(aggregate.loc['2023-03-01','workers'],80.)
        self.assertTrue(aggregate.loc['2024'].reference_activity_year.eq(False).all())
        self.assertTrue(aggregate.loc['2023-04-01','inside_reference_span'])
        # A poisoned record after the endpoint must not extend the archive span.
        future=frame.iloc[[0]].copy();future['date']=pd.Timestamp('2026-02-01')
        short,_=w.monthly_panel(pd.concat([frame,future]),employment,['AL'],dict(assertions=[]),calendar[0],calendar[-1],ragged=True)
        pd.testing.assert_frame_equal(panel,short)

    def test_ragged_selection_is_source_only_and_requires_activity_months(self):
        d,_=self.data();d['notice_date']=d.notification_reference_date;d['effective_date']=d.notification_reference_date
        dates=['2023-03-01','2023-04-01','2025-04-01']
        notices=pd.concat([d.assign(dedupe_key=str(i),notification_reference_date=date) for i,date in enumerate(dates)],ignore_index=True)
        selected=w.select_ragged_states(notices,dict(assertions=[]),'2023-01-01','2025-12-01',3)
        self.assertTrue(selected.selected.iloc[0])
        limits=dict(assertions=[dict(state='AL',start_year=2025,end_year=2025)])
        self.assertFalse(w.select_ragged_states(notices,limits,'2023-01-01','2025-12-01',3).selected.iloc[0])
        notices['notification_reference_date_basis']='notice_date';notices['notice_date_precision']='year'
        self.assertFalse(w.select_ragged_states(notices,dict(assertions=[]),'2023-01-01','2025-12-01',1).selected.iloc[0])

if __name__=='__main__': unittest.main()
