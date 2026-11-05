"""Publish an independently reopened directory. Artist reports and image pins travel with it."""
import hashlib
import json
import re
from pathlib import Path
from uuid import uuid4
from ..forge_artist import summarize, markdown
from ..shared_asset import require
from ..mirror_texture_transfer.files import sha256
from ..visual_inspector.analysis import open_package
from . import store, pipeline


def emit(folder,name,data,expected):
    """Derive the expected digest from verified in-memory data before touching disk."""
    value=(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False) if not isinstance(data,str) else data).encode('utf8')
    expected[name]=hashlib.sha256(value).hexdigest()
    with (folder/name).open('xb') as stream:
        stream.write(value)


def quarantine_orphans(job,state):
    committed=state['artifacts'].get('delivery') if state['status']=='DELIVERED' else None
    for child in store.local(job/'outputs').iterdir():
        store.local(child)
        require(child.is_dir() and re.fullmatch('[0-9a-f]{32}',child.name),'HOLD_UNKNOWN_OUTPUT')
        if child.relative_to(job).as_posix()!=committed:
            child.rename(job/'validation'/('orphan-'+uuid4().hex))


def summary(job,state):
    refs=state['artifacts']
    def report(key):
        return store.read(job/refs[key]) if key in refs else None
    visual=None
    if 'visual' in refs:
        visual=open_package(job/refs['visual'],project_diagnostic=state['profile']=='INSPECT_ONLY')[0]
    projected=summarize(state,report('inspection'),report('plan'),report('execution'),visual)
    if visual:
        projected['artifacts']['contact_sheet']=refs['visual']+'/Contact_Sheet.png'
    return projected


def publish(host,job,state):
    require(state['status'] in ('READY_TO_EXPORT','PUBLISHING','DELIVERED'),'HOLD_DELIVERY_NOT_AUTHORIZED')
    store.check(job,state)
    if state['status']=='DELIVERED':
        return
    require(all(state['gates'][f'G{i}']=='PASS' for i in range(1,5)) and
            all(state['gates'][f'G{i}'] in ('PASS','NOT_APPLICABLE') for i in (5,6)),
            'HOLD_MISSING_GATE')
    repaired='candidate' in state['artifacts']
    require(not state.get('approval_digest') or repaired,'HOLD_UNVALIDATED_REPAIR')
    key='candidate' if repaired else 'package'
    seal=state['repaired_seal'] if repaired else state['seal']
    store.stage(job,state,'PUBLISHING')
    # Per-attempt private directories are never accepted based on mere existence.
    pending=job/'validation'/('delivery-'+uuid4().hex)
    pending.mkdir()
    pipeline.copy_tree(job/state['artifacts'][key],pending/'Scene',state['pins'][key])
    verify_out=pipeline.attempt(job,'validation')
    phase='reopen-repair' if repaired else 'open'
    args=pipeline.options(job,state)
    proof=host.run(phase,dict(args,package=str(pending/'Scene'),seal=seal),verify_out)
    require(proof['status']=='VERIFIED_THIS_PROCESS' and proof['contract_sha256']==seal,'HOLD_RELOCATION')
    require(not repaired or proof['approved_plan']==state['approval_digest'],'HOLD_DELIVERY_APPROVAL')
    pipeline.copy_tree(job/state['artifacts']['visual'],pending/'Visual',state['pins']['visual'])
    open_package(pending/'Visual')
    files={'Scene/'+rel:pin for rel,pin in state['pins'][key].items()}
    files.update({'Visual/'+rel:pin for rel,pin in state['pins']['visual'].items()})
    if 'original_bundle' in state['artifacts']:
        pipeline.copy_tree(job/state['artifacts']['original_bundle'],pending/'Original',state['pins']['original_bundle'])
        files.update({'Original/'+rel:pin for rel,pin in state['pins']['original_bundle'].items()})
    docs={'visual':'Visual','scene':'Scene/'+('Repaired.mb' if repaired else 'Portable_Clean.mb'),
          'independent_readback':'Readback.json','contact_sheet':'Visual/Contact_Sheet.png'}
    for name in ('inspection','plan','execution','validation','import','packing','receiver_receipt'):
        if name in state['artifacts']:
            rel=name+'.json'
            from ..portable_clean import copy_checked
            copy_checked(job/state['artifacts'][name],pending/rel,state['pins'][name])
            docs[name]=rel
            files[rel]=state['pins'][name]
    emit(pending,'Readback.json',proof,files)
    display=summary(job,state)
    display.update(status='DELIVERED',independent_validation='PASS',delivery='PASS',artifacts=docs)
    display['gates'].update(G7='PASS',G8='PASS')
    emit(pending,'Artist_Report.json',display,files)
    emit(pending,'Artist_Report.md',markdown(display),files)
    require(store.inventory(pending)==files,'HOLD_DELIVERY_CHANGED')
    manifest=dict(schema='forge-delivery/1',job_id=job.name,
        scene_contract_sha256=seal,source_kind=state['source_kind'],originals=state['originals'],
        approved_plan=state.get('approval_digest') if repaired else None,files=dict(files))
    emit(pending,'Delivery.json',manifest,files)
    store.check(job,state)
    require(store.inventory(pending/'Scene')==state['pins'][key] and
            store.inventory(pending/'Visual')==state['pins']['visual'],'HOLD_CHANGED_DELIVERY_PAYLOAD')
    require(store.inventory(pending)==files,'HOLD_DELIVERY_CHANGED')
    final=job/'outputs'/uuid4().hex
    # Directory publication comes before the one authoritative job commit. An orphan is unverified.
    pending.rename(final)
    require(store.inventory(final)==files,'HOLD_DELIVERY_CHANGED')
    state['artifacts']['delivery']=final.relative_to(job).as_posix()
    state['pins']['delivery']=files
    state['gates'].update(G7='PASS',G8='PASS')
    store.stage(job,state,'DELIVERED')


def rollback(job,state):
    # Revocation is durable before any relocation. Earlier exported external copies stay with their owner.
    store.stage(job,state,'ROLLED_BACK')
    directory=job/'outputs'
    for published in directory.iterdir():
        store.local(published)
        require(published.is_dir(),'HOLD_UNEXPECTED_OUTPUT')
        published.rename(job/'validation'/('revoked-'+uuid4().hex))
    state['artifacts'].pop('delivery',None)
    state['pins'].pop('delivery',None)
    state['gates']['G8']='REVOKED'
    store.save(job/'state.json',state)
