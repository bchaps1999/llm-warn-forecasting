"""Check CES source retrieval guards without external calls.

Inputs: synthetic BLS response and temporary directories. Outputs: assertions
and temporary source snapshots. Python extends the existing CES builder.
No network, keys or paid calls.
Usage: .venv/bin/python -m unittest discover -s code/tests/build -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import importlib.util
import json
import tempfile
import unittest
from unittest.mock import patch, Mock
import project


def builder():
    spec = importlib.util.spec_from_file_location('ces_builder_test', project.path('code','build','get_ces_data.py'))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


class CesBuildTests(unittest.TestCase):
    def test_source_snapshot_excludes_annual_average_and_is_immutable(self):
        m = builder()
        series = m.generate_series_ids(['AL'], True)
        sid = series.iloc[0].series_id
        answer = dict(status='REQUEST_SUCCEEDED', message=[], Results=dict(series=[dict(seriesID=sid, data=[
            dict(year='2025', period='M01', value='10.5'), dict(year='2025', period='M13', value='11')])]))
        response = Mock(content=json.dumps(answer).encode(), status_code=200); response.json.return_value = answer
        with tempfile.TemporaryDirectory() as t:
            argv = ['ces', '--states','AL','--include-totals','--start-year','2025','--end-year','2026',
                    '--output',t+'/ces.csv','--raw-dir',t+'/raw']
            with patch.object(sys,'argv',argv), patch.object(m,'load_dotenv'), patch.dict(m.os.environ,{},clear=True), \
                 patch.object(m.requests,'post',return_value=response) as send, patch.object(m.time,'sleep'):
                m.main()
                self.assertEqual(send.call_count,1)
                query = send.call_args.kwargs['json']
                self.assertNotIn('registrationkey',query)
                self.assertLessEqual(len(query['seriesid']),20)
                self.assertEqual(len(m.pd.read_csv(t+'/ces.csv')),1)
                manifest = json.loads(pathlib.Path(t+'/raw/manifest.json').read_text())
                self.assertEqual(manifest['rows'],1)
                self.assertEqual(manifest['requested_series'],13)
                with self.assertRaises(FileExistsError): m.main()
    def test_request_count_guard_precedes_network(self):
        m = builder()
        with tempfile.TemporaryDirectory() as t:
            argv=['ces','--states','AL','--start-year','2000','--end-year','2026','--max-api-requests','1',
                  '--output',t+'/ces.csv','--raw-dir',t+'/raw']
            with patch.object(sys,'argv',argv), patch.object(m,'load_dotenv'), patch.dict(m.os.environ,{},clear=True), \
                 patch.object(m.requests,'post') as send:
                with self.assertRaises(ValueError): m.main()
                send.assert_not_called()
                self.assertFalse(pathlib.Path(t+'/raw').exists())



    def test_fred_mirror_metadata_and_requested_years(self):
        m=builder();series=m.fred_series_ids(m.generate_series_ids(['IL'],True)).iloc[[0]];sid=series.iloc[0].series_id
        self.assertEqual(sid,'ILNRMNN');self.assertTrue(series.iloc[0].bls_series_id.startswith('SMU'))
        with tempfile.TemporaryDirectory() as t:
            root=pathlib.Path(t)
            metadata=dict(seriess=[dict(id=sid,frequency='Monthly',units='Thousands of Persons',seasonal_adjustment_short='NSA',title='All Employees: Mining and Logging in Illinois')])
            (root/(sid+'_metadata.json')).write_text(json.dumps(metadata))
            (root/(sid+'_observations.json')).write_text(json.dumps(dict(observations=[dict(date='1996-01-01',value='20.1'),dict(date='2026-01-01',value='30.2')])))
            frame=m.fred_data(root,series,1996,1999)
            self.assertEqual(len(frame),1);self.assertEqual(frame.employment_thousands.iloc[0],20.1)
            metadata['seriess'][0]['seasonal_adjustment_short']='SA'
            (root/(sid+'_metadata.json')).write_text(json.dumps(metadata))
            with self.assertRaises(ValueError):m.fred_data(root,series,1996,1999)

if __name__ == '__main__': unittest.main()
