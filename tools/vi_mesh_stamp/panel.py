from maya import OpenMayaUI, cmds
from PySide6 import QtCore, QtGui
from PySide6 import QtWidgets as W
from shiboken6 import isValid, wrapInstance

from . import scene
from .brush import Brush
from .geometry import Settings, cross, dot, unit
from .library import LIBRARY

_panel = None


def thumbnail(preset):
    camera = unit((0.40, 0.38, 0.86))
    right = unit(cross((0, 1, 0), camera))
    up = cross(camera, right)
    points = [(dot(p, right), -dot(p, up), dot(p, camera)) for p in preset.points]
    xs, ys, _ = zip(*points)
    scale = 42 / max(max(xs) - min(xs), max(ys) - min(ys), 1e-9)
    xy = [
        QtCore.QPointF(25 + (x - (max(xs) + min(xs)) / 2) * scale, 25 + (y - (max(ys) + min(ys)) / 2) * scale)
        for x, y, _ in points
    ]
    pix = QtGui.QPixmap(50, 50)
    pix.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pix)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    painter.setPen(QtGui.QPen(QtGui.QColor("#214663"), 0.7))
    for f in sorted(preset.faces, key=lambda f: sum(points[i][2] for i in f) / len(f)):
        a, b, c = [points[i] for i in f[:3]]
        n = cross(tuple(x - y for x, y in zip(b, a)), tuple(x - y for x, y in zip(c, a)))
        shade = abs(dot(n, (0.2, -0.6, 0.77))) / max(1e-12, dot(n, n) ** 0.5)
        painter.setBrush(QtGui.QColor.fromRgbF(0.18 + 0.19 * shade, 0.39 + 0.28 * shade, 0.62 + 0.30 * shade))
        painter.drawPolygon(QtGui.QPolygonF([xy[i] for i in f]))
    painter.end()
    return QtGui.QIcon(pix)


class Panel(W.QDialog):
    def __init__(self, presets):
        super().__init__(wrapInstance(int(OpenMayaUI.MQtUtil.mainWindow()), W.QWidget), QtCore.Qt.Tool)
        self.setWindowTitle("VI · Mesh Stamp")
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        self.last = None
        self.jobs = []
        self.setStyleSheet(
            "QDialog {background:#22252a;color:#e2e5e9} QToolButton {background:#2b2f35;border:1px solid #3b4149;border-radius:4px} QToolButton:checked {border:2px solid #ffa21a} QToolButton:hover {background:#343a43}"
        )
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        grid = W.QGridLayout()
        layout.addLayout(grid)
        self.more = W.QPushButton("▸  More shapes")
        self.more.setCheckable(True)
        self.more.setVisible(len(presets) > len(LIBRARY))
        layout.addWidget(self.more)
        self.extra_buttons = []
        self.more.toggled.connect(self.toggle_extras)
        buttons = W.QButtonGroup(self)
        for i, preset in enumerate(presets):
            btn = W.QToolButton()
            btn.setIcon(thumbnail(preset))
            btn.setIconSize(QtCore.QSize(46, 42))
            btn.setText(preset.label)
            btn.setToolTip(preset.label)
            btn.setAccessibleName(preset.label)
            btn.setCheckable(True)
            buttons.addButton(btn, i)
            btn.setChecked(i == 0)
            grid.addWidget(btn, i // 4, i % 4)
            if i >= len(LIBRARY):
                self.extra_buttons.append(btn)
                btn.hide()
        buttons.idClicked.connect(lambda index: self.active(presets[index]))
        self.active(presets[0])
        form = W.QFormLayout()
        layout.addLayout(form)
        self.fields = []
        for label, low, high, default, step in (
            ("Size", 0.01, 100, 1, 0.01),
            ("Depth", -10, 10, 0, 0.01),
            ("Rotation", -180, 180, 0, 1),
            ("Thickness", 0.01, 10, 1, 0.01),
        ):
            field = W.QDoubleSpinBox()
            field.setRange(low, high)
            field.setSingleStep(step)
            field.setValue(default)
            self.fields.append(field)
            row = W.QHBoxLayout()
            row.addWidget(field)
            if label in ("Size", "Depth"):
                slider = W.QSlider(QtCore.Qt.Horizontal)
                slider.setRange(1 if label == "Size" else -100, 400 if label == "Size" else 100)
                slider.setValue(round(default * 100))
                slider.valueChanged.connect(lambda value, f=field: f.setValue(value / 100))

                def sync(value, s=slider):
                    with QtCore.QSignalBlocker(s):
                        s.setValue(round(value * 100))

                field.valueChanged.connect(sync)
                row.addWidget(slider)
            form.addRow(label, row)
        self.lock = W.QCheckBox("Selected surface only")
        layout.addWidget(self.lock)
        self.pack_uvs = W.QCheckBox("UVs side by side")
        self.pack_uvs.setChecked(True)
        self.pack_uvs.setToolTip(
            "New stamps use adjacent cells (12 × 12 per UV tile). Turn off to use the full 0–1 tile."
        )
        layout.addWidget(self.pack_uvs)
        self.brush_button = W.QPushButton("Stamp brush")
        self.brush_button.setCheckable(True)
        layout.addWidget(self.brush_button)
        self.brush = Brush(self)
        self.brush_button.clicked.connect(self.toggle_brush)
        adjust = W.QPushButton("Adjust Last")
        adjust.clicked.connect(self.adjust)
        layout.addWidget(adjust)
        self.pivot = W.QComboBox()
        self.pivot.addItems(["Geometry centre", "Rotate pivot"])
        form2 = W.QFormLayout()
        layout.addLayout(form2)
        form2.addRow("Align to", self.pivot)
        self.axis = W.QComboBox()
        self.axis.addItems(["Auto", "X", "Y", "Z"])
        self.flip = W.QCheckBox("Flip")
        axes = W.QHBoxLayout()
        axes.addWidget(self.axis)
        axes.addWidget(self.flip)
        form2.addRow("Normal", axes)
        replace = W.QPushButton("Replace Selected")
        replace.clicked.connect(self.replace)
        layout.addWidget(replace)
        for event in ("NewSceneOpened", "SceneOpened"):
            self.jobs.append(cmds.scriptJob(event=[event, self.reset_scene]))
        self.setFixedWidth(244)

    def active(self, preset):
        self.preset = preset
        self.edges = preset.edges()[0]
        if not self.more.isChecked():
            self.more.setText("▸  More shapes")

    def toggle_extras(self, expanded):
        for button in self.extra_buttons:
            button.setVisible(expanded)
        active = next((button.text() for button in self.extra_buttons if button.isChecked()), None)
        self.more.setText("▾  Less" if expanded else "▸  " + (active or "More shapes"))
        self.adjustSize()

    def settings(self):
        return Settings(*(field.value() for field in self.fields), pack_uvs=self.pack_uvs.isChecked())

    def toggle_brush(self, checked):
        try:
            if checked:
                self.brush.start(self.lock.isChecked())
                self.brush_button.setChecked(True)
            else:
                self.brush.stop()
        except (RuntimeError, ValueError) as exc:
            self.brush.stop()
            cmds.warning(str(exc))

    def adjust(self):
        if not self.last:
            cmds.warning("Create a stamp first")
            return
        try:
            self.last.adjust(self.settings())
        except (RuntimeError, ValueError) as exc:
            cmds.warning(str(exc))

    def replace(self):
        self.brush.stop()
        try:
            self.last = scene.replace(
                self.preset,
                self.settings(),
                self.pivot.currentIndex() == 1,
                self.axis.currentText(),
                self.flip.isChecked(),
            )
        except (RuntimeError, ValueError) as exc:
            cmds.warning(str(exc))

    def reset_scene(self):
        self.brush.stop()
        self.last = None

    def closeEvent(self, event):
        self.reset_scene()
        for job in self.jobs:
            if cmds.scriptJob(exists=job):
                cmds.scriptJob(kill=job, force=True)
        super().closeEvent(event)


def open_panel(presets):
    global _panel
    if not presets:
        raise ValueError("Empty mesh library")
    if _panel is not None and isValid(_panel):
        _panel.close()
    _panel = Panel(presets)
    _panel.show()
    return _panel
