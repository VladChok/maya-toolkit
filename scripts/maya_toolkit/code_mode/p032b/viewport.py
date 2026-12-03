"""Wheel isolation for a specifically opted-in disposable QA viewport."""
import json
import os
from pathlib import Path
import time


def consume(watched,event,wheel_type):
    if event.type()!=wheel_type or not watched.inherits('QmayaGLWidget'):
        return False
    event.accept()
    return True


def install(host):
    if not host.cfg.get('qualification_viewport'):
        return
    import maya.cmds as cmds
    from PySide6 import QtCore, QtWidgets
    if (json.loads((host.out/'GO.json').read_bytes())!={'child_pid':os.getpid()}
            or Path(cmds.internalVar(userAppDir=True)).resolve()!=host.out/'profile'):
        raise RuntimeError('QUALIFICATION_VIEWPORT_REQUIRES_OWNED_GUI')

    class WheelFilter(QtCore.QObject):
        def eventFilter(self, watched, event):
            if consume(watched,event,QtCore.QEvent.Type.Wheel):
                host.log('qa_viewport_wheel_consumed',angle_y=event.angleDelta().y(),
                         spontaneous=event.spontaneous(),utc_ns=time.time_ns())
                return True
            return False

    host.viewport_wheel_filter=WheelFilter()
    QtWidgets.QApplication.instance().installEventFilter(host.viewport_wheel_filter)
    host.log('qa_viewport_filter_installed',utc_ns=time.time_ns())
