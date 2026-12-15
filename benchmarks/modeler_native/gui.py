"""Main thread in a dedicated job-owned Maya. No command port or trusted path."""
import json, os, time, traceback
from pathlib import Path
import maya.cmds as c
import maya.utils
from PySide6 import QtCore, QtWidgets
from maya_toolkit.code_mode.p032b.ui import attestation
from first_assembly_hold.guard import empty_allowlist
from modeler_lab import admitted, plan, host
from modeler_lab.plan import require, save, pin


class CaptureOnly:
    """Run the two display commands outside recording, as individual MGlobal calls.
    The Maya Undo queue stays enabled. Model operations never use this wrapper.
    """
    def __getattr__(self,name):
        return getattr(c,name)

    def refresh(self,force):
        import maya.OpenMaya as om
        require(force is True,'REFRESH')
        om.MGlobal.executeCommand('refresh -force;',False,False)

    def playblast(self,**kw):
        import maya.OpenMaya as om
        path=Path(kw['completeFilename'])
        panel=kw['editorPanelName']
        require(panel.replace('|','').replace('_','').isalnum()
                and path.parent.parent==folder and path.resolve()==path and not path.exists()
                and path.name in {v+s+'.png' for v in plan.VIEWS for s in ('','_wire')}
                and path.parent.name in {f'view-{i}' for i in range(1,5)},'CAPTURE_SCOPE')
        global display
        display=kw
        try:
            om.MGlobal.executeCommand('python("from modeler_native import gui; gui.capture_frame()");',False,False)
        finally:
            display=None


def capture_frame():
    require(display is not None,'NO_FRAME')
    c.playblast(**display)


def install_capture(h):
    h.rig.c=CaptureOnly()
    original=h.rig.capture
    def measured(path,witness):
        def sample():
            state=witness()
            with (folder/'capture-states.jsonl').open('a') as fp:
                fp.write(json.dumps(state)+'\n')
            return state
        return original(path,sample)
    h.rig.capture=measured


class Events(QtCore.QObject):
    count=0
    locked=False
    def eventFilter(self,w,e):
        if e.type()==QtCore.QEvent.Show and isinstance(w,QtWidgets.QDialog) and w.isWindow():
            if w.windowTitle()=='Untrusted Plugin Loading - Security Warning':
                self.count+=1
                save(folder/f'prompt-{self.count}.json',dict(name=plugin.name))
        if self.locked and e.spontaneous() and e.type() in (QtCore.QEvent.MouseButtonPress,
                QtCore.QEvent.MouseButtonRelease,QtCore.QEvent.KeyPress,QtCore.QEvent.Wheel,QtCore.QEvent.Drop):
            return True
        return False


def finish(ok):
    global finished
    if finished:
        return
    finished=True
    if dispatch:
        dispatch.closed=True
    events.locked=False
    try:
        empty_allowlist(c)
        require(events.count==(0 if visual else 1),'DIALOG_COUNT')
        if ok and not qual:
            h=dispatch.host
            require(h.owned and h.witness()==h.owned,'FINAL_OWNERSHIP')
            target=folder/'Result.ma'
            require(not target.exists(),'RESULT_EXISTS')
            c.file(target.as_posix(),exportAll=True,type='mayaAscii',preserveReferences=True)
            require(target.is_file() and target.stat().st_size>10000 and h.witness()==h.owned,'EXPORT')
            save(folder/'export.json',dict(sha256=pin(target),size=target.stat().st_size))
    except BaseException:
        (folder/'exit-error.txt').write_text(traceback.format_exc(),encoding='utf8')
        ok=False
    save(folder/'ui-result.json',dict(status='PASS' if ok else 'HOLD',dialogs=events.count,revoked=True))
    maya.utils.executeDeferred(lambda:c.quit(force=True,exitCode=0 if ok else 2))


def qualify(h):
    from modeler_lab.test_lab import sample
    from modeler_mesh import transaction, MeshError, create, verify
    from modeler_mesh.host import probe
    m=sample()
    # Seed a real Redo entry on a lab-only camera, then prove that a late failure preserves it.
    plug=h.rig.panels['front',False][2]+'.nearClipPlane'
    old=c.getAttr(plug)
    c.setAttr(plug,old+.025)
    c.undo()
    before=probe(c)
    require(not before['history']['redo_empty'],'SEED')
    compare=transaction.compare
    def reject(*args):
        compare(*args)
        raise MeshError('INJECT_AFTER_READBACK')
    transaction.compare=reject
    try:
        try:
            create(m)
        except MeshError as e:
            save(folder/'fault.json',e.receipt)
            require(e.receipt['status']=='ROLLED_BACK' and e.receipt['cause']=='INJECT_AFTER_READBACK'
                    and probe(c)==before,'ROLLBACK')
        else:
            raise ValueError('NO_FAULT')
    finally:
        transaction.compare=compare
    c.redo()
    require(abs(c.getAttr(plug)-old-.025)<1e-6,'PRIOR_REDO')
    c.undo()
    require(h.contents()==h.original,'PRIOR_UNDO')
    start=h.witness()
    h.forge_validate(m)
    receipt=h.forge_create(m)
    save(folder/'receipt.json',receipt)
    h.verify_created(m,receipt,start)
    current=h.witness()
    for i in range(2):
        h.history_check(current,start)
        require(verify(receipt)['matches'],'READBACK')
    h.capture(1)
    h.undo_owned(current)
    save(folder/'qualification.json',dict(prior_redo=True,rollback=True,cycles=2,restored=True,
                                         before=start,created=current,after=h.witness()))


def tick():
    global previous, since, equal, ready
    if finished:
        return
    try:
        require(time.monotonic()<permit['deadline'] and not (folder/'cancel').exists(),'CANCEL_OR_TIMEOUT')
        if not ready:
            require(time.monotonic()-started<90,'SETTLE')
            h=dispatch.host
            s=h.witness()
            ik=[c.getAttr('ikSystem.'+k) for k in ('handleGroupsListDirtyFlag','handleGroupsListSortedFlag')]
            if s!=previous:
                previous,since,equal=s,time.monotonic(),0
            equal+=1
            age=time.monotonic()-since
            with (folder/'settle.jsonl').open('a') as out:
                out.write(json.dumps([ik,equal,age,s['depth']])+'\n')
            if not (ik==[False,True] and equal>=3 and age>=3):
                return
            require(events.count==(0 if visual else 1) and h.contents()==h.original,'SETUP_DRIFT')
            empty_allowlist(c)
            ready=True
            save(folder/'ready.json',dict(dialog_count=events.count,trusted_paths=0,ik_ready=True,
                 equal_samples=equal,stable_seconds=age,profile_owned=True))
            if qual:
                if visual:
                    h.capture(1)
                else:
                    qualify(h)
                finish(True)
                return
        if (folder/'done').exists():
            finish(True)
            return
        dispatch.poll()
    except BaseException:
        (folder/'failure.txt').write_text(traceback.format_exc(),encoding='utf8')
        finish(False)
    finally:
        if not finished:
            QtCore.QTimer.singleShot(50 if ready else 350,tick)


def setup():
    global dispatch, started
    try:
        attestation(dict(output=str(folder),stage=permit['stage']))
        require(os.getpid()==json.loads((folder/'GO.json').read_bytes())['child_pid'],'PID')
        plan.verify(folder.parent)
        if visual:
            require(arm=='B' and folder.parent.name.startswith('views-'),'VIEWS')
            admitted.open_copy(c,folder)
            from types import SimpleNamespace
            dispatch=SimpleNamespace(host=host.Host(c,folder.parent,arm))
        elif qual:
            require(arm=='B' and folder.parent.name.startswith('qual-'),'QUAL')
            admitted.open_copy(c,folder)
            require(pin(plugin)==permit['plugin_sha256'] and not c.pluginInfo(plugin.stem,q=True,loaded=True),'PLUGIN')
            c.loadPlugin(str(plugin),quiet=True)
            empty_allowlist(c)
            require(Path(c.pluginInfo(plugin.stem,q=True,path=True)).resolve()==plugin,'PLUGIN_PATH')
            from types import SimpleNamespace
            dispatch=SimpleNamespace(host=host.Host(c,folder.parent,arm))
        else:
            dispatch=admitted.host_side(c,folder.parent,arm,permit,key)
        install_capture(dispatch.host)
        events.locked=True
        started=time.monotonic()
        QtCore.QTimer.singleShot(500,tick)
    except BaseException:
        (folder/'failure.txt').write_text(traceback.format_exc(),encoding='utf8')
        finish(False)


def start(path):
    global folder,permit,plugin,arm,events,dispatch,qual,ready,finished,previous,key,visual
    folder=Path(path)
    permit=json.loads((folder/'permit.json').read_bytes())
    key=bytes.fromhex(os.environ.pop('P01_SESSION'))
    arm=folder.name
    qual=permit['qualification']
    visual=permit['capture_only']
    if arm=='B':
        from modeler_mesh.transaction import PLUGIN as plugin
    else:
        from modeler_lab.direct import PLUGIN as plugin
    events=Events()
    dispatch=previous=None
    finished=ready=False
    QtWidgets.QApplication.instance().installEventFilter(events)
    maya.utils.executeDeferred(setup)
