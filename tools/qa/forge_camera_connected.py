"""Connected arms of the staged camera experiment. No writable grant is issued."""
import json
from pathlib import Path
import queue
import socket
import sys
import threading
import time
from types import SimpleNamespace
import uuid

from forge_camera_fixture import WINDOW_SECONDS, confirm, file_sha, observe_view, prepare_fixture, save_sample, verify_camera
from maya_toolkit.code_mode.v1.ui import FixtureHost
from maya_toolkit.code_mode.v1.client import SessionClient


class ConnectedCamera(FixtureHost):
    def poll(self):
        # The baseline comparison uses an older installed FixtureHost.
        if (self.out/'launcher-hold.json').is_file():
            self.monitor.stop()
            self.result.update(status='HOLD',error='LAUNCHER_HOLD')
            self.save('ui-result.json',self.result)
            self.quit_host(2)
            return
        return super().poll()

    def setup(self):
        import maya.api.OpenMaya as om
        self.service = None
        self.scene_handles = []
        self.frozen = None
        self.read_id = None
        self.last_warmup = None
        self.warmup_count = 0
        observe_view(self)
        prepare_fixture(self)
        sys.path.insert(0,self.cfg['bridge_copy'])
        import mesh_scout_maya as bridge
        from mesh_scout_receiver import Receiver
        class FixtureReceiver:
            service_recovery_witness = Receiver.service_recovery_witness
            def __init__(self,*args,**kwargs):
                self.recovery_mailbox=queue.Queue(maxsize=1)
                self.queue=queue.Queue()
                self.jobs,self.uploads={},{}
                self.thread=SimpleNamespace(is_alive=lambda:False)
                self.server=SimpleNamespace(fileno=lambda:-1)
            def expire(self):
                pass
            def close(self):
                pass
        bridge.Receiver = FixtureReceiver
        bridge.PAIR=self.out/'synthetic-pair.json'
        bridge.PAIR.write_text(json.dumps({'origin':'chrome-extension://'+'a'*32,'token':'Q'*48}))
        self.bridge=bridge
        self.original_tick=bridge._tick
        bridge.start(show_ui=False)
        confirm(bridge._STATE['timer'] is not None,'TIMER_REGISTRATION_FAILED')
        self.start_generation=bridge._STATE['generation']
        self.phase='ORIGINAL_IDLE'
        self.deadline=time.monotonic()+45
        self.exit_callback=om.MSceneMessage.addCallback(om.MSceneMessage.kMayaExiting,self.on_exit)
        for msg in (om.MSceneMessage.kAfterNew,om.MSceneMessage.kAfterOpen):
            self.scene_handles.append(om.MSceneMessage.addCallback(msg,self.changed_scene))

    def oracle(self):
        data=super().oracle()
        if self.phase=='ORIGINAL_IDLE':
            if self.last_warmup!=data:
                self.warmup_count+=1
                save_sample(self,f'warmup-{self.warmup_count:02}.json',data)
                self.last_warmup=data
            verify_camera(data)
        if self.phase=='WIRE' and data!=self.initial:
            save_sample(self,'first-drift.json',data)
            raise RuntimeError('PRESERVATION_FAILED')
        return data

    def save(self,name,value):
        super().save(name,value)
        if name=='preservation-before.json':
            self.t0=time.monotonic()
            self.log('stable_window_started',utc_ns=time.time_ns())

    def read_witness(self,op,args,owner):
        confirm(not (self.out/'launcher-hold.json').is_file(),'LAUNCHER_HOLD')
        confirm(op=='scene.inspect' and not self.native_calls,'EXTRA_DISPATCH')
        self.read_id=self.engine.active
        save_sample(self,'direct-before.json',self.previous_oracle)
        return super().read_witness(op,args,owner)

    def baseline(self):
        binding=super().baseline()
        if (self.read_id and threading.current_thread() is threading.main_thread()
                and self.engine.active==self.read_id):
            save_sample(self,'direct-after.json',self.previous_oracle)
            self.read_id=None
        return binding

    def client_work(self):
        arm=self.cfg['camera_study']['arm']
        grant=self.issue(('scene.inspect',))
        self.clients.append(grant)
        self.publish_grant(grant)
        direct=SessionClient(self.out)
        confirm(direct.available(),'OWNED_SERVICE_UNAVAILABLE')
        # Same window and read-only grant for every connected arm.
        with socket.create_connection(('127.0.0.1',direct.port),timeout=3):
            self.log('control_connected',arm=arm,utc_ns=time.time_ns())
            time.sleep(max(0,self.t0+1-time.monotonic()))
            if arm!='connected':
                rid=str(uuid.uuid4())
                row=direct.action('scene.inspect',dict(section='summary',offset=0,limit=1),rid)
                confirm(row['state']=='COMPLETED' and row['preservation']=='PASS','READ_NOT_PRESERVED')
                self.checks.update(read_id=rid,terminal=row['state'],preservation=row['preservation'])
                if arm=='reconnect':
                    fresh=SessionClient(self.out)
                    recovered=fresh.receipt('status',fresh.stored(rid))
                    confirm(all(row[k]==recovered[k] for k in row),'ORIGINAL_RECEIPT_CHANGED')
                    self.checks['reconnected']=True
            time.sleep(max(0,self.t0+WINDOW_SECONDS-time.monotonic()))
        self.authority.revoke_client(grant.principal.client_id)
        (self.out/'codex-grant.private').unlink(missing_ok=True)

    def verify_work(self):
        data=self.oracle()
        save_sample(self,'modeling-after.json',data)
        elapsed=time.monotonic()-self.t0
        self.result.update(elapsed=elapsed,arm=self.cfg['camera_study']['arm'])
        confirm(WINDOW_SECONDS <= elapsed <= WINDOW_SECONDS+1,'WINDOW_NOT_MATCHED')
        expected=[] if self.cfg['camera_study']['arm']=='connected' else ['scene.inspect']
        confirm(self.native_calls==expected and not self.native_fixture.undo_names,'READ_ONLY_DISPATCH_COUNT')
        confirm(self.bridge._tick is self.original_tick,'ORIGINAL_TICK')
        final_pins = {n:file_sha(Path(n)) for n in self.file_pins}
        self.save('final-file-pins.json',final_pins)
        confirm(final_pins==self.file_pins and data==self.initial,'PRESERVATION_FAILED')
