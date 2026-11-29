"""Session-scoped VI Color RC for the approved 11.1.1 host."""
import os
import sys
from pathlib import Path
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from substance_painter import application, ui
import substance_painter as sp
import substance_painter.textureset
import substance_painter.layerstack

root=Path(__file__).resolve().parents[1]
panel=action=picker=None

def start_plugin():
    global panel,action,picker
    if panel is not None:return
    if str(application.version())!="11.1.1":
        raise RuntimeError("VI Color P02.2 RC requires Painter 11.1.1")
    location=str(root/"modules")
    sys.path.insert(0,location)
    try:
        from vi_trial_painter import PainterBridge
        from vi_trial_palette import Palette
        from vi_trial_input import Picker
    finally:
        sys.path.remove(location)
    import vi_color as stable
    import vi_color_core as core
    panel=Palette(PainterBridge(sp),os.environ.get("VI_COLOR_TRIAL_PALETTE") or core.state_path())
    picker=Picker(panel);panel.input=picker
    action=G.QAction("VI Color · Artist RC",panel)
    action.setShortcut(G.QKeySequence("Alt+Shift+V"))
    action.setShortcutContext(C.Qt.ApplicationShortcut)
    def toggle():
        if stable._panel and stable._panel.isVisible():stable._panel.hide()
        panel.toggle()
    action.triggered.connect(toggle)
    try:
        ui.add_action(ui.ApplicationMenu.Edit,action)
        W.QApplication.instance().installEventFilter(picker)
    except Exception:
        close_plugin();raise

def close_plugin():
    global panel,action,picker
    if picker:
        W.QApplication.instance().removeEventFilter(picker);picker.detach()
    if action:ui.delete_ui_element(action)
    if panel:panel.hide();panel.deleteLater()
    action=panel=picker=None

