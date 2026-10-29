"""Recover explicitly credit-declined and explicitly identified gateway-failed notices without changing their first attempts.

Python extends the existing paid classification pipeline. Inputs: completed
production journal, original bundle, fixed project registration and explicit
execution assertion. Outputs: NEW local subset bundles, per-notice dry/live
serial journals, durable extra reservation, merged predictions and lineage.
Only explicit execution makes PAID OpenRouter calls via the existing serial
runner and OPENROUTER_API_KEY. Project/run locks cover the entire operation;
original jobs, caps, production registration and exports remain unchanged. A
separate fixed recovery registration permits only one execution destination.
No auto-resume.
"""
import json
import sqlite3
import subprocess
from decimal import Decimal, ROUND_CEILING

import project
import classification_data as data
import classification_journal as journal
import classification_recovery as recovery
import llm_classify as llm


def verify_result(checkpoint, original, config, subset_metadata):
    """Recompute a single recovered result from its raw response and receipt."""
    receipts = checkpoint['receipts']
    if len(receipts) != 1:
        raise ValueError('Exactly one recovery attempt required')
    receipt = receipts[0]
    ident = original['id']; packet = json.loads(original['packet'])
    cp_config = checkpoint['config']
    expected_config = dict(backend='jev', model=config['model'], prompt_profile='labels',
        contract='probability', max_tokens=1600, max_requests=1, max_attempts=1,
        max_request_bytes=config['max_request_bytes'], mode='execute', splits=['all'])
    for key,value in expected_config.items():
        if cp_config.get(key)!=value: raise ValueError('Recovery configuration mismatch')
    for key,path in [('implementation_sha256',llm.__file__),('data_implementation_sha256',data.__file__),
                     ('evidence_implementation_sha256',data.notice_evidence.__file__),('scores_implementation_sha256',llm.scores.__file__)]:
        if cp_config.get(key)!=data.file_hash(path): raise ValueError('Recovery implementation mismatch')
    expected_identity=data.fingerprint(dict(bundle=subset_metadata,packets=[packet],config=cp_config))
    if checkpoint['run_fingerprint']!=expected_identity: raise ValueError('Recovery fingerprint mismatch')
    if (receipt['id'] != ident or receipt['attempt'] != 1 or receipt['status'] != 'completed'
            or receipt['packet_hash'] != original['packet_hash']
            or receipt['request_hash'] != original['request_hash']):
        raise ValueError('Recovery receipt identity/status mismatch')
    event = receipt['response']
    raw = event['response']
    if isinstance(raw, str): raw = llm.strict_json(raw)
    if event['http_status'] != 200 or raw.get('model') != config['served_model']:
        raise ValueError('Recovery HTTP/served-model mismatch')
    if receipt['served_model'] != raw['model'] or receipt['usage'] != raw.get('usage'):
        raise ValueError('Recovery raw usage/model mismatch')
    prediction = checkpoint['predictions'][ident]
    if set(checkpoint['predictions']) != {ident} or prediction['status'] != 'completed' or prediction['id'] != ident:
        raise ValueError('Recovery prediction coverage mismatch')
    parsed = llm.parse_response(raw, packet, 'jev', 'probability')
    for key, value in parsed.items():
        expected = data.canonical(value) if isinstance(value, (list, dict)) else value
        if key == 'confidence' and value is None: expected = ''
        if key not in prediction or str(prediction[key]) != str(expected):
            raise ValueError('Reparsed recovery prediction mismatch: '+key)
    if prediction['run_fingerprint'] != checkpoint['run_fingerprint'] or receipt['run_fingerprint'] != checkpoint['run_fingerprint']:
        raise ValueError('Recovery run lineage mismatch')
    if prediction['packet_hash'] != original['packet_hash']:
        raise ValueError('Recovery prediction packet mismatch')
    cap = Decimal(config['max_call_nanos']) / Decimal(10**9)
    usage=raw.get('usage')
    if usage is not None and not isinstance(usage,dict): raise ValueError('Malformed recovery usage')
    reported=(usage or {}).get('cost')
    if reported is None:
        if receipt['reported_cost_usd'] is not None: raise ValueError('Unexpected receipt cost')
        charged = cap
    else:
        charged = Decimal(str(reported))
        if not charged.is_finite() or charged < 0 or charged > cap:
            raise ValueError('Recovery cost exceeds cap or is invalid')
        if Decimal(receipt['reported_cost_usd']) != charged:
            raise ValueError('Recovery raw/receipt cost mismatch')
    if Decimal(receipt['reserved_usd']) != cap or Decimal(checkpoint['reserved_usd']) != cap:
        raise ValueError('Recovery reservation mismatch')
    return prediction, receipt, charged


def recover_declines(run, bundle, output, *, execute=False, expected_failures=18,
                     project_ledger_path=None, runner=None, gateway_failure_ids=()):
    """Run a bounded manual recovery once; refuse existing output destinations."""
    run, bundle, output = (project.path(p).resolve() for p in (run, bundle, output))
    ledger = (project.path(project_ledger_path).resolve() if project_ledger_path else
              project.output('tables', 'classification', '.production_budget.json'))
    runner = runner or llm.run
    if output.exists(): raise FileExistsError('Recovery output exists; inspect, never blindly restart')
    registration_path=ledger.with_name(ledger.stem+'.credit_recovery.json')
    with recovery._lock(ledger.with_suffix('.lock')), recovery._lock(run/'.production.lock'):
        if execute and registration_path.exists():
            raise ValueError('Manual recovery already registered; inspect existing attempt history')
        db = sqlite3.connect((run/'journal.sqlite3').as_uri()+'?mode=ro', uri=True)
        db.row_factory = sqlite3.Row
        try:
            db.execute('BEGIN'); recovery._schema(db)
            config = recovery._meta(db, 'config'); identity = recovery._meta(db, 'identity')
            jobs = [dict(r) for r in db.execute('SELECT * FROM jobs ORDER BY ordinal')]
            used = sum(r['accounted'] for r in jobs)
            if used != recovery._meta(db, 'local_nanos'): raise ValueError('Journal cost mismatch')
            if any(r['status'] not in {'completed','reused','failure'} for r in jobs):
                raise ValueError('Production must finish before manual recovery')
            expected_registry = dict(schema='warn-production-project-allocation-v1',identity=identity,
                destination=str(run), **{k:config[k] for k in ('project_budget_nanos','prior_nanos','budget_nanos')})
            try: registered = journal.open_campaign(json.loads(ledger.read_text()), identity)
            except ValueError as exc: raise ValueError(f'Project registration mismatch: {exc}') from None
            if registered != expected_registry: raise ValueError('Project registration mismatch')
            if (config['backend'],config['model'],config['prompt_profile'],config['contract'],config['max_tokens']) != (
                    'jev','typesafe/jev-1.13','labels','probability',1600):
                raise ValueError('Unsupported frozen classifier configuration')
            for key, path in [('llm_sha256',llm.__file__),('scores_sha256',llm.scores.__file__)]:
                if config[key] != data.file_hash(path): raise ValueError('Frozen parser changed')
            failures = [r for r in jobs if r['status']=='failure']
            if not failures or len(failures) != expected_failures:
                raise ValueError('Unexpected credit decline count')
            packets, references, splits, metadata = data.load_bundle(bundle)
            packet_map = data.unique(packets); reference_map=data.unique(references); split_map=data.unique(splits)
            if set(packet_map) != {r['id'] for r in jobs}: raise ValueError('Bundle/journal IDs mismatch')
            gateway_ids=set(gateway_failure_ids)
            if len(gateway_ids)!=len(gateway_failure_ids) or not gateway_ids.issubset({r['id'] for r in failures}):
                raise ValueError('Explicit gateway IDs must uniquely identify failed jobs')
            for r in failures:
                event=json.loads(r['response'])
                gateway=(r['id'] in gateway_ids and event.get('http_status')==502
                    and isinstance(event.get('response'),str) and '<title>502 Bad Gateway</title>' in event['response'])
                if (not recovery._credit_failure(r['response']) and not gateway) or r['accounted'] != config['max_call_nanos']:
                    raise ValueError('Only confirmed credit declines with retained caps allowed')
                packet=json.loads(r['packet']); request=json.loads(r['request'])
                if (packet!=packet_map[r['id']] or data.fingerprint(packet)!=r['packet_hash']
                        or data.fingerprint(request)!=r['request_hash']
                        or data.fingerprint(llm.request(packet,'jev',config['model'],1600,'probability','labels'))!=r['request_hash']):
                    raise ValueError('Original packet/request identity mismatch')
            reservation=len(failures)*config['max_call_nanos']
            prior_total=used+config['prior_nanos']
            if prior_total+reservation > config['project_budget_nanos']: raise ValueError('Project budget insufficient')
            audit=dict(parent_identity=identity,parent_config=config,parent_accounted_nanos=used,
                prior_accounted_nanos=config['prior_nanos'],project_before_nanos=prior_total,
                additional_reserved_nanos=reservation,project_worst_case_nanos=prior_total+reservation,
                project_cap_nanos=config['project_budget_nanos'],failures=failures,
                production_snapshot_sha256=data.fingerprint(jobs),bundle_metadata_sha256=data.fingerprint(metadata),
                gateway_failure_ids=sorted(gateway_ids),driver_sha256=data.file_hash(__file__),code_commit=subprocess.check_output(
                    ['git','rev-parse','HEAD'],cwd=project.root(),text=True).strip(),execute=execute)
            # Publish the reservation before the first send; it stays even on interruption.
            if execute:
                data.atomic_text(registration_path,data.canonical(dict(parent_identity=identity,destination=str(output),
                    reservation_sha256=data.fingerprint(audit),additional_reserved_nanos=reservation))+'\n')
            output.mkdir(parents=True)
            data.atomic_text(output/'reservation.json',data.canonical(audit)+'\n')
            recovered={}; lineage=[]; new_cost=Decimal(0)
            cap=str(Decimal(config['max_call_nanos'])/Decimal(10**9))
            for i,r in enumerate(failures):
                subset=output/f'notice_{i:02d}'/'bundle';subset.mkdir(parents=True)
                contents={'packets.jsonl':data.canonical(json.loads(r['packet']))+'\n',
                    'references.csv':data.csv_text([reference_map[r['id']]],list(references[0])),
                    'splits.csv':data.csv_text([split_map[r['id']]],list(splits[0]))}
                for name,content in contents.items(): data.atomic_text(subset/name,content)
                meta=dict(schema=metadata['schema'],rows=1,sources=metadata['sources'],
                    parent_bundle=str(bundle),parent_metadata_hash=data.fingerprint(metadata),
                    parent_identity=identity,files={name:data.file_hash(subset/name) for name in contents})
                data.atomic_text(subset/'metadata.json',data.canonical(meta)+'\n')
                kwargs=dict(backend='jev',model=config['model'],max_tokens=1600,max_requests=1,
                    max_attempts=1,max_request_bytes=config['max_request_bytes'],selected=('all',),
                    contract='probability',prompt_profile='labels')
                dry=subset.parent/'dry';runner(subset,dry,execute=False,**kwargs)
                dry_request=json.loads((dry/'requests.jsonl').read_text())
                if (dry_request['request_hash'],dry_request['packet_hash'])!=(r['request_hash'],r['packet_hash']):
                    raise ValueError('Serial dry-run identity mismatch')
                if not execute: continue
                live=subset.parent/'live'
                runner(subset,live,execute=True,budget_usd=cap,max_call_usd=cap,**kwargs)
                checkpoint=json.loads((live/'checkpoint.json').read_text())
                prediction,receipt,charged=verify_result(checkpoint,r,config,meta)
                recovered[r['id']]=prediction;new_cost+=charged
                lineage.append(dict(id=r['id'],request_hash=r['request_hash'],packet_hash=r['packet_hash'],
                    original_run=identity,recovery_run=checkpoint['run_fingerprint'],
                    original_receipt_sha256=data.fingerprint(json.loads(r['receipt'])),
                    recovery_receipt_sha256=data.fingerprint(receipt),prediction_sha256=data.fingerprint(prediction),
                    charged_usd=str(charged)))
                data.atomic_text(output/'verified_lineage.json',data.canonical(lineage)+'\n')
            if execute:
                rows=[recovered[r['id']] if r['id'] in recovered else json.loads(r['prediction']) for r in jobs]
                if len(data.unique(rows))!=len(jobs) or any(r['status']!='completed' for r in rows):
                    raise ValueError('Merged output not completely classified')
                # Include all keys, preserving original production predictions field-for-field.
                fields=list(dict.fromkeys(key for row in rows for key in row))
                data.atomic_text(output/'predictions.csv',data.csv_text(rows,fields))
                extra=int((new_cost*Decimal(10**9)).to_integral_value(rounding=ROUND_CEILING))
                result=dict(rows=len(rows),recovered=len(recovered),new_accounted_usd=str(new_cost),
                    project_accounted_nanos=prior_total+extra,project_cap_nanos=config['project_budget_nanos'],
                    predictions_sha256=data.file_hash(output/'predictions.csv'),lineage_sha256=data.file_hash(output/'verified_lineage.json'))
                data.atomic_text(output/'summary.json',data.canonical(result)+'\n')
            else: result=dict(dry_runs=len(failures),additional_reserved_nanos=reservation,model_calls=0)
            return result
        finally: db.close()
