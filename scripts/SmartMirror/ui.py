"""Compact Smart Mirror settings and fast-apply entry points."""
import json
import os
from pathlib import Path
from uuid import uuid4
from maya import OpenMayaUI, cmds
from maya.api import OpenMaya as om
from PySide6 import QtWidgets as W, QtCore
from shiboken6 import wrapInstance, isValid
from . import engine, seam
from .preview import Preview

WINDOW = None
DEFAULT = dict(axis="X",space="World",offset=0.,flip=False,weld=True,custom="")
def preset_path():
    if os.environ.get("CLEAR_SMART_MIRROR_ISOLATED") == "1":
        return Path(os.environ["MAYA_APP_DIR"]) / "smart_mirror_preset.json"
    pointer = Path("E:/CLEAR/clear_working_release.json")
    return Path(json.loads(pointer.read_text(encoding="utf8"))["state_root"]) / "smart_mirror_preset.json"


def preset():
    try:
        saved = json.loads(preset_path().read_text(encoding="utf8"))
        return DEFAULT | saved
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return DEFAULT.copy()


def save_preset(settings):
    target = preset_path()
    temporary = target.with_suffix("." + uuid4().hex + ".tmp")
    try:
        temporary.write_text(json.dumps(settings, indent=2), encoding="utf8")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def selection():
    names = cmds.ls(sl=True,long=True,objectsOnly=True) or []
    if len(names) != 1:
        raise ValueError("Select a single polygon mesh transform.")
    node = names[0]
    if cmds.nodeType(node) == "mesh":
        node = cmds.listRelatives(node,parent=True,fullPath=True)[0]
    engine.mesh_path(node)
    return node


def run(settings):
    node = selection()
    return engine.apply(node,engine.plane_for(node,**{k:v for k,v in settings.items() if k != "weld"}),settings["weld"])


def quick_apply():
    return run(preset())


class Settings(W.QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle("CLEAR / Smart Mirror")
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        self.setMinimumWidth(320)
        self.preview = Preview(self)
        form = W.QFormLayout(self)
        self.axis = W.QComboBox(); self.axis.addItems(["X","Y","Z"])
        self.space = W.QComboBox(); self.space.addItems(["World","Object","Custom"])
        self.offset = W.QDoubleSpinBox(); self.offset.setRange(-1000000,1000000); self.offset.setDecimals(5)
        self.flip = W.QCheckBox("Flip direction")
        self.weld = W.QCheckBox("Weld central seam")
        self.visible = W.QCheckBox("Show symmetry plane")
        self.custom = W.QLineEdit()
        self.custom.setPlaceholderText("Transform name or full DAG path")
        self.direction = W.QLabel()
        self.status = W.QLabel()
        self.status.setWordWrap(True)
        self.apply_button = W.QPushButton("Apply")
        for label,widget in (("Axis",self.axis),("Space",self.space),("Custom transform",self.custom),
                             ("Offset",self.offset),("Source → target",self.direction)):
            form.addRow(label,widget)
        for widget in (self.flip,self.weld,self.visible,self.apply_button,self.status):
            form.addRow(widget)
        smart = W.QGroupBox("Smart Seam")
        seam_form = W.QFormLayout(smart)
        self.seam_mode = W.QComboBox()
        self.seam_mode.addItems(["Auto Detect Seam", "Use Selected Seam"])
        self.tolerance = W.QDoubleSpinBox()
        self.tolerance.setDecimals(6)
        unit = om.MDistance.uiUnit()
        self.tolerance.setRange(om.MDistance(.0001, om.MDistance.kCentimeters).asUnits(unit),
                                om.MDistance(1000, om.MDistance.kCentimeters).asUnits(unit))
        self.tolerance.setValue(om.MDistance(.05, om.MDistance.kCentimeters).asUnits(unit))
        self.seam_preview = W.QCheckBox("Preview Seam")
        self.align_button = W.QPushButton("Align Seam")
        self.align_mirror_button = W.QPushButton("Align && Mirror")
        self.validate_button = W.QPushButton("Validate Mesh")
        seam_form.addRow(self.seam_mode)
        seam_form.addRow("Seam Tolerance", self.tolerance)
        seam_form.addRow(self.seam_preview)
        buttons = W.QHBoxLayout()
        buttons.addWidget(self.align_button)
        buttons.addWidget(self.align_mirror_button)
        seam_form.addRow(buttons)
        seam_form.addRow(self.validate_button)
        form.insertRow(form.rowCount() - 1, smart)
        self.align_button.clicked.connect(lambda: self.apply_seam(False))
        self.align_mirror_button.clicked.connect(lambda: self.apply_seam(True))
        self.validate_button.clicked.connect(self.validate_mesh)
        p = preset()
        self.axis.setCurrentText(p["axis"])
        self.space.setCurrentText(p["space"])
        self.offset.setValue(p["offset"])
        self.flip.setChecked(p["flip"])
        self.weld.setChecked(p["weld"])
        self.custom.setText(p["custom"])
        for signal in (self.axis.currentTextChanged,self.space.currentTextChanged,self.offset.valueChanged,
                       self.flip.toggled,self.visible.toggled,self.custom.textChanged,
                       self.seam_mode.currentIndexChanged,self.tolerance.valueChanged,self.seam_preview.toggled):
            signal.connect(self.update_preview)
        self.apply_button.clicked.connect(self.apply)
        self.selection_timer = QtCore.QTimer(self)
        self.selection_timer.setSingleShot(True)
        self.selection_timer.timeout.connect(self.update_preview)
        self.preview_jobs = [cmds.scriptJob(event=[event,self.selection_timer.start])
                             for event in ("SelectionChanged", "Undo", "Redo")]
        self.update_preview()

    def values(self):
        return dict(axis=self.axis.currentText(),space=self.space.currentText(),offset=self.offset.value(),
                    flip=self.flip.isChecked(),weld=self.weld.isChecked(),custom=self.custom.text().strip())

    def update_preview(self,*_):
        values = self.values()
        self.custom.setEnabled(values["space"]=="Custom")
        sign = "− → +" if values["flip"] else "+ → −"
        label = sign + values["axis"]
        if values["space"]=="World" and values["axis"]=="X":
            label += " · " + ("Right → Left" if values["flip"] else "Left → Right")
        self.direction.setText(label)
        self.status.clear()
        if not (self.visible.isChecked() or self.seam_preview.isChecked()):
            self.preview.clear()
            return
        try:
            mesh = selection()
            plane = self.plane(mesh)
            candidate = None
            if self.seam_preview.isChecked():
                try:
                    candidate = self.resolve_seam(mesh, plane)
                    self.status.setText(candidate.reason or f"{len(candidate.vertices)} seam vertices.")
                except ValueError as error:
                    self.status.setText(str(error))
            self.preview.show_plane(plane, mesh, self.visible.isChecked(), candidate)
        except Exception as error:
            self.preview.clear()
            self.status.setText(str(error))

    def plane(self, mesh):
        return engine.plane_for(mesh, **{k:v for k,v in self.values().items() if k != "weld"})

    def resolve_seam(self, mesh, plane):
        path = engine.mesh_path(mesh)
        picked = seam.selected_vertices(path) if self.seam_mode.currentIndex() == 1 else None
        tolerance = om.MDistance(self.tolerance.value(), om.MDistance.uiUnit()).asCentimeters()
        return seam.resolve(path, plane, tolerance, picked)

    def apply_seam(self, mirror):
        try:
            mesh = selection()
            plane = self.plane(mesh)
            candidate = self.resolve_seam(mesh, plane)
            if candidate.state == "ambiguous" or (not mirror and candidate.state == "none"):
                raise ValueError(candidate.reason)
            if mirror:
                result = engine.apply(mesh, plane, self.weld.isChecked(), candidate.vertices or None)
                self.update_preview()
                self.status.setText("Created " + result.rsplit("|", 1)[-1] + (
                    " with the ordinary cut." if candidate.state == "none" else " with the aligned seam."))
            else:
                path = engine.mesh_path(mesh)
                aligned = seam.projected(path, plane, candidate.vertices)
                self.move_seam(path, aligned)
                self.update_preview()
                self.status.setText(f"Aligned {len(aligned)} vertices." if aligned
                                    else "The selected seam is already on the symmetry plane.")
        except Exception as error:
            self.status.setText(str(error))

    @staticmethod
    def move_seam(path, aligned):
        if not aligned:
            return
        if not cmds.undoInfo(q=True,state=True):
            raise ValueError("Enable Maya Undo before aligning a seam.")
        points = om.MFnMesh(path).getPoints(om.MSpace.kWorld)
        unit = om.MDistance(1, om.MDistance.kCentimeters).asUnits(om.MDistance.uiUnit())
        moved = False
        cmds.undoInfo(openChunk=True, chunkName="Smart Mirror Align Seam")
        try:
            try:
                for index, point in aligned.items():
                    if (point-points[index]).length() > engine.EPSILON:
                        cmds.xform(f"{path.fullPathName()}.vtx[{index}]", worldSpace=True,
                                   translation=(point.x*unit,point.y*unit,point.z*unit))
                        moved = True
            finally:
                cmds.undoInfo(closeChunk=True)
        except Exception:
            if moved:
                cmds.undo()
            raise

    def validate_mesh(self):
        try:
            path = engine.mesh_path(selection())
            report = seam.inspect(path)
            self.status.setText(
                f"{report['vertices']} vertices, {report['edges']} edges, {report['faces']} faces. "
                f"Boundary edges {report['boundary']}, duplicate faces {report['duplicate_faces']}, "
                f"lamina {report['laminaFaces']}, non-manifold edges/vertices "
                f"{report['nonManifoldEdges']}/{report['nonManifoldVertices']}, "
                f"degenerate faces {report['degenerate_faces']}.")
        except Exception as error:
            self.status.setText(str(error))

    def apply(self):
        try:
            settings = self.values()
            self.preview.clear()
            result = run(settings)
            try:
                save_preset(settings)
            except OSError as error:
                self.status.setText(f"Created {result.rsplit('|',1)[-1]}. Preset save failed: {error}")
            else:
                self.status.setText("Created "+result.rsplit("|",1)[-1])
        except Exception as error:
            self.status.setText(str(error))

    def closeEvent(self,event):
        self.selection_timer.stop()
        self.preview.dispose()
        global WINDOW
        for job in self.preview_jobs:
            if cmds.scriptJob(exists=job):
                cmds.scriptJob(kill=job,force=True)
        if WINDOW is self:
            WINDOW = None
        super().closeEvent(event)


def show():
    global WINDOW
    if WINDOW is None or not isValid(WINDOW):
        parent = wrapInstance(int(OpenMayaUI.MQtUtil.mainWindow()),W.QWidget)
        WINDOW = Settings(parent)
    WINDOW.show()
    WINDOW.raise_()
    return WINDOW


