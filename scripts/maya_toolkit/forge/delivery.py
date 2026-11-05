"""Publish an independently reopened directory. Artist reports and image pins travel with it."""
import os
from pathlib import Path
from uuid import uuid4
from ..forge_artist import summarize, markdown
from ..shared_asset import require
from ..mirror_texture_transfer.files import sha256
from ..visual_inspector.analysis import open_package
from . import store, pipeline


def summary(job,state):
    refs=state['artifacts']
    def report(key):
        return store.read(job/refs[key]) if key in refs else None
    visual=open_package(job/refs['visual'])[0] if 'visual' in refs else None
    return summarize(state,report('inspection'),report('plan'),report('execution'),visual)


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
    proof=host.run(phase,dict(package=str(pending/'Scene'),seal=seal),verify_out)
    require(proof['status']=='VERIFIED_THIS_PROCESS' and proof['contract_sha256']==seal,'HOLD_RELOCATION')
    require(not repaired or proof['approved_plan']==state['approval_digest'],'HOLD_DELIVERY_APPROVAL')
    pipeline.copy_tree(job/state['artifacts']['visual'],pending/'Visual',state['pins']['visual'])
    open_package(pending/'Visual')
    docs={'visual':'Visual','scene':'Scene/'+('Repaired.mb' if repaired else 'Portable_Clean.mb'),
          'independent_readback':'Readback.json'}
    for name in ('inspection','plan','execution','validation','import'):
        if name in state['artifacts']:
            rel=name+'.json'
            from ..portable_clean import copy_checked
            copy_checked(job/state['artifacts'][name],pending/rel,state['pins'][name])
            docs[name]=rel
    store.save(pending/'Readback.json',proof)
    display=summary(job,state)
    display.update(status='DELIVERED',independent_validation='PASS',delivery='PASS',artifacts=docs)
    display['gates'].update(G7='PASS',G8='PASS')
    store.save(pending/'Artist_Report.json',display)
    (pending/'Artist_Report.md').write_text(markdown(display),encoding='utf8')
    files=store.inventory(pending)
    store.save(pending/'Delivery.json',dict(schema='forge-delivery/1',job_id=job.name,
        scene_contract_sha256=seal,source_kind=state['source_kind'],originals=state['originals'],
        approved_plan=state.get('approval_digest') if repaired else None,files=files))
    store.check(job,state)
    require(store.inventory(pending/'Scene')==state['pins'][key] and
            store.inventory(pending/'Visual')==state['pins']['visual'],'HOLD_CHANGED_DELIVERY_PAYLOAD')
    require(store.inventory(pending)==dict(files,**{'Delivery.json':sha256(pending/'Delivery.json')}),'HOLD_DELIVERY_CHANGED')
    final=job/'outputs'/uuid4().hex
    # Directory publication comes before the one authoritative job commit. An orphan is unverified.
    pending.rename(final)
    store.pin(job,state,'delivery',final)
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
