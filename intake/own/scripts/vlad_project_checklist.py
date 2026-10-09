"""Project Checklist for Autodesk Maya 2026.

Run from Maya's Python tab:

    import vlad_project_checklist
    vlad_project_checklist.show()

Checklist data is stored as JSON in a network node inside the current scene.
"""

from __future__ import annotations

import json

from maya import cmds
from maya import OpenMayaUI as omui
from maya.api import OpenMaya as om

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:  # Maya 2024 and older
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance


WINDOW_TITLE = "Чек лист"
OBJECT_NAME = "vladProjectChecklistWindow"
DATA_NODE = "vladProjectChecklist_DATA"
DATA_ATTRIBUTE = "checklistJson"

DEFAULT_ROWS = [
    {
        "done": False,
        "task": "Проверить padding текстур на разрешении 512",
        "notes": "",
    },
    {
        "done": False,
        "task": "Проверить совместимость клиринга с головами",
        "notes": "",
    },
    {
        "done": False,
        "task": "Проверить совместимость с ригом",
        "notes": "Расположение плаща и другие возможные пересечения",
    },
]

_window = None


def maya_main_window():
    """Return Maya's main window as a QWidget."""
    pointer = omui.MQtUtil.mainWindow()
    return wrapInstance(int(pointer), QtWidgets.QWidget) if pointer else None


def _ensure_data_node():
    """Create the scene storage node and string attribute when needed."""
    if not cmds.objExists(DATA_NODE):
        node = cmds.createNode("network", name=DATA_NODE)
    else:
        node = DATA_NODE

    plug = "{}.{}".format(node, DATA_ATTRIBUTE)
    if not cmds.attributeQuery(DATA_ATTRIBUTE, node=node, exists=True):
        cmds.addAttr(node, longName=DATA_ATTRIBUTE, dataType="string")
        cmds.setAttr(plug, json.dumps(DEFAULT_ROWS, ensure_ascii=False), type="string")
    return plug


def _read_scene_data():
    plug = _ensure_data_node()
    raw = cmds.getAttr(plug) or ""
    try:
        rows = json.loads(raw)
        if isinstance(rows, list):
            return rows
    except (TypeError, ValueError):
        pass
    return [dict(row) for row in DEFAULT_ROWS]


def _write_scene_data(rows):
    plug = _ensure_data_node()
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
    cmds.setAttr(plug, payload, type="string")


class GreenCheckBox(QtWidgets.QAbstractButton):
    """Large checkbox with a Maya-friendly green checked state."""

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFixedSize(30, 30)
        self.setToolTip("Готово")

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)

        box = QtCore.QRectF(4.0, 4.0, 22.0, 22.0)
        if self.isChecked():
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QColor("#43A65B"))
            painter.drawRoundedRect(box, 3.0, 3.0)

            check = QtGui.QPainterPath()
            check.moveTo(9.0, 15.0)
            check.lineTo(13.2, 19.2)
            check.lineTo(21.5, 10.5)
            pen = QtGui.QPen(QtGui.QColor("#FFFFFF"), 2.7)
            pen.setCapStyle(QtCore.Qt.RoundCap)
            pen.setJoinStyle(QtCore.Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.drawPath(check)
        else:
            painter.setPen(QtGui.QPen(QtGui.QColor("#777777"), 1.5))
            painter.setBrush(QtGui.QColor("#303030"))
            painter.drawRoundedRect(box, 3.0, 3.0)


class ChecklistWindow(QtWidgets.QDialog):
    def __init__(self, parent=maya_main_window()):
        super().__init__(parent)
        self.setObjectName(OBJECT_NAME)
        self.setWindowTitle(WINDOW_TITLE)
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.Window)
        self.resize(760, 370)

        self._loading = False
        self._callbacks = []
        self._build_ui()
        self._install_scene_callbacks()
        self.load_from_scene()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        title = QtWidgets.QLabel("Чек лист")
        title.setStyleSheet("font-size: 16px; font-weight: 600;")
        layout.addWidget(title)

        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["", "Что проверить", "Комментарий"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(True)
        self.table.setColumnWidth(0, 52)
        self.table.horizontalHeader().setMinimumHeight(28)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QtWidgets.QHeaderView.Fixed
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QtWidgets.QHeaderView.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QtWidgets.QHeaderView.Stretch
        )
        self.table.itemChanged.connect(self.save_to_scene)
        layout.addWidget(self.table)

        buttons = QtWidgets.QHBoxLayout()
        add_button = QtWidgets.QPushButton("+ Добавить пункт")
        remove_button = QtWidgets.QPushButton("Удалить выбранное")
        reset_button = QtWidgets.QPushButton("Снять все отметки")
        close_button = QtWidgets.QPushButton("Закрыть")

        add_button.clicked.connect(self.add_row)
        remove_button.clicked.connect(self.remove_selected_rows)
        reset_button.clicked.connect(self.reset_checks)
        close_button.clicked.connect(self.close)

        buttons.addWidget(add_button)
        buttons.addWidget(remove_button)
        buttons.addWidget(reset_button)
        buttons.addStretch()
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

    def _install_scene_callbacks(self):
        self._callbacks.append(
            om.MSceneMessage.addCallback(om.MSceneMessage.kAfterOpen, self._scene_changed)
        )
        self._callbacks.append(
            om.MSceneMessage.addCallback(om.MSceneMessage.kAfterNew, self._scene_changed)
        )

    def _scene_changed(self, *unused):
        QtCore.QTimer.singleShot(0, self.load_from_scene)

    def load_from_scene(self):
        self._loading = True
        self.table.setRowCount(0)
        for row_data in _read_scene_data():
            self._append_row(
                bool(row_data.get("done", False)),
                str(row_data.get("task", "")),
                str(row_data.get("notes", "")),
            )
        self._loading = False

    def _append_row(self, done=False, task="", notes=""):
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setRowHeight(row, 44)

        check_cell = QtWidgets.QWidget()
        check_layout = QtWidgets.QHBoxLayout(check_cell)
        check_layout.setContentsMargins(0, 0, 0, 0)
        check_layout.setAlignment(QtCore.Qt.AlignCenter)
        checkbox = GreenCheckBox(done, check_cell)
        checkbox.toggled.connect(self.save_to_scene)
        check_layout.addWidget(checkbox)

        self.table.setCellWidget(row, 0, check_cell)
        self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(task))
        self.table.setItem(row, 2, QtWidgets.QTableWidgetItem(notes))

    def _checkbox(self, row):
        cell = self.table.cellWidget(row, 0)
        return cell.findChild(GreenCheckBox) if cell else None

    def rows_data(self):
        rows = []
        for row in range(self.table.rowCount()):
            checkbox = self._checkbox(row)
            task_item = self.table.item(row, 1)
            notes_item = self.table.item(row, 2)
            rows.append(
                {
                    "done": checkbox.isChecked() if checkbox else False,
                    "task": task_item.text() if task_item else "",
                    "notes": notes_item.text() if notes_item else "",
                }
            )
        return rows

    def save_to_scene(self, *unused):
        if not self._loading:
            _write_scene_data(self.rows_data())

    def add_row(self):
        self._loading = True
        self._append_row(False, "Новая проверка", "")
        self._loading = False
        self.save_to_scene()
        row = self.table.rowCount() - 1
        self.table.setCurrentCell(row, 1)
        self.table.editItem(self.table.item(row, 1))

    def remove_selected_rows(self):
        rows = sorted({index.row() for index in self.table.selectedIndexes()}, reverse=True)
        if not rows:
            return
        self._loading = True
        for row in rows:
            self.table.removeRow(row)
        self._loading = False
        self.save_to_scene()

    def reset_checks(self):
        self._loading = True
        for row in range(self.table.rowCount()):
            checkbox = self._checkbox(row)
            if checkbox:
                checkbox.setChecked(False)
        self._loading = False
        self.save_to_scene()

    def closeEvent(self, event):
        self.save_to_scene()
        for callback_id in self._callbacks:
            try:
                om.MMessage.removeCallback(callback_id)
            except RuntimeError:
                pass
        self._callbacks = []
        super().closeEvent(event)


def show():
    """Open one instance of the checklist window."""
    global _window
    try:
        if _window is not None:
            _window.close()
            _window.deleteLater()
    except RuntimeError:
        pass

    _window = ChecklistWindow()
    _window.show()
    _window.raise_()
    _window.activateWindow()
    return _window
