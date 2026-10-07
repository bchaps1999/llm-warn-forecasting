"""Append pre2000 FRED macro history to a frozen later macro snapshot.

Python extends the existing frozen FRED adapter. Inputs: parent monthly CSV and
FRED_API_KEY in .env; network retrieves metadata/observations for five series.
Outputs: NEW snapshot folder with immutable responses, monthly levels and hashed
lineage. Later parent values remain unchanged; ICSA weekly observations are
averaged by calendar month. No paid calls.
Usage: .venv/bin/python code/build/get_macro_history.py --snapshot LABEL
"""
import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))
import argparse
import json
import pandas as pd
import project
from vacancies import fetch_series
from warn_signals import digest


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--snapshot',required=True)
    parser.add_argument('--parent',default='2026-10-02');args=parser.parse_args()
    folder=project.data_raw('fred',args.snapshot)
    if folder.exists():raise FileExistsError(folder)
    responses=folder/'responses'
    fetch_series(responses,['UNRATE','UEMPLT5','CLF16OV','USPRIV','ICSA'],minimum_interval=.55)
    series={}
    for name in ['UNRATE','UEMPLT5','CLF16OV','USPRIV','ICSA']:
        meta=json.loads((responses/(name+'_metadata.json')).read_text())['seriess'][0]
        units={'UNRATE':'Percent','UEMPLT5':'Thousands of Persons','CLF16OV':'Thousands of Persons','USPRIV':'Thousands of Persons','ICSA':'Number'}
        if meta['units']!=units[name] or meta['seasonal_adjustment_short']!='SA' or meta['frequency_short']!=('W' if name=='ICSA' else 'M'):
            raise ValueError('Unexpected macro metadata: '+name)
        x=pd.DataFrame(json.loads((responses/(name+'_observations.json')).read_text())['observations'])
        dates=pd.to_datetime(x.date)
        if dates.duplicated().any():raise ValueError('Duplicate macro observations')
        values=pd.Series(pd.to_numeric(x.value,errors='coerce').to_numpy(),index=dates)
        series[name]=values.resample('MS').mean() if name=='ICSA' else values
    parent=project.data_raw('fred',args.parent,'fred_monthly.csv')
    later=pd.read_csv(parent,index_col=0,parse_dates=True)
    early=pd.DataFrame(series).loc['1990-01-01':later.index.min()-pd.offsets.MonthBegin(1)]
    result=pd.concat([early,later]);result.index.name=later.index.name
    if early.isna().any().any():raise ValueError('Incomplete macro history')
    pd.testing.assert_frame_equal(result.loc[later.index],later,check_freq=False)
    result.to_csv(folder/'fred_monthly.csv')
    sources={str(p.relative_to(project.root())):digest(p) for p in [parent,*sorted(responses.iterdir())]}
    (folder/'manifest.json').write_text(json.dumps(dict(parent=str(parent.relative_to(project.root())),sources=sources,
        output_sha256=digest(folder/'fred_monthly.csv'),early_months=len(early),later_months=len(later),
        retrieval=(responses/'retrieved_at.txt').read_text().strip(),definition='Pre2000 new FRED levels;2000+ frozen October2 parent; ICSA monthly mean'),indent=2)+'\n')
    print(json.dumps(dict(early_months=len(early),later_months=len(later),sha256=digest(folder/'fred_monthly.csv'))))


if __name__=='__main__':main()
