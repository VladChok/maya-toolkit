"""Native read-only P13 projection panel; importing this loads neither Qt nor Maya.

There is no server, WebEngine, execution dispatcher, mutation API or shelf setup.
Only show() imports Maya, after the Qt GUI-thread gate. Offline QA uses
create_panel(reader, runtime_kind='OFFLINE') with an explicitly supplied reader.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import queue
import threading
import time
import uuid

OBJECT_NAME = "ToolVaultManagedBridgeP14"
OWNER_PROPERTY = "toolVaultP14Owner"
REAL_MAYA_HOLD = "REAL_MAYA_HOLD — actual Maya startup, compatibility and execution acceptance are not established."
_panel = None
_panel_owner = None
_fonts = None


def _gui_context():
    from PySide6 import QtCore, QtWidgets
    app = QtCore.QCoreApplication.instance()
    if not isinstance(app, QtWidgets.QApplication) or app.thread() != QtCore.QThread.currentThread():
        raise RuntimeError("Open or close ToolVault on the existing Qt GUI main thread")
    return QtCore, QtWidgets


def _readable_fonts(QtGui):
    global _fonts
    if _fonts is None:
        families = {"ui": "Segoe UI", "mono": "Consolas"}
        if os.name == "nt":
            root = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
            for role, filename in (("ui", "segoeui.ttf"), ("mono", "consola.ttf")):
                if (root / filename).is_file():
                    font_id = QtGui.QFontDatabase.addApplicationFont(str(root / filename))
                    names = QtGui.QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
                    if names:
                        families[role] = names[0]
        _fonts = QtGui.QFont(families["ui"], 10), QtGui.QFont(families["mono"], 10)
    return _fonts


def _owned(widget, token):
    if widget is None or token is None:
        return False
    from shiboken6 import isValid
    return isValid(widget) and widget.property(OWNER_PROPERTY) == token


def maya_version(cmds):
    parts = [str(cmds.about(**{flag: True})) for flag in ("majorVersion", "minorVersion", "patchVersion")]
    if not re.fullmatch(r"[0-9]{4}", parts[0]) or any(not re.fullmatch(r"[0-9]{1,3}", p) for p in parts[1:]):
        raise RuntimeError("Cannot establish Maya's numeric runtime version")
    return ".".join(str(int(p)) for p in parts)


def create_panel(reader, parent=None, runtime_version="2026.3", runtime_kind="OFFLINE"):
    """Build native widgets over an injected, strictly read-only projection reader.

    Reader I/O runs in one owned read-only worker, never on the Qt/Maya thread.
    The returned widget has search/category/favorites/list/source/inspector,
    review_button/allow_button/run_button/status, select_action(), refresh(),
    worker_alive and wait_for_idle(). No reader means an explicit root chooser.
    """
    QtCore, QtWidgets = _gui_context()
    from PySide6 import QtGui
    from shiboken6 import isValid
    for existing in QtWidgets.QApplication.topLevelWidgets():
        if existing.objectName() == OBJECT_NAME and isValid(existing):
            raise RuntimeError("A ToolVault P14 panel already exists; focus it through show()")
    token = uuid.uuid4().hex
    created = []

    class Panel(QtWidgets.QDialog):
        def __init__(self):
            super().__init__(parent)
            created.append(self)
            self.setProperty(OWNER_PROPERTY, token)
            self.owner_token = token
            self.setObjectName(OBJECT_NAME)
            self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose, True)
            self.setWindowTitle("ToolVault · Native managed library (read-only)")
            self.resize(1080, 730)
            self.setMinimumSize(620, 480)
            self.setFont(_readable_fonts(QtGui)[0])
            self.reader = reader
            self.runtime_version, self.runtime_kind = str(runtime_version), str(runtime_kind)
            self.snapshot_data = None
            self.current_action = None
            self.current_details = None
            self._actions = []
            self._epoch = 0
            self._worker = None
            self._pending = None
            self._closed = False
            self._results = queue.Queue()
            self._read_timer = QtCore.QTimer(self)
            self._read_timer.setInterval(10)
            self._read_timer.timeout.connect(self._drain_reads)
            self.worker_close_status = "IDLE"
            self.setStyleSheet("""
              QDialog {background:#101a19;color:#f1e6c7;}
              QWidget {color:#f1e6c7;font-size:12px;}
              QLineEdit,QComboBox,QListWidget,QPlainTextEdit {background:#1b2825;border:1px solid #9e8c60;padding:7px;selection-background-color:#35584c;}
              QPushButton {background:#2c3830;border:1px solid #9e8c60;border-radius:4px;padding:7px 11px;}
              QPushButton:hover {border-color:#8dcbbb;}
              QPushButton:disabled {color:#929681;border-color:#4c4835;}
              QPushButton:focus,QLineEdit:focus,QComboBox:focus,QListWidget:focus,QPlainTextEdit:focus {border:2px solid #ffd27b;}
              QLabel {background:transparent;} QTabWidget::pane {border:1px solid #4c4835;}
              QTabBar::tab {background:#1b2825;padding:8px;border:1px solid #4c4835;}
              QTabBar::tab:selected {color:#ffbd50;border-color:#9e8c60;}
            """)
            layout = QtWidgets.QVBoxLayout(self)
            heading = QtWidgets.QHBoxLayout()
            title = self._label("TOOLVAULT  /  Native managed library")
            title.setStyleSheet("font-size:19px;font-weight:700;color:#d6c49b")
            heading.addWidget(title, 1)
            self.choose_button = QtWidgets.QPushButton("Choose library…")
            self.choose_button.clicked.connect(self.choose_root)
            self.refresh_button = QtWidgets.QPushButton("Refresh read-only")
            self.refresh_button.clicked.connect(self.refresh)
            heading.addWidget(self.choose_button)
            heading.addWidget(self.refresh_button)
            layout.addLayout(heading)
            self.context = self._label(("OFFLINE test context — Maya was not queried" if self.runtime_kind == "OFFLINE"
                else "Maya context " + self.runtime_version + " — runtime acceptance remains HOLD") + " · no library writes")
            layout.addWidget(self.context)
            self.root_label = self._label("No library selected" if reader is None else "Explicit managed library · read-only")
            layout.addWidget(self.root_label)
            controls = QtWidgets.QHBoxLayout()
            self.search = QtWidgets.QLineEdit()
            self.search.setPlaceholderText("Search registered tools, IDs or entrypoints")
            self.search.setMaxLength(256)
            self.search.setAccessibleName("Search registered actions")
            self.category = QtWidgets.QComboBox()
            self.category.setAccessibleName("Category filter")
            self.category.addItem("All categories", None)
            self.favorites = QtWidgets.QCheckBox("Favorites only (read-only)")
            controls.addWidget(self.search, 1)
            controls.addWidget(self.category)
            controls.addWidget(self.favorites)
            layout.addLayout(controls)
            splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
            self.list = QtWidgets.QListWidget()
            self.list.setAccessibleName("Registered managed entrypoints")
            self.list.setWordWrap(True)
            self.list.setTextElideMode(QtCore.Qt.TextElideMode.ElideNone)
            splitter.addWidget(self.list)
            self.inspector = QtWidgets.QTabWidget()
            overview = QtWidgets.QWidget()
            overview_layout = QtWidgets.QVBoxLayout(overview)
            self.icon = QtWidgets.QLabel("No managed icon selected")
            self.icon.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            self.icon.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
            self.icon.setFixedHeight(120)
            overview_layout.addWidget(self.icon)
            self.details = QtWidgets.QPlainTextEdit()
            self.details.setReadOnly(True)
            self.details.setAccessibleName("Selected action and closure status")
            overview_layout.addWidget(self.details, 1)
            self.inspector.addTab(overview, "Overview")
            self.source = QtWidgets.QPlainTextEdit()
            self.source.setReadOnly(True)
            self.source.setFont(_readable_fonts(QtGui)[1])
            self.source.setAccessibleName("Registered entrypoint source — read-only")
            self.inspector.addTab(self.source, "Source text")
            self.binding = QtWidgets.QPlainTextEdit()
            self.binding.setReadOnly(True)
            self.binding.setFont(_readable_fonts(QtGui)[1])
            self.binding.setAccessibleName("Full projection binding and closure evidence")
            self.inspector.addTab(self.binding, "Binding / closure")
            splitter.addWidget(self.inspector)
            splitter.setSizes([420, 640])
            layout.addWidget(splitter, 1)
            actions = QtWidgets.QHBoxLayout()
            self.review_button = QtWidgets.QPushButton("Review unavailable")
            self.allow_button = QtWidgets.QPushButton("Allow unavailable")
            self.run_button = QtWidgets.QPushButton("Run unavailable")
            for button in (self.review_button, self.allow_button, self.run_button):
                button.setEnabled(False)
                button.setToolTip(REAL_MAYA_HOLD)  # Fixed trusted text only.
                actions.addWidget(button)
            layout.addLayout(actions)
            self.hold = self._label(REAL_MAYA_HOLD + " Execution policy: DENY / approval NOT_GRANTED.")
            self.hold.setStyleSheet("color:#ffbd50")
            layout.addWidget(self.hold)
            self.status = self._label("Choose an existing initialized managed library. No default folder is scanned.")
            self.status.setAccessibleName("Read-only projection status")
            layout.addWidget(self.status)
            self.search.textChanged.connect(self.filter_actions)
            self.category.currentIndexChanged.connect(self.filter_actions)
            self.favorites.toggled.connect(self.filter_actions)
            self.list.currentItemChanged.connect(self._selected)
            shortcut = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+F"), self)
            shortcut.activated.connect(self.search.setFocus)
            self._search_shortcut = shortcut
            if reader is not None:
                self.refresh()

        def _label(self, text):
            label = QtWidgets.QLabel(text)
            label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
            return label

        @property
        def worker_alive(self):
            return self._worker is not None and self._worker.is_alive()

        def wait_for_idle(self, timeout_ms=5000):
            _gui_context()
            deadline = time.monotonic() + timeout_ms / 1000
            while time.monotonic() < deadline:
                QtWidgets.QApplication.processEvents()
                if not self.worker_alive and self._pending is None and self._results.empty():
                    # A queued result may schedule the next inspection.
                    QtWidgets.QApplication.processEvents()
                    if not self.worker_alive and self._pending is None and self._results.empty():
                        return True
                time.sleep(.005)
            return False

        def _request(self, kind, callback):
            self._epoch += 1
            self._pending = (self._epoch, kind, callback)
            self._read_timer.start()
            self._launch_pending()

        def _launch_pending(self):
            if self._closed or self.worker_alive or self._pending is None:
                return
            epoch, kind, callback = self._pending
            self._pending = None
            results = self._results
            def run():
                value, error = None, None
                try:
                    value = callback()
                except Exception as exc:
                    error = str(exc)[:2000]
                results.put((epoch, kind, value, error))
            self._worker = threading.Thread(target=run, name="toolvault-p14-read-" + token[:8], daemon=True)
            self._worker.start()

        def _drain_reads(self):
            # The worker touches no Qt objects. Retire it before admitting its
            # result or launching the latest coalesced request.
            if self._closed or not _owned(self, token) or self.worker_alive:
                return
            try:
                result = self._results.get_nowait()
            except queue.Empty:
                result = None
            if result is not None:
                self._read_finished(*result)
            self._launch_pending()
            if not self.worker_alive and self._pending is None and self._results.empty():
                self._read_timer.stop()

        def _read_finished(self, epoch, kind, value, error):
            if self._closed or not _owned(self, token):
                return
            if epoch == self._epoch:
                if error is not None:
                    self._clear_details()
                    if kind == "snapshot":
                        self._actions = []
                        self.filter_actions()
                    self.status.setText("UNAVAILABLE — " + error + " · execution DENY")
                elif kind == "snapshot":
                    self._apply_snapshot(value)
                else:
                    self._apply_inspection(value)
            self._launch_pending()

        def _clear_details(self):
            self.current_details = None
            self.source.clear()
            self.binding.clear()
            self.details.setPlainText("Select a registered entrypoint. Execution remains DENY.")
            self.icon.clear()
            self.icon.setText("No managed icon selected")

        def refresh(self):
            _gui_context()
            if self.reader is None or self._closed:
                return
            self.status.setText("Reading the explicit managed root… UI remains read-only.")
            self._actions = []
            self.filter_actions()
            self._clear_details()
            selected_reader = self.reader
            self._request("snapshot", selected_reader.snapshot)

        def attach_reader(self, selected_reader):
            _gui_context()
            if self._closed:
                raise RuntimeError("This panel has closed")
            self.reader = selected_reader
            self.snapshot_data = None
            self.current_action = None
            self.search.clear()
            self.favorites.setChecked(False)
            self.refresh()

        def choose_root(self):
            _gui_context()
            path = QtWidgets.QFileDialog.getExistingDirectory(self, "Choose an existing initialized ToolVault managed library")
            if not path:
                return
            try:
                from .projection import ReadOnlyLibrary
                self.attach_reader(ReadOnlyLibrary(Path(path)))
                self.root_label.setText("Selected managed root · " + Path(path).name + " · read-only")
            except (ValueError, OSError) as error:
                self._epoch += 1
                self._pending = None
                self.reader = None
                self._actions = []
                self.filter_actions()
                self._clear_details()
                self.status.setText("UNAVAILABLE — " + str(error) + ". No directory was initialized or changed.")

        def _apply_snapshot(self, value):
            self.snapshot_data = value
            state = value.get("status", "UNAVAILABLE")
            if state not in ("AVAILABLE", "EMPTY"):
                self._actions = []
                self.filter_actions()
                self._clear_details()
                self.status.setText(state + " — " + str(value.get("reason") or "No current verified projection") + " · no cards admitted")
                return
            self._actions = list(value.get("actions", []))
            selected_category = self.category.currentData()
            self.category.blockSignals(True)
            self.category.clear()
            self.category.addItem("All categories", None)
            for name in value.get("categories", []):
                self.category.addItem(name, name)
            index = self.category.findData(selected_category)
            self.category.setCurrentIndex(max(0, index))
            self.category.blockSignals(False)
            self.filter_actions()
            self.status.setText(f"{state} · {len(value.get('packages', []))} managed packages / {len(self._actions)} registered entrypoints · execution DENY")
            if self.list.count():
                self.list.setCurrentRow(0)

        def filter_actions(self, *_):
            query = self.search.text().strip().casefold()
            category = self.category.currentData()
            old_id = self.current_action.get("action_id") if self.current_action else None
            self.list.blockSignals(True)
            self.list.clear()
            for action in self._actions:
                if category is not None and action.get("category") != category:
                    continue
                if self.favorites.isChecked() and not action.get("favorite"):
                    continue
                if query and query not in " ".join(str(action.get(k, "")) for k in ("title", "action_id", "relative_entrypoint", "category", "managed_package_id")).casefold():
                    continue
                language = str(action.get("language", "UNKNOWN")).upper()
                text = ("★ " if action.get("favorite") else "") + str(action.get("title", "Unnamed"))
                text += "\n" + language + " · " + str(action.get("category", "Unknown")) + " · " + str(action.get("relative_entrypoint", "Unknown"))
                text += "\n" + ("Package disabled · " if not action.get("enabled", False) else "") + "DENY / REAL_MAYA_HOLD"
                item = QtWidgets.QListWidgetItem(text)
                item.setData(QtCore.Qt.ItemDataRole.UserRole, action["action_id"])
                pixmap = QtGui.QPixmap(14, 14)
                pixmap.fill(QtGui.QColor("#8dcbbb" if language == "PYTHON" else "#ffbd50"))
                item.setIcon(QtGui.QIcon(pixmap))
                self.list.addItem(item)
                if action["action_id"] == old_id:
                    self.list.setCurrentItem(item)
            self.list.blockSignals(False)

        def select_action(self, action_id):
            _gui_context()
            if self._closed:
                raise RuntimeError("This panel has closed")
            if not isinstance(action_id, str) or len(action_id) > 200:
                raise ValueError("Select an action ID from the registered projection")
            if not any(row.get("action_id") == action_id for row in self._actions):
                raise ValueError("Unknown or unavailable registered action")
            self.search.clear()
            self.favorites.setChecked(False)
            self.category.setCurrentIndex(0)
            self.filter_actions()
            for index in range(self.list.count()):
                item = self.list.item(index)
                if item.data(QtCore.Qt.ItemDataRole.UserRole) == action_id:
                    self.list.blockSignals(True)
                    self.list.setCurrentItem(item)
                    self.list.blockSignals(False)
                    self._selected(item)
                    return

        def _selected(self, item, *_):
            if item is None:
                return
            action_id = item.data(QtCore.Qt.ItemDataRole.UserRole)
            action = next((row for row in self._actions if row.get("action_id") == action_id), None)
            if action is None:
                return
            self.current_action = action
            self._clear_details()
            self.status.setText("Reading selected registered source and full closure binding… execution DENY")
            selected_reader = self.reader
            version = self.runtime_version
            package_id = action["managed_package_id"]
            def inspect():
                info = selected_reader.inspect_action(action_id, maya_version=version, available_dependencies=())
                icon = selected_reader.icon_bytes(package_id)
                return {"info": info, "icon": icon}
            self._request("inspection", inspect)

        def _apply_inspection(self, payload):
            info = payload["info"]
            action = self.current_action or {}
            keys = ("action_id", "version_id", "source_sha256", "closure_sha256", "trust_revision", "generation", "state_sha256")
            if info.get("status") != "AVAILABLE" or any(info.get(k) != action.get(k) for k in keys):
                self._clear_details()
                self._actions = []
                self.filter_actions()
                self.status.setText(str(info.get("status", "STALE")) + " — selection binding changed or unavailable; refresh required · no source admitted · DENY")
                return
            self.current_details = info
            self.source.setPlainText(str(info.get("source", info.get("source_text", "Source text unavailable"))))
            projection = {k: v for k, v in info.items() if k not in ("source", "source_text", "source_bytes")}
            package = next((p for p in (self.snapshot_data or {}).get("packages", [])
                            if p.get("package_id") == action.get("managed_package_id")), {})
            version = next((v for v in package.get("versions", [])
                            if v.get("version_id") == action.get("version_id")), None)
            projection["complete_package_manifest"] = version
            self.binding.setPlainText(json.dumps(projection, ensure_ascii=False, indent=2, default=str))
            values = ["Title: " + str(action.get("title")), "Action ID: " + str(action.get("action_id")),
                "Registered entrypoint: " + str(action.get("relative_entrypoint")),
                "Language: " + str(action.get("language")), "Managed package: " + str(action.get("managed_package_id")),
                "Version: " + str(action.get("version_id")), "Source SHA-256: " + str(info.get("source_sha256", action.get("source_sha256"))),
                "Package closure SHA-256: " + str(info.get("closure_sha256", action.get("closure_sha256"))),
                "Dependencies: static evidence only; runtime availability NOT_QUERIED",
                json.dumps(info.get("dependencies", "UNKNOWN"), ensure_ascii=False, default=str),
                "Compatibility: " + json.dumps(info.get("compatibility", "UNKNOWN / NOT_RUN"), ensure_ascii=False, default=str),
                "Hold reasons:", *[str(reason) for reason in info.get("hold_reasons", action.get("hold_reasons", []))],
                REAL_MAYA_HOLD, "Execution DENY · approval NOT_GRANTED"]
            self.details.setPlainText("\n".join(values))
            raw = payload.get("icon")
            if raw:
                data = QtCore.QByteArray(raw)
                image = QtGui.QImage.fromData(data, "PNG")
                if not image.isNull() and image.width() <= 2048 and image.height() <= 2048:
                    self.icon.setPixmap(QtGui.QPixmap.fromImage(image).scaled(160, 110,
                        QtCore.Qt.AspectRatioMode.KeepAspectRatio, QtCore.Qt.TransformationMode.SmoothTransformation))
            self.status.setText("Read-only source and binding displayed. " + REAL_MAYA_HOLD)

        def closeEvent(self, event):
            if not _owned(self, token):
                event.ignore()
                return
            self._closed = True
            self._read_timer.stop()
            self._epoch += 1
            self._pending = None
            if self.worker_alive:
                self._worker.join(timeout=.15)
            self.worker_close_status = "DRAINING_READ_ONLY" if self.worker_alive else "RETIRED"
            event.accept()

    try:
        return Panel()
    except BaseException:
        for candidate in created:
            if _owned(candidate, token):
                candidate._closed = True
                candidate.deleteLater()
        raise


def show(root=None):
    """Future Maya command entrypoint; current work does not invoke it in Maya."""
    global _panel, _panel_owner
    QtCore, QtWidgets = _gui_context()  # Must precede Maya imports and root access.
    if _owned(_panel, _panel_owner) and _panel._closed:
        closing = _panel
        QtCore.QCoreApplication.sendPostedEvents(closing, QtCore.QEvent.Type.DeferredDelete)
        from shiboken6 import isValid
        if isValid(closing):
            raise RuntimeError("The owned panel is still closing")
    if _panel is not None:
        if not _owned(_panel, _panel_owner):
            from shiboken6 import isValid
            if isValid(_panel):
                raise RuntimeError("Existing ToolVault panel ownership changed; refusing to replace it")
            _panel = _panel_owner = None
        else:
            if root is not None:
                from .projection import ReadOnlyLibrary
                _panel.attach_reader(ReadOnlyLibrary(root))
            _panel.show()
            _panel.raise_()
            _panel.activateWindow()
            return _panel
    import maya.cmds as cmds
    import maya.OpenMayaUI as omui
    from shiboken6 import wrapInstance
    pointer = omui.MQtUtil.mainWindow()
    if not pointer:
        raise RuntimeError("Maya's main window is unavailable")
    parent = wrapInstance(int(pointer), QtWidgets.QWidget)
    reader = None
    if root is not None:
        from .projection import ReadOnlyLibrary
        reader = ReadOnlyLibrary(root)
    candidate = create_panel(reader, parent=parent, runtime_version=maya_version(cmds), runtime_kind="MAYA")
    token = candidate.owner_token
    _panel, _panel_owner = candidate, token
    def cleared(*_):
        global _panel, _panel_owner
        if _panel_owner == token and _panel is candidate:
            _panel = _panel_owner = None
    candidate.destroyed.connect(cleared)
    candidate.show()
    return candidate


def close():
    global _panel, _panel_owner
    _gui_context()
    if _panel is None:
        return True
    if not _owned(_panel, _panel_owner):
        from shiboken6 import isValid
        if not isValid(_panel):
            _panel = _panel_owner = None
            return True
        return False
    return bool(_panel.close())
