"""Unit tests for deterministic firm_id_clean and WARN breadth/scale aggregators (DEC-032).

Tests real-notice false-split and false-merge edge cases audited from warn-live,
firm-level aggregation prior to HHI, workplace-only county counts, and 18-sector
expected-worker SectorBreadth invariants. No network or paid calls.
Usage: .venv/bin/python -m unittest code/tests/lib/test_warn_breadth.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / 'code' / 'lib' for p in pathlib.Path(__file__).resolve().parents
                            if (p / 'code' / 'lib' / 'project.py').is_file())))

import json
import unittest
import numpy as np
import pandas as pd
import warn_breadth


class WarnBreadthTest(unittest.TestCase):
    def test_real_notice_multi_site_collapses(self):
        """Real multi-site notices from FL, NY, TX, CA, NJ, CO, AL collapse to one firm."""
        groups = [
            [
                "Albertson's Store #4346 1590 U.S. 41 Venice By-Pass Venice, FL 34293",
                "Albertson's Store #4353 200 S. Highway 17-92 Longwood, FL 32750",
                "Albertson's Store #4354 7415 Manatee Ave., West Bradenton, FL 34205",
            ],
            [
                "Macy's Systems and Technology, Inc.'s (Field Services Operational Unit)  2085 Broadway",
                "Macy's Systems and Technology, Inc.'s (Field Services Operational Unit) 1000 Third Avenue",
                "Macy's Systems and Technology, Inc.'s (Field Services Operational Unit) Fulton St",
            ],
            [
                "Sodexo (SDH Services East, LLC) HCA Clear Lake",
                "Sodexo (SDH Services East, LLC) HCA Kingwood",
            ],
            [
                "P.F. Chang's -Allen,TX",
                "P.F. Chang's -Basse Rd",
                "P.F. Chang's -Colony,TX",
            ],
            [
                "(1045) San Diego LGBT Community Center",
                "(1180) San Diego LGBT Community Center",
            ],
            [
                "Safeway Inc. Store 0017",
                "Safeway Inc. Store 0137",
            ],
            [
                "The Great Atlantic & Pacific Tea Co- A&P-Allendale",
                "The Great Atlantic & Pacific Tea Co. - A&P-Basking Ridge",
            ],
            [
                "GM - Brownstown Plant",
                "GM - Hamtramck #1",
                "GM - Hamtramck #2",
            ],
        ]
        for names in groups:
            cleaned = {warn_breadth.firm_id_clean(n) for n in names}
            self.assertEqual(len(cleaned), 1, f'Expected single firm for {names}, got {cleaned}')
            self.assertTrue(next(iter(cleaned)))

    def test_real_notice_distinct_firms_not_false_merged(self):
        """Distinct firms with suffix-only DBA prefixes or distinct names stay separate."""
        a = warn_breadth.firm_id_clean('LLC DBA Mavericks Beach Club')
        b = warn_breadth.firm_id_clean('LLC DBA The Smoking Gun')
        self.assertEqual(a, 'mavericks beach club')
        self.assertEqual(b, 'the smoking gun')
        self.assertNotEqual(a, b)
        self.assertNotEqual(
            warn_breadth.firm_id_clean('Wal-Mart Associates, Inc.'),
            warn_breadth.firm_id_clean('Target Corporation'),
        )
        # Non-empty raw strings never collapse to empty
        for odd in ['LLC', 'Inc.', '(123)', '#45', 'Group Holdings LLC']:
            self.assertTrue(warn_breadth.firm_id_clean(odd), f'Empty output for {odd}')

    def test_hhi_aggregates_firm_before_squaring_and_workplace_counties(self):
        """Ten 100-worker firms -> EffFirms=10; one 1000-worker firm split across 2 sites -> EffFirms=1."""
        p_mfg = json.dumps({c: (1.0 if c == '31-33' else 0.0) for c in warn_breadth.PRIVATE_NAICS})
        p_ret = json.dumps({c: (1.0 if c == '44-45' else 0.0) for c in warn_breadth.PRIVATE_NAICS})
        rows = []
        # Cell 1: 10 distinct firms x 100 workers each (5 mfg, 5 retail -> sector_breadth = 2.0)
        for i in range(10):
            rows.append(dict(
                state='TX', date='2010-01-01', employer_name=f'Firm {i} LLC',
                Aggregate=100.0, workers=100.0,
                county_fips=f'480{i:02d}', county_role='workplace',
                probabilities=p_mfg if i < 5 else p_ret,
            ))
        # Cell 2: 1 firm split across 2 store notices x 500 workers each, 1 workplace + 1 employer county
        rows.append(dict(
            state='TX', date='2010-02-01', employer_name='Safeway Inc. Store 0017',
            Aggregate=500.0, workers=500.0, county_fips='48001', county_role='workplace',
            probabilities=p_ret,
        ))
        rows.append(dict(
            state='TX', date='2010-02-01', employer_name='Safeway Inc. Store 0137',
            Aggregate=500.0, workers=500.0, county_fips='48999', county_role='employer',
            probabilities=p_ret,
        ))
        out = warn_breadth.state_month_breadth(pd.DataFrame(rows), include_sectors=True)
        c1 = out[out.date == pd.Timestamp('2010-01-01')].iloc[0]
        c2 = out[out.date == pd.Timestamp('2010-02-01')].iloc[0]
        self.assertAlmostEqual(c1.workers, 1000.0)
        self.assertAlmostEqual(c1.firms, 10.0)
        self.assertAlmostEqual(c1.eff_firms, 10.0)
        self.assertAlmostEqual(c1.avg_size, 100.0)
        self.assertAlmostEqual(c1.counties, 10.0)
        self.assertAlmostEqual(c1.sector_breadth, 2.0)

        self.assertAlmostEqual(c2.workers, 1000.0)
        self.assertAlmostEqual(c2.firms, 1.0)
        self.assertAlmostEqual(c2.eff_firms, 1.0)
        self.assertAlmostEqual(c2.avg_size, 1000.0)
        self.assertAlmostEqual(c2.counties, 1.0)  # employer-role county excluded
        self.assertAlmostEqual(c2.sector_breadth, 1.0)


if __name__ == '__main__':
    unittest.main()
