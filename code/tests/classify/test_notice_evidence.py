"""Check realistic source packets, masking, exposure flags and sampling policies.

Python tests extend classification preparation. Inputs: synthetic notices,
matching bundles, raw extras and a read-only SQLite fixture. Outputs: temporary
validation/source snapshots and assertions. No network or paid calls.
Usage: .venv/bin/python -m unittest discover -s code/tests/classify -p test_notice_evidence.py -v
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import gzip
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import classification_data as data
import classification_validation as validation
import notice_evidence as evidence
import project


class NoticeEvidenceTest(unittest.TestCase):
    def test_source_context_and_derived_label_masking(self):
        row = dict(employer_name='Alpha', employees_affected='50', state='IA',
                   location='Town; other sites', site_role='unknown',
                   notice_date='2019-01-01', notice_date_precision='month',
                   industry='DERIVED_SECRET', naics='31', sic='2000', parent_company='PARENT_SECRET',
                   source_details=json.dumps({'industry_text': 'DERIVED_SECRET',
                       'raw_fields': {'Notes': 'Factory closing', 'NAICS': '31', 'SIC': '2000'}}))
        facts, provenance = evidence.rich_facts(row, {'Industry': 'Manufacturing', 'Notes': 'Observed activity',
                                                     'NAICS Description': 'DERIVED_SECRET', 'SIC': '2000'})
        serialized = data.canonical(facts)
        self.assertNotIn('DERIVED_SECRET', serialized)
        self.assertNotIn('PARENT_SECRET', serialized)
        self.assertNotIn('NAICS', serialized)
        self.assertIn('Manufacturing', serialized)
        self.assertEqual(facts['location'], 'Town; other sites')
        self.assertEqual(facts['notice_date_precision'], 'month')
        self.assertIn('source_fields', provenance['fields'])
        data.validate_packet(dict(id='x', schema=evidence.RICH_SCHEMA, evidence={'notice': facts}))
        with self.assertRaises(ValueError):
            evidence.validate_facts(dict(facts, naics='31'))
        with self.assertRaises(ValueError):
            evidence.validate_facts(dict(facts, source_fields={'unproven:Industry': 'Manufacturing'}))

    def test_documented_layouts_and_numeric_codes(self):
        ia = [{'type': 'text', 'value': 'Company'}] * 11 + [{'type': 'text', 'value': 'Retail Trade'}]
        self.assertEqual(evidence.typed_source_fields(ia, 'IA')['Industry'], 'Retail Trade')
        self.assertEqual(evidence.typed_source_fields(ia, 'OH'), {})
        self.assertEqual(evidence.typed_source_fields([c['value'] for c in ia], 'IA')['Industry'], 'Retail Trade')
        _, provenance = evidence.rich_facts({'employer_name':'A', 'state':'OH'}, [1,2,3])
        self.assertEqual(provenance['unsupported_source_containers'], ['notice_versions.raw_extra'])
        self.assertEqual(evidence.typed_source_fields(['A', '2019-01-01', '2019-02-01', '20', 'Manufacturing'], 'LA')['Industry'], 'Manufacturing')
        for field in ('Industry', 'Industry Description', 'Industry Sector', 'Industry Name', 'Industry Type', 'Industry Category'):
            for value in ('31-33', 31, 31.0, '31-33 Manufacturing', '311 Food manufacturing'):
                with self.subTest(field=field,value=value):
                    self.assertFalse(evidence.safe_raw_field(field,value))
        self.assertFalse(evidence.safe_raw_field('Notes', 'NAICS: 31'))
        self.assertFalse(evidence.safe_raw_field('NAICS', 'Manufacturing'))

    def prior_bundle(self, root, employer='Previously exposed'):
        source=root/'prior.csv'
        source.write_text(data.csv_text([dict(id='old', company=employer)], ['id','company']))
        data.prepare([('kl', source, 'id')], root/'prior')
        return root/'prior'

    def matching_bundle(self, root):
        root.mkdir()
        rows, pairs, refs = [], [], []
        for i in range(80):
            rows.append(dict(pair_id='p'+str(i), kl_row_id='k'+str(i), dedupe_key='n'+str(i),
                employer_name='Employer '+str(i), employees_affected='50', state='OH',
                notice_date='2019-01-01', effective_date='2019-02-01', current_version='1',
                source_details=json.dumps({'raw_fields': {'Notes': 'Site closing'}})))
            pairs.append(dict(pair_id='p'+str(i), kl_row_id='k'+str(i), dedupe_key='n'+str(i),
                              accepted=True, tier='corroborated_exact_dates'))
            refs.append(dict(kl_row_id='k'+str(i), reference_field='naics_2digit', code='31-33', code_status='valid'))
        for name, values in [('adopted_notices.csv',rows),('adopted_pairs.csv',pairs),('references.csv',refs)]:
            (root/name).write_text(data.csv_text(values, list(values[0])))
        (root/'manifest.json').write_text(data.canonical(dict(schema='synthetic-correspondence',
            output_sha256={p.name:data.file_hash(p) for p in root.iterdir()})))
        return rows

    def test_paired_preparation_provenance_and_label_value_invariance(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); match=root/'match';rows=self.matching_bundle(match);prior=self.prior_bundle(root)
            report=validation.prepare_matched(match, root/'first', sample_size=5, seed='fixed', exclude_bundles=[prior])
            self.assertEqual(report['selected_n'], 5)
            rich, refs, splits, _=data.load_bundle(root/'first'/'trial_rich')
            sparse, sparse_refs, sparse_splits, _=data.load_bundle(root/'first'/'trial_sparse')
            self.assertEqual(refs, sparse_refs); self.assertEqual(splits,sparse_splits)
            self.assertEqual([r['id'] for r in rich],[r['id'] for r in sparse])
            self.assertTrue(all('source_fields' in r['evidence']['notice'] for r in rich))
            self.assertTrue(all(set(r['evidence']['notice'])=={'employer','workers'} for r in sparse))
            path=match/'references.csv'; path.write_text(path.read_text().replace('31-33','44-45'))
            manifest=json.loads((match/'manifest.json').read_text());manifest['output_sha256']['references.csv']=data.file_hash(path)
            (match/'manifest.json').write_text(data.canonical(manifest))
            validation.prepare_matched(match,root/'second',sample_size=5,seed='fixed',exclude_bundles=[prior])
            self.assertEqual((root/'first'/'trial_rich'/'packets.jsonl').read_bytes(),(root/'second'/'trial_rich'/'packets.jsonl').read_bytes())
            with self.assertRaises(FileExistsError): validation.prepare_matched(match,root/'first',exclude_bundles=[prior])
            path.write_text(path.read_text()+'changed')
            with self.assertRaisesRegex(ValueError,'hash mismatch'):validation.prepare_matched(match,root/'third',exclude_bundles=[prior])

    def test_prior_employer_group_is_excluded_and_required(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); match=root/'match';rows=self.matching_bundle(match)
            prior=self.prior_bundle(root, 'Employer 0')
            rows[0]['employer_key']='shared'
            rows[1]['employer_key']='shared'
            rows[1]['employer_name']='Alias of old employer'
            path=match/'adopted_notices.csv';path.write_text(data.csv_text(rows,list(rows[0])))
            manifest=json.loads((match/'manifest.json').read_text())
            manifest['output_sha256']['adopted_notices.csv']=data.file_hash(path)
            (match/'manifest.json').write_text(data.canonical(manifest))
            report=validation.prepare_matched(match,root/'out',sample_size=100,seed='fixed',exclude_bundles=[prior])
            self.assertEqual(report['excluded_prior_groups'],1)
            packets,_,_,_=data.load_bundle(root/'out'/'trial_rich')
            self.assertFalse({'n0','n1'} & {p['id'] for p in packets})
            self.assertEqual(report['prior_exposure_sources'][0]['metadata_sha256'],data.file_hash(prior/'metadata.json'))
            with self.assertRaisesRegex(ValueError,'Prior exposure'):
                validation.prepare_matched(match,root/'missing')

    def test_ten_cell_archive_layout_requires_artifact_provenance(self):
        cells=['A','Street','City','County','IA','50000','Layoff','20','2019-01-01','2019-02-01']
        artifact='agency/ia_archive/warn_20150812-20161227190458.pdf'
        details={'source_artifact':artifact,'source_row':artifact+':p1:r2','address_role':'unverified'}
        mapped=evidence.typed_source_fields(cells,'IA',details)
        self.assertEqual(mapped['Address'],'Street');self.assertNotIn('Industry',mapped)
        self.assertEqual(evidence.typed_source_fields(cells,'IA'),{})
        artifact='agency/ia_archive/WARN_20180503-20210309152211.xlsx'
        details={'source_artifact':artifact,'source_row':artifact+':sheet:r2'}
        typed=[{'type':'text','value':v} for v in cells]
        self.assertEqual(evidence.typed_source_fields(typed,'IA',details)['Company'],'A')
        self.assertEqual(evidence.typed_source_fields(cells,'IA',details),{})

    def test_all_labelled_retains_prior_groups_and_full_partitions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); match = root / 'match'; rows = self.matching_bundle(match)
            prior = self.prior_bundle(root, 'Employer 0')
            rows[0]['employer_key'] = rows[1]['employer_key'] = 'shared'
            rows[1]['employer_name'] = 'Alias of prior employer'
            path = match / 'adopted_notices.csv'
            path.write_text(data.csv_text(rows, list(rows[0])))
            refs = data.read_csv(match / 'references.csv')
            refs[2].update(code='', code_status='missing')
            path = match / 'references.csv'; path.write_text(data.csv_text(refs, list(refs[0])))
            manifest = json.loads((match / 'manifest.json').read_text())
            for name in ('adopted_notices.csv', 'references.csv'):
                manifest['output_sha256'][name] = data.file_hash(match / name)
            (match / 'manifest.json').write_text(data.canonical(manifest))
            report = validation.prepare_matched(match, root / 'all', exclude_bundles=[prior],
                sample_size=100, seed='fixed', sampling_policy='all-labelled')
            self.assertEqual(report['labelled_rows'], 79)
            self.assertEqual(report['selected_n'], 78)
            self.assertEqual(report['excluded_prior_groups'], 0)
            self.assertEqual(report['prior_exposed_rows'], 2)
            self.assertEqual(report['selected_prior_exposed_rows'], 1)
            rich, rich_refs, trial_splits, metadata = data.load_bundle(root / 'all' / 'trial_rich')
            sparse, sparse_refs, sparse_splits, _ = data.load_bundle(root / 'all' / 'trial_sparse')
            self.assertEqual(rich_refs, sparse_refs); self.assertEqual(trial_splits, sparse_splits)
            self.assertEqual({s['split'] for s in trial_splits}, {'benchmark'})
            self.assertEqual(len({s['group'] for s in trial_splits}), len(rich))
            self.assertEqual(len({'n0', 'n1'} & {p['id'] for p in rich}), 1)
            labelled, _, labelled_splits, labelled_metadata = data.load_bundle(root / 'all' / 'labelled')
            self.assertEqual(len(labelled), 79)
            self.assertEqual({s['split'] for s in labelled_splits}, {'benchmark'})
            self.assertIn('no holdout claim', labelled_metadata['interpretation'])
            exposure = data.unique(data.read_csv(root / 'all' / 'full' / 'exposure.csv'))
            self.assertEqual(exposure['n0']['prior_exposed_employer'], 'True')
            self.assertEqual(exposure['n1']['prior_exposed_employer'], 'False')
            self.assertEqual(exposure['n1']['prior_exposed_group'], 'True')
            for bundle in ('full', 'labelled', 'trial_rich', 'trial_sparse'):
                serialized = (root / 'all' / bundle / 'packets.jsonl').read_text()
                self.assertNotIn('prior_exposed', serialized)
                self.assertNotIn('31-33', serialized)
            self.assertEqual(metadata['files']['exposure.csv'],
                             data.file_hash(root / 'all' / 'trial_rich' / 'exposure.csv'))
            validation.prepare_matched(match, root / 'old', exclude_bundles=[prior], seed='fixed')
            self.assertEqual((root / 'all' / 'full' / 'splits.csv').read_bytes(),
                             (root / 'old' / 'full' / 'splits.csv').read_bytes())
            self.assertEqual((root / 'all' / 'full' / 'packets.jsonl').read_bytes(),
                             (root / 'old' / 'full' / 'packets.jsonl').read_bytes())

    def test_all_labelled_optional_prior_determinism_and_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); match = root / 'match'; self.matching_bundle(match)
            report = validation.prepare_matched(match, root / 'first', sampling_policy='all-labelled',
                                                sample_size=5, seed='fixed')
            self.assertEqual(report['selected_n'], 5)
            self.assertFalse(report['prior_exposure_checked'])
            flags = data.read_csv(root / 'first' / 'labelled' / 'exposure.csv')
            self.assertTrue(all(r['prior_exposure_checked'] == 'False' for r in flags))
            path = match / 'references.csv'; path.write_text(path.read_text().replace('31-33', '44-45'))
            manifest = json.loads((match / 'manifest.json').read_text())
            manifest['output_sha256']['references.csv'] = data.file_hash(path)
            (match / 'manifest.json').write_text(data.canonical(manifest))
            script = project.path('code', 'build', 'classify', 'prepare_classification.py')
            command = [sys.executable, str(script), '--matched-bundle', str(match),
                       '--output', str(root / 'second'), '--sampling-policy', 'all-labelled',
                       '--sample-size', '5', '--seed', 'fixed']
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root / 'first' / 'trial_rich' / 'packets.jsonl').read_bytes(),
                             (root / 'second' / 'trial_rich' / 'packets.jsonl').read_bytes())
            with self.assertRaisesRegex(ValueError, 'Sampling policy'):
                validation.prepare_matched(match, root / 'bad', sampling_policy='invalid')
            default = subprocess.run([sys.executable, str(script), '--matched-bundle', str(match),
                '--output', str(root / 'default')], capture_output=True, text=True)
            self.assertEqual(default.returncode, 2)
            self.assertIn('requires --exclude-bundle', default.stderr)

    def test_raw_extra_alignment_rejects_updated_versions(self):
        row=dict(dedupe_key='n',state='OH',employer_name='A',employees_affected='50',notice_date='2019-01-01',effective_date='2019-02-01',current_version='1')
        extra={'n':dict(core_fields={k:row[k] for k in validation.CORE_FIELDS},raw_extra={'Industry':'Manufacturing'})}
        self.assertEqual(validation.aligned_extra(row,extra)[1],'aligned')
        extra['n']['core_fields']['current_version']='2'
        self.assertEqual(validation.aligned_extra(row,extra),(None,'core_or_version_conflict'))

    def test_production_rich_packets_identical_to_matched_without_label_or_employer_reuse(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); match = root / 'match'; rows = self.matching_bundle(match)
            # Same employer at distinct notices still produces independent packets.
            rows[1]['employer_name'] = rows[0]['employer_name']
            rows[1].update(state='PA', notice_date_precision='month', worker_count_scope='workforce_region',
                           is_amended='1', current_version='2')
            path = match / 'adopted_notices.csv'; path.write_text(data.csv_text(rows, list(dict.fromkeys(k for r in rows for k in r))))
            manifest = json.loads((match / 'manifest.json').read_text())
            manifest['output_sha256']['adopted_notices.csv'] = data.file_hash(path)
            (match / 'manifest.json').write_text(data.canonical(manifest))
            source = root / 'export.csv.gz'
            fields = list(dict.fromkeys([*(k for r in rows for k in r), 'naics', 'naics_level', 'naics_basis']))
            with gzip.open(source, 'wt') as stream:
                stream.write(data.csv_text([dict(r, naics='31-33', naics_level='establishment', naics_basis='source')
                                            for r in rows], fields))
            raw = root / 'raw.json.gz'
            extras = [dict(dedupe_key=r['dedupe_key'], core_fields={k: r.get(k, '') for k in validation.CORE_FIELDS},
                           raw_extra={'Industry': 'Construction', 'NAICS': '31'}) for r in rows]
            extras[2]['core_fields']['current_version'] = 'updated'
            extras[3]['raw_extra'] = [1, 2, 3]
            raw.write_bytes(gzip.compress(data.canonical(dict(records=extras, metadata={'fixture': True})).encode()))
            metadata = validation.prepare_warn_live(source, root / 'production', raw_evidence=raw)
            validation.prepare_matched(match, root / 'validation', raw_evidence=raw,
                                       sampling_policy='all-labelled', sample_size=5)
            production, references, _, _ = data.load_bundle(root / 'production')
            benchmark = data.load_bundle(root / 'validation' / 'full')[0]
            self.assertEqual(data.unique(production), data.unique(benchmark))
            self.assertEqual(len(production), 80)
            self.assertTrue(all(r['pool'] == 'unlabelled' and not r['naics'] and not r['naics_basis'] for r in references))
            packets = data.unique(production)
            self.assertEqual(packets['n1']['evidence']['notice']['notice_date_precision'], 'month')
            self.assertEqual(packets['n1']['evidence']['notice']['is_amended'], '1')
            self.assertNotIn('Industry', data.canonical(packets['n2']))
            self.assertEqual(metadata['raw_evidence_alignment']['core_or_version_conflict'], 1)
            self.assertEqual(metadata['unsupported_source_containers'], {'notice_versions.raw_extra': 1})
            self.assertEqual(metadata['sources'][0]['sha256'], data.file_hash(source))
            self.assertEqual(metadata['sources'][0]['rows'], 80)
            self.assertEqual(metadata['missing_fields']['effective_date'], 0)
            self.assertEqual(metadata['missing_fields']['site_address'], 80)
            prediction = dict(id='n0', status='completed', choice='23', run_fingerprint='fixture',
                              packet_hash=data.fingerprint(packets['n0']))
            data.compatibility_export(source, [prediction], root / 'exported.csv', bundle=root / 'production')
            exported = data.read_csv(root / 'exported.csv')
            self.assertEqual(len(exported), 80)
            self.assertEqual(exported[0]['predicted_naics_code'], '23')
            self.assertEqual(exported[1]['classification_status'], 'missing')
            with self.assertRaises(FileExistsError):
                validation.prepare_warn_live(source, root / 'production', raw_evidence=raw)

    def test_production_cli_ids_and_source_publication_guards(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / 'source.csv'; raw = root / 'raw.json'
            row = dict(dedupe_key='notice', employer_name='Employer', employees_affected='0',
                       notice_date='', effective_date='', current_version='2', is_amended='1')
            source.write_text(data.csv_text([row], list(row)))
            raw.write_text(data.canonical(dict(records=[])))
            script = project.path('code', 'build', 'classify', 'prepare_classification.py')
            command = [sys.executable, str(script), '--source', 'warn-live', str(source), '-',
                       '--raw-evidence', str(raw), '--output', str(root / 'cli')]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['rows'], 1)
            self.assertEqual(json.loads(result.stdout)['raw_evidence_alignment'], {'absent': 1})
            self.assertEqual(data.load_bundle(root / 'cli')[0][0]['evidence']['notice']['workers'], 0)
            source.write_text(data.csv_text([row, row], list(row)))
            with self.assertRaises(ValueError):
                validation.prepare_warn_live(source, root / 'duplicates', raw_evidence=raw)
            source.write_text(data.csv_text([dict(row, dedupe_key='')], list(row)))
            with self.assertRaises(ValueError):
                validation.prepare_warn_live(source, root / 'missing-id', raw_evidence=raw)
            source.write_text(data.csv_text([row], list(row)))
            original = data.file_hash; calls = 0

            def changed(path):
                nonlocal calls
                digest = original(path)
                if Path(path).resolve() == source.resolve():
                    calls += 1
                    if calls == 3:
                        return 'changed'
                return digest

            with patch.object(data, 'file_hash', side_effect=changed):
                with self.assertRaisesRegex(ValueError, 'before publication'):
                    validation.prepare_warn_live(source, root / 'changed', raw_evidence=raw)
            self.assertFalse((root / 'changed').exists())

    def test_snapshot_reads_database_without_modifying_it(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); db=root/'store.sqlite';conn=sqlite3.connect(db)
            conn.executescript('CREATE TABLE notices(id, dedupe_key, state, employer_name, employees_affected, notice_date, effective_date, current_version); CREATE TABLE notice_versions(notice_id, version, raw_record_hash, observed_at, fields_json);')
            conn.execute('INSERT INTO notices VALUES(1,?,?,?,?,?,?,?)',('n','OH','A',50,'2019-01-01','2019-02-01',1))
            conn.execute('INSERT INTO notice_versions VALUES(1,1,?,?,?)',('hash','2026-10-07',json.dumps({'raw_extra':json.dumps({'Industry':'Manufacturing'})})))
            conn.commit();conn.close();before=data.file_hash(db)
            source=root/'export.csv';source.write_text(data.csv_text([{'dedupe_key':'n'}],['dedupe_key']))
            output=root/'extra.json.gz'
            result=subprocess.run([sys.executable,str(project.path('code','build','classify','snapshot_notice_evidence.py')),'--database',str(db),'--notice-export',str(source),'--output',str(output)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(before,data.file_hash(db))
            raw=json.loads(gzip.decompress(output.read_bytes()));self.assertEqual(raw['records'][0]['raw_extra']['Industry'],'Manufacturing')
            self.assertEqual(raw['metadata']['records'],1)


if __name__ == '__main__':
    unittest.main()
