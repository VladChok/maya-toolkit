from contextlib import contextmanager

from maya import cmds
from maya.api import OpenMaya as om
from maya.api import OpenMayaUI as omui
from PySide6 import QtCore, QtGui, QtWidgets
from shiboken6 import isValid, wrapInstance

from . import scene
from .geometry import cross, frame, transform


@contextmanager
def context_edit():
    # Context creation, setToolTo and deleteUI are undoable Maya commands.
    # Keep these synchronous UI-only operations off the artist's geometry queue.
    enabled = cmds.undoInfo(q=True, state=True)
    if enabled:
        cmds.undoInfo(stateWithoutFlush=False)
    try:
        yield
    finally:
        if enabled:
            cmds.undoInfo(stateWithoutFlush=True)


class Overlay(QtWidgets.QWidget):
    """Transient wire preview, transparent to pointer events."""

    def __init__(self, parent):
        flags = (
            QtCore.Qt.Tool
            | QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowTransparentForInput
            | QtCore.Qt.WindowDoesNotAcceptFocus
            | QtCore.Qt.NoDropShadowWindowHint
        )
        super().__init__(parent, flags)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.lines = []

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setPen(QtGui.QPen(QtGui.QColor("#76beff"), 1.4))
        painter.drawLines(self.lines)
        painter.end()


class Brush(QtCore.QObject):
    def __init__(self, panel):
        super().__init__(panel)
        self.panel = panel
        self.timer = QtCore.QTimer(panel)
        self.timer.setInterval(32)
        self.timer.timeout.connect(self.preview)
        self.context = None
        self.overlay = None
        self.targets = None
        self.armed = False
        self.previous = None
        self.event_position = None

    def start(self, selected_only):
        self.stop()
        if selected_only:
            paths = [scene.selection_target()[1]]
        else:
            paths = [
                scene.dag(name)
                for name in cmds.ls(dag=True, allPaths=True, type="mesh", noIntermediate=True, long=True)
                or []
            ]
        if not paths:
            raise ValueError("No polygon surface in scene")
        self.targets = scene.Targets(paths)
        self.previous = cmds.currentCtx()
        with context_edit():
            self.context = cmds.draggerContext(
                cursor="crossHair",
                pressCommand=self.press,
                releaseCommand=self.release,
                dragCommand=self.preview,
                finalize=self.finalize,
                undoMode="step",
            )
            cmds.setToolTo(self.context)
        QtWidgets.QApplication.instance().installEventFilter(self)
        self.panel.lock.setEnabled(False)
        self.timer.start()

    def eventFilter(self, watched, event):
        if event.type() == QtCore.QEvent.KeyPress and event.key() == QtCore.Qt.Key_Escape:
            self.stop()
            return True
        if event.type() in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonRelease):
            self.event_position = event.globalPosition().toPoint()
        return False

    def finalize(self, *_):
        QtWidgets.QApplication.instance().removeEventFilter(self)
        self.timer.stop()
        self.armed = False
        self.targets = None
        self.clear_overlay()
        self.panel.lock.setEnabled(True)
        self.panel.brush_button.setChecked(False)

    def clear_overlay(self):
        if self.overlay is not None and isValid(self.overlay):
            self.overlay.hide()
            self.overlay.deleteLater()
        self.overlay = None

    def stop(self):
        with context_edit():
            if self.context and self.context == cmds.currentCtx():
                cmds.setToolTo(
                    self.previous
                    if self.previous and cmds.contextInfo(self.previous, exists=True)
                    else "selectSuperContext"
                )
            if self.context and cmds.draggerContext(self.context, exists=True):
                cmds.deleteUI(self.context, toolContext=True)
        self.context = None
        self.finalize()

    def sample(self, event_position=None):
        panel = cmds.getPanel(underPointer=True)
        if not panel or cmds.getPanel(typeOf=panel) != "modelPanel" or self.targets is None:
            return None
        view = omui.M3dView.getM3dViewFromModelPanel(panel)
        widget = wrapInstance(int(view.widget()), QtWidgets.QWidget)
        pos = widget.mapFromGlobal(QtGui.QCursor.pos() if event_position is None else event_position)
        if not widget.rect().contains(pos):
            return None
        sx = view.portWidth() / max(1, widget.width())
        sy = view.portHeight() / max(1, widget.height())
        origin, direction = om.MPoint(), om.MVector()
        view.viewToWorld(int(pos.x() * sx), view.portHeight() - 1 - int(pos.y() * sy), origin, direction)
        # Resolve isolate-select membership to mesh instance paths.
        allowed = None
        if cmds.isolateSelect(panel, q=True, state=True):
            members = cmds.isolateSelect(panel, q=True, viewObjects=True)
            items = (cmds.sets(members, q=True) or []) if members else []
            allowed = set(cmds.ls(items, dag=True, shapes=True, long=True) or []) if items else set()
        hit = self.targets.hit(origin, direction.normal(), allowed)
        if hit is None:
            return None
        normal = hit[2]
        up = (0, 1, 0) if abs(normal[1]) < 0.99999 else (0, 0, 1)
        tangent = cross(up, normal)
        placement = scene.Placement(frame(hit[2], tangent), hit[1])
        return placement, view, widget, sx, sy

    def preview(self, *_):
        try:
            sample = self.sample()
            if not sample:
                if self.overlay is not None and isValid(self.overlay):
                    self.overlay.hide()
                return
            placement, view, widget, sx, sy = sample
            if self.overlay is None or not isValid(self.overlay) or self.overlay.parentWidget() != widget:
                self.clear_overlay()
                self.overlay = Overlay(widget)
            self.overlay.setGeometry(QtCore.QRect(widget.mapToGlobal(QtCore.QPoint(0, 0)), widget.size()))
            preset = self.panel.preset
            m = placement.matrix(preset, self.panel.settings())
            projected = [view.worldToView(om.MPoint(*transform(p, m))) for p in preset.points]

            def point(v):
                return QtCore.QPointF(v[0] / sx, (view.portHeight() - 1 - v[1]) / sy)

            self.overlay.lines = [
                QtCore.QLineF(point(projected[a]), point(projected[b]))
                for a, b, _ in self.panel.edges
                if projected[a][2] and projected[b][2]
            ]
            self.overlay.show()
            self.overlay.update()
        except (ValueError, RuntimeError) as exc:
            self.stop()
            cmds.warning(str(exc))

    def press(self, *_):
        self.armed = cmds.draggerContext(self.context, q=True, button=True) == 1 and self.sample(self.event_position) is not None

    def release(self, *_):
        armed, self.armed = self.armed, False
        if armed:
            sample = self.sample(self.event_position)
            if sample:
                self.panel.last = scene.stamp(self.panel.preset, self.panel.settings(), sample[0])
