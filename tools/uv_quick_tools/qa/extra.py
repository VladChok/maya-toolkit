import math
from unittest.mock import patch
from PySide6 import QtGui, QtWidgets
from maya import cmds

def extra(uv, window, work, scale, report):
    def check(label, ok, details=""):
        report(("PASS" if ok else "FAIL", label, details))

    with patch.object(QtWidgets.QMessageBox, "information") as about:
        window._about_action.trigger()
    check("Diagnostics about", about.called)
    window._echo_action.trigger()
    check("Diagnostics echo on", cmds.commandEcho(query=True, state=True))
    window._echo_action.trigger()
    check("Diagnostics echo off", not cmds.commandEcho(query=True, state=True))

    cmds.selectMode(object=True)
    mesh = cmds.polyPlane(sx=2, sy=1, ch=False)[0]
    uv_names = mesh + ".map[*]"
    cmds.select(mesh)
    window.map_size_combo.setCurrentText("1536")
    window.get_density_btn.click()
    before_density = window.density_spin.value()
    check("Get density", before_density > 0 and window.status_label.text().startswith("Texel density:"))
    window.density_spin.setValue(before_density * 1.25)
    window.set_density_btn.click()
    window.get_density_btn.click()
    check("Set density", math.isclose(window.density_spin.value(), before_density * 1.25, rel_tol=1e-4))
    for checked in (True, False):
        window.backface_btn.click()
        check("Back-Facing " + str(checked), window.backface_btn.isChecked() == checked
              and uv.MayaUVCommands.get_backface_constraint_state() == checked,
              (window.status_label.text(), cmds.polySelectConstraint(query=True, uvFaceOrientation=True)))

    for name, axis, expected in (
        ("left", 0, min), ("right", 0, max),
        ("top", 1, max), ("bottom", 1, min),
        ("hcenter", 0, lambda values: (min(values) + max(values)) / 2),
        ("vcenter", 1, lambda values: (min(values) + max(values)) / 2),
    ):
        cmds.selectMode(component=True)
        cmds.selectType(polymeshUV=True)
        cmds.select(uv_names)
        before = cmds.polyEditUV(uv_names, query=True)
        getattr(window, "align_" + name + "_btn").click()
        after = cmds.polyEditUV(uv_names, query=True)
        check("Align " + name, all(math.isclose(v, expected(before[axis::2]), abs_tol=1e-6)
                                  for v in after[axis::2]), window.status_label.text())
        if after != before:
            cmds.undo()

    cmds.polyEditUV(uv_names, angle=22, pivotU=.5, pivotV=.5)
    cmds.selectType(polymeshEdge=True)
    cmds.select(mesh + ".e[0]")
    before = cmds.polyEditUV(uv_names, query=True)
    window.orient_edges_btn.click()
    check("Orient to Edges", before != cmds.polyEditUV(uv_names, query=True), window.status_label.text())

    cmds.selectMode(object=True)
    cmds.select(mesh)
    window.snapshot_resolution_combo.setCurrentText("256")
    window.snapshot_linewidth_spin.setValue(3)
    window.snapshot_shell_border_spin.setValue(5)
    window.snapshot_frame_spin.setValue(7)
    window.snapshot_background_combo.setCurrentText("Transparent")
    color = QtGui.QColor("#ffeecc")
    with patch.object(QtWidgets.QColorDialog, "getColor", return_value=color):
        window.snapshot_linecolor_btn.click()
    check("Snapshot color", window._snapshot_line_color == color)
    for mode, rgba in uv.UVSnapshotProcessor.BACKGROUND_COLORS.items():
        window.snapshot_background_combo.setCurrentText(mode)
        png = work / ("snapshot-" + mode.lower().replace(" ", "-") + "-" + scale + ".png")
        with patch.object(QtWidgets.QFileDialog, "getSaveFileName", return_value=(str(png), "PNG")), patch.object(QtWidgets.QMessageBox, "information"):
            window.export_snapshot_btn.click()
        image = QtGui.QImage(str(png))
        valid = image.width() == 256 and image.height() == 256
        check("Snapshot PNG " + mode, valid and image.pixelColor(128, 40).getRgb() == rgba,
              window.status_label.text())
    window.snapshot_background_combo.setCurrentText("Transparent")
    with patch.object(QtWidgets.QFileDialog, "getSaveFileName", return_value=("", "")):
        window.export_snapshot_btn.click()
    check("Snapshot Cancel", window.status_label.text() == "Export cancelled.")
    window.snapshot_btn.click()
    check("Native UV Snapshot Options", any(w is not window and "UV Snapshot" in w.windowTitle() for w in QtWidgets.QApplication.topLevelWidgets() if w.isVisible()), window.status_label.text())
    window.map_size_combo.setCurrentText("1536")
    window.density_spin.setValue(51.125)
    window.close()
    QtWidgets.QApplication.processEvents()
    reopened = uv.show()
    QtWidgets.QApplication.processEvents()
    actual = (reopened.map_size_combo.currentText(), reopened.density_spin.value(),
              reopened.snapshot_resolution_combo.currentText(), reopened.snapshot_linewidth_spin.value(),
              reopened.snapshot_shell_border_spin.value(), reopened.snapshot_frame_spin.value(),
              reopened.snapshot_background_combo.currentText(), reopened._snapshot_line_color.name())
    check("Settings round-trip", actual == ("1536", 51.125, "256", 3, 5, 7, "Transparent", "#ffeecc"), actual)
    return reopened
