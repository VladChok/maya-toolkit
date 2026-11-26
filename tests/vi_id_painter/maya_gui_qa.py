"""Run from an isolated Maya GUI with CLEAR available in PYTHONPATH."""

import os
from pathlib import Path
import time
import traceback
from types import SimpleNamespace

from maya import OpenMaya as om, OpenMayaUI as omui, cmds, utils
from PySide6 import QtCore, QtTest

from clear import clear_core, clear_panels
from VIIDPainter import integration, maya_scene as scene, protocol


ROOT = Path(os.environ["VI_ID_QA_DIR"])
QA = SimpleNamespace(report={})


def guarded(action, *args):
    try:
        action(*args)
    except Exception:
        QA.report["error"] = traceback.format_exc()
        protocol.write_json(ROOT / "maya_gui_qa.json", QA.report)


def later(action, *args, delay=300):
    QtCore.QTimer.singleShot(delay, lambda: guarded(action, *args))


def wait_for(predicate, callback, seconds=70):
    deadline = time.monotonic() + seconds

    def poll():
        if predicate():
            callback()
        elif time.monotonic() > deadline:
            raise RuntimeError(f"Timed out waiting for {callback.__name__}: {QA.panel.status.text()}")
        else:
            later(poll)

    poll()


def open_scene(name, nodes):
    if QA.panel.preview_button.isChecked():
        QA.panel.preview_button.click()
    cmds.file(str(ROOT / name), open=True, force=True)
    cmds.selectMode(object=True)
    cmds.select(nodes, replace=True)
    cmds.setAttr("persp.rotate", -12, 26, 0, type="double3")
    cmds.viewFit("persp", fitFactor=0.8)
    for model_panel in cmds.getPanel(type="modelPanel") or []:
        if cmds.modelEditor(model_panel, query=True, exists=True):
            cmds.modelEditor(model_panel, edit=True, displayAppearance="smoothShaded", grid=False,
                             selectionHiliteDisplay=False)
    QA.panel.refresh()


def show():
    cmds.file(new=True, force=True)
    window = clear_panels.main_window()
    window.show()
    window.resize(1500, 890)
    QA.clear = clear_core.show()
    if not QA.clear.minimal:
        QA.clear.toggle()
    integration.install_clear()
    integration.install_clear()
    assert QA.clear.document["ui"]["favorites"].count(integration.PANEL_ID) == 1
    assert QA.clear.file.is_file()
    QA.clear.run(integration.PANEL_ID)
    QA.panel = QA.clear.shell.host.widgets[integration.PANEL_ID]
    workspace_control = QA.clear.shell.host.prefix + integration.PANEL_ID
    assert cmds.workspaceControl(workspace_control, query=True, visible=True)
    QA.report["clear_native_dock"] = workspace_control
    open_scene("Synthetic_Updated.ma", ["Demo_A", "Demo_B"])
    later(use_panel, delay=1800)


def use_panel():
    panel = QA.panel
    shapes = cmds.ls("Demo_AShape", type="mesh", long=True, noIntermediate=True) or []
    if not shapes:
        open_scene("Synthetic_Updated.ma", ["Demo_A", "Demo_B"])
        shapes = cmds.ls("Demo_AShape", type="mesh", long=True, noIntermediate=True) or []
    assert len(shapes) == 1, (cmds.file(query=True, sceneName=True), shapes)
    panel.mode.setCurrentText("Face")
    cmds.select(f"{shapes[0]}.f[1]", replace=True)
    panel.refresh()
    item = next(panel.swatches.item(index) for index in range(panel.swatches.count())
                if panel.swatches.item(index).text() == "Fabric")
    QtTest.QTest.mouseClick(panel.swatches.viewport(), QtCore.Qt.MouseButton.LeftButton,
                            pos=panel.swatches.visualItemRect(item).center())
    assert panel.status.text() == "Painted 1 polygons.", panel.status.text()
    assert scene.pick(scene.selected_faces("Face")).name == "Fabric"
    QA.report["swatch_click"] = True
    panel.mode.setCurrentText("Object")
    cmds.select("Demo_A", "Demo_B", replace=True)
    panel.refresh()
    panel.preview_button.click()
    assert panel.preview_button.isChecked()
    panel.output.setText(str(ROOT / "Gui_Bakes"))
    panel.resolution.setCurrentText("512")
    panel.bake_button.click()
    wait_for(lambda: panel.last_bake is not None, baked)


def screenshot(name):
    window = clear_panels.main_window()
    cmds.refresh(force=True)
    assert window.grab().save(str(ROOT / f"Maya_{name}.png"))
    assert QA.panel.grab().save(str(ROOT / f"Maya_{name}_panel.png"))
    screen = window.windowHandle().screen()
    screen.grabWindow(int(window.winId())).save(str(ROOT / f"Maya_{name}_native.png"))
    view = omui.M3dView.active3dView()
    buffer = om.MImage()
    view.readColorBuffer(buffer, True)
    buffer.writeToFile(str(ROOT / f"Maya_{name}_viewport.png"), "png")


def baked():
    assert QA.panel.coverage.text() == "3 painted  ·  0 unpainted", QA.panel.coverage.text()
    QA.report["bake_click"] = QA.panel.status.text()
    screenshot("synthetic")

    def painter_ready():
        try:
            return "synthetic" in protocol.connection(protocol.bridge_root())["project_name"].casefold()
        except protocol.Conflict:
            return False

    wait_for(painter_ready, send)


def send():
    QA.panel.send_button.click()
    assert QA.panel.sending is not None
    wait_for(lambda: QA.panel.sending is None, acknowledged)


def acknowledged():
    assert QA.panel.status.text().startswith("Painter synchronized VI_Synthetic."), QA.panel.status.text()
    QA.report["send_click_and_acknowledgement"] = QA.panel.status.text()
    report = protocol.read_json(ROOT / "maya_qa.json")
    if report["cases"].get("clown", {}).get("pass"):
        open_scene("Clown_Updated.ma", ["head", "body", "leg", "key", "arm"])
        QA.panel.preview_button.click()
        QA.panel.resolution.setCurrentText("2048")
        QA.report["clown_panel"] = QA.panel.coverage.text()
        later(finish, delay=1800)
    else:
        later(finish)


def finish():
    if "clown_panel" in QA.report:
        screenshot("clown")
    preview_was_on = QA.panel.preview_button.isChecked()
    integration.uninstall_clear()
    assert integration.PANEL_ID not in QA.clear.document["ui"]["favorites"]
    assert not cmds.workspaceControl(QA.report["clear_native_dock"], query=True, exists=True)
    if preview_was_on:
        assert all(not cmds.getAttr(shape + ".displayColors") for shape in scene.selected_shapes())
    QA.report["clear_rollback"] = True
    QA.report["pass"] = True
    protocol.write_json(ROOT / "maya_gui_qa.json", QA.report)


utils.executeDeferred(lambda: later(show, delay=3000))
