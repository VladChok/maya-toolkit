"""Faults are applied to temporary file copies or unsaved, isolated Maya state."""
from pathlib import Path
import json
import shutil
from unittest.mock import patch
from maya_toolkit import preserve_scene as scene
from maya_toolkit.mirror_texture_transfer.files import sha256


def verify(cmds,qa,original,pin,seal,host):
    src=scene.original(original,pin)
    result={}

    def rejects(name,action,expected):
        try:
            action()
        except (ValueError,RuntimeError,OSError) as exc:
            if expected not in str(exc):
                raise AssertionError((name,str(exc))) from exc
            result[name]={'status':'PASS','diagnostic':expected}
        else:
            raise AssertionError('unexpected success: '+name)

    def snap():
        return scene.validate(original,src)
    # Restore after each fault, then validate the positive control again.
    for dest,source,replacement in (
            ('PbrSurface.specularRoughness','PbrMR.outColorG','PbrMR.outColorB'),
            ('PbrTwice.input1','PbrNormal.outColor','PbrBase.outColor'),
            ('PbrSurface.normalCamera','PbrWorld.outValue',None)):
        cmds.disconnectAttr(source,dest)
        if replacement: cmds.connectAttr(replacement,dest)
        try:
            rejects('wrong_edge_'+dest,snap,'HOLD_PBR_EDGE')
        finally:
            if replacement: cmds.disconnectAttr(replacement,dest)
            cmds.connectAttr(source,dest)
        snap()
    cmds.setAttr('PbrBase.colorSpace','Raw',type='string')
    rejects('wrong_color_space',snap,'HOLD_PBR_BINDING')
    cmds.setAttr('PbrBase.colorSpace','sRGB',type='string')
    shape='|'+src['name']+'|'+src['name']+'Shape'
    cmds.sets(shape+'.f[1]',edit=True,forceElement='initialShadingGroup')
    rejects('face_assignment',snap,'HOLD_FACE_MATERIAL')
    cmds.sets(shape,edit=True,forceElement='PbrSG')
    cmds.move(1,0,0,'|'+src['name'],relative=True,worldSpace=True)
    rejects('world_space_move',snap,'HOLD_WORLD_GEOMETRY')
    cmds.move(-1,0,0,'|'+src['name'],relative=True,worldSpace=True)
    snap()
    rejects('existing_target',lambda:scene.build(original,None,None,None,None,None,qa,host),'HOLD_EXISTING_PACKAGE')
    rejects('package_inside_receiver',lambda:scene.build(qa/'imports'/'unsafe',None,None,None,None,None,qa,host),'HOLD_PACKAGE_LOCATION')
    rejects('open_canonical_binary',lambda:scene.open_verified(original/scene.SCENE,original/scene.SCENE,seal,qa),'HOLD_READER_REQUIRES_COPY')
    rejects('foreign_profile',lambda:scene.native.qa_host(qa/'workspace',host),'HOLD_WORKING_MAYA')
    clone=qa/'workspace'/'copy'
    shutil.copytree(original,clone)
    for name,relative,missing,reason in (
        ('raw_source','Source.glb',False,'HOLD_SOURCE_DIGEST'),
        ('changed_png','textures/'+src['roles']['baseColor']+'.png',False,'HOLD_TEXTURE_DIGEST'),
        ('missing_png','textures/'+src['roles']['normal']+'.png',True,'HOLD_ARTIFACT_PATH'),
        ('stale_receipt','Receipt.json',False,'JSON input changed'),
        ('changed_stage','Preserve_Stage.json',False,'JSON input changed'),
        ('changed_binary',scene.SCENE,False,'HOLD_PRESERVE_BINARY'),
        ('partial_package',scene.SEAL,True,'HOLD_ARTIFACT_PATH')):
        target=clone/relative
        target.unlink()
        if not missing: target.write_bytes(b'tampered')
        try:
            rejects(name,lambda:scene.custody(clone,seal),reason)
        finally:
            shutil.copyfile(original/relative,target)
    target=qa/'workspace'/'crash-output'
    def inject(pending,*args):
        pending.mkdir()
        (pending/scene.SCENE).write_bytes(b'incomplete')
        raise RuntimeError('injected before seal')
    with patch.object(scene,'_build',side_effect=inject):
        rejects('interrupted_publication',lambda:scene.build(target,None,None,None,None,None,qa,host),'injected before seal')
    assert not target.exists() and not list(target.parent.glob('.preserve-pending-*'))
    scene.custody(original,seal)
    assert sha256(original/'Source.glb')==pin
    return dict(cases=result,original_verified=True,published_partial=False)
