"""P01.1 measurements, exclusively inside a witnessed disposable Maya GUI."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import time

from maya_toolkit.code_mode.p031.reconciliation import digest
from maya_toolkit.code_mode.p032b.ui import StableHost, attestation


PINS = {
    'fixture-main.ma': '8362705afefa9c78d2538cb520d477ceac14dadcc67f9e274e501baf6abcd692',
    'fixture-reference.ma': '3e8163f550a42a2b99c2b99b9745266c0572d9f174400afbe91e22a2eade0783',
    'texture.ppm': '8dee30e2caa26a23f15a2e903788b34b4bd247a15ccb4feed7ec8b3db1bc71ee',
}
WINDOW_SECONDS = 4.0


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def confirm(value, reason):
    if not value:
        raise RuntimeError(reason)


def prepare_fixture(host):
    import maya.cmds as c
    from maya_toolkit.code_mode.v1.install import plain
    confirm(os.getpid() == host.cfg['child_pid'], 'OWNED_HOST_REQUIRED')
    attestation(host.cfg)
    if host.cfg.get('qualification_viewport'):
        # The common QA guard also wraps the comparator's original installed
        # runtime without altering that release's files.
        path=Path(__file__).resolve().parents[2]/'scripts/maya_toolkit/code_mode/p032b/viewport.py'
        spec=importlib.util.spec_from_file_location('forge_study_viewport',path)
        guard=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        guard.install(host)
    study = host.cfg['camera_study']
    root = plain(study['fixture'])
    confirm(all(file_sha(plain(root / name)) == pin for name, pin in PINS.items()), 'INPUT_PIN_DRIFT')
    confirm(not (root / 'missing.png').exists(), 'FIXTURE_MISSING_TEXTURE_PRESENT')
    host.scene_file = host.out / 'fixture-main.ma'
    with host.scene_file.open('xb') as copied:
        copied.write((root / 'fixture-main.ma').read_bytes())
    confirm(file_sha(host.scene_file) == PINS['fixture-main.ma'], 'SESSION_SCENE_PIN')
    c.file(str(host.scene_file), open=True, force=True, executeScriptNodes=False, prompt=False)
    host.reference_file = root / 'fixture-reference.ma'
    host.texture, host.missing = 'P032_texture', 'P032_missing'
    confirm(Path(c.referenceQuery('qaRefRN', filename=True, withoutCopyNumber=True)).resolve() == host.reference_file
            and Path(c.getAttr(host.texture + '.fileTextureName')).resolve() == root / 'texture.ppm'
            and Path(c.getAttr(host.missing + '.fileTextureName')).resolve() == root / 'missing.png',
            'RESOLVED_FIXTURE_INPUTS_CHANGED')
    host.plugin_node = 'P032_plugin'
    if not c.objExists(host.plugin_node + '.payload'):
        host.plugin_node = None
        host.setup_plugin(c)
    confirm(host.plugin_node == 'P032_plugin', 'EXPECTED_TEST_SOLVER_UNAVAILABLE')
    host.file_pins = {str(root / name): pin for name, pin in PINS.items()}
    host.file_pins[str(host.scene_file)] = PINS['fixture-main.ma']
    host.save('initial-file-pins.json', host.file_pins)
    host.log('staged_scene_opened', arm=study['arm'], utc_ns=time.time_ns(),
             camera_uuids=[c.ls(n,uuid=True) for n in ('|persp','|persp|perspShape')])


def verify_camera(snapshot):
    attrs = snapshot['attributes']
    confirm([attrs['|persp']['translate' + axis] for axis in 'XYZ'] == [[28.,False],[21.,False],[28.,False]]
            and attrs['|persp|perspShape']['centerOfInterest'] == [44.82186966202994,False],
            'STAGED_CAMERA_CHANGED')


def save_sample(host, name, data):
    host.save(name, data)
    host.log('camera_sample', file=name, utc_ns=time.time_ns(), fingerprint=digest(data))


def observe_view(host):
    from PySide6 import QtCore, QtWidgets
    events = {getattr(QtCore.QEvent.Type,name):name for name in
              ('Wheel','MouseButtonPress','MouseButtonRelease','WindowActivate','WindowDeactivate','Resize')}
    class Observer(QtCore.QObject):
        def eventFilter(self, widget, event):
            kind = events.get(event.type())
            if kind and event.spontaneous() and isinstance(widget, QtWidgets.QWidget):
                host.log('view_event', kind=kind, widget=widget.metaObject().className(), utc_ns=time.time_ns())
            return False
    host.view_observer = Observer()
    QtWidgets.QApplication.instance().installEventFilter(host.view_observer)


def send_fixture_wheel(host):
    from PySide6 import QtCore, QtGui, QtWidgets
    import maya.cmds as cmds
    from maya.OpenMayaUI import M3dView
    from shiboken6 import wrapInstance
    panels=[p for p in cmds.getPanel(visiblePanels=True) if cmds.getPanel(typeOf=p)=='modelPanel'
            and cmds.modelPanel(p,q=True,camera=True) in ('persp','perspShape','|persp','|persp|perspShape')]
    confirm(len(panels)==1,'SINGLE_VISIBLE_PERSPECTIVE_REQUIRED')
    view=M3dView()
    M3dView.getM3dViewFromModelPanel(panels[0],view)
    widget=wrapInstance(int(view.widget()),QtWidgets.QWidget)
    confirm(widget.inherits('QmayaGLWidget') and widget.isVisible(),'OWNED_VISIBLE_GL_WIDGET_REQUIRED')
    pos=widget.rect().center()
    event=QtGui.QWheelEvent(QtCore.QPointF(pos),QtCore.QPointF(widget.mapToGlobal(pos)),QtCore.QPoint(),
                            QtCore.QPoint(0,120),QtCore.Qt.NoButton,QtCore.Qt.NoModifier,QtCore.Qt.NoScrollPhase,False)
    QtWidgets.QApplication.sendEvent(widget,event)
    host.log('test_wheel_sent',arm=host.cfg['camera_study']['arm'],angle_y=120,utc_ns=time.time_ns())


class PlainCamera(StableHost):
    def finish_control(self, status, error=None):
        self.monitor.stop()
        final_pins = {name:file_sha(Path(name)) if Path(name).is_file() else None
                      for name in getattr(self,'file_pins',{})}
        self.save('final-file-pins.json', final_pins)
        if final_pins != getattr(self,'file_pins',{}):
            status, error = 'HOLD', 'FILE_PIN_DRIFT'
        self.result.update(status=status, error=error, bridge_loaded='mesh_scout_maya' in sys.modules,
                           native_calls=[], arm=self.cfg['camera_study']['arm'])
        if self.result['bridge_loaded']:
            self.result.update(status='HOLD',error='BRIDGE_PRESENT_IN_PLAIN_CONTROL')
        self.save('ui-result.json',self.result)
        self.quit_host(0 if self.result['status']=='PASS' else 2)

    def poll(self):
        try:
            confirm(not (self.out/'launcher-hold.json').is_file(),'LAUNCHER_HOLD')
            if time.monotonic()-self.started > 72:
                raise RuntimeError('PLAIN_CONTROL_DEADLINE')
            if self.phase=='WAIT_GO':
                if not (self.out/'GO.json').is_file():
                    return
                self.cfg.update(json.loads((self.out/'GO.json').read_bytes()))
                observe_view(self)
                prepare_fixture(self)
                self.phase='SETTLE'
                self.next_sample=0
                self.last_key=None
                self.warmup=0
                return
            now=time.monotonic()
            if self.phase=='SETTLE':
                if now < self.next_sample:
                    return
                self.next_sample=now+.45
                data=self.oracle()
                key=digest(data)
                if key!=self.last_key:
                    self.warmup+=1
                    save_sample(self,f'warmup-{self.warmup:02}.json',data)
                    self.last_key=key
                    self.stable_since=now
                verify_camera(data)
                ik=data['attributes']['ikSystem']
                if (now-self.stable_since < 3 or ik['handleGroupsListDirtyFlag'][0] is not False
                        or ik['handleGroupsListSortedFlag'][0] is not True):
                    return
                self.initial=data
                save_sample(self,'preservation-before.json',data)
                self.t0=time.monotonic()
                self.additional=0
                self.wheel_steps=0
                self.phase='WINDOW'
                return
            elapsed=now-self.t0
            arm=self.cfg['camera_study']['arm']
            if arm.startswith('wheel-') and self.wheel_steps<4 and elapsed >= (1,1.5,2,2.5)[self.wheel_steps]:
                if self.wheel_steps%2==0:
                    send_fixture_wheel(self)
                else:
                    data=self.oracle()
                    save_sample(self,f'window-wheel-{self.wheel_steps//2+1}.json',data)
                    if arm=='wheel-guarded':
                        confirm(data==self.initial,'PRESERVATION_FAILED')
                self.wheel_steps+=1
            if elapsed >= WINDOW_SECONDS:
                final=self.oracle()
                save_sample(self,'preservation-after.json',final)
                confirm(final==self.initial,'PRESERVATION_FAILED')
                self.result.update(elapsed=elapsed,initial=digest(self.initial),final=digest(final))
                self.finish_control('PASS')
            elif self.cfg['camera_study']['arm']=='snapshot' and elapsed >= .45*(self.additional+1):
                self.additional+=1
                data=self.oracle()
                save_sample(self,f'window-{self.additional:02}.json',data)
                confirm(data==self.initial,'PRESERVATION_FAILED')
        except Exception as exc:
            self.finish_control('HOLD',str(exc))


_host = None


def start(request):
    from PySide6 import QtCore
    def begin():
        global _host
        arm=json.loads(Path(request).read_bytes())['camera_study']['arm']
        if arm in ('idle','snapshot','wheel-open','wheel-guarded'):
            _host=PlainCamera(request)
        else:
            from forge_camera_connected import ConnectedCamera
            _host=ConnectedCamera(request)
    QtCore.QTimer.singleShot(1500,begin)
