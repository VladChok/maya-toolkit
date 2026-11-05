"""Trusted local dispatch in mayapy, independent QA process for every phase."""
from pathlib import Path
import os
import shutil
import sys
from types import SimpleNamespace
from .. import clean_handoff as native, portable_clean as package
from ..mirror_texture_transfer.files import read_bound_json, sha256
from ..shared_asset import require, write_new


def execute(cmds,phase,a,out,qa,host):
    if phase=='project-diagnostic':
        from .diagnostic_maya import diagnose
        return diagnose(cmds,a,out,host)
    if phase=='project-reopen':
        from .material_scene import reopen
        return reopen(cmds,Path(a['package']),a['seal'],a['source_sha256'],qa,host)
    if phase=='received':
        from mesh_scout_forge import resolve_received_glb
        path=resolve_received_glb(Path(a['root']),a['job_id'],a['receipt_pin'],a['source_pin'])
        return dict(source=str(path),source_sha256=a['source_pin'],receipt_sha256=a['receipt_pin'])
    if phase=='pack-gltf':
        from mesh_scout_forge import pack_local_gltf
        return pack_local_gltf(Path(a['source']),out/'source.glb')
    if phase=='save-review':
        from ..forge_validation import save_review
        return save_review(Path(a['package']),a['seal'],a['kind'],qa,out/'Review.mb')
    if phase=='verify-review':
        from ..forge_validation import verify_review
        return verify_review(Path(a['package']),a['seal'],a['kind'],qa,Path(a['model']),a['model_pin'])
    if phase.startswith('import-'):
        source=Path(a['source'])
        pin=a['source_sha256']
        if phase=='import-clean':
            from mesh_scout_forge import build_clean
            folder=out/'import'
            build_clean(source,pin,folder,qa,host)
            meta=read_bound_json(folder/'Import.json',sha256(folder/'Import.json'))
            require(meta['contract_sha256']==sha256(folder/'package'/package.SEAL),'HOLD_IMPORT_SEAL')
            return meta
        from preserve_asset_pilot import build
        from mesh_scout_forge import preflight
        preflight(source,pin,'PRESERVE_VERIFIED')
        folder=out/'import'
        folder.mkdir()
        return build(SimpleNamespace(source=source,source_sha256=pin,qa_root=qa,package=folder/'package',
                                     blender_sha256=host['blender_sha256']),host)
    if phase=='reopen-repair':
        from ..forge_validation import reopen_repair
        return reopen_repair(Path(a['package']),a['seal'],qa)
    if phase=='validate':
        from ..forge_validation import validate_repair
        return validate_repair(Path(a['package']),a['seal'],Path(a['execution']),a['report_pin'],a['approve'],out,qa)
    from ..agent_inspector.worker import run
    if phase=='squid':
        from ..agent_inspector.squid_recipe import FBX
        model=Path(a['source'])
        require(sha256(model)==FBX,'HOLD_UNREVIEWED_FBX')
        seal=None
    else:
        model=Path(a['package'])/package.SCENE
        seal=a['seal']
        record,_=package.custody(model.parent,seal)
        if phase=='open':
            staged=qa/'workspace'/'read.mb'
            package.copy_checked(model,staged,record['scene_sha256'])
            proof=package.open_verified(model,staged,seal,qa)
            if record['schema']=='mesh-scout-preserve-verified/1':
                from preserve_arnold_acceptance import verify
                from ..preserve_scene import original
                proof['arnold']=verify(cmds,qa,model.parent,original(model.parent,record['source_sha256']))
            else:
                from ..forge_validation import _source_check
                proof['source_equivalence']=_source_check(cmds,model.parent,record,package.snapshot(model.parent))
            return proof
    require(phase in ('inspect','plan','apply','squid'),'HOLD_UNREGISTERED_PHASE')
    opts=SimpleNamespace(model=model,output=out/'agent',portable_contract_sha256=seal,clean_contract_sha256=None,
        qa_root=qa if seal else None,source=None,target=None,texture=None,history=None,asset_profile=None,
        approve_plan=a.get('approve'),apply=phase=='apply',dry_run=phase=='plan',general_repair=phase in ('plan','apply'),
        visual_capture=phase in ('inspect','squid'),pivot_strategy=a.get('strategy','keep'))
    result=run(opts)
    require(result['originals_unchanged'] and result['inputs']['model']==sha256(model),'HOLD_SOURCE_CHANGED')
    if phase=='apply':
        require(result['status']=='TECHNICALLY_VERIFIED' and result['plan']['id']==a['approve']
                and result['technical_validation']=='VERIFIED_THIS_RUN','HOLD_REPAIR_EXECUTION')
    elif phase=='plan':
        require(result['status'] in ('INSPECTION_ONLY','DRY_RUN'), 'HOLD_PLAN_'+result['status'])
    else:
        require(result['status']=='INSPECTION_ONLY','HOLD_CAPTURE_'+result['status']+' '+
                result.get('failure',{}).get('message',''))
    return dict(status=result['status'],pid=os.getpid(),report_sha256=sha256(opts.output/'Agent_Report.json'))


def main():
    request=read_bound_json(Path(sys.argv[1]),sys.argv[2])
    qa,out=map(Path,(request['qa'],request['out']))
    host,phase=request['host'],request['phase']
    native.qa_host(qa,host,initialized=False)
    import maya.standalone
    maya.standalone.initialize(name='python')
    try:
        import maya.cmds as cmds
        cmds.workspace(str(qa/'workspace'),openWorkspace=True)
        native.qa_host(qa,host)
        data=execute(cmds,phase,request['args'],out,qa,host)
        write_new(out/'result.json',dict(phase=phase,status='OK',pid=os.getpid(),data=data))
    except Exception as exc:
        write_new(out/'result.json',dict(phase=phase,status='HOLD',error=str(exc)))
        raise
    finally:
        maya.standalone.uninitialize()


if __name__=='__main__':
    main()
