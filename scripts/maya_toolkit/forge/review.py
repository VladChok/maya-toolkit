"""Relocated artist delivery: operator pin, full payload inventory, fresh Maya readers."""
import tempfile
from pathlib import Path
from ..shared_asset import artifact, require
from ..mirror_texture_transfer.files import read_bound_json, sha256
from ..visual_inspector.analysis import open_package
from . import store


def verify_files(folder,pin):
    seal=artifact(folder,'Delivery.json')
    manifest=read_bound_json(seal,pin)
    require(manifest.get('schema')=='forge-delivery/1','HOLD_DELIVERY_SCHEMA')
    expected=dict(manifest['files'])
    require('Delivery.json' not in expected,'HOLD_CYCLIC_MANIFEST')
    expected['Delivery.json']=pin
    require(store.inventory(folder)==expected,'HOLD_DELIVERY_CONTENT')
    open_package(folder/'Visual')
    return manifest


def open_delivery(host,folder,pin,*,review):
    folder=store.local(folder)
    manifest=verify_files(folder,pin)
    root=host.jobs/'.reviews'
    root.mkdir(exist_ok=True)
    attempt=Path(tempfile.mkdtemp(dir=store.local(root)))
    package=folder/'Scene'
    repaired=bool(manifest.get('approved_plan'))
    args=dict(package=str(package),seal=manifest['scene_contract_sha256'])
    if repaired:
        from ..forge_validation import CONTRACT
        record=read_bound_json(artifact(package,CONTRACT),args['seal'])
        require(record.get('approved_plan')==manifest['approved_plan'],'HOLD_DELIVERY_APPROVAL')
        kind='REPAIRED'
    else:
        record=read_bound_json(artifact(package,'Portable_Contract.json'),args['seal'])
        kind='PRESERVE_VERIFIED' if record.get('policy')=='PRESERVE_VERIFIED' else 'CLEAN_STRICT'
    if not review:
        phase='reopen-repair' if repaired else 'open'
        result=host.run(phase,args,attempt/'verify')
        require(result['status']=='VERIFIED_THIS_PROCESS' and result['contract_sha256']==args['seal'],'HOLD_RELOCATION')
        require(not repaired or result.get('approved_plan')==manifest['approved_plan'],'HOLD_DELIVERY_APPROVAL')
        verify_files(folder,pin)
        return dict(status='VERIFIED_THIS_PROCESS',readback=result)
    saved=host.run('save-review',dict(args,kind=kind),attempt/'draft')
    model=artifact(attempt/'draft','Review.mb')
    checksum=sha256(model)
    require(saved.get('status')=='SAVED_AWAITING_REOPEN' and saved.get('kind')==kind
            and saved.get('contract_sha256')==args['seal'] and saved['scene_sha256']==checksum,'HOLD_REVIEW_MODEL')
    proof=host.run('verify-review',dict(args,kind=kind,model=str(model),model_pin=checksum),attempt/'verify')
    require(proof['status']=='VERIFIED_THIS_PROCESS' and proof.get('kind')==kind
            and proof.get('contract_sha256')==args['seal'] and proof['scene_sha256']==checksum and sha256(model)==checksum,
            'HOLD_REVIEW_READBACK')
    verify_files(folder,pin)
    dest=attempt/'Review.mb'
    model.rename(dest)
    return dict(status='REVIEW_COPY_VERIFIED',scene=str(dest),scene_sha256=checksum,
                texture_root=str(package),readback=proof)
