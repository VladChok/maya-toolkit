"""Disposable host only. Observe exact P04 body length and fail closed on unverified shutdown."""
import hashlib
import json
import sys
from pathlib import Path


def observe(folder, control):
    from maya_toolkit.code_mode.p031.reconciliation import canonical
    from maya_toolkit.code_mode.v1.contract import require
    from maya_toolkit.code_mode.p031.reconciliation import identifier
    original = control.handle

    def measured(self, name, envelope):
        if name == 'submit':
            req = envelope['body']
            rid = identifier(req['request_id'])
            frame = sys._getframe(1)
            while frame and not (frame.f_code.co_name == 'do_POST' and 'raw' in frame.f_locals):
                frame = frame.f_back
            size = len(frame.f_locals['raw']) if frame else None
            del frame
            require(size == len(canonical(envelope)) and 0 < size <= 1024, 'WIRE_SIZE')
            data = dict(operation=req['operation'], request_id=rid, bytes=size,
                        intent_sha256=hashlib.sha256(canonical(req)).hexdigest())
            with (folder/('wire-'+rid+'.json')).open('xb') as fp:
                fp.write(canonical(data))
        return original(self, name, envelope)
    control.handle = measured


def attach(folder):
    from forge_b11.host import ControlB11
    from forge_b11_mcp.host import HostB11Mcp
    import maya.cmds as c
    folder = Path(folder)
    observe(folder, ControlB11)
    from forge_b11.native_hook import Controls
    from maya_toolkit.code_mode.v1.contract import require
    from maya_toolkit.code_mode.p031.reconciliation import digest
    verify = HostB11Mcp.verify_work
    configure, call = HostB11Mcp.configure_host, Controls.call
    active = []

    def configured(self, *args, **kw):
        require(not active, 'SECOND_HOST')
        active.append(self)
        return configure(self,*args,**kw)

    def checked(self, name, value=None):
        host, = active
        require(name in ('observe','undo','redo') and value is None and not host.engine.held,'QA_SCOPE')
        require(c.undoInfo(q=True,state=True) and c.undoInfo(q=True,infinity=True),'QUEUE')
        if name=='undo':
            require(len(host.ownership.proven(c))==1 and not hasattr(self,'undone_scene'),'NOT_OWNED')
        if name=='redo':
            entry, = host.ownership.entries
            work=entry.work()
            require(not entry.applied and work is not None and work.state=='UNDONE' and
                    c.undoInfo(q=True)==entry.depth-1 and not c.undoInfo(q=True,redoQueueEmpty=True)
                    and digest(self.oracle())==self.undone_scene,'REDO_UNPROVEN')
        row=call(self,name,value)
        if name=='undo':
            self.undone_scene=digest(row['full'])
        if name=='redo':
            require(len(host.ownership.proven(c))==1,'REDO_RESULT')
        return row

    HostB11Mcp.configure_host,Controls.call = configured,checked

    def safe_stop(self):
        # An interrupted controller must never authorize an Undo by its absence.
        marker = folder/'verified-redo.json'
        entries = self.ownership.entries
        if entries:
            if not (marker.is_file() and len(entries)==1 and entries[0].applied and
                    c.undoInfo(q=True, infinity=True) and c.undoInfo(q=True, state=True) and
                    json.loads(marker.read_bytes()) == dict(after=entries[0].after)):
                self.engine.held = True
        return verify(self)
    HostB11Mcp.verify_work = safe_stop
