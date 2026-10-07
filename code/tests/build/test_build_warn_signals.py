"""Exercise the full descriptive signal entry point on a synthetic source.

Python extends existing build tests. Inputs: simulated two-state notice vectors,
complete CES partition and empty coverage limits in a temporary directory.
Outputs: temporary factors/plots and accounting assertions. No network/paid calls.
Usage: .venv/bin/python -m unittest discover -s code/tests/build -v
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
import project
import warn_signals as w


class PipelineTests(unittest.TestCase):
    def test_end_to_end_source_accounting_and_plotted_factors(self):
        rng=np.random.default_rng(19);dates=pd.date_range('2006-01-01','2026-08-01',freq='MS')
        factor=np.zeros(len(dates))
        for t in range(1,len(dates)):factor[t]=.65*factor[t-1]+rng.normal(scale=.5)
        notices=[];predictions=[];employment=[]
        for state in ['AL','NY']:
            for t,date in enumerate(dates):
                ident=f'{state}-{t}';workers=float(round(np.exp(4+.5*factor[t]+rng.normal(scale=.2))))
                weights=np.exp(rng.normal(scale=.2,size=10)+.1*np.sin(t/5+np.arange(10)))
                weights=weights/weights.sum()*.98
                probabilities={c:0. for c in w.CODES};probabilities['11']=.01;probabilities['92']=.01
                for (sector,codes),weight in zip(w.CES_CODES.items(),weights):probabilities[codes[0]]=float(weight)
                choice=max(probabilities,key=probabilities.get)
                notices.append(dict(dedupe_key=ident,state=state,notification_reference_date=str(date.date()),notice_date=str(date.date()),
                    effective_date=str(date.date()),notice_date_precision='day',notification_reference_date_basis='notice_date',employees_affected=workers,is_amendment=0,worker_count_scope='unknown'))
                predictions.append(dict(id=ident,status='completed',choice=choice,probabilities=json.dumps(probabilities)))
                for sector in w.CES_CODES:employment.append(dict(state=state,date=str(date.date()),sector=sector,employment_thousands=100.))
                employment.append(dict(state=state,date=str(date.date()),sector='Total Private',employment_thousands=1000.))
        with tempfile.TemporaryDirectory() as directory:
            root=pathlib.Path(directory);pd.DataFrame(notices).to_csv(root/'notices.csv',index=False)
            pd.DataFrame(predictions).to_csv(root/'predictions.csv',index=False)
            e=pd.DataFrame(employment);e[e.date<'2025-01-01'].to_csv(root/'history.csv',index=False);e[e.date>='2025-01-01'].to_csv(root/'refresh.csv',index=False)
            (root/'limits.json').write_text('{"assertions":[]}')
            published=pd.DataFrame(dict(month=[d.strftime('%Y-%m') for d in dates],**{'WARN Factor':factor}))
            published.to_csv(root/'published.csv',index=False)
            spec=importlib.util.spec_from_file_location('signal_pipeline_test',project.path('code','build','build_warn_signals.py'))
            module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            args=['signals','--notices',str(root/'notices.csv'),'--predictions',str(root/'predictions.csv'),'--ces-history',str(root/'history.csv'),
                  '--ces-refresh',str(root/'refresh.csv'),'--kl-factor',str(root/'published.csv'),'--coverage-limits',str(root/'limits.json'),'--last-month','2026-08','--output',str(root/'output'),'--figure-output',str(root/'figures')]
            with patch.object(sys,'argv',args): module.main()
            summary=json.loads((root/'output'/'summary.json').read_text())
            self.assertEqual(summary['failed_fits'],[])
            factors=pd.read_csv(root/'output'/'factors.csv');self.assertTrue(np.isfinite(factors.factor).all())
            self.assertEqual(factors.groupby('panel').signal.nunique().to_dict(),{'long':15,'modern':15})
            for name in ['warn_signals.png','sector_signals.png','state_coverage.png','kl_comparison.png']:self.assertTrue((root/'figures'/name).stat().st_size>1000)
            for panel in ['long','modern']:
                waterfall=pd.read_csv(root/'output'/f'{panel}_exclusion_waterfall.csv')
                self.assertEqual(waterfall.rows.sum(),len(notices))
                self.assertAlmostEqual(waterfall.known_workers.sum(),sum(n['employees_affected'] for n in notices))
            ragged_args=[str(root/'ragged') if arg==str(root/'output') else str(root/'ragged_figures') if arg==str(root/'figures') else arg for arg in args]
            ragged_args+=['--panels','ragged','--ragged-start','2006-07']
            with patch.object(sys,'argv',ragged_args): module.main()
            ragged_summary=json.loads((root/'ragged'/'summary.json').read_text())
            self.assertEqual(ragged_summary['failed_fits'],[])
            self.assertEqual(ragged_summary['panels']['ragged']['start'],'2006-07-01')
            self.assertEqual(ragged_summary['panels']['ragged']['selection_mode'],'ragged')
            self.assertTrue((root/'ragged_figures'/'historical_extension.png').stat().st_size>1000)
            ragged_factor=pd.read_csv(root/'ragged'/'factors.csv')
            self.assertEqual(ragged_factor.signal.nunique(),15)
            self.assertTrue(ragged_factor.standard_error.between(0,1).all())

    def test_published_comparison_reports_available_fit_when_total_warn_failed(self):
        spec=importlib.util.spec_from_file_location('signal_comparison_test',project.path('code','build','build_warn_signals.py'))
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        dates=pd.date_range('2015-01-01',periods=3,freq='MS')
        factors=pd.DataFrame([dict(panel=panel,signal='Aggregate',date=date,factor=float(i)) for panel in ['modern','long'] for i,date in enumerate(dates)])
        published=pd.DataFrame(dict(month=dates.strftime('%Y-%m'),**{'WARN Factor':[0.,2.,1.]}))
        with tempfile.TemporaryDirectory() as directory:
            root=pathlib.Path(directory);tables=root/'tables';figures=root/'figures';tables.mkdir();figures.mkdir();summary={}
            module.compare_published(factors,published,tables,summary,figures)
            self.assertEqual(summary['published_factor_comparison']['modern']['included_sector_aggregate_comparison']['months'],3)
            self.assertTrue((tables/'kl_included_aggregate_comparison.csv').exists())

if __name__=='__main__': unittest.main()
