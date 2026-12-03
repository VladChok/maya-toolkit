"""Drive the publicly registered V1 fixture through separate read and model grants."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p031.reconciliation import digest
from maya_toolkit.code_mode.p039.client import CodexClient, CODEX, CODEX_SHA
from maya_toolkit.code_mode.v1.client import SessionClient
from maya_toolkit.code_mode.v1.install import save_new
from maya_toolkit.code_mode.v1.mcp import DEFINITIONS
from maya_toolkit.code_mode.v1.operator import submit


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def wait_file(path, seconds=90):
    end = time.monotonic()+seconds
    while not path.is_file():
        if path.name=='p04-port.json' and (path.parent/'launch.json').is_file():
            raise RuntimeError('HOST_CLOSED_BEFORE_READY')
        if time.monotonic()>=end:
            raise RuntimeError('FILE_DEADLINE_'+path.name)
        time.sleep(.2)
    return path


def load(path):
    return json.loads(path.read_bytes())


def check_closure(folder):
    launch = load(wait_file(folder/'launch.json',70))
    check(launch['status']=='PASS' and all(launch[k] for k in
          ('child_gone','pins_preserved','peers_preserved','peer_listeners_preserved')), 'HOST_SHUTDOWN')
    before,after = [load(folder/n) for n in ('preservation-before.json','preservation-after.json')]
    h = digest(before)
    check(h==digest(after), 'UNDO_SNAPSHOT_MISMATCH')
    info = load(folder/'ui-result.json')
    check(info['maya_api']==20260300 and info['autonomous_timer'] and info['manual_callback_calls']==0,'NATIVE_TIMER')
    check(not (folder/'codex-grant.private').exists(), 'GRANT_NOT_RELEASED')
    return dict(snapshot_sha256=h, maya_api=info['maya_api'], launch=launch['status'],
                peers_preserved=True, installed_pins_preserved=True)


def accept(folder, *, build=(CODEX, CODEX_SHA)):
    wait_file(folder/'p04-port.json')
    release = folder/'profile/forge-v1/releases/1.0.0'
    entry = release/'scripts/maya_toolkit/code_mode/v1/mcp.py'
    fixture_files = {n:hashlib.sha256((folder/n).read_bytes()).hexdigest()
                     for n in ('fixture-main.ma','fixture-reference.ma','texture.ppm')}
    log, observations = [], {}
    client = None
    def op(name):
        check(submit(folder,name)['state']=='DONE', 'OWNER_'+name)
    def rpc(name, **args):
        if name not in ('health','disconnect','status'):
            args['request_id']=str(uuid.uuid4())
        t = time.monotonic()
        value = json.loads(client.call(dict(name='forge_'+name,arguments=args)))
        log.append(dict(tool=name,arguments=args,reply=value,ms=round((time.monotonic()-t)*1000,2)))
        if name not in ('health','disconnect'):
            check(value.get('state')=='COMPLETED','INCOMPLETE_'+name)
        return value
    def edit(spec):
        dry = rpc('preview',edit=spec)
        check(dry['result']['dry_run'] and dry['result']['edit']==spec,'PREVIEW_MISMATCH')
        applied = rpc('apply',preview=dry['request_id'])
        check(applied['result']['verified'] and applied['preservation']=='SCOPED_DELTA','READBACK')
        return applied
    try:
        check(not (folder/'codex-grant.private').exists(),'HOST_HAS_PREEXISTING_GRANT')
        op('grant-inspect')
        reader = SessionClient(folder)
        read_health = reader.health()
        check(read_health['operations']==['scene.inspect'],'READ_SCOPE')
        baseline = reader.action('scene.inspect',dict(section='summary',offset=0,limit=1),str(uuid.uuid4()))
        check(baseline['state']=='COMPLETED','INITIAL_SCENE')
        request = reader.stored(baseline['request_id'])
        reconnected = SessionClient(folder)
        check(reconnected.action(request['operation'],request['arguments'],request['request_id'])==baseline,
              'RECONNECT_RECEIPT_CHANGED')
        denials = {}
        try:
            reconnected.action(request['operation'],dict(request['arguments'],limit=2),request['request_id'])
        except Denied as exc:
            check(str(exc)=='REQUEST_ID_COLLISION','WRONG_ID_DENIAL')
            denials['changed_arguments_same_id']=str(exc)
        else:
            raise RuntimeError('CONFLICTING_ID_ACCEPTED')
        for operation in ('model.preview','geometry.bevel'):
            trial = dict(request,request_id=str(uuid.uuid4()),operation=operation,
                         arguments=dict(kind='primitive.create',shape='cube',name='Forge_ScopeTest'))
            try:
                reader.wire('submit',trial)
            except Fault as exc:
                check(str(exc)=='HOLD_CAPABILITY','WRONG_SCOPE_DENIAL')
                denials[operation]=str(exc)
            else:
                raise RuntimeError('UNAUTHORIZED_OPERATION_ACCEPTED')
        op('revoke')
        try:
            reader.health()
        except Fault as exc:
            check(str(exc)=='HOLD_AUTH','REVOCATION')
        else:
            raise RuntimeError('OLD_GRANT_ACTIVE')
        op('grant-model')
        client = CodexClient(folder,entry,build=build)
        inventory = client.connect(folder,DEFINITIONS)
        check({t['name'] for t in inventory}==set(DEFINITIONS),'UNEXPECTED_CODEX_CATALOG')
        health = rpc('health')
        check(health['scope']=='DISPOSABLE_SCENE' and not health['held']
              and set(health['operations'])=={'scene.inspect','model.preview','model.apply','object.validate'},
              'MODEL_GRANT')
        check(read_health['client_id']!=health['client_id'] and read_health['context']==health['context'],
              'SCENE_BINDING')
        def summary():
            return rpc('inspect',section='summary',offset=0,limit=1)['result']
        before = summary()
        check(before==baseline['result'],'BASELINE_DRIFT')
        first = None
        for shape,name,xyz,uv,faces in (('cube','Forge_OwnerCube',[2,0,0],[.25,-.125],6),
                                         ('plane','Forge_OwnerPlane',[-2,0,1],[-.125,.25],1)):
            created = edit(dict(kind='primitive.create',shape=shape,name=name))
            first = first or created
            obj = created['result']['object']
            old = created['result']['observed']
            edit(dict(kind='transform.set',object=obj,xyz=xyz))
            edit(dict(kind='material.assign',object=obj,group='fixture'))
            edit(dict(kind='uv.translate',object=obj,duv=uv))
            readback = rpc('validate',object=obj)['result']
            check(readback['object']==obj and readback['name']==name and readback['xyz']==xyz
                  and readback['groups']==['P032_SG'] and readback['assigned_faces']==faces
                  and readback['faces']==faces and not readback['findings'], 'OBJECT_VALIDATION')
            check(all(abs(a+d-b)<1e-6 for u,v,d in zip(old['uv_bounds'],readback['uv_bounds'],uv)
                      for a,b in zip(u,v)), 'UV_READBACK')
            observations[name]=readback
        after = summary()
        check(after['polygons']-before['polygons']==7 and after['vertices']-before['vertices']==12,
              'GEOMETRY_DELTA')
        first_home = client.home
        client.close()
        client = None
        first_home.rename(folder/'codex-profile-first')
        client = CodexClient(folder,entry,build=build)
        second_inventory = client.connect(folder,DEFINITIONS)
        check({t['name'] for t in second_inventory}==set(DEFINITIONS),'RECONNECT_CATALOG')
        check(rpc('health')['client_id']==health['client_id'],'RECONNECT_CLIENT_CHANGED')
        check(rpc('status',request_id=first['request_id'])==first,'ORIGINAL_RECEIPT')
        check(rpc('disconnect')['disconnected'],'DISCONNECT')
        report = dict(phase='OWNER_ACCEPTANCE',model_turns=0,codex=client.version,codex_sha256=client.binary_sha256,
                      live_controls=dict(reconnected_request=baseline['request_id'],codex_processes=2,
                                         reconnected_codex_receipt=first['request_id'],denied=denials,
                                         revoked_client='HOLD_AUTH'),
                      tools=sorted(t['name'] for t in inventory),observations=observations,
                      first_grant=read_health['operations'],model_grant=health['operations'],calls=len(log))
    finally:
        try:
            if client:
                client.close()
        finally:
            save_new(folder/'owner-codex-calls.json',log)
            op('stop')
    report.update(check_closure(folder))
    check(all(hashlib.sha256((folder/n).read_bytes()).hexdigest()==h for n,h in fixture_files.items()),'FIXTURE_DRIFT')
    report.update(status='PASS',original_files=fixture_files)
    save_new(folder/'owner-acceptance.json',report)
    print(json.dumps(dict(status='PASS',calls=len(log),snapshot=report['snapshot_sha256'])))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('session',type=Path)
    accept(parser.parse_args().session.resolve())
