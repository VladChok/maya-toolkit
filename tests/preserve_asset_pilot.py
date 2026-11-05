"""Bounded QA entry point. The operator supplies the two trusted checkout paths via PYTHONPATH."""
import argparse
import json
from pathlib import Path
import shutil
from uuid import uuid4

from maya_toolkit import clean_handoff, preserve_scene, shared_asset
from maya_toolkit.mirror_texture_transfer.files import read_bound_json, sha256


def build(args, host):
    from mesh_scout_pilot import submit_owned_asset
    from mesh_scout_receiver import Receiver
    import mesh_scout_maya as bridge
    from mesh_scout_preserve import PRESERVE_VERIFIED, convert

    shared_asset.require(args.source and args.blender_sha256 and sha256(args.source)==args.source_sha256,
                         'HOLD_OPERATOR_SOURCE')
    intake=args.qa_root/'intake'
    intake.mkdir()
    shutil.copyfile(args.source,intake/'payload.glb')
    shared_asset.require(sha256(intake/'payload.glb')==args.source_sha256,'HOLD_INPUT_CHANGED')
    receiver=Receiver('chrome-extension://'+'a'*32,uuid4().hex,port=0,import_root=args.qa_root/'imports')
    try:
        job,_=submit_owned_asset(receiver,intake,dict(clean_root='Preserve',asset_id=args.source_sha256),clean_maya=False)
        bridge._STATE['receiver']=receiver
        receiver.write_receipt(job.name)
        fbx,manifest=convert(PRESERVE_VERIFIED,job,args.source_sha256,args.qa_root,host,args.blender_sha256)
        preserve_scene.build(args.package,job,args.source_sha256,sha256(job/'receipt.json'),sha256(fbx),
                             sha256(manifest),args.qa_root,host)
        seal=sha256(args.package/preserve_scene.SEAL)
        preserve_scene.custody(args.package,seal)
        return dict(status='SEALED_AWAITING_INDEPENDENT_REOPEN',contract_sha256=seal,source_sha256=args.source_sha256)
    finally:
        bridge._STATE['receiver']=None
        receiver.close()


def run(args):
    host=read_bound_json(args.host_manifest,args.host_sha256)
    clean_handoff.qa_host(args.qa_root,host,initialized=False)
    import maya.standalone
    maya.standalone.initialize(name='python')
    try:
        from maya import cmds
        cmds.workspace(str(args.qa_root/'workspace'),openWorkspace=True)
        clean_handoff.qa_host(args.qa_root,host)
        if args.phase=='build':
            return build(args,host)
        model=args.package/preserve_scene.SCENE
        record,_=preserve_scene.custody(args.package,args.contract_sha256)
        shared_asset.require(record['source_sha256']==args.source_sha256,'HOLD_OPERATOR_SOURCE')
        staged=args.qa_root/'workspace'/'read.mb'
        shared_asset.require(not staged.exists(),'HOLD_EXISTING_STAGE')
        shutil.copyfile(model,staged)
        proof=preserve_scene.open_verified(model,staged,args.contract_sha256,args.qa_root)
        if args.phase=='arnold':
            from preserve_arnold_acceptance import verify
            proof['arnold']=verify(cmds,args.qa_root,args.package,preserve_scene.original(args.package,args.source_sha256))
        if args.phase=='faults':
            from preserve_negative_acceptance import verify
            proof['safety']=verify(cmds,args.qa_root,args.package,args.source_sha256,args.contract_sha256,host)
        return proof
    finally:
        maya.standalone.uninitialize()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('build','reopen','arnold','faults'))
    for name in ('qa-root','package','host-manifest','report'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--source',type=Path)
    p.add_argument('--source-sha256',required=True)
    p.add_argument('--host-sha256',required=True)
    p.add_argument('--blender-sha256')
    p.add_argument('--contract-sha256')
    args=p.parse_args()
    shared_asset.require(not args.report.exists(),'HOLD_EXISTING_REPORT')
    try:
        result=run(args)
    except Exception as exc:
        shared_asset.write_new(args.report,dict(status='HOLD',reason=str(exc)))
        raise
    shared_asset.write_new(args.report,result)
