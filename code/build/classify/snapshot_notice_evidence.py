"""Freeze original source fields for an immutable warn-live notice export.

Python uses SQLite's read-only transaction and gzip snapshot tools. Inputs: local
warn-live SQLite DB and frozen notice CSV.gz; outputs: NEW compressed JSON sidecar
with current-version raw_extra, exact core fields and source/version provenance.
No network, API keys or paid calls. This is a current source snapshot, not proof
of historical information availability; preparation rejects version/core conflicts.
Usage: .venv/bin/python code/build/classify/snapshot_notice_evidence.py --database DB --notice-export CSV.gz --output NEW.json.gz
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import gzip
import json
import os
import sqlite3
import tempfile
from datetime import datetime, timezone

import classification_data as data
from classification_validation import CORE_FIELDS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--notice-export', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    database, source, output = map(data.resolve, (args.database, args.notice_export, args.output))
    if output.exists():
        raise FileExistsError(output)
    source_hash = data.file_hash(source)
    notices = data.unique(data.read_csv(source), 'dedupe_key')
    if data.file_hash(source) != source_hash:
        raise ValueError('Notice export changed during read')
    conn = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute('BEGIN')
    query = ('SELECT n.dedupe_key, n.state, n.employer_name, n.employees_affected, '
             'n.notice_date, n.effective_date, n.current_version, v.raw_record_hash, '
             'v.observed_at, v.fields_json FROM notices n JOIN notice_versions v '
             'ON v.notice_id=n.id AND v.version=n.current_version ORDER BY n.dedupe_key')
    records, present, malformed = [], set(), 0
    try:
        for row in conn.execute(query):
            if row['dedupe_key'] not in notices:
                continue
            present.add(row['dedupe_key'])
            try:
                fields = json.loads(row['fields_json'])
                raw = fields.get('raw_extra')
                if isinstance(raw, str):
                    raw = json.loads(raw)
                if not isinstance(raw, (dict, list)):
                    raise ValueError('Raw fields not structured')
            except (ValueError, TypeError, AttributeError):
                malformed += 1
                continue
            records.append(dict(dedupe_key=row['dedupe_key'],
                core_fields={key: str(row[key] if row[key] is not None else '') for key in CORE_FIELDS},
                raw_extra=raw, raw_record_hash=row['raw_record_hash'], observed_at=row['observed_at']))
    finally:
        conn.rollback(); conn.close()
    metadata = dict(database_path=str(database), source_export=str(source), source_export_sha256=source_hash,
                    source_export_rows=len(notices), frozen_keys_present=len(present),
                    missing_keys=len(notices)-len(present), malformed_raw_rows=malformed,
                    records=len(records), captured_at=datetime.now(timezone.utc).isoformat(), query=query,
                    caveat='Current DB version; raw fields used only after exact frozen-export core/version alignment')
    payload = data.canonical(dict(metadata=metadata, records=records)).encode() + b'\n'
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.'+output.name, dir=output.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(gzip.compress(payload, mtime=0)); stream.flush(); os.fsync(stream.fileno())
        os.link(temporary, output)
    finally:
        os.unlink(temporary)
    print(data.canonical(dict(metadata, output=str(output), sha256=data.file_hash(output))))


if __name__ == '__main__':
    main()
