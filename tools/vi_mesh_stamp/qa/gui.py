"""Isolated GUI acceptance driver. Launch via ordinary Python with --maya and --output."""

import argparse
import json
import os
import shutil
import subprocess
import traceback
from pathlib import Path

from .trial import TOOLS, environment


def launch(maya, room):
    maya = maya.resolve(strict=True)
    if maya.stem.lower() != "maya":
        raise ValueError("Use the Maya GUI executable")
    room.mkdir(parents=True, exist_ok=False)
    profile = room / "profile"
    profile.mkdir()
    env = environment(profile)
    env["MAYA_NO_HOME"] = "1"
    env["MAYA_SKIP_BLOCK_CHECK"] = "1"
    env["VI_STAMP_QA_ROOT"] = str(TOOLS)
    env["VI_STAMP_QA_ROOM"] = str(room)
    # No user paths are interpolated in MEL. Schedule after native views are ready.
    init = """python("import sys, os; sys.path.insert(0, os.environ['VI_STAMP_QA_ROOT']); from vi_mesh_stamp.qa.gui import after_startup; after_startup()")"""
    process = subprocess.run(
        [str(maya), "-log", str(room / "maya.log"), "-noAutoloadPlugins", "-command", init],
        env=env,
        cwd=room,
        check=False,
        stdin=subprocess.DEVNULL,
        timeout=180,
    )
    evidence = room / "gui.json"
    if process.returncode or not evidence.exists() or json.loads(evidence.read_bytes())["status"] != "PASS":
        return process.returncode or 1
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-n",
                "-loglevel",
                "error",
                "-framerate",
                "5",
                "-i",
                "brush-%02d.png",
                "-vf",
                "pad=ceil(iw/2)*2:ceil(ih/2)*2,tpad=stop_mode=clone:stop_duration=1",
                "-pix_fmt",
                "yuv420p",
                "brush.mp4",
            ],
            cwd=room,
            check=True,
        )
    return 0


def after_startup():
    from maya import cmds
    from PySide6 import QtCore

    # Let Maya finish first-run UI and undo initialization before opening the fixture.
    cmds.evalDeferred(lambda: QtCore.QTimer.singleShot(2000, execute), lowestPriority=True)


def execute():
    from maya import cmds

    room = Path(os.environ["VI_STAMP_QA_ROOM"]).resolve(strict=True)
    if Path(cmds.internalVar(userAppDir=True)).resolve() != room / "profile" or cmds.about(batch=True):
        raise RuntimeError("Expected isolated GUI profile")
    result = {"checks": [], "status": "FAIL"}
    try:
        if cmds.optionVar(query="SafeModeExecUserSetupScript") != 0:
            raise RuntimeError("User setup scripts must be disabled in the private test profile")
        if cmds.about(apiVersion=True) != 20260300:
            raise RuntimeError("Maya 2026.3 required")
        exercise(room, result["checks"])
        result["status"] = "PASS"
    except Exception:  # noqa: BLE001 - preserve the native failure in the evidence file.
        result["error"] = traceback.format_exc()
    finally:
        (room / "gui.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        exit_code = int(result["status"] != "PASS")
        cmds.file(modified=False)
        cmds.quit(force=True, exitCode=exit_code)


def exercise(room, checks):
    from maya import cmds
    from maya.api import OpenMaya as om
    from maya.api import OpenMayaUI as omui
    from PySide6 import QtCore, QtGui, QtTest
    from PySide6 import QtWidgets as W
    from shiboken6 import wrapInstance

    from .. import show
    from .fixtures import SCENES
    from .runtime import check_surface, count, node_for, snapshot

    # Work only on disposable scene copies, including when Maya prompts on exit.
    for name in ("plane.ma", "offset-pivot.ma"):
        shutil.copyfile(SCENES / name, room / name)
    cmds.file(prompt=False)
    cmds.file(str(room / "plane.ma"), open=True, force=True, executeScriptNodes=False, loadReferenceDepth="none")
    pane = next(p for p in cmds.getPanel(visiblePanels=True) if cmds.getPanel(typeOf=p) == "modelPanel")
    camera = cmds.camera()[0]
    cmds.xform(camera, ws=True, translation=(0, 8, 8), rotation=(-45, 0, 0))
    cmds.lookThru(pane, camera)
    cmds.modelEditor(pane, edit=True, displayAppearance="smoothShaded", grid=True)
    cmds.setFocus(pane)
    view = omui.M3dView.getM3dViewFromModelPanel(pane)
    widget = wrapInstance(int(view.widget()), W.QWidget)
    # This unselected surface both occludes part of the target and extends past it.
    decoy = cmds.duplicate("Plane", name="OtherSurface")[0]
    cmds.setAttr(decoy + ".translateX", 6)
    cmds.setAttr(decoy + ".translateY", 0.25)
    cmds.select("Plane")
    panel = show()
    widget.window().showNormal()
    widget.window().raise_()
    widget.window().activateWindow()
    # Move the palette clear of the centre of the view.
    available = widget.screen().availableGeometry()
    panel.move(available.left() + 8, available.top() + 8)
    QtTest.QTest.qWait(300)
    icons = panel.findChildren(W.QToolButton)
    assert len(icons) == 16 and sum(btn.isVisible() for btn in icons) == 12
    assert panel.settings().pack_uvs
    panel.pack_uvs.click()
    assert not panel.settings().pack_uvs
    panel.pack_uvs.click()
    panel.more.click()
    assert all(btn.isVisible() for btn in icons)
    for btn in icons:
        QtTest.QTest.mouseClick(btn, QtCore.Qt.LeftButton)
        assert btn.isChecked() and panel.preset.label == btn.text() and sum(b.isChecked() for b in icons) == 1
    panel.more.click()
    assert icons[-1].text() in panel.more.text() and not icons[-1].isVisible()
    QtTest.QTest.mouseClick(icons[0], QtCore.Qt.LeftButton)
    checks.append("12 default previews, 4 collapsible extras, exclusive selection and UV switch")
    assert panel.grab().save(str(room / "panel.png"))
    panel.lock.setChecked(True)
    QtTest.QTest.mouseClick(panel.brush_button, QtCore.Qt.LeftButton)
    assert cmds.currentCtx() == panel.brush.context
    original = snapshot("|Plane|PlaneShape")
    initial = count()

    def cursor(x, z):
        px, py, visible = view.worldToView(om.MPoint(x, 0, z))
        assert visible
        p = QtCore.QPoint(
            round(px * widget.width() / view.portWidth()),
            round((view.portHeight() - 1 - py) * widget.height() / view.portHeight()),
        )
        for _ in range(12):
            QtGui.QCursor.setPos(widget.mapToGlobal(p))
            QtTest.QTest.mouseMove(widget, p)
            QtTest.QTest.qWait(65)
            observed = widget.mapFromGlobal(QtGui.QCursor.pos())
            if cmds.getPanel(underPointer=True) == pane and (observed - p).manhattanLength() <= 2:
                break
        else:
            raise AssertionError(
                f"Cursor requested at {p} in {pane}, observed at {observed} "
                f"in {cmds.getPanel(underPointer=True)} (device pixel ratio {widget.devicePixelRatioF()})"
            )
        return p

    def capture(index):
        # Capture the real viewport including the overlaid preview.
        point = widget.mapToGlobal(QtCore.QPoint(0, 0))
        screen = widget.screen()
        point -= screen.geometry().topLeft()
        pix = screen.grabWindow(0, point.x(), point.y(), widget.width(), widget.height())
        assert not pix.isNull() and pix.save(str(room / f"brush-{index:02}.png"))

    start = cursor(-1.8, 0)
    assert panel.brush.overlay and panel.brush.overlay.isVisible() and panel.brush.overlay.lines
    assert count() == initial
    capture(0)
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, pos=start)
    assert panel.brush.armed
    for index, x in enumerate((-1.2, -0.6, 0, 0.5, 1.0, 1.5), 1):
        end = cursor(x, 0)
        assert count() == initial and panel.brush.overlay.lines
        capture(index)
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, pos=end)
    QtTest.QTest.qWait(80)
    assert count() == initial + 1 and panel.last
    node = node_for(panel.last)
    (shape,) = cmds.listRelatives(node, shapes=True, fullPath=True)
    check_surface(shape, snapshot(shape), panel.preset, 0)
    anchor = panel.last.placement.anchor
    assert abs(anchor[0] - 1.5) < 0.1 and abs(anchor[1]) < 1e-4, anchor
    cursor(-1.8, 0)
    cmds.refresh(force=True)
    capture(7)
    checks.append("visible hover, press, drag, release at endpoint, one mesh")
    assert not cmds.undoInfo(q=True, undoQueueEmpty=True), "Stamp missing from Undo queue before Escape"
    QtTest.QTest.keyClick(widget, QtCore.Qt.Key_Escape)
    assert cmds.currentCtx() != panel.brush.context and panel.brush.overlay is None
    assert not cmds.undoInfo(q=True, undoQueueEmpty=True), "Undo queue cleared on Escape"
    cmds.undo()
    assert count() == initial
    cmds.redo()
    assert count() == initial + 1 and cmds.objExists(node)
    checks.append("Escape, Undo and Redo")
    before = cmds.xform(node, q=True, ws=True, matrix=True)
    panel.fields[0].setValue(1.8)

    def click_button(label):
        button = next(b for b in panel.findChildren(W.QPushButton) if b.text() == label)
        QtTest.QTest.mouseClick(button, QtCore.Qt.LeftButton)

    click_button("Adjust Last")
    assert count() == initial + 1 and before != cmds.xform(node, q=True, ws=True, matrix=True)
    checks.append("Adjust Last")
    cmds.select("Plane")
    panel.brush_button.click()
    start = cursor(2.4, 0)
    placement = panel.brush.sample(widget.mapToGlobal(start))[0]
    assert abs(placement.anchor[0] - 2.4) < 0.1 and abs(placement.anchor[1]) < 1e-4
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, pos=start)
    miss = cursor(4.3, 0)
    assert panel.brush.armed and not panel.brush.overlay.isVisible()
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, pos=miss)
    assert not panel.brush.armed and count() == initial + 1
    QtTest.QTest.keyClick(widget, QtCore.Qt.Key_Escape)
    checks.append("selected target under occluder, hidden preview and cancelled release on other surface")
    cmds.select("Plane")
    panel.brush_button.click()
    point = cursor(0, 0)
    for i in range(100):
        QtTest.QTest.mouseClick(widget, QtCore.Qt.LeftButton, pos=point)
        assert count() == initial + i + 2
        assert cmds.getAttr(node_for(panel.last) + ".viStampUvSlot") == i + 1
    QtTest.QTest.keyClick(widget, QtCore.Qt.Key_Escape)
    assert snapshot("|Plane|PlaneShape") == original
    checks.append("100 sequential viewport clicks and exact source preservation")
    cmds.file(
        str(room / "offset-pivot.ma"),
        open=True,
        force=True,
        executeScriptNodes=False,
        loadReferenceDepth="none",
    )
    cmds.select("OffsetPivot")
    panel.pivot.setCurrentIndex(1)
    click_button("Replace Selected")
    assert count() == 2 and not cmds.getAttr("OffsetPivot.visibility")
    cmds.undo()
    assert count() == 1 and cmds.getAttr("OffsetPivot.visibility")
    cmds.redo()
    assert count() == 2 and not cmds.getAttr("OffsetPivot.visibility")
    checks.append("Replace Selected at rotate pivot, Undo and Redo")
    second = show()
    assert second is not panel and second.isVisible()
    assert (
        len(
            [
                w
                for w in W.QApplication.topLevelWidgets()
                if w.windowTitle() == "VI · Mesh Stamp" and w.isVisible()
            ]
        )
        == 1
    )
    checks.append("reopen palette")
    target = room / "gui-reopen.mb"
    cmds.file(rename=str(target))
    cmds.file(save=True, type="mayaBinary")
    cmds.file(str(target), open=True, force=True, executeScriptNodes=False, loadReferenceDepth="none")
    assert count() == 2 and not cmds.getAttr("OffsetPivot.visibility")
    checks.append("save/reopen")
    second.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--maya", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    raise SystemExit(launch(args.maya, args.output.resolve()))
