"""Synthetic offline tests of exact-key notice candidate auditing and publication.

Python extends the existing classifier tests. Inputs: temporary tiny CSV snapshots;
outputs: temporary audit bundles only. No full-source build, network, API keys,
paid calls or Git commands. Checks labels never influence normalized join results.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -p test_notice_matching.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import csv
import json
import tempfile
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

import notice_matching as matching

KL_FIELDS = ['state', 'date_notice', 'num_affected', 'layoff_begin',
             'year_notice', 'month_notice', 'time_notice', 'naics_2digit']
LD_FIELDS = ['State', 'WARN Received Date', 'Number of Workers', 'Effective Date',
             'Company', 'City', 'County', 'Industry', 'Notes']


def kl(**changes):
    return dict({'state': 'CA', 'date_notice': '01jan2019', 'num_affected': '10',
                 'layoff_begin': '01mar2019', 'year_notice': '2019',
                 'month_notice': '1', 'time_notice': '2019m1', 'naics_2digit': '31'}, **changes)


def ld(**changes):
    row = {'State': 'California', 'WARN Received Date': '1/1/2019',
           'Number of Workers': '10.0', 'Effective Date': '2019-03-01',
           'Company': 'Audit only', 'City': 'City', 'County': 'County',
           'Industry': 'Ignored', 'Notes': 'Ignored'}
    row.update(changes)
    return row


def write_source(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


class NoticeMatchingTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.kl_dir = self.base / 'kl'
        self.ld_path = self.base / 'raw.csv'

    def sources(self, kl_rows=None, ld_rows=None, state='CA'):
        path = self.kl_dir / state / f'WARN_{state}_clean_NAICS.csv'
        write_source(path, [kl()] if kl_rows is None else kl_rows, KL_FIELDS)
        write_source(self.ld_path, [ld()] if ld_rows is None else ld_rows, LD_FIELDS)
        return path

    def build(self, name='bundle', **kwargs):
        output = self.base / name
        result = matching.build_bundle(self.kl_dir, self.ld_path, output, **kwargs)
        return output, result

    def test_full_precision_dates(self):
        for raw, expected in [('19nov2007', '2007-11-19'), ('1JAN2019', '2019-01-01'),
                              ('02/29/2020', '2020-02-29'), ('2019-12-31', '2019-12-31')]:
            self.assertEqual(matching.parse_date(raw), (expected, 'valid'))
        for raw in ['2019', '2019m1', '2019-01', '1/2019', 'jan2019']:
            self.assertEqual(matching.parse_date(raw)[1], 'insufficient_precision')
        for raw in ['02/29/2019', '2019-13-01', '19xyz2007', '1/1/19',
                    '2019-01-01T00:00:00', '1/1/2019 to 1/2/2019', '.']:
            self.assertEqual(matching.parse_date(raw)[1], 'invalid')
        self.assertEqual(matching.parse_date(' '), ('', 'missing'))

    def test_decimal_workers_and_states(self):
        for raw, expected in [('10.00', '10'), ('1e2', '100'), ('-0', '0'),
                              ('9007199254740993', '9007199254740993')]:
            self.assertEqual(matching.parse_workers(raw), (expected, 'valid'))
        for raw in ['NaN', 'Infinity', '-Infinity', '-1', '0.1', '1.00000000000000001',
                    '1,000', '1_000', 'ten']:
            self.assertEqual(matching.parse_workers(raw), ('', 'invalid'))
        self.assertEqual(matching.parse_workers(''), ('', 'missing'))
        self.assertEqual(matching.parse_state(' California '), ('CA', 'valid'))
        self.assertEqual(matching.parse_state('ca'), ('CA', 'valid'))
        self.assertEqual(matching.parse_state('ZZ'), ('', 'invalid'))
        self.assertEqual(matching.parse_state(''), ('', 'missing'))

    def test_small_bundle_schema_and_reconciliation(self):
        source = self.sources()
        output, result = self.build(argv=['synthetic'])
        self.assertEqual(result['candidate_edges'], 1)
        self.assertEqual(result['diagnostic_candidates'], 1)
        self.assertEqual({p.name for p in output.iterdir()},
                         {'source_rows.csv', 'candidates.csv', 'references.csv', 'audit.json', 'manifest.json'})
        edges = read_csv(output / 'candidates.csv')
        self.assertEqual(edges[0]['effective_signed_diff_days'], '0')
        self.assertEqual(edges[0]['notice_link_verified'], 'False')
        self.assertEqual(edges[0]['reference_unit_verified'], 'False')
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertEqual(manifest['argv'], ['synthetic'])
        self.assertEqual(manifest['inputs'][0]['sha256'], matching.digest(source))
        self.assertEqual(manifest['inputs'][0]['parsed_rows'], 1)
        self.assertEqual(manifest['inputs'][0]['physical_lines'], 2)
        for name, sha in manifest['output_sha256'].items():
            self.assertEqual(matching.digest(output / name), sha)
        audit = json.loads((output / 'audit.json').read_text())
        for counts in audit['source_counts'].values():
            self.assertEqual(counts['rows'], counts['complete_keys'] + counts['incomplete_keys'])
            self.assertEqual(counts['rows'], counts['match_eligible'] + counts['match_excluded'])
            self.assertEqual(counts['match_eligible'], counts['matched_rows'] + counts['unmatched_rows'])
        self.assertEqual(audit['candidate_counts']['effective_singletons'], {'agree': 1})

    def test_cartesian_multiplicities_before_effective_guards(self):
        self.sources([kl(), kl(layoff_begin='02mar2019')],
                     [ld(), ld(**{'Effective Date': 'bad'}), ld(**{'Effective Date': ''})])
        output, result = self.build()
        edges = read_csv(output / 'candidates.csv')
        self.assertEqual(result['candidate_edges'], 6)
        self.assertEqual(result['diagnostic_candidates'], 0)
        self.assertEqual({e['kl_key_multiplicity'] for e in edges}, {'2'})
        self.assertEqual({e['layoffdata_key_multiplicity'] for e in edges}, {'3'})
        audit = json.loads((output / 'audit.json').read_text())['candidate_counts']
        self.assertEqual(audit['ambiguous_groups'], 1)
        self.assertEqual(audit['ambiguous_edges'], 6)
        self.assertEqual(audit['effective_all_edges'],
                         {'agree': 1, 'conflict': 1, 'invalid': 2, 'missing_unchecked': 2})

    def test_effective_dates_and_zero_workers(self):
        cases = [('2019-03-01', 'agree', '0', 1), ('2019-03-02', 'conflict', '1', 0),
                 ('2019-02-28', 'conflict', '-1', 0), ('', 'missing_unchecked', '', 1),
                 ('bad', 'invalid', '', 0), ('2019-03', 'invalid', '', 0)]
        for index, (effective, comparison, diff, diagnostic) in enumerate(cases):
            self.sources(ld_rows=[ld(**{'Effective Date': effective})])
            output, result = self.build(f'bundle{index}')
            edge = read_csv(output / 'candidates.csv')[0]
            self.assertEqual((edge['effective_comparison'], edge['effective_signed_diff_days']),
                             (comparison, diff))
            self.assertEqual(result['diagnostic_candidates'], diagnostic)
        self.sources([kl(num_affected='0')], [ld(**{'Number of Workers': '0'})])
        output, result = self.build('zero')
        self.assertEqual(result['candidate_edges'], 1)
        self.assertEqual(result['diagnostic_candidates'], 0)
        self.assertTrue(all(r['zero_workers'] == 'True' for r in read_csv(output / 'source_rows.csv')))

    def test_missing_effective_on_either_side_invalid_takes_priority(self):
        for index, (left, right, expected) in enumerate([
                ('', '', 'missing_unchecked'), ('', 'bad', 'invalid'),
                ('bad', '', 'invalid'), ('', '2019-03-01', 'missing_unchecked')]):
            self.sources([kl(layoff_begin=left)], [ld(**{'Effective Date': right})])
            output, _ = self.build(f'case{index}')
            self.assertEqual(read_csv(output / 'candidates.csv')[0]['effective_comparison'], expected)

    def test_cohort_contradictions_and_chronology(self):
        self.sources([kl(date_notice='31dec2018'), kl(year_notice='2018', layoff_begin='01dec2018'),
                      kl(date_notice='31dec2019', month_notice='12', time_notice='2019m12'),
                      kl(date_notice='01jan2020'), kl(date_notice='2019m1')], [ld()])
        output, result = self.build()
        source = [r for r in read_csv(output / 'source_rows.csv') if r['namespace'] == 'kl']
        self.assertEqual([r['cohort_status'] for r in source],
                         ['outside', 'selected', 'selected', 'outside', 'unknown'])
        self.assertEqual(source[1]['year_notice_contradiction'], 'True')
        self.assertEqual(source[1]['chronology_anomaly'], 'True')
        self.assertEqual(result['candidate_edges'], 1)
        self.assertEqual(result['diagnostic_candidates'], 0)
        audit = json.loads((output / 'audit.json').read_text())
        self.assertEqual(audit['source_counts']['kl']['requested_year_without_exact_notice_day'], 1)
        self.assertEqual(audit['candidate_counts']['diagnostic_exclusions'], {'effective_conflict': 1, 'notice_period_contradiction': 1})
        output, _ = self.build('wide', start_date='2018-12-31', end_date='2020-01-01')
        self.assertEqual(sum(r['in_cohort'] == 'True' for r in read_csv(output / 'source_rows.csv')), 5)
        with self.assertRaises(ValueError):
            self.build('bad', start_date='2020-01-01', end_date='2019-01-01')

    def test_known_masks_and_file_mismatch(self):
        for state in ['PA', 'NJ', 'SC', 'MN', 'AZ']:
            self.sources([kl(state=state, date_notice='01jul2019', month_notice='7', time_notice='2019m7')],
                         [ld(State=state, **{'WARN Received Date': '7/1/2019'})], state)
        output, result = self.build()
        self.assertEqual(result['candidate_edges'], 0)
        sources = read_csv(output / 'source_rows.csv')
        self.assertEqual(sum(r['date_role_status'] != 'unaudited' for r in sources), 5)
        self.assertEqual(matching.known_role_exclusion('MN', '2015-06-30'), 'unaudited')
        self.assertNotEqual(matching.known_role_exclusion('MN', '2015-07-01'), 'unaudited')
        self.assertEqual(matching.known_role_exclusion('AZ', '2019-06-30'), 'unaudited')
        self.assertNotEqual(matching.known_role_exclusion('AZ', '2019-07-01'), 'unaudited')
        self.assertNotEqual(matching.known_role_exclusion('AZ', '2019-01-01', '2019', '7'), 'unaudited')
        self.sources([kl(state='NY')], [ld(State='NY')])
        output, result = self.build('mismatch')
        self.assertEqual(result['candidate_edges'], 0)
        self.assertTrue(result['warnings'])
        self.assertEqual(next(r for r in read_csv(output / 'source_rows.csv')
                              if r['file_state'] == 'CA')['state_file_mismatch'], 'True')

    def test_stable_snapshot_ids_changed_sources_and_collisions(self):
        self.sources()
        first, _ = self.build('first')
        second, _ = self.build('second')
        self.assertEqual(read_csv(first / 'source_rows.csv'), read_csv(second / 'source_rows.csv'))
        self.sources([kl(naics_2digit='99')])
        third, _ = self.build('third')
        self.assertNotEqual(read_csv(first / 'source_rows.csv')[0]['row_id'],
                            read_csv(third / 'source_rows.csv')[0]['row_id'])
        with patch.object(matching, 'snapshot_row_id', return_value='collision'):
            with self.assertRaisesRegex(ValueError, 'collision'):
                self.build('collision')
        self.assertFalse((self.base / 'collision').exists())

    def test_changed_source_during_read_fails_no_publication(self):
        source = self.sources()
        original = matching.digest
        calls = 0

        def changed(path):
            nonlocal calls
            value = original(path)
            if Path(path).resolve() == source.resolve():
                calls += 1
                if calls == 2:
                    return 'changed'
            return value

        with patch.object(matching, 'digest', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'Source changed during read'):
                self.build()
        self.assertFalse((self.base / 'bundle').exists())

    def test_changed_source_before_publication_and_cleanup(self):
        source = self.sources()
        original = matching.digest
        calls = 0

        def changed(path):
            nonlocal calls
            value = original(path)
            if Path(path).resolve() == source.resolve():
                calls += 1
                if calls == 3:
                    return 'changed'
            return value

        with patch.object(matching, 'digest', side_effect=changed):
            with self.assertRaisesRegex(ValueError, 'before publication'):
                self.build()
        self.assertFalse((self.base / 'bundle').exists())
        self.assertFalse(list(self.base.glob('.bundle-*')))

    def test_no_overwrite_and_atomic_race(self):
        self.sources()
        output, _ = self.build()
        before = matching.digest(output / 'manifest.json')
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(matching.digest(output / 'manifest.json'), before)
        empty = self.base / 'empty'
        empty.mkdir()
        with self.assertRaises(FileExistsError):
            self.build('empty')
        original = matching.publish_new_directory

        def race(staging, destination):
            self.assertEqual(len(list(staging.iterdir())), 5)
            destination.mkdir()
            original(staging, destination)

        with patch.object(matching, 'publish_new_directory', side_effect=race):
            with self.assertRaises(FileExistsError):
                self.build('race')
        self.assertEqual(list((self.base / 'race').iterdir()), [])
        self.assertFalse(list(self.base.glob('.race-*')))

    def test_labels_and_narratives_do_not_change_normalized_joins(self):
        self.sources([kl(), kl(layoff_begin='02mar2019', naics_2digit='')],
                     [ld(), ld(**{'Effective Date': ''})])
        first, _ = self.build('first')
        self.sources([kl(naics_2digit='99'), kl(layoff_begin='02mar2019', naics_2digit='nonsense')],
                     [ld(Company='Changed', Industry='31', Notes='misleading'),
                      ld(Company='Different', **{'Effective Date': '', 'Notes': 'other'})])
        second, _ = self.build('second')

        def normalized(bundle):
            return [{k: v for k, v in row.items() if k not in {'pair_id', 'kl_row_id', 'layoffdata_row_id'}}
                    for row in read_csv(bundle / 'candidates.csv')]

        self.assertEqual(normalized(first), normalized(second))
        self.assertEqual([r['code_status'] for r in read_csv(second / 'references.csv')], ['invalid', 'invalid'])
        # Removing the label column is also harmless to matching structure.
        write_source(self.kl_dir / 'CA' / 'WARN_CA_clean_NAICS.csv',
                     [{k: v for k, v in r.items() if k != 'naics_2digit'} for r in
                      [kl(), kl(layoff_begin='02mar2019')]], KL_FIELDS[:-1])
        third, _ = self.build('third')
        self.assertEqual(normalized(first), normalized(third))
        missing = read_csv(third / 'references.csv')
        self.assertEqual(len(missing), 2)
        self.assertTrue(all(r['code_status'] == 'missing' and r['field_present'] == 'False' for r in missing))


    def test_named_naics_references_exact_allowlist_and_numeric_compatibility(self):
        expected = {
            'Agriculture, forestry, fishing, and hunting': '11', 'Mining': '21',
            'Utilities': '22', 'Construction': '23', 'Manufacturing': '31-33',
            'Wholesale trade': '42', 'Retail trade': '44-45',
            'Transportation and warehousing': '48-49', 'Information': '51',
            'Finance and insurance': '52', 'Real estate rental and leasing': '53',
            'Professional and technical services': '54',
            'Management of companies and enterprises': '55',
            'Administrative and waste services': '56', 'Educational services': '61',
            'Health care and social assistance': '62',
            'Arts, entertainment, and recreation': '71',
            'Accommodation and food services': '72',
            'Other services (excl public administration)': '81',
            'Public administration': '92'}
        for name, code in expected.items():
            with self.subTest(name=name):
                self.assertEqual(matching.parse_naics_reference(name), (code, 'valid'))
        for name, code in [('Retail Trade', '44-45'),
                           ('Professional, Scientific, and Technical Services', '54'),
                           ('  Manufacturing  ', '31-33'), ('31', '31'),
                           ('31.0', '31'), ('31-33', '31-33'), ('44-45', '44-45')]:
            self.assertEqual(matching.parse_naics_reference(name), (code, 'valid'))
        self.assertEqual(matching.parse_naics_reference('  '), ('', 'missing'))
        for name in ['Unknown', 'manufacturing', 'Manufacturing plant',
                     'Retail trade?', 'Professional and Business Services', '99', 'NaN']:
            self.assertEqual(matching.parse_naics_reference(name), ('', 'invalid'))

    def test_named_reference_fixture_preserves_raw_hashes_and_join_invariance(self):
        names = ['Manufacturing', 'Retail trade', '', 'Unknown industry']
        source = self.sources([kl(naics_2digit=name) for name in names], [ld()])
        before_hash = matching.digest(source)
        output, result = self.build('named')
        refs = read_csv(output / 'references.csv')
        self.assertEqual([r['code_raw'] for r in refs], names)
        self.assertEqual([r['code'] for r in refs], ['31-33', '44-45', '', ''])
        self.assertEqual([r['code_status'] for r in refs], ['valid', 'valid', 'missing', 'invalid'])
        self.assertEqual(matching.digest(source), before_hash)
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertEqual(manifest['inputs'][0]['sha256'], before_hash)
        self.assertEqual(result['candidate_edges'], 4)
        self.assertEqual(result['diagnostic_candidates'], 0)
        for row in read_csv(output / 'source_rows.csv'):
            if row['namespace'] == 'kl':
                self.assertEqual(row['source_sha256'], before_hash)
        # Change valid/missing/invalid reference availability without changing keys.
        self.sources([kl(naics_2digit=name) for name in ['31', 'Other services (excl public administration)',
                                                      'Manufacturing', '']], [ld()])
        changed, _ = self.build('changed')
        def normalized(bundle):
            return [{k: v for k, v in row.items()
                     if k not in {'pair_id', 'kl_row_id', 'layoffdata_row_id'}}
                    for row in read_csv(bundle / 'candidates.csv')]
        self.assertEqual(normalized(output), normalized(changed))
        self.assertTrue(all(r['notice_link_verified'] == r['reference_unit_verified'] == 'False'
                            for r in refs))

    def test_singleton_named_reference_status_never_changes_eligibility(self):
        baseline = None
        for index, name in enumerate(['Manufacturing', 'Retail trade', '', 'Unknown industry', '31']):
            self.sources([kl(naics_2digit=name)], [ld()])
            output, result = self.build(f'label{index}')
            self.assertEqual(result['diagnostic_candidates'], 1)
            edge = read_csv(output / 'candidates.csv')[0]
            normalized = {k: v for k, v in edge.items()
                          if k not in {'pair_id', 'kl_row_id', 'layoffdata_row_id'}}
            if baseline is None:
                baseline = normalized
            self.assertEqual(normalized, baseline)

    def test_requested_year_missing_day_counts_are_separate(self):
        self.sources([kl(date_notice='', year_notice='2019'),
                      kl(date_notice='2019m4', year_notice='2019'),
                      kl(date_notice='bad', year_notice='2018'),
                      kl(date_notice='bad', year_notice='2019'),
                      kl(date_notice='', year_notice='bad')], [ld()])
        output, _ = self.build()
        counts = json.loads((output / 'audit.json').read_text())['source_counts']['kl']
        self.assertEqual(counts['requested_year_without_exact_notice_day'], 3)
        self.assertEqual(counts['requested_year_without_exact_notice_day_by_year'], {'2019': 3})
        self.assertEqual(counts['requested_year_without_exact_notice_day_statuses'],
                         {'missing': 1, 'insufficient_precision': 1, 'invalid': 1})
        self.assertEqual(counts['cohort_selected'], 0)

    def test_equivalent_year_spellings_share_missing_day_bucket(self):
        self.sources([kl(date_notice='', year_notice=value)
                      for value in ('2019', '2019.0', '2.019e3')], [])
        output, _ = self.build()
        counts = json.loads((output / 'audit.json').read_text())['source_counts']['kl']
        self.assertEqual(counts['requested_year_without_exact_notice_day_by_year'], {'2019': 3})
        self.assertEqual(counts['requested_year_without_exact_notice_day'], 3)

    def test_period_contradictions_preserve_edges_but_exclude_diagnostics(self):
        for index, changes in enumerate([{'year_notice': '2018'}, {'month_notice': '2'},
                                         {'time_notice': '2019m2'}]):
            self.sources([kl(**changes)], [ld()])
            output, result = self.build(f'contradiction{index}')
            self.assertEqual(result['candidate_edges'], 1)
            self.assertEqual(result['diagnostic_candidates'], 0)
            edge = read_csv(output / 'candidates.csv')[0]
            self.assertEqual(edge['effective_comparison'], 'agree')
            self.assertEqual(edge['diagnostic_exclusions'], 'notice_period_contradiction')

    def test_output_symlink_rejected(self):
        self.sources()
        target = self.base / 'not_created'
        (self.base / 'symlink').symlink_to(target, target_is_directory=True)
        with self.assertRaises(FileExistsError):
            self.build('symlink')
        self.assertFalse(target.exists())

    def test_cli_synthetic_summary_and_defaults(self):
        self.sources()
        script = matching.project.path('code', 'build', 'classify', 'build_match_candidates.py')
        command = [sys.executable, str(script), '--kl-dir', str(self.kl_dir),
                   '--layoffdata', str(self.ld_path), '--output', str(self.base / 'cli')]
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        summary = json.loads(result.stdout)
        self.assertEqual(summary['candidate_edges'], 1)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        manifest = json.loads((self.base / 'cli' / 'manifest.json').read_text())
        self.assertEqual(manifest['date_bounds'], ['2019-01-01', '2019-12-31'])
        self.assertEqual(manifest['argv'][1:], command[2:])
        help_result = subprocess.run([sys.executable, str(script), '--help'],
                                     capture_output=True, text=True, check=True)
        self.assertIn('--start-date', help_result.stdout)
        self.assertIn('--end-date', help_result.stdout)
        self.assertIn('[--kl-dir KL_DIR]', help_result.stdout)
        overwrite = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(overwrite.returncode, 2)
        self.assertEqual(overwrite.stdout, '')

    def test_missing_invalid_keys_unmatched_rows_and_physical_lines(self):
        self.sources([kl(), kl(num_affected='bad'), kl(date_notice=''), kl(state='ZZ'),
                      kl(num_affected='11')], [ld(Company='two\nlines')])
        output, result = self.build()
        self.assertEqual(result['candidate_edges'], 1)
        audit = json.loads((output / 'audit.json').read_text())
        counts = audit['source_counts']['kl']
        self.assertEqual(counts['incomplete_keys'], 3)
        self.assertEqual(counts['matched_rows'], 1)
        self.assertEqual(counts['unmatched_rows'], 1)
        self.assertEqual(int(counts['workers_valid_total']),
                         int(counts['workers_match_eligible']) + int(counts['workers_match_excluded']))
        self.assertEqual(int(counts['workers_valid_total']),
                         int(counts['workers_diagnostic_selected']) + int(counts['workers_diagnostic_excluded']))
        coverage = audit['state_month_coverage']
        self.assertEqual(sum(b['source_counts']['kl']['rows'] for b in coverage), counts['rows'])
        manifest = json.loads((output / 'manifest.json').read_text())
        self.assertEqual(manifest['inputs'][-1]['physical_lines'], 3)


if __name__ == '__main__':
    unittest.main()
