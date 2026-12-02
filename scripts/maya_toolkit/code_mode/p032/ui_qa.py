"""Trusted fixed UI experiment. No manual callback fallback, live RPC or witness dispatch."""
import base64
import concurrent.futures
import hashlib
import inspect
import json
import os
from pathlib import Path
import queue
import sys
import threading
import time
import types
import uuid

from ..p031.native_qa import snapshot as base_snapshot
from ..p031.reconciliation import Baseline, Principal, Journal, Executor, request_for, digest
from ..p031.registry import OPERATIONS, Denied
from .hook import ReadQueueHook

_owner = None


class HostQA:
    def __init__(self, request):
        self.cfg = json.loads(Path(request).read_text())
        self.out = Path(self.cfg['output'])
        self.events = self.out/'ui-events.jsonl'
        self.phase, self.started = 'WAIT_GO', time.monotonic()
        self.bridge = self.journal = self.hook = None
        self.tasks, self.samples, self.native_calls = [], [], []
        self.timed = threading.Event()
        self.revision = 1
        self.session, self.scene = str(uuid.uuid4()), str(uuid.uuid4())
        self.principal = Principal(self.session, str(uuid.uuid4()))
        self.other = Principal(self.session, str(uuid.uuid4()))
        self.result = dict(status='RUNNING', manual_callback_calls=0, recovery_dispatches=0, production='HOLD')
        from PySide6 import QtCore
        self.monitor = QtCore.QTimer()
        self.monitor.timeout.connect(self.poll)
        self.monitor.start(100)

    def log(self, event, **fields):
        value = dict(event=event, monotonic=time.monotonic(), pid=os.getpid(),
                     thread_id=threading.get_ident(), main_thread=threading.current_thread() is threading.main_thread(), **fields)
        with self.events.open('a', encoding='utf8') as target:
            target.write(json.dumps(value, ensure_ascii=True)+'\n'); target.flush(); os.fsync(target.fileno())

    def save(self, name, value):
        (self.out/name).write_text(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True)+'\n',encoding='utf8')

    def oracle(self):
        if threading.current_thread() is not threading.main_thread():
            raise RuntimeError('MAYA_API_MAIN_THREAD_REQUIRED')
        import maya.cmds as c
        value = base_snapshot()
        value['animation'] = {}
        for node in sorted(c.ls(type='animCurve') or []):
            value['animation'][node] = dict(times=c.keyframe(node, query=True, timeChange=True),
                                           values=c.keyframe(node, query=True, valueChange=True),
                                           incoming=c.keyTangent(node, query=True, inTangentType=True),
                                           outgoing=c.keyTangent(node, query=True, outTangentType=True),
                                           angles_in=c.keyTangent(node, query=True, inAngle=True),
                                           angles_out=c.keyTangent(node, query=True, outAngle=True),
                                           weighted=c.keyTangent(node, query=True, weightedTangents=True))
        value['references'] = {}
        for ref in sorted(c.ls(type='reference') or []):
            if ref == 'sharedReferenceNode': continue
            path = c.referenceQuery(ref, filename=True, withoutCopyNumber=True)
            value['references'][ref] = dict(path=path, loaded=c.referenceQuery(ref, isLoaded=True),
                                            edits=c.referenceQuery(ref, editStrings=True),
                                            sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())
        value['fixture_plugin'] = c.getAttr(self.plugin_node+'.payload') if self.plugin_node else 'UNAVAILABLE'
        value['textures'] = {}
        for name in (self.texture, self.missing):
            path = Path(c.getAttr(name+'.fileTextureName'))
            value['textures'][name] = dict(path=str(path), exists=path.is_file(),
                                          sha256=hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None)
        return value

    def baseline(self):
        # Network/client admission may inspect only this immutable cached binding.
        # Every queued request is independently revalidated on native main thread.
        if threading.current_thread() is not threading.main_thread():
            return self.cached_baseline
        snapshot=self.oracle()
        previous=getattr(self,'last_baseline_snapshot',None)
        if previous is not None and previous!=snapshot:
            index=getattr(self,'oracle_changes',0)+1
            self.oracle_changes=index
            if index<=8:
                self.save('oracle-change-%02d-before.json'%index,previous)
                self.save('oracle-change-%02d-after.json'%index,snapshot)
            self.log('oracle_baseline_changed',index=index,phase=self.phase)
        self.last_baseline_snapshot=snapshot
        value = Baseline(self.session, self.scene, self.revision,
                         str(uuid.uuid5(uuid.UUID(self.session), str(self.bridge._STATE['generation']))), digest(snapshot))
        self.cached_baseline = value
        return value

    def setup(self):
        import maya.cmds as c
        import maya.api.OpenMaya as om
        if c.about(batch=True): raise RuntimeError('UI_REQUIRED')
        if os.getpid() != self.cfg['child_pid']: raise RuntimeError('OWNED_PID_REQUIRED')
        if Path(c.internalVar(userAppDir=True)).resolve() != (self.out/'profile').resolve():
            raise RuntimeError('ISOLATED_PROFILE_REQUIRED')
        self.result.update(maya_api=c.about(apiVersion=True), maya_version=c.about(version=True),
                           python=sys.version, batch=c.about(batch=True), profile=c.internalVar(userAppDir=True))
        # All fixture mutations precede preservation intervals, only in this child.
        c.file(new=True, force=True)
        c.polyCube(name='referenceMesh')
        self.reference_file = self.out/'fixture-reference.ma'
        c.file(rename=str(self.reference_file)); c.file(save=True, type='mayaAscii')
        c.file(new=True, force=True)
        cube = c.polyCube(name='P032_cube')[0]
        c.polySphere(name='P032_sphere', subdivisionsX=12, subdivisionsY=8)
        c.file(str(self.reference_file), reference=True, namespace='qaRef')
        c.setAttr('qaRef:referenceMesh.translateZ', 3)
        c.polyUVSet(cube, create=True, uvSet='detailUV')
        c.polyUVSet(cube, copy=True, uvSet='map1', newUVSet='detailUV')
        shader = c.shadingNode('lambert', asShader=True, name='P032_shader')
        sg = c.sets(renderable=True, noSurfaceShader=True, empty=True, name='P032_SG')
        c.connectAttr(shader+'.outColor', sg+'.surfaceShader'); c.sets(cube, edit=True, forceElement=sg)
        image = self.out/'texture.ppm'; image.write_bytes(b'P6\n1 1\n255\n\xff\x00\x00')
        self.texture = c.shadingNode('file', asTexture=True, name='P032_texture')
        self.missing = c.shadingNode('file', asTexture=True, name='P032_missing')
        c.setAttr(self.texture+'.fileTextureName',str(image),type='string')
        c.setAttr(self.missing+'.fileTextureName',str(self.out/'missing.png'),type='string')
        c.connectAttr(self.texture+'.outColor',shader+'.color')
        c.setKeyframe(cube,attribute='translateX',time=1,value=0)
        c.setKeyframe(cube,attribute='translateX',time=12,value=20)
        c.currentTime(5); c.select(cube)
        self.plugin_node = None
        self.setup_plugin(c)
        self.scene_file = self.out/'fixture-main.ma'
        c.file(rename=str(self.scene_file)); c.file(save=True,type='mayaAscii')
        self.file_pins = {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                          (self.scene_file,self.reference_file,image)}
        sys.path.insert(0,self.cfg['bridge_copy'])
        import mesh_scout_maya as bridge
        from mesh_scout_receiver import Receiver
        self.bridge = bridge
        class FixtureReceiver:
            def __init__(rec,*args,**kwargs):
                rec.recovery_mailbox=queue.Queue(maxsize=1)
                rec.queue=queue.Queue(); rec.jobs={}; rec.uploads={}
                rec.thread=types.SimpleNamespace(is_alive=lambda:False)
                rec.server=types.SimpleNamespace(fileno=lambda:-1)
            service_recovery_witness = Receiver.service_recovery_witness
            def expire(rec): pass
            def close(rec): pass
        # No collector replacement, witness items or recovery challenge submission.
        bridge.Receiver = FixtureReceiver
        pair = self.out/'synthetic-pair.json'
        pair.write_text(json.dumps({'origin':'chrome-extension://'+'a'*32,'token':'Q'*48}))
        bridge.PAIR = pair
        self.original_tick = bridge._tick
        bridge.start(show_ui=False)
        if bridge._STATE['timer'] is None: raise RuntimeError('TIMER_REGISTRATION_FAILED')
        self.initial = self.oracle(); self.save('preservation-before.json',self.initial)
        self.start_generation = bridge._STATE['generation']
        self.phase='ORIGINAL_IDLE'; self.deadline=time.monotonic()+12
        self.log('original_timer_registered',timer=int(bridge._STATE['timer']),generation=self.start_generation)
        self.exit_callback = om.MSceneMessage.addCallback(om.MSceneMessage.kMayaExiting,self.on_exit)

    def setup_plugin(self, c):
        try:
            c.loadPlugin(str(Path(__file__).with_name('fixture_plugin.py')), quiet=True)
            self.plugin_node = c.createNode('forgeP032FixtureData',name='P032_plugin')
            c.setAttr(self.plugin_node+'.payload',2,'alpha','beta',type='stringArray')
            self.result['plugin_data'] = 'FIXTURE_MPxNode_STRING_ARRAY'
        except Exception as exc:
            self.result['plugin_data'] = 'UNAVAILABLE'
            self.log('plugin_unavailable', error=type(exc).__name__)

    def reader(self, operation):
        import maya.api.OpenMaya as om
        stack = inspect.stack()
        frames = [dict(name=f.function,file=f.filename) for f in stack if f.function in ('dispatch','__call__','reader')]
        if not any(f.function=='dispatch' and Path(f.filename).resolve()==Path(self.bridge.__file__).resolve() for f in stack):
            raise RuntimeError('ORIGINAL_TIMER_DISPATCH_REQUIRED')
        if threading.current_thread() is not threading.main_thread(): raise RuntimeError('MAIN_THREAD_REQUIRED')
        self.native_calls.append(operation)
        self.log('native_read', operation=operation, frames=frames)
        if self.slow_next:
            self.slow_next=False; self.in_reader.set(); time.sleep(.8)
        value=self.oracle()
        if operation=='geometry.inspect': return {'meshes':{k:dict(vertices=len(v['points']),faces=len(v['topology'][0])) for k,v in value['meshes'].items()}}
        if operation=='uv.inspect': return {'uv':{k:v['uv'] for k,v in value['meshes'].items()}}
        if operation=='material.inspect': return {'assignments':value['set_members'],'textures':value['textures']}
        if operation=='scene.inspect': return {'nodes':value['nodes'],'animation':value['animation'],'references':value['references']}
        return {'fingerprint':digest(value),'checks':'FIXTURE_ORACLE'}

    def start_requests(self):
        # UI startup may settle during the original idle phase. Start the read
        # preservation interval after that explicit warmup, retaining both snapshots.
        settled=self.oracle()
        self.save('fixture-before-ui-idle.json',self.initial)
        self.result['startup_stabilized']=settled!=self.initial
        self.initial=settled
        self.save('preservation-before.json',self.initial)
        self.journal=Journal(self.out/'request-audit.jsonl')
        self.engine=Executor(self.journal,self.baseline,{op:(lambda op=op:self.reader(op)) for op in OPERATIONS},isolated=True)
        self.slow_next=False; self.in_reader=threading.Event()
        self.hook=ReadQueueHook(self.original_tick,self.engine)
        self.bridge._tick=self.hook  # proposed seam only in this owned disposable module
        self.requests=[request_for(self.baseline(),self.principal,op,timeout=30) for op in OPERATIONS]
        for req in self.requests: self.engine.submit(req,self.principal)
        # Lost ACK: discard and re-submit identical envelope before timer dispatch.
        self.engine.submit(self.requests[0],self.principal)
        cancelled=request_for(self.baseline(),self.principal,timeout=30)
        self.engine.submit(cancelled,self.principal); self.engine.cancel(cancelled['request_id'],self.principal)
        self.result['queued_cancel']=self.engine.status(cancelled['request_id'],self.principal)['state']
        try: self.engine.status(self.requests[0]['request_id'],self.other)
        except Denied: self.result['owner_conflict']='DENIED'
        else: raise RuntimeError('OWNER_CONFLICT_NOT_DENIED')
        try: self.engine.submit(dict(self.requests[0],operation='python'),self.principal)
        except Denied: self.result['unsupported']='DENIED'
        else: raise RuntimeError('ARBITRARY_OPERATION_ALLOWED')
        self.phase='READS'; self.deadline=time.monotonic()+25
        self.log('queue_admitted', requests=5)

    def timeout_watch(self, req):
        if not self.in_reader.wait(10): return
        row=self.engine.timeout(req['request_id'],self.principal)
        self.result['running_timeout_observed']=row['state']
        self.log('running_timeout', state=row['state'], reason=row['reason'])
        self.timed.set()

    def on_exit(self,*args):
        try:
            if self.hook: self.hook.close(); self.bridge._tick=self.original_tick
            if self.bridge: self.bridge.stop(show_ui=False)
            if self.journal: self.journal.close(); self.journal=None
            self.log('maya_exiting',timer_cleared=self.bridge._STATE['timer'] is None,
                     dispatch_disabled=not self.bridge._STATE['enabled'])
        except Exception as exc: self.log('exit_cleanup_failed',error=type(exc).__name__)

    def finish(self):
        import maya.cmds as c
        after=self.oracle(); self.save('preservation-after.json',after)
        if after!=self.initial: raise RuntimeError('PRESERVATION_FAILED')
        if self.file_pins!={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in self.file_pins}:
            raise RuntimeError('FIXTURE_FILE_CHANGED')
        self.result.update(status='PASS',autonomous_timer=True,original_idle_ticks=self.idle_ticks,
                           native_reader_calls=len(self.native_calls),original_callback_only=True,
                           preservation='PASS',before_sha256=digest(self.initial),after_sha256=digest(after),
                           fixture_file_pins=self.file_pins,listeners_started=0,command_ports_created=0,
                           installed_rpc_admission='NOT_IMPLEMENTED',receiver='IN_MEMORY_FIXTURE_DOUBLE')
        self.save('ui-result.json',self.result)
        self.save('request-receipts.json',[self.engine.status(r['request_id'],self.principal) for r in self.requests])
        try:
            from maya.OpenMayaUI import MQtUtil
            from shiboken6 import wrapInstance
            from PySide6.QtWidgets import QWidget
            wrapInstance(int(MQtUtil.mainWindow()),QWidget).grab().save(str(self.out/'maya-ui.png'))
        except Exception as exc: self.log('screenshot_unavailable',error=type(exc).__name__)
        self.log('qa_completed', result='PASS')
        self.monitor.stop()
        self.quit_host(0)

    def quit_host(self, exit_code):
        import maya.cmds as c
        c.quit(force=True, exitCode=exit_code)

    def poll(self):
        try:
            if time.monotonic()-self.started>90: raise RuntimeError('UI_QA_DEADLINE')
            if self.phase=='WAIT_GO':
                if not (self.out/'GO.json').exists(): return
                self.cfg.update(json.loads((self.out/'GO.json').read_text()))
                self.setup(); return
            if time.monotonic()>self.deadline: raise RuntimeError('AUTONOMOUS_DISPATCH_NOT_CONFIRMED')
            if self.phase=='ORIGINAL_IDLE':
                if self.bridge._STATE['ticks']<3: return
                self.idle_ticks=self.bridge._STATE['ticks']
                self.result['autonomous_timer']=True
                self.log('original_idle_verified',ticks=self.idle_ticks)
                self.start_requests(); return
            if self.phase=='READS':
                if self.engine.queue or self.engine.active: return
                if len(self.native_calls)!=5: raise RuntimeError('NATIVE_READ_COUNT_MISMATCH')
                for req in self.requests:
                    if self.engine.submit(req,self.principal)['state']!='COMPLETED': raise RuntimeError('READ_NOT_COMPLETED')
                self.result['lost_ack_duplicate']='PASS'
                self.slow_next=True
                req=request_for(self.baseline(),self.principal,timeout=30)
                self.slow_req=req; self.engine.submit(req,self.principal)
                threading.Thread(target=self.timeout_watch,args=(req,),daemon=True).start()
                self.phase='TIMEOUT'; self.deadline=time.monotonic()+15; return
            if self.phase=='TIMEOUT':
                if self.engine.active or self.engine.queue: return
                if not self.timed.is_set() or self.result.get('running_timeout_observed')!='UNKNOWN': raise RuntimeError('TIMEOUT_NOT_OBSERVED')
                if self.engine.submit(self.slow_req,self.principal)['state']!='COMPLETED': raise RuntimeError('ORIGINAL_COMPLETION_NOT_RECONCILED')
                if len(self.native_calls)!=6: raise RuntimeError('TIMEOUT_REPLAY')
                self.result['timeout_reconciliation']='ORIGINAL_COMPLETION_NO_REPLAY'
                # Scene epoch changes between requests (logical marker, no hidden scene edit).
                req=request_for(self.baseline(),self.principal,timeout=30); self.engine.submit(req,self.principal)
                self.stale_req=req; self.revision+=1
                self.phase='REVISION'; return
            if self.phase=='REVISION':
                if self.engine.queue: return
                if self.engine.status(self.stale_req['request_id'],self.principal)['state']!='FAILED': raise RuntimeError('STALE_SCENE_NOT_REFUSED')
                self.result['scene_revision_invalidation']='PASS'
                # Two real local submitting threads, distinct trusted principals. No claim
                # of independent bearer-authenticated RPC clients (no proposed route exists).
                baseline=self.baseline()
                pairs=[(request_for(baseline,p,timeout=30),p) for p in (self.principal,self.other)]
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    list(pool.map(lambda item:self.engine.submit(*item),pairs))
                self.client_pairs=pairs; self.phase='TWO_CLIENTS'; return
            if self.phase=='TWO_CLIENTS':
                if self.engine.queue or self.engine.active: return
                if any(self.engine.status(r['request_id'],p)['state']!='COMPLETED' for r,p in self.client_pairs): raise RuntimeError('TWO_CLIENT_FAILURE')
                self.result['two_local_principals']='PASS'
                self.stale_generation=request_for(self.baseline(),self.principal,timeout=30)
                self.engine.submit(self.stale_generation,self.principal)
                old=self.bridge._STATE['generation']; self.bridge.stop(show_ui=False)
                if self.bridge._STATE['timer'] is not None: raise RuntimeError('OLD_TIMER_NOT_REMOVED')
                self.bridge.start(show_ui=False)
                if self.bridge._STATE['generation']==old: raise RuntimeError('GENERATION_NOT_CHANGED')
                self.result['receiver_restart_generation']='CHANGED'
                self.phase='RESTART'; self.deadline=time.monotonic()+12; return
            if self.phase=='RESTART':
                if self.bridge._STATE['ticks']<2 or self.engine.queue: return
                if self.engine.status(self.stale_generation['request_id'],self.principal)['state']!='FAILED': raise RuntimeError('STALE_GENERATION_DISPATCHED')
                self.result['restart_autonomous_ticks']=self.bridge._STATE['ticks']
                self.result['generation_invalidation']='PASS'
                self.finish()
        except Exception as exc:
            self.result.update(status='HOLD',error=str(exc),phase=self.phase)
            self.save('ui-result.json',self.result); self.log('qa_hold',error=str(exc),phase=self.phase)
            self.monitor.stop()
            self.quit_host(2)


def start(request):
    global _owner
    from PySide6 import QtCore
    QtCore.QTimer.singleShot(1500,lambda: _begin(request))


def _begin(request):
    global _owner
    _owner=HostQA(request)
