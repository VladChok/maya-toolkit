"""Stage transitions for a single locked job. All callable selection lives in code."""
from pathlib import Path
import re
import shutil
from uuid import uuid4

from .. import portable_clean
from ..agent_inspector.policy import registry
from ..asset_paths import local_file_path
from ..mirror_texture_transfer.files import sha256, read_bound_json
from ..shared_asset import artifact, require
from ..visual_inspector.analysis import open_package
from . import store


def copy_tree(src,dest,pins):
    dest.mkdir()
    for rel,dig in pins.items():
        original=artifact(src,rel)
        target=store.local(dest/rel)
        require(target.is_relative_to(dest),'HOLD_ARTIFACT_PATH')
        target.parent.mkdir(exist_ok=True,parents=True)
        portable_clean.copy_checked(original,target,dig)
    require(store.inventory(dest)==pins,'HOLD_CHANGED_COPY')


def intake(job,state,seal,host=None):
    src=store.local(state['source'])
    require(src.is_file() and not src.is_relative_to(job.parent),'HOLD_INPUT_LOCATION')
    if src.suffix.lower()=='.mb':
        require(src.name==portable_clean.SCENE and seal and re.fullmatch('[0-9a-f]{64}',seal),'HOLD_INDEPENDENT_SEAL_REQUIRED')
        require(not job.parent.is_relative_to(src.parent),'HOLD_OVERLAPPING_ROOTS')
        record=read_bound_json(artifact(src.parent,portable_clean.SEAL),seal)
        preserve=state['profile']=='PRESERVE_VERIFIED'
        schema='mesh-scout-preserve-verified/1' if preserve else portable_clean.SCHEMA
        require(record.get('schema')==schema,'HOLD_EXPLICIT_PROFILE_REQUIRED')
        pins=store.inventory(src.parent)
        names={portable_clean.SCENE,portable_clean.SEAL}
        if preserve:
            names.update(('Source.glb','Receipt.json','Converter.fbx','Material.json','Preserve_Stage.json'))
            # Read only role digests from the externally pinned operator record.
            # The reader also re-derives them from Source.glb before opening MB.
            roles=record['baseline']['material']['slots']
            require(set(roles)=={'baseColor','normal','metallicRoughness'},'HOLD_PBR_SLOTS')
            names.update(portable_clean.image_name(role['sha256']) for role in roles.values())
        else:
            names.update('provenance/'+n for n in portable_clean.SOURCES)
            names.update(rel for rel,_ in portable_clean.bindings(record['baseline']).values())
        require(names==pins.keys(),'HOLD_UNDECLARED_DEPENDENCY')
        folder=job/'inputs'/'package'
        copy_tree(src.parent,folder,pins)
        state.update(source_kind='sealed_scene',originals=pins,seal=seal)
        store.pin(job,state,'package',folder)
    elif src.suffix.lower()=='.gltf':
        require(not seal and host is not None,'HOLD_GLTF_ROUTE')
        out=attempt(job,'provenance')
        derived=host.run('pack-gltf',dict(source=str(src)),out)
        originals=derived['files']
        require(src.name in originals,'HOLD_GLTF_SOURCE')
        raw=job/'inputs'/'original'
        copy_tree(src.parent,raw,originals)
        path=job/'inputs'/'source.glb'
        portable_clean.copy_checked(artifact(out,'source.glb'),path,derived['glb_sha256'])
        state.update(source_kind='gltf',originals=originals,source_sha256=derived['glb_sha256'])
        store.pin(job,state,'source',path)
        store.pin(job,state,'original_bundle',raw)
        store.pin(job,state,'packing',out/'result.json')
    else:
        require(not seal,'HOLD_UNEXPECTED_SEAL')
        require(0<src.stat().st_size<=64*1024*1024,'HOLD_INPUT_SIZE')
        suffix=src.suffix.lower()
        require(suffix in ('.glb','.fbx','.gltf'),'HOLD_UNSUPPORTED_FORMAT')
        pin=sha256(src)
        if state['profile']=='INSPECT_ONLY':
            require(pin==state.get('requested_pin'),'HOLD_SOURCE_DIGEST')
        if 'receiver' in state:
            require(pin==state['receiver']['source_sha256'],'HOLD_RECEIVER_SOURCE')
        staged=job/'inputs'/('source'+suffix)
        portable_clean.copy_checked(src,staged,pin)
        state.update(source_kind=suffix[1:],originals={src.name:pin},source_sha256=pin)
        if 'receiver' in state:
            state['originals']['receipt.json']=state['receiver']['receipt_sha256']
        store.pin(job,state,'source',staged)
    if state.get('sid_head'):
        from .sid_head import stage_provenance
        stage_provenance(src, job, state)
    state['gates']['G1']='PASS'
    store.stage(job,state,'STAGED')


def attempt(job,area):
    return job/area/uuid4().hex


def checkpoint(job,state):
    store.check(job,state)
    store.save(job/'state.json',state)


def options(job,state):
    args=dict(package=str(artifact(job,state['artifacts']['package']+'/'+portable_clean.SCENE).parent),
              seal=state['seal'],strategy=state['strategy'])
    return args


def capture(host,job,state,args,phase='inspect'):
    out=attempt(job,'inspection')
    response=host.run(phase,args,out)
    report=read_bound_json(out/'agent/Agent_Report.json',response['report_sha256'])
    raw=out/'agent'/'Visual'
    package,images=open_package(raw)
    expected_model=sha256(Path(args['source'])) if phase=='squid' else sha256(Path(args['package'])/portable_clean.SCENE)
    require(len(images)==31 and package['inputs']['model']==expected_model and
            report['visual_package']['package_id']==package['package_id'],'HOLD_CAPTURE_BINDING')
    visible=attempt(job,'visual')
    copy_tree(raw,visible,store.inventory(raw))
    store.pin(job,state,'visual',visible)
    store.pin(job,state,'inspection',out/'agent/Agent_Report.json')
    state['gates'].update(G3='PASS',G4='PASS')
    checkpoint(job,state)


def prepare(host,job,state):
    store.check(job,state)
    kind=state['source_kind']
    if kind=='fbx':
        from ..agent_inspector.squid_recipe import FBX
        require(state['source_sha256']==FBX and state['profile']=='CLEAN_STRICT','HOLD_UNREVIEWED_FBX_DEPENDENCIES')
        if 'visual' not in state['artifacts']:
            capture(host,job,state,dict(source=str(job/state['artifacts']['source'])),'squid')
        raise ValueError('HOLD_FBX_SOURCE_MATERIAL_EQUIVALENCE_UNVERIFIED')
    preserve=state['profile']=='PRESERVE_VERIFIED'
    if 'package' not in state['artifacts']:
        out=attempt(job,'provenance')
        result=host.run('import-preserve' if preserve else 'import-clean',
                        dict(source=str(job/state['artifacts']['source']),source_sha256=state['source_sha256']),out)
        folder=out/'import'/'package'
        state['seal']=result['contract_sha256']
        require(sha256(artifact(folder,portable_clean.SEAL))==state['seal'],'HOLD_IMPORT_SEAL')
        store.pin(job,state,'package',folder)
        store.pin(job,state,'import',out/'result.json')
        checkpoint(job,state)
    args=options(job,state)
    if 'readback' not in state['artifacts']:
        out=attempt(job,'validation')
        opened=host.run('open',args,out)
        require(opened['status']=='VERIFIED_THIS_PROCESS' and opened['contract_sha256']==state['seal'],
                'HOLD_OPEN_PROOF')
        if preserve:
            require(opened['arnold']['status']=='VERIFIED_TRANSLATED_GRAPH','HOLD_PBR_PROOF')
        store.pin(job,state,'readback',out/'result.json')
        state['gates']['G2']='PASS'
        checkpoint(job,state)
    if 'inspection' not in state['artifacts']:
        capture(host,job,state,args)
    if preserve:
        state['gates'].update(G5='NOT_APPLICABLE',G6='NOT_APPLICABLE')
        store.stage(job,state,'READY_TO_EXPORT')
        return
    if 'plan' not in state['artifacts']:
        out=attempt(job,'plans')
        response=host.run('plan',args,out)
        report=read_bound_json(out/'agent/Agent_Report.json',response['report_sha256'])
        plan=report['plan']
        require(plan.get('status') in ('INSPECTION_ONLY','PLANNED') and not plan.get('refusals'),
                'HOLD_PLAN_BLOCKED')
        require(report['inputs']['portable_contract_sha256']==state['seal'] and
                all(tool in registry() for tool in plan['steps']),'HOLD_PLAN_BINDING')
        require(all(op['tool']=='MAYA-027-PIVOT' for op in plan['operations']),'HOLD_UNSUPPORTED_INDEPENDENT_VALIDATOR')
        if plan['operations']:
            require(plan['requires_confirmation'] and plan['status']=='PLANNED','HOLD_PLAN')
        state['approval_digest']=plan['id'] if plan['operations'] else None
        store.pin(job,state,'plan',out/'agent/Agent_Report.json')
        state['gates']['G5']='PASS'
        checkpoint(job,state)
    if state.get('approval_digest'):
        store.stage(job,state,'AWAITING_APPROVAL')
    else:
        state['gates']['G6']='NOT_APPLICABLE'
        store.stage(job,state,'READY_TO_EXPORT')


def repair(host,job,state,approval):
    require(state['profile']=='CLEAN_STRICT' and 'execution' not in state['artifacts'] and state.get('approval_digest') and
            state['status'] in ('AWAITING_APPROVAL','APPLYING','REVIEW_RETRY'),
            'HOLD_REPAIR_NOT_AUTHORIZED')
    store.check(job,state)
    require(approval==state['approval_digest'],'HOLD_STALE_APPROVAL')
    args=options(job,state)
    out=attempt(job,'execution')
    store.stage(job,state,'APPLYING')
    result=host.run('apply',dict(args,approve=approval),out)
    report=read_bound_json(out/'agent/Agent_Report.json',result['report_sha256'])
    approved=store.read(job/state['artifacts']['plan'])['plan']
    require(report['plan']==approved and report['inputs']['portable_contract_sha256']==state['seal']
            and report['verified_outputs'].keys()=={'Repaired.mb'} and report['actions']
            and all(e['verification']=='VERIFIED_THIS_RUN' for e in report['actions']),'HOLD_EXECUTION_BINDING')
    product=artifact(out/'agent','work_products/Repaired.mb')
    require(sha256(product)==report['verified_outputs']['Repaired.mb'],'HOLD_REPAIRED_BYTES')
    store.pin(job,state,'execution',out/'agent/Agent_Report.json')
    store.pin(job,state,'repaired',product)
    state['gates']['G6']='PASS'
    store.stage(job,state,'VALIDATING')
    validate(host,job,state)


def validate(host,job,state):
    store.check(job,state)
    args=options(job,state)
    report=job/state['artifacts']['execution']
    out=attempt(job,'validation')
    proof=host.run('validate',dict(args,execution=str(report.parent),report_pin=sha256(report),
                                   approve=state['approval_digest']),out)
    from ..forge_validation import CONTRACT
    require(proof.get('status')=='SEALED_PENDING_REOPEN' and
            sha256(artifact(out/'package',CONTRACT))==proof['contract_sha256'],'HOLD_CANDIDATE_SEAL')
    state['repaired_seal']=proof['contract_sha256']
    store.pin(job,state,'candidate',out/'package')
    store.pin(job,state,'validation',out/'result.json')
    store.check(job,state)
    store.stage(job,state,'READY_TO_EXPORT')
