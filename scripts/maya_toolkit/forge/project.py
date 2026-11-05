"""Project-facing read-only FORGE entry point. Rebind all success claims to the operator's local job."""
import json
from pathlib import Path
import re
import subprocess
import sys

from ..mirror_texture_transfer.files import read_bound_json, sha256
from ..shared_asset import artifact, require
from ..visual_inspector.analysis import open_package
from . import pipeline, store
from . import project_material
from .host import Host


def reopen(host,job,folder,record):
    """Only open bytes attested by the producer of this diagnostic, in a fresh QA process."""
    seal=record['material_seal']
    contract=read_bound_json(artifact(folder,'Contract.json'),seal)
    original=record['source_sha256']
    pin=record['project_material']['image_sha256']
    require(sha256(artifact(folder,'Source.glb'))==original and sha256(artifact(folder,'BaseColor.png'))==pin,
            'HOLD_DIAGNOSTIC_PACKAGE_SOURCE')
    attempt=pipeline.attempt(job,'validation')
    proof=host.run('project-reopen',dict(package=str(folder),seal=seal,source_sha256=original),attempt)
    require(proof['status']=='VERIFIED_THIS_PROCESS' and proof['contract_sha256']==seal
            and proof['source_sha256']==original and proof['image_sha256']==pin
            and proof['scene_sha256']==sha256(artifact(folder,'Scene.mb'))
            and proof['producer_pid']==contract['producer_pid'] and proof['producer_pid']!=proof['reader_pid']
            and proof['binding']==record['project_material'], 'HOLD_DIAGNOSTIC_SCENE_READBACK')
    return proof,attempt/'result.json'


def verify_copy(host,key,folder):
    job,_=store.lookup(host.jobs,key)
    with store.writer(job):
        _,state=store.lookup(host.jobs,key)
        require(state['status']=='DIAGNOSTIC_VERIFIED' and state['host_config_sha256']==host.config_sha
                and state['profile']=='INSPECT_ONLY' and 'material_scene' in state['pins'],'HOLD_DIAGNOSTIC_JOB')
        store.check(job,state)
        folder=store.local(folder)
        require(store.inventory(folder)==state['pins']['material_scene'],'HOLD_CHANGED_DIAGNOSTIC_SCENE')
        record=read_bound_json(artifact(job,state['artifacts']['diagnostic']),state['pins']['diagnostic'])
        proof,_=reopen(host,job,folder,record)
        require(store.inventory(folder)==state['pins']['material_scene'],'HOLD_CHANGED_DIAGNOSTIC_SCENE')
        return proof


def prepare(host, job, state):
    store.check(job,state)
    require(state['profile']=='INSPECT_ONLY' and state['source_kind']=='glb'
            and state['requested_pin']==state['source_sha256'],'HOLD_DIAGNOSTIC_INPUT')
    out=pipeline.attempt(job,'inspection')
    record=host.run('project-diagnostic',dict(source=str(job/state['artifacts']['source']),
                    source_sha256=state['source_sha256'], sid_head=state.get('sid_head', False)),out)
    report=out/'agent'/'Agent_Report.json'
    visual=out/'agent'/'Visual'
    attestation=read_bound_json(report,record['report_sha256'])
    package,images=open_package(visual,project_diagnostic=True)
    converted=artifact(out,'convert/import.fbx')
    conversion=artifact(out,'convert/material_manifest.json')
    manifest=read_bound_json(conversion,record['conversion_sha256'])
    require(manifest.get('format')=='maya-fbx-bridge-v2' and manifest['source_sha256']==state['requested_pin']
            and manifest['generated_fbx']==converted.name and len(manifest['images'])==int('texture' in record['source']),
            'HOLD_DIAGNOSTIC_CONVERSION_BINDING')
    texture=None
    if 'texture' in record['source']:
        texture,_=project_material.converted_texture(conversion.parent,manifest,record['source'])
        require(record['project_material']==attestation.get('project_material')
                and sha256(texture)==attestation['inputs']['project_basecolor'], 'HOLD_PROJECT_REPORT_MATERIAL')
        project_material.check_capture(record['source'],record['project_material'],package)
    require(record['schema']=='forge-project-diagnostic/1' and record['status']=='DIAGNOSTIC_VERIFIED'
            and record['source_sha256']==state['requested_pin'] and record['actions']==[]
            and record['eligible_repairs']==[] and record['asset_acceptance']=='NOT_VERIFIED'
            and record['converted_fbx_sha256']==sha256(converted)==attestation['inputs']['model']==package['inputs']['model']
            and attestation['inputs']['project_source']==package['inputs']['project_source']==state['requested_pin']
            and attestation['tool_id']=='MAYA-026' and attestation['status']=='INSPECTION_ONLY' and not attestation['actions']
            and record['package_id']==package['package_id']==attestation['visual_package']['package_id']
            and len(images)==record['images']==30+int(record['source']['uv0'])
            and record['unavailable']==package.get('project_profile',{}).get('unavailable',{})
            and record['comparison']['uv']==('VERIFIED_CORNERS' if record['source']['uv0'] else 'ABSENT_IN_SOURCE_AND_MAYA')
            and package.get('project_profile',{}).get('source_sha256',state['requested_pin'])==state['requested_pin']
            and record['manifest_sha256']==sha256(visual/'Package.json'),
            'HOLD_DIAGNOSTIC_PROOF')
    if state.get('sid_head'):
        from .sid_head import verify_proof
        color_dir = out/'Vertex_Color'
        verify_proof(record, attestation, package, color_dir)
        store.pin(job, state, 'vertex_color', color_dir)
    proof=out/'Project_Diagnostic.json'
    store.save(proof,record)
    for key,path in [('converted_fbx',converted),('conversion',conversion),
                     ('diagnostic',proof),('inspection',report),('visual',visual)]:
        store.pin(job,state,key,path)
    if texture:
        require(record['material_seal']==attestation['material_seal'], 'HOLD_DIAGNOSTIC_SEAL')
        packaged=out/'material-scene'
        relocated=pipeline.attempt(job,'validation')
        pins=store.inventory(packaged)
        require(set(pins)=={'Source.glb','BaseColor.png','Contract.json','Scene.mb'} and
                pins['Contract.json']==record['material_seal'],'HOLD_DIAGNOSTIC_SCENE_INVENTORY')
        pipeline.copy_tree(packaged,relocated,pins)
        _,readback=reopen(host,job,relocated,record)
        require(store.inventory(relocated)==pins,'HOLD_CHANGED_DIAGNOSTIC_SCENE')
        store.pin(job,state,'material_scene',relocated)
        store.pin(job,state,'material_readback',readback)
        store.pin(job,state,'basecolor',texture)
    state['gates'].update(G3='PASS',G4='PASS',G5='NOT_APPLICABLE',G6='NOT_APPLICABLE')
    store.check(job,state)
    store.stage(job,state,'DIAGNOSTIC_VERIFIED')


def evidence(host, job_id, source, source_sha256):
    job,state=store.lookup(host.jobs,job_id)
    with store.writer(job):
        _,state=store.lookup(host.jobs,job_id)
        require(state['status']=='DIAGNOSTIC_VERIFIED' and state['profile']=='INSPECT_ONLY'
                and state['host_config_sha256']==host.config_sha and store.local(source)==store.local(state['source'])
                and state['source_sha256']==source_sha256==state['requested_pin'], 'HOLD_PROJECT_JOB')
        store.check(job,state)
        diagnostic=artifact(job,state['artifacts']['diagnostic'])
        record=read_bound_json(diagnostic,state['pins']['diagnostic'])
        inspection=artifact(job,state['artifacts']['inspection'])
        report=read_bound_json(inspection,record['report_sha256'])
        visual=store.local(job/state['artifacts']['visual'])
        package,images=open_package(visual,project_diagnostic=True)
        require(record['source_sha256']==source_sha256 and len(images)==record['images']==30+int(record['source']['uv0'])
                and report['inputs']['project_source']==package['inputs']['project_source']==source_sha256
                and record['package_id']==report['visual_package']['package_id']==package['package_id']
                and record['converted_fbx_sha256']==report['inputs']['model']==package['inputs']['model']
                and record['manifest_sha256']==sha256(visual/'Package.json'),'HOLD_PROJECT_DIAGNOSTIC')
        extra={}
        if state.get('sid_head'):
            from .sid_head import verify_proof
            color_dir = store.local(job/state['artifacts']['vertex_color'])
            verify_proof(record, report, package, color_dir)
            extra['vertex_color'] = str(color_dir)
        if 'texture' in record['source']:
            project_material.check_capture(record['source'],record['project_material'],package)
            color=artifact(job,state['artifacts']['basecolor'])
            require(sha256(color)==report['inputs']['project_basecolor']==record['project_material']['image_sha256']
                    and report.get('project_material')==record['project_material'],'HOLD_PROJECT_REPORT_MATERIAL')
            extra.update(basecolor=str(color), basecolor_sha256=sha256(color), project_material=record['project_material'])
            native=artifact(job,state['artifacts']['material_readback'])
            reader=read_bound_json(native,state['pins']['material_readback'])['data']
            require(reader['contract_sha256']==record['material_seal']==state['pins']['material_scene']['Contract.json']
                    and reader['source_sha256']==source_sha256 and reader['binding']==record['project_material'],
                    'HOLD_DIAGNOSTIC_SCENE_BINDING')
            extra.update(material_scene=str(job/state['artifacts']['material_scene']),
                         material_seal=record['material_seal'],material_readback=str(native))
        return dict(status=state['status'],job_id=job_id,source_sha256=source_sha256,**extra,
                    inspection=str(inspection),inspection_sha256=state['pins']['inspection'],visual=str(visual),
                    diagnostic=str(diagnostic),diagnostic_sha256=state['pins']['diagnostic'],
                    manifest_sha256=record['manifest_sha256'], package_id=package['package_id'],
                    images=len(images),unavailable=record['unavailable'],eligible_repairs=[],asset_acceptance='NOT_VERIFIED')


def inspect_asset(source, source_sha256, config, *, config_sha256=None, sid_head=False):
    """Run the public CLI and independently validate its committed diagnostic before returning paths."""
    source=store.local(source)
    require(not store.local(config).is_relative_to(source.parent),'HOLD_HOST_IN_SOURCE')
    host=Host(config,expected_sha=config_sha256)
    require(re.fullmatch('[0-9a-f]{64}',source_sha256) and sha256(source)==source_sha256,'HOLD_SOURCE_DIGEST')
    result=subprocess.run([sys.executable,'-m','maya_toolkit.forge','--config',str(host.config_path),'--config-sha256',host.config_sha,
                           'diagnose',str(source),'--source-sha256',source_sha256]+(['--sid-head'] if sid_head else []),
                          cwd=host.scripts,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=990)
    try:
        reply=json.loads(result.stdout or result.stderr)
    except (ValueError,UnicodeError) as exc:
        raise ValueError('HOLD_FORGE_NO_RECEIPT') from exc
    require(result.returncode==0 and reply.get('status')=='DIAGNOSTIC_VERIFIED',
            str(reply.get('reason') or 'HOLD_FORGE_DIAGNOSTIC')+' job='+str(reply.get('job_id')))
    require(sha256(host.config_path)==host.config_sha,'HOLD_CHANGED_HOST_CONFIG')
    return evidence(host,reply['job_id'],source,source_sha256)
