"""Painter 11.1.1 bridge. Base Color is sampled only by the native material tool."""
from contextlib import contextmanager
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
import vi_color as stable
import vi_color_core as core

Qt = C.Qt
APP = W.QApplication


class PainterBridge:
    def __init__(self, sp):
        self.sp = sp
        self.main = sp.ui.get_main_window()
        self.stable = stable.PainterAdapter(sp)
        self.disabled = []
        self.native = False

    def button(self, name):
        widget = self.main.findChild(W.QToolButton, name)
        if widget is None or not widget.isEnabled():
            raise ValueError("Painter tool unavailable: " + name)
        return widget

    def validate(self):
        stack = self.sp.textureset.get_active_stack()
        ls = self.sp.layerstack
        nodes = ls.get_selected_nodes(stack)
        if len(nodes) != 1 or not isinstance(nodes[0], ls.PaintLayerNode) or ls.get_selection_type(nodes[0]) != ls.SelectionType.Content:
            raise ValueError("Select one Paint Layer and its content")
        if not self.button("Paint").isChecked():
            raise ValueError("Select the Paint tool")

    def selectors(self):
        dock = self.main.findChild(W.QDockWidget, "Tool")
        return {w.toolTip(): w for w in dock.findChildren(W.QToolButton, "channelSelector") if w.isVisible()} if dock else {}

    def color_zone(self):
        zones=[]
        for box in self.main.findChildren(W.QWidget,"SourceParametersView"):
            title=box.findChild(W.QLabel,"dropzone_title")
            if box.isVisible() and title and title.text().casefold()=="<b>base color</b>":
                zones.extend(w for w in box.findChildren(W.QToolButton,"colorZone") if w.isVisible() and w.isEnabled())
        if len(zones)!=1:
            raise ValueError("Show Paint Properties and enable uniform Base color")
        return zones[0]

    @contextmanager
    def editor(self):
        self.validate()
        def visible():
            return [w for w in APP.topLevelWidgets() if w.isVisible() and w.metaObject().className() == "Alg::ColorWidget"]
        editors = visible()
        opened = None
        if not editors:
            self.color_zone().click()
            editors = visible()
            opened = editors[0] if len(editors) == 1 else None
        try:
            if len(editors) != 1:
                raise ValueError("Brush color editor unavailable")
            yield self.stable.brush_hex_editor()
        finally:
            if opened is not None:
                opened.close()

    def brush(self, color=None):
        with self.editor() as field:
            if color is not None:
                value = core.normalize(color)[1:]
                field.setText(value)
                field.textEdited.emit(value)
                field.editingFinished.emit()
            return core.normalize(field.text())

    def restore_focus(self, view=None):
        if view is None:
            view = next((w for w in self.main.findChildren(W.QWidget) if w.isVisible() and w.metaObject().className()=="Alg::PaintViewer"), None)
        if view is not None:
            view.window().activateWindow()
            view.setFocus(Qt.OtherFocusReason)

    def viewer(self, point):
        w = APP.widgetAt(point)
        if w is not None and w.metaObject().className() == "Alg::PaintViewer" and w.objectName() in ("Viewer3D","TextureViewer"):
            return w
        return None

    def arm(self):
        self.validate()
        # Opening a native dialog during key-down can cause a spontaneous key release.
        self.color_zone()
        channels = self.selectors()
        if "Base color" not in channels or not channels["Base color"].isChecked():
            raise ValueError("Enable the Base color brush channel")
        try:
            for name, widget in channels.items():
                if name != "Base color" and widget.isChecked():
                    widget.click()
                    self.disabled.append(name)
            if any(w.isChecked() for n,w in self.selectors().items() if n != "Base color"):
                raise ValueError("Could not isolate Base color")
            picker = self.button("Material_picker")
            if not picker.isChecked():picker.click()
            self.native = picker.isChecked()
            if not self.native:
                raise ValueError("Painter material picker unavailable")
        except Exception:
            self.disarm()
            raise

    def disarm(self):
        try:
            if self.native:
                picker=self.main.findChild(W.QToolButton,"Material_picker")
                if picker and picker.isEnabled() and picker.isChecked():picker.click()
                paint=self.main.findChild(W.QToolButton,"Paint")
                if paint and paint.isEnabled() and not paint.isChecked() and paint.defaultAction():
                    paint.defaultAction().trigger()
        finally:
            self.native = False
            channels = self.selectors()
            for name in self.disabled:
                if name in channels and not channels[name].isChecked():
                    channels[name].click()
            self.disabled.clear()

    def native_pick(self, view, point):
        if not self.native or not self.button("Material_picker").isChecked() or self.viewer(point) is not view:
            raise ValueError("Place the cursor on the model or texture")
        local = C.QPointF(view.mapFromGlobal(point))
        scene = C.QPointF(view.window().mapFromGlobal(point))
        for kind,button,held in ((C.QEvent.MouseMove,Qt.NoButton,Qt.NoButton),
                                 (C.QEvent.MouseButtonPress,Qt.LeftButton,Qt.LeftButton),
                                 (C.QEvent.MouseButtonRelease,Qt.LeftButton,Qt.NoButton)):
            if not self.button("Material_picker").isChecked():
                break
            APP.sendEvent(view,G.QMouseEvent(kind,local,scene,C.QPointF(point),button,held,Qt.NoModifier))
        if self.button("Material_picker").isChecked() or not self.button("Paint").isChecked():
            raise ValueError("Painter did not complete the material pick")
        self.disarm()
        return self.brush()

