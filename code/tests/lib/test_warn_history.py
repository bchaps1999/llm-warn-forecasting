"""Test historical count masks, explicit quiet-month assumptions and overlap mass.

Inputs: small synthetic notice/benchmark frames. Outputs: unittest assertions.
No network, API keys, paid calls or source modifications.
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import unittest
import numpy as np
import pandas as pd
import warn_history as history


class HistoryTests(unittest.TestCase):
    def notices(self, dates, workers):
        return pd.DataFrame(dict(state=['WI']*len(dates), dedupe_key=list(range(len(dates))),
            notification_reference_date=dates, notice_date=dates,effective_date=dates,
            employees_affected=workers,notification_reference_date_basis='notice_date',notice_date_precision='day'))

    def test_no_quiet_zero_before_span_or_in_empty_year(self):
        frame=history.prepare_notices(self.notices(['1998-02-01','2000-02-01'],[10,20]))
        x=history.monthly_counts(frame,['WI'],'1998-01-01','2000-03-01',{'assertions':[]}).set_index('date')
        self.assertTrue(np.isnan(x.loc['1998-01-01','conditional_workers']))
        self.assertEqual(x.loc['1998-03-01','conditional_workers'],0)
        self.assertTrue(x.loc['1999','conditional_workers'].isna().all())
        self.assertTrue(np.isnan(x.loc['2000-03-01','conditional_workers']))

    def test_pre_target_activity_can_support_first_quiet_month(self):
        frame=history.prepare_notices(self.notices(['1996-01-01','1996-09-01'],[10,20]))
        x=history.monthly_counts(frame,['WI'],'1996-07-01','1996-09-01',{'assertions':[]}).set_index('date')
        self.assertEqual(x.loc['1996-07-01','conditional_workers'],0)
        self.assertTrue(np.isnan(x.loc['1996-07-01','known_workers']))

    def test_missing_worker_and_scope_masks_preserve_known_mass(self):
        source=self.notices(['2000-01-01','2000-01-02','2000-02-01'],[10,np.nan,20])
        source['worker_count_scope']=['site','site','multi_site']
        x=history.monthly_counts(history.prepare_notices(source),['WI'],'2000-01-01','2000-02-01',{'assertions':[]})
        self.assertEqual(x.known_workers.tolist(),[10,20]);self.assertTrue(x.conditional_workers.isna().all())
        self.assertEqual(x.reported_workers_candidate.tolist(),[10,20])

    def test_effective_date_does_not_fill_missing_reference(self):
        source=self.notices([None],[10]);source['effective_date']='1996-07-01'
        x=history.monthly_counts(history.prepare_notices(source),['WI'],'1996-07-01','1996-07-01',{'assertions':[]})
        self.assertEqual(x.notice_rows.iloc[0],0);self.assertTrue(np.isnan(x.conditional_workers.iloc[0]))

    def test_coarse_reference_and_duplicate_keys_rejected(self):
        source=self.notices(['2000-01-01'],[10]);source['notice_date_precision']='year'
        self.assertTrue(history.prepare_notices(source).notification_reference_date.isna().all())
        with self.assertRaisesRegex(ValueError,'Unique'):history.prepare_notices(pd.concat([source,source]))

    def test_coverage_limit_and_worker_overlap_are_distinct(self):
        frame=history.prepare_notices(self.notices(['2000-01-01','2000-02-01','2000-03-01'],[10,20,10]))
        x=history.monthly_counts(frame,['WI'],'2000-01-01','2000-03-01',{'assertions':[]})
        x['kl_workers']=[10,20,30];x.loc[1,'conditional_workers']=np.nan
        result=history.overlap_summaries(x);r=result[(result.state=='ALL')&(result.period=='1996-2005')].iloc[0]
        self.assertAlmostEqual(r.kl_input_mass_supported_fraction,40/60)
        self.assertAlmostEqual(r.live_over_kl_shared,.5)
        limit={'assertions':[dict(state='WI',start_year=2000,end_year=2000)]}
        self.assertTrue(history.monthly_counts(frame,['WI'],'2000-01-01','2000-03-01',limit).conditional_workers.isna().all())

    def test_pooled_conventions_preserve_distinct_support(self):
        frame=history.prepare_notices(self.notices(['2000-01-01','2000-02-01'],[10,20]))
        x=history.monthly_counts(frame,['WI'],'2000-01-01','2000-02-01',{'assertions':[]})
        x['kl_workers']=[10,np.nan];x.loc[0,'conditional_workers']=np.nan
        monthly=history.pooled_comparisons(x)
        self.assertTrue(np.isnan(monthly.live_shared_workers.iloc[0]))
        self.assertEqual(monthly.live_reported_shared_workers.iloc[0],10)
        self.assertEqual(monthly.kl_input_mass_reported_fraction.iloc[0],1)
        self.assertTrue(np.isnan(monthly.kl_total_workers.iloc[1]))
