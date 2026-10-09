# -*- coding: utf-8 -*-
"""Custom modeling marking menu for Maya 2026.

Bind ``press()`` to a hotkey press and ``release()`` to the same hotkey's
release command.
"""

from __future__ import print_function

import importlib
import os

import maya.cmds as cmds
from PySide6 import QtCore, QtGui, QtWidgets


MENU_NAME = "vladModelingPieMenu"
PRESS_RUNTIME = "VladModelingPiePress"
RELEASE_RUNTIME = "VladModelingPieRelease"
PRESS_NAME_COMMAND = "VladModelingPiePressNameCommand"
RELEASE_NAME_COMMAND = "VladModelingPieReleaseNameCommand"
ICON_DIR = os.environ.get("MAYA_MODELING_PIE_ICON_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons"))
ICONS = {
    "thickness": "thickness.png",
    "create": "create_update.png",
    "pivot": "center_pivot.png",
    "load": "load.png",
    "apply": "apply.png",
    "remove": "remove.png",
    "history": "history.png",
    "freeze": "freeze.png",
}

_POPUP = None
_CLICK_WATCHER = None
_DEFERRED_ACTION = None


def _reload(module):
    try:
        return importlib.reload(module)
    except Exception:
        return module


def open_live_thickness(*_):
    import live_thickness_tool
    _reload(live_thickness_tool).show()


def create_update_thickness(*_):
    import live_thickness_tool
    _reload(live_thickness_tool)
    if not cmds.window(live_thickness_tool.WINDOW, exists=True):
        live_thickness_tool.show()
    live_thickness_tool.create_or_update()


def load_thickness(*_):
    import live_thickness_tool
    _reload(live_thickness_tool)
    if not cmds.window(live_thickness_tool.WINDOW, exists=True):
        live_thickness_tool.show()
    live_thickness_tool.load_from_selected()


def apply_thickness(*_):
    import live_thickness_tool
    _reload(live_thickness_tool)
    live_thickness_tool.apply()


def remove_thickness(*_):
    import live_thickness_tool
    _reload(live_thickness_tool)
    live_thickness_tool.remove()


def center_pivot(*_):
    import center_pivot_fast
    _reload(center_pivot_fast).run()


def delete_history(*_):
    selection = cmds.ls(selection=True, long=True) or []
    if not selection:
        cmds.warning("Delete History: select an object first.")
        return
    cmds.delete(selection, constructionHistory=True)


def freeze_transforms(*_):
    selection = cmds.ls(selection=True, long=True) or []
    if not selection:
        cmds.warning("Freeze Transforms: select an object first.")
        return
    cmds.makeIdentity(selection, apply=True, translate=True, rotate=True, scale=True)


def _build_menu(menu, *_):
    cmds.popupMenu(menu, edit=True, deleteAllItems=True)

    def icon_item(key, tooltip, position, command):
        cmds.menuItem(
            parent=menu,
            label=" ",
            annotation=tooltip,
            image=os.path.join(ICON_DIR, ICONS[key]).replace("\\", "/"),
            radialPosition=position,
            command=command,
        )

    # Radial positions: N, NE, E, SE, S, SW, W, NW.
    icon_item("thickness", "Live Thickness", "N", open_live_thickness)
    icon_item("create", "Create / Update Thickness", "NE", create_update_thickness)
    icon_item("pivot", "Center Pivot", "E", center_pivot)
    icon_item("load", "Load Thickness", "SE", load_thickness)
    icon_item("apply", "Apply Thickness", "S", apply_thickness)
    icon_item("remove", "Remove Thickness", "SW", remove_thickness)
    icon_item("history", "Delete History", "W", delete_history)
    icon_item("freeze", "Freeze Transforms", "NW", freeze_transforms)


class _PiePopup(QtWidgets.QWidget):
    SIZE = 430
    BUTTON_W = 112
    BUTTON_H = 92

    ITEMS = (
        ("thickness", "Live\nThickness", 159, 8, open_live_thickness),
        ("create", "Create /\nUpdate", 292, 48, create_update_thickness),
        ("pivot", "Center\nPivot", 310, 169, center_pivot),
        ("load", "Load\nThickness", 292, 290, load_thickness),
        ("apply", "Apply\nThickness", 159, 330, apply_thickness),
        ("remove", "Remove\nThickness", 26, 290, remove_thickness),
        ("history", "Delete\nHistory", 8, 169, delete_history),
        ("freeze", "Freeze\nTransforms", 26, 48, freeze_transforms),
    )

    def __init__(self):
        super(_PiePopup, self).__init__(None)
        self.setWindowFlags(
            QtCore.Qt.Popup
            | QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.NoDropShadowWindowHint
        )
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        self.setFixedSize(self.SIZE, self.SIZE)

        plate = QtWidgets.QFrame(self)
        plate.setGeometry(115, 115, 200, 200)
        plate.setStyleSheet(
            "QFrame { background: rgba(30, 34, 38, 210); "
            "border: 2px solid #69747a; border-radius: 100px; }"
        )

        title = QtWidgets.QLabel("MODELING", self)
        title.setAlignment(QtCore.Qt.AlignCenter)
        title.setGeometry(150, 196, 130, 38)
        title.setStyleSheet(
            "color: #dce7ea; font-size: 13px; font-weight: bold; "
            "background: transparent;"
        )

        for key, label, x, y, command in self.ITEMS:
            button = QtWidgets.QToolButton(self)
            button.setGeometry(x, y, self.BUTTON_W, self.BUTTON_H)
            button.setText(label)
            button.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
            button.setIcon(QtGui.QIcon(os.path.join(ICON_DIR, ICONS[key])))
            button.setIconSize(QtCore.QSize(52, 52))
            button.setToolTip(label.replace("\n", " "))
            button.setStyleSheet(
                "QToolButton { color: #eef4f5; background: rgba(52, 57, 61, 238); "
                "border: 1px solid #7a858a; border-radius: 9px; "
                "font-size: 12px; padding: 3px; }"
                "QToolButton:hover { background: #526a70; border: 2px solid #58d5df; }"
                "QToolButton:pressed { background: #34474b; }"
            )
            button.clicked.connect(
                lambda checked=False, action=command: self._run(action)
            )

    def _run(self, command):
        global _DEFERRED_ACTION
        _DEFERRED_ACTION = command
        self.hide()
        close_popup()
        cmds.evalDeferred(_execute_deferred_action)

    def show_at(self, global_pos):
        screen = QtGui.QGuiApplication.screenAt(global_pos)
        if screen is None:
            screen = QtGui.QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        x = global_pos.x() - self.width() // 2
        y = global_pos.y() - self.height() // 2
        x = max(area.left(), min(x, area.right() - self.width()))
        y = max(area.top(), min(y, area.bottom() - self.height()))
        self.move(x, y)
        self.show()
        self.raise_()
        self.activateWindow()


class _ClickWatcher(QtCore.QObject):
    def eventFilter(self, watched, event):
        if (
            event.type() == QtCore.QEvent.MouseButtonPress
            and event.button() == QtCore.Qt.LeftButton
        ):
            pos = QtGui.QCursor.pos()
            _remove_click_watcher()
            QtCore.QTimer.singleShot(0, lambda: show_popup(pos))
            return True
        return False


def _remove_click_watcher():
    global _CLICK_WATCHER
    if _CLICK_WATCHER is not None:
        app = QtWidgets.QApplication.instance()
        if app is not None:
            app.removeEventFilter(_CLICK_WATCHER)
        _CLICK_WATCHER.deleteLater()
        _CLICK_WATCHER = None


def close_popup():
    global _POPUP
    if _POPUP is not None:
        _POPUP.close()
        _POPUP.deleteLater()
        _POPUP = None


def _execute_deferred_action():
    """Run the chosen action after the popup has completely closed."""
    global _DEFERRED_ACTION
    action = _DEFERRED_ACTION
    _DEFERRED_ACTION = None
    if action:
        action()


def show_popup(position=None):
    global _POPUP
    close_popup()
    _POPUP = _PiePopup()
    _POPUP.show_at(position or QtGui.QCursor.pos())


def press():
    """Wait for the next LMB click, then open the large radial menu there."""
    global _CLICK_WATCHER
    release()
    app = QtWidgets.QApplication.instance()
    if app is None:
        cmds.warning("Modeling Pie: Maya QApplication was not found.")
        return
    _CLICK_WATCHER = _ClickWatcher(app)
    app.installEventFilter(_CLICK_WATCHER)


def release():
    """Close the popup and cancel click waiting when Alt+A is released."""
    _remove_click_watcher()
    close_popup()
    if cmds.popupMenu(MENU_NAME, exists=True):
        cmds.deleteUI(MENU_NAME)


def _ensure_runtime_command(name, annotation, command):
    kwargs = {
        "annotation": annotation,
        "category": "Vlad Tools",
        "commandLanguage": "python",
        "command": command,
    }
    if cmds.runTimeCommand(name, exists=True):
        cmds.runTimeCommand(name, edit=True, **kwargs)
    else:
        cmds.runTimeCommand(name, **kwargs)


def _ensure_name_command(name, annotation, runtime_command):
    try:
        cmds.nameCommand(
            name,
            annotation=annotation,
            command=runtime_command,
            sourceType="mel",
        )
    except RuntimeError:
        pass


def install_alt_a():
    """Install the menu on Alt+A press/release in the active Hotkey Set."""
    press_code = (
        "import vlad_modeling_pie\n"
        "vlad_modeling_pie.press()"
    )
    release_code = (
        "import vlad_modeling_pie\n"
        "vlad_modeling_pie.release()"
    )

    old_press = cmds.hotkey(
        "a", altModifier=True, query=True, name=True
    ) or "<empty>"
    old_release = cmds.hotkey(
        "a", altModifier=True, query=True, releaseName=True
    ) or "<empty>"

    _ensure_runtime_command(PRESS_RUNTIME, "Open Vlad Modeling Pie", press_code)
    _ensure_runtime_command(RELEASE_RUNTIME, "Close Vlad Modeling Pie", release_code)
    _ensure_name_command(
        PRESS_NAME_COMMAND, "Open Vlad Modeling Pie", PRESS_RUNTIME
    )
    _ensure_name_command(
        RELEASE_NAME_COMMAND, "Close Vlad Modeling Pie", RELEASE_RUNTIME
    )

    cmds.hotkey(
        keyShortcut="a",
        altModifier=True,
        name=PRESS_NAME_COMMAND,
        releaseName=RELEASE_NAME_COMMAND,
    )
    cmds.savePrefs(hotkeys=True)

    print("[Vlad Modeling Pie] Installed on Alt+A")
    print("Previous press command: {}".format(old_press))
    print("Previous release command: {}".format(old_release))
    cmds.inViewMessage(
        assistMessage="Modeling Pie installed: <hl>Alt+A, then LMB</hl>",
        position="topCenter",
        fade=True,
    )
    return old_press, old_release


if __name__ == "__main__":
    press()
