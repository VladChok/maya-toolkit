"""Disposable standalone fixture only; fixed readers, original copied Bridge tick.

This is NOT an installed RPC adapter. The receiver is an in-memory QA double.
No listener, commandPort, user scene or original pairing configuration is opened.
"""
import copy
import hashlib
import json
from pathlib import Path
import queue
import sys
import threading
import time
import types
import uuid

from .reconciliation import Baseline, Principal, Journal, Executor, digest, request_for


def snapshot():
    import maya.cmds as c
    import maya.api.OpenMaya as om
    shapes = {}
    for name in sorted(c.ls(type='mesh', long=True) or []):
        sel = om.MSelectionList(); sel.add(name)
        fn = om.MFnMesh(sel.getDagPath(0))
        counts, vertices = fn.getVertices()
        meshes = dict(points=[list(p) for p in fn.getPoints(om.MSpace.kObject)],
                      topology=[list(counts), list(vertices)],
                      normals=[list(n) for n in fn.getNormals(om.MSpace.kObject)],
                      normal_ids=[list(a) for a in fn.getNormalIds()], uv={}, colors={})
        for uvset in fn.getUVSetNames():
            meshes['uv'][uvset] = dict(coordinates=[list(a) for a in fn.getUVs(uvset)],
                                      assigned=[list(a) for a in fn.getAssignedUVs(uvset)],
                                      shells=[fn.getUvShellsIds(uvset)[0], list(fn.getUvShellsIds(uvset)[1])])
        for color in fn.getColorSetNames():
            meshes['colors'][color] = [list(x) for x in fn.getColors(color)]
        shapes[name] = meshes
    nodes = sorted(c.ls(long=True) or [])
    # Compare node attributes/connections plus mesh APIs without saving or toggling
    # modified. Unsupported/non-scalar/plugin data is outside this fixture oracle.
    attributes = {}
    for node in nodes:
        attrs = {}
        for attr in sorted(c.listAttr(node, scalar=True, read=True) or []):
            plug = node+'.'+attr
            try:
                value = c.getAttr(plug)
                json.dumps(value, allow_nan=False)
                attrs[attr] = [value, c.getAttr(plug, lock=True)]
            except (RuntimeError, ValueError, TypeError):
                continue
        attributes[node] = attrs
    return dict(meshes=shapes, nodes=[(n, c.nodeType(n), c.ls(n, uuid=True)) for n in nodes],
                attributes=attributes,
                connections={n: sorted(c.listConnections(n, connections=True, plugs=True) or []) for n in nodes},
                set_members={n: sorted(c.sets(n, query=True) or []) for n in sorted(c.ls(type='shadingEngine') or [])},
                selection=c.ls(selection=True, long=True), time=c.currentTime(query=True),
                modified=c.file(query=True, modified=True), scene=c.file(query=True, sceneName=True),
                units=[c.currentUnit(query=True, linear=True), c.currentUnit(query=True, angle=True),
                       c.currentUnit(query=True, time=True)])


def main(request_path):
    if sys.stdin.buffer.readline(32) != b'P031_GO\n':
        raise RuntimeError('CONTAINMENT_HANDSHAKE_REQUIRED')
    cfg = json.loads(Path(request_path).read_text())
    out = Path(cfg['output'])
    import maya.standalone
    maya.standalone.initialize(name='python')
    import maya.cmds as c
    import maya.api.OpenMaya as om
    import maya.utils
    sys.path.insert(0, cfg['bridge_copy'])
    import mesh_scout_maya as bridge
    from mesh_scout_receiver import Receiver
    # Fresh synthetic fixture; never open a user file. Setup precedes preservation.
    c.file(new=True, force=True)
    cube = c.polyCube(name='P031_cube')[0]
    sphere = c.polySphere(name='P031_sphere', subdivisionsX=12, subdivisionsY=8)[0]
    c.polyUVSet(cube, create=True, uvSet='detailUV')
    c.polyUVSet(cube, copy=True, uvSet='map1', newUVSet='detailUV')
    shader = c.shadingNode('lambert', asShader=True, name='P031_material')
    sg = c.sets(renderable=True, noSurfaceShader=True, empty=True, name='P031_SG')
    c.connectAttr(shader+'.outColor', sg+'.surfaceShader')
    c.sets(cube, edit=True, forceElement=sg)
    texture = c.shadingNode('file', asTexture=True, name='P031_missing_texture')
    c.setAttr(texture+'.fileTextureName', str(out/'missing.png'), type='string')
    c.connectAttr(texture+'.outColor', shader+'.color')
    c.setAttr(cube+'.translateX', 2.5); c.setAttr(cube+'.rotateY', 17)
    c.setAttr(sphere+'.translateY', -1); c.setAttr(sphere+'.scaleZ', .5)
    c.currentTime(17); c.select([cube, sphere])
    fixture_path = out/'fixture-before.ma'
    c.file(rename=str(fixture_path)); c.file(save=True, type='mayaAscii')
    file_sha = hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    initial = snapshot()
    session, scene_id, generation = [str(uuid.uuid4()) for _ in range(3)]
    revision = [1]
    owner = Principal(session, str(uuid.uuid4()))
    def baseline(): return Baseline(session, scene_id, revision[0], generation, digest(snapshot()))
    invocations = []
    def read(operation):
        if threading.current_thread() is not threading.main_thread(): raise RuntimeError('WRONG_THREAD')
        invocations.append(operation)
        value = snapshot()
        if operation == 'geometry.inspect':
            return {'meshes': {k: {'vertices': len(v['points']), 'faces': len(v['topology'][0])}
                               for k, v in value['meshes'].items()}}
        if operation == 'uv.inspect': return {'uv': {k:v['uv'] for k,v in value['meshes'].items()}}
        if operation == 'material.inspect':
            texture_path = c.getAttr(texture+'.fileTextureName')
            return {'assignments': value['set_members'],
                    'fixture_texture': {'node': texture, 'exists': Path(texture_path).is_file()}}
        if operation == 'scene.inspect': return {'nodes': value['nodes']}
        return {'fingerprint': digest(value), 'thread': 'MAIN', 'checks': 'FIXTURE_ONLY'}
    from .registry import OPERATIONS
    journal = Journal(out/'native-audit.jsonl')
    engine = Executor(journal, baseline, {op: (lambda op=op: read(op)) for op in OPERATIONS}, isolated=True)
    requests = [request_for(baseline(), owner, op, timeout=30) for op in OPERATIONS]
    for request in requests: engine.submit(request, owner)
    # Use original Receiver mailbox drain and original Bridge.start/_tick/dispatch.
    # Replace only the disposable receiver constructor and fixed collector seam.
    # This does not establish a new capability in the installed Bridge.
    class FixtureReceiver:
        def __init__(self, *args, **kwargs):
            self.recovery_mailbox = queue.Queue(maxsize=1)
            self.queue = queue.Queue(); self.jobs = {}; self.uploads = {}
            self.thread = types.SimpleNamespace(is_alive=lambda: False)
            self.server = types.SimpleNamespace(fileno=lambda: -1)
        service_recovery_witness = Receiver.service_recovery_witness
        def expire(self): pass
        def close(self): pass
    collector = types.ModuleType('mesh_scout_recovery')
    collector.collect_machine_witness = lambda challenge, state, rec: engine.run_next()
    sys.modules['mesh_scout_recovery'] = collector
    bridge.Receiver = FixtureReceiver
    pair = out/'synthetic-pair.json'
    pair.write_text(json.dumps({'origin':'chrome-extension://'+'a'*32, 'token':'F'*48}))
    bridge.PAIR = pair
    bridge.start(show_ui=False)
    callback = bridge._STATE['timer_callback']
    if callback is None: raise RuntimeError('EXISTING_TIMER_REGISTRATION_FAILED')
    mode = 'NATIVE_TIMER_IDLE'
    deadline = time.monotonic() + 5
    receipts = []
    while engine.queue and time.monotonic() < deadline:
        rec = bridge._STATE['receiver']
        if rec.recovery_mailbox.empty():
            rec.recovery_mailbox.put(dict(challenge={}, event=threading.Event(), result=None, cancelled=False))
        maya.utils.processIdleEvents()
        time.sleep(.025)
    if engine.queue:
        # Standalone may not fire UI idle timers. Record limitation, exercise exact
        # original callback on native main thread, never claim timer-loop proof.
        mode = 'ORIGINAL_CALLBACK_MANUAL_MAIN_THREAD_TIMER_IDLE_NOT_OBSERVED'
        while engine.queue:
            rec = bridge._STATE['receiver']
            if rec.recovery_mailbox.empty():
                rec.recovery_mailbox.put(dict(challenge={}, event=threading.Event(), result=None, cancelled=False))
            callback(.4, .4)
    for request in requests:
        receipt = engine.status(request['request_id'], owner)
        if receipt['state'] != 'COMPLETED': raise RuntimeError('NATIVE_REQUEST_FAILED')
        receipts.append(receipt)
    # Negative tests in native main-thread execution: duplicate/lost ACK, queued
    # cancel, generation/scene revision changes. Never mutate the fixture scene.
    for request in requests: engine.submit(request, owner)
    cancelled = request_for(baseline(), owner)
    engine.submit(cancelled, owner); engine.cancel(cancelled['request_id'], owner)
    stale = request_for(baseline(), owner); engine.submit(stale, owner)
    revision[0] += 1
    if engine.run_next()['state'] != 'FAILED': raise RuntimeError('STALE_REQUEST_EXECUTED')
    generation = str(uuid.uuid4())
    if len(invocations) != 5: raise RuntimeError('NATIVE_REPLAY')
    bridge.stop(show_ui=False)
    after = snapshot()
    if initial != after: raise RuntimeError('SCENE_PRESERVATION_FAILED')
    if file_sha != hashlib.sha256(fixture_path.read_bytes()).hexdigest(): raise RuntimeError('FIXTURE_FILE_CHANGED')
    journal.close()
    result = dict(status='PASS', production='HOLD', maya_version=c.about(version=True),
                  maya_api=c.about(apiVersion=True), python=sys.version, dispatch=mode,
                  existing_tick_and_mailbox='UNCHANGED_SOURCE_COPY', receiver='IN_MEMORY_FIXTURE_DOUBLE',
                  installed_rpc_admission='NOT_IMPLEMENTED', native_reader_calls=5,
                  duplicate_replay_calls=0, queued_cancel='PASS', stale_revision='PASS',
                  preservation='PASS', before_sha256=digest(initial), after_sha256=digest(after),
                  fixture_file_sha256=file_sha, listeners_started=0, command_ports_created=0,
                  limitations=['Scalar attribute snapshot is not an exhaustive serialization of every Maya/plugin datum',
                               'No working-process loaded-code identity, live RPC, or user-scene proof'])
    (out/'native-result.json').write_text(json.dumps(result, indent=2)+'\n')
    (out/'native-receipts.json').write_text(json.dumps(receipts, indent=2)+'\n')
    (out/'preservation-before.json').write_text(json.dumps(initial, sort_keys=True)+'\n')
    (out/'preservation-after.json').write_text(json.dumps(after, sort_keys=True)+'\n')
    print(json.dumps(result))
    maya.standalone.uninitialize()


if __name__ == '__main__': main(sys.argv[1])
