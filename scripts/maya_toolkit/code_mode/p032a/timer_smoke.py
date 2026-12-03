"""Minimal licensed UI dispatcher smoke. No manual callback or recovery execution."""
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

from ..p031.reconciliation import Baseline,Principal,Journal,Executor,request_for,digest
from ..p032.hook import ReadQueueHook

_owner=None


class Smoke:
    def __init__(self,request):
        self.cfg=json.loads(Path(request).read_text()); self.out=Path(self.cfg['output'])
        self.phase='GO'; self.started=time.monotonic(); self.calls=0
        self.events=self.out/'timer-events.jsonl'; self.journal=self.hook=self.bridge=None
        from PySide6 import QtCore
        self.monitor=QtCore.QTimer(); self.monitor.timeout.connect(self.poll); self.monitor.start(100)

    def log(self,event,**fields):
        with self.events.open('a') as stream:
            stream.write(json.dumps(dict(event=event,monotonic=time.monotonic(),pid=os.getpid(),
                                         main_thread=threading.current_thread() is threading.main_thread(),**fields))+'\n')
            stream.flush(); os.fsync(stream.fileno())

    def facts(self):
        if threading.current_thread() is not threading.main_thread(): raise RuntimeError('MAIN_THREAD_REQUIRED')
        import maya.cmds as c
        import maya.api.OpenMaya as om
        sel=om.MSelectionList(); sel.add(self.shape); fn=om.MFnMesh(sel.getDagPath(0))
        return dict(uuid=c.ls(self.shape,uuid=True),points=[list(p) for p in fn.getPoints()],
                    topology=[list(a) for a in fn.getVertices()],uv_sets=list(fn.getUVSetNames()),
                    transform=c.xform(self.mesh,query=True,matrix=True,worldSpace=True),
                    modified=c.file(query=True,modified=True),selection=c.ls(selection=True,long=True),
                    time=c.currentTime(query=True))

    def baseline(self):
        return Baseline(self.session,self.scene,1,
                        str(uuid.uuid5(uuid.UUID(self.session),str(self.bridge._STATE['generation']))),digest(self.facts()))

    def read(self):
        if not any(f.function=='dispatch' and Path(f.filename).resolve()==Path(self.bridge.__file__).resolve() for f in inspect.stack()):
            raise RuntimeError('ORIGINAL_DISPATCH_REQUIRED')
        value=self.facts(); self.calls+=1
        self.log('native_read',call=self.calls,generation=self.bridge._STATE['generation'])
        return dict(vertices=len(value['points']),faces=len(value['topology'][0]),fingerprint=digest(value))

    def setup(self):
        import maya.cmds as c
        import maya.api.OpenMaya as om
        if c.about(batch=True) or os.getpid()!=self.cfg['child_pid']: raise RuntimeError('OWNED_UI_REQUIRED')
        if Path(c.internalVar(userAppDir=True)).resolve()!=(self.out/'profile').resolve(): raise RuntimeError('PROFILE_REQUIRED')
        from maya.app.general.CommandPort import listCommandPorts
        if listCommandPorts(): raise RuntimeError('COMMAND_PORT_PRESENT')
        c.file(new=True,force=True); self.mesh=c.polyCube(name='P032a_fixture')[0]
        self.shape=c.listRelatives(self.mesh,shapes=True,fullPath=True)[0]
        c.select(self.mesh); c.currentTime(7)
        sys.path.insert(0,self.cfg['bridge_copy'])
        import mesh_scout_maya as bridge
        from mesh_scout_receiver import Receiver
        self.bridge=bridge; self.original_tick=bridge._tick
        class FixtureReceiver:
            def __init__(rec,*args,**kwargs):
                rec.recovery_mailbox=queue.Queue(); rec.queue=queue.Queue(); rec.jobs={}; rec.uploads={}
                rec.thread=types.SimpleNamespace(is_alive=lambda:False)
                rec.server=types.SimpleNamespace(fileno=lambda:-1)
            service_recovery_witness=Receiver.service_recovery_witness
            def expire(rec): pass
            def close(rec): pass
        bridge.Receiver=FixtureReceiver
        pair=self.out/'synthetic-pair.json'; pair.write_text(json.dumps({'origin':'chrome-extension://'+'a'*32,'token':'F'*48}))
        bridge.PAIR=pair; bridge.start(show_ui=False)
        self.exit_handle=om.MSceneMessage.addCallback(om.MSceneMessage.kMayaExiting,self.exiting)
        self.phase='IDLE'; self.deadline=time.monotonic()+30
        self.log('registered',timer=int(bridge._STATE['timer']),generation=bridge._STATE['generation'])

    def exiting(self,*args):
        if self.hook: self.hook.close(); self.bridge._tick=self.original_tick
        self.bridge.stop(show_ui=False)
        if self.journal: self.journal.close(); self.journal=None
        self.log('maya_exiting',timer_cleared=self.bridge._STATE['timer'] is None,dispatch_disabled=not self.bridge._STATE['enabled'])

    def poll(self):
        try:
            if time.monotonic()-self.started>90: raise RuntimeError('SMOKE_DEADLINE')
            if self.phase=='GO':
                if not (self.out/'GO.json').is_file(): return
                self.cfg.update(json.loads((self.out/'GO.json').read_text())); self.setup(); return
            if time.monotonic()>self.deadline: raise RuntimeError('AUTONOMOUS_TIMER_NOT_CONFIRMED')
            if self.phase=='IDLE':
                ticks=self.bridge._STATE['ticks']
                if ticks<3: return
                self.log('idle_verified',ticks=ticks); self.idle_ticks=ticks
                self.session,self.scene=str(uuid.uuid4()),str(uuid.uuid4())
                self.principal=Principal(self.session,str(uuid.uuid4()))
                self.before=self.facts()
                self.journal=Journal(self.out/'smoke-audit.jsonl')
                self.engine=Executor(self.journal,self.baseline,{'geometry.inspect':self.read},isolated=True)
                self.hook=ReadQueueHook(self.original_tick,self.engine); self.bridge._tick=self.hook
                self.requests=[request_for(self.baseline(),self.principal,'geometry.inspect',timeout=30) for _ in range(3)]
                for req in self.requests: self.engine.submit(req,self.principal)
                self.engine.submit(self.requests[0],self.principal)
                cancelled=request_for(self.baseline(),self.principal,'geometry.inspect',timeout=30)
                self.engine.submit(cancelled,self.principal)
                if self.engine.cancel(cancelled['request_id'],self.principal)['state']!='CANCELLED': raise RuntimeError('CANCEL_FAILED')
                self.phase='READS'; self.deadline=time.monotonic()+30; return
            if self.phase=='READS':
                if self.engine.queue or self.engine.active: return
                if self.calls!=3: raise RuntimeError('READ_COUNT')
                for req in self.requests:
                    if self.engine.submit(req,self.principal)['state']!='COMPLETED': raise RuntimeError('READ_STATUS')
                self.pending=request_for(self.baseline(),self.principal,'geometry.inspect',timeout=30)
                self.engine.submit(self.pending,self.principal)
                self.old_generation=self.bridge._STATE['generation']
                self.bridge.stop(show_ui=False); self.bridge.start(show_ui=False)
                self.phase='RESTART'; self.deadline=time.monotonic()+30; return
            if self.phase=='RESTART':
                if self.bridge._STATE['ticks']<2 or self.engine.queue: return
                if self.engine.status(self.pending['request_id'],self.principal)['state']!='FAILED': raise RuntimeError('STALE_GENERATION')
                if self.calls!=3 or self.before!=self.facts(): raise RuntimeError('PRESERVATION_OR_REPLAY')
                result=dict(status='PASS',autonomous_timer=True,idle_ticks=self.idle_ticks,
                            restarted_idle_ticks=self.bridge._STATE['ticks'],main_thread=True,native_reads=3,
                            duplicate_suppression='PASS',queued_cancel='PASS',generation_rejection='PASS',
                            manual_callback_calls=0,recovery_dispatches=0,receiver='IN_MEMORY_NO_SOCKET',
                            fixture_preservation='PASS_LIMITED_SMOKE',before_sha256=digest(self.before),after_sha256=digest(self.facts()),
                            command_ports=[],maya_api=20260300,production='HOLD')
                (self.out/'ui-result.json').write_text(json.dumps(result,indent=2)+'\n')
                (self.out/'smoke-before.json').write_text(json.dumps(self.before,sort_keys=True)+'\n')
                (self.out/'smoke-after.json').write_text(json.dumps(self.facts(),sort_keys=True)+'\n')
                self.log('smoke_complete',native_reads=3); self.monitor.stop()
                import maya.cmds as c
                c.quit(force=True,exitCode=0)
        except Exception as exc:
            (self.out/'ui-result.json').write_text(json.dumps(dict(status='HOLD',phase=self.phase,error=str(exc),manual_callback_calls=0),indent=2))
            self.log('smoke_hold',phase=self.phase,error=str(exc)); self.monitor.stop()
            import maya.cmds as c
            c.quit(force=True,exitCode=2)


def start(request):
    from PySide6 import QtCore
    QtCore.QTimer.singleShot(1500,lambda:begin(request))


def begin(request):
    global _owner
    _owner=Smoke(request)
