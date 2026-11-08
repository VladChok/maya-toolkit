"""Trusted-side ToolVault panel. No HTTP execution bridge and no startup hooks.

Importing this module is safe outside Maya; Maya/Qt imports happen in show().
"""
from __future__ import annotations

import importlib.machinery
import os
from pathlib import Path
import re
import sys

_panel = None


def maya_version(cmds):
    """Use numeric runtime components, including the installed update/patch.

    Autodesk 2026 about documents these three flags; a marketing version string
    alone need not distinguish an update. Unknown components fail closed.
    """
    parts = [str(cmds.about(**{flag: True})) for flag in
             ("majorVersion", "minorVersion", "patchVersion")]
    if not re.fullmatch(r"[0-9]{4}", parts[0]) or any(
            not re.fullmatch(r"[0-9]{1,3}", part) for part in parts[1:]):
        raise ValueError("Cannot establish the numeric Maya runtime version")
    return ".".join(str(int(part)) for part in parts)


def validate_profile(profile_dir, cmds):
    """Refuse writes in or above Maya's active preferences/profile directories."""
    path = Path(profile_dir)
    if not path.is_absolute():
        raise ValueError("ToolVault requires an explicit absolute state directory")
    resolved = path.resolve()
    protected = [cmds.internalVar(userAppDir=True), cmds.internalVar(userPrefDir=True)]
    if os.environ.get("MAYA_APP_DIR"):
        protected.append(os.environ["MAYA_APP_DIR"])
    for value in protected:
        if not value or not Path(value).is_absolute():
            raise ValueError("Cannot establish Maya's protected profile directories")
        root = Path(value).resolve()
        if resolved.is_relative_to(root) or root.is_relative_to(resolved):
            raise ValueError("ToolVault state must be outside Maya's profile and preferences")
    return path


def available_dependencies(dependencies, cmds):
    """Probe declared top-level modules and already loaded plug-ins, without imports."""
    found = []
    for token in dependencies:
        kind, _, name = token.partition(":")
        try:
            if kind == "python" and name.isidentifier():
                if name in sys.builtin_module_names or sys.modules.get(name) is not None or importlib.machinery.PathFinder.find_spec(name, sys.path):
                    found.append(token)
            elif kind == "plugin" and name and cmds.pluginInfo(name, query=True, loaded=True):
                found.append(token)
        except (ImportError, ValueError, RuntimeError, OSError):
            pass
    return tuple(found)


def execute_source(language, source, filename):
    """Called only after LocalLibrary validates the selected approval snapshot."""
    if not is_gui_thread():
        raise RuntimeError("ToolVault execution requires Maya's main thread")
    if language == "python":
        scope = {"__name__": "__main__", "__file__": filename}
        exec(compile(source, filename, "exec"), scope, scope)
    elif language == "mel":
        import maya.mel
        result = maya.mel.eval(source)
        if result is not None:
            print(result)
    else:
        raise ValueError("Unsupported tool language")


def is_gui_thread():
    """Use the documented Qt application/thread boundary; no Maya utility hook."""
    from PySide6 import QtCore, QtWidgets
    app = QtCore.QCoreApplication.instance()
    return (isinstance(app, QtWidgets.QApplication) and
            app.thread() == QtCore.QThread.currentThread())


def close():
    global _panel
    if _panel is not None:
        from shiboken6 import isValid
        if not isValid(_panel) or _panel.close():
            _panel = None


def show(profile_dir=None):
    """Open or focus one panel; explicit profile path is required for first use.

    This does not install anything or write Maya preferences. Call from Maya's
    Python Script Editor after adding the reviewed checkout to sys.path.
    """
    global _panel
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance, isValid
    if not is_gui_thread():
        raise RuntimeError("Open ToolVault on Maya's GUI main thread")
    import maya.cmds as cmds
    import maya.OpenMayaUI as omui
    from toolvault.core.local_library import LocalLibrary

    if _panel is not None and isValid(_panel):
        _panel.show()
        _panel.raise_()
        _panel.activateWindow()
        return _panel
    configured = profile_dir or os.environ.get("TOOLVAULT_LOCAL_PROFILE")
    if not configured or not Path(configured).is_absolute():
        raise ValueError("Set an explicit absolute TOOLVAULT_LOCAL_PROFILE outside your Maya profile")
    # Establish runtime/profile identity before constructing a writable library.
    version = maya_version(cmds)
    library = LocalLibrary(validate_profile(configured, cmds))

    class Panel(QtWidgets.QDialog):
        def __init__(self):
            pointer = omui.MQtUtil.mainWindow()
            super().__init__(wrapInstance(int(pointer), QtWidgets.QWidget) if pointer else None)
            self.setObjectName("ToolVaultLocalV1")
            self.setAttribute(QtCore.Qt.WidgetAttribute.WA_DeleteOnClose, True)
            self.setWindowTitle("ToolVault · Local Library")
            self.resize(900, 670)
            self.setMinimumSize(440, 400)
            self.library = library
            self.tools = []
            self.current = None
            self._owns_catalog = False
            self._catalog_instance = None
            self.version = version
            self.setStyleSheet("""
                QDialog {background:#14171b;color:#edf1f5;}
                QWidget {color:#edf1f5;font-size:12px;}
                QLineEdit,QComboBox,QListWidget,QPlainTextEdit {background:#1b2026;
                    border:1px solid #39424d;padding:7px;selection-background-color:#395d58;}
                QPushButton {background:#242b32;border:1px solid #39424d;padding:8px;border-radius:4px;}
                QPushButton:hover {border-color:#83d9cb;}
                QPushButton:focus,QLineEdit:focus,QComboBox:focus,QListWidget:focus {border:2px solid #ffcc79;}
                QPushButton:disabled {color:#74808b;}
                QCheckBox {spacing:6px;} QLabel {background:transparent;}
            """)
            layout = QtWidgets.QVBoxLayout(self)
            header = QtWidgets.QHBoxLayout()
            title = QtWidgets.QLabel("ToolVault   /   Local Library")
            title.setStyleSheet("font-size:18px;font-weight:600;color:#83d9cb")
            header.addWidget(title, 1)
            registry = QtWidgets.QPushButton("Graphite Registry")
            registry.clicked.connect(self.open_registry)
            header.addWidget(registry)
            layout.addLayout(header)
            self.root_label = QtWidgets.QLabel()
            self.root_label.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            self.root_label.setWordWrap(True)
            layout.addWidget(self.root_label)
            roots = QtWidgets.QHBoxLayout()
            choose = QtWidgets.QPushButton("Choose trusted folder…")
            choose.clicked.connect(self.choose_root)
            rescan = QtWidgets.QPushButton("Rescan")
            rescan.clicked.connect(self.rescan)
            roots.addWidget(choose)
            roots.addWidget(rescan)
            layout.addLayout(roots)
            filters = QtWidgets.QHBoxLayout()
            self.search = QtWidgets.QLineEdit()
            self.search.setPlaceholderText("Search tools, descriptions or paths")
            self.search.setAccessibleName("Search tools")
            self.search.textChanged.connect(self.filter_tools)
            self.category = QtWidgets.QComboBox()
            self.category.setAccessibleName("Category")
            self.category.currentTextChanged.connect(self.filter_tools)
            self.favorites = QtWidgets.QCheckBox("Favorites")
            self.favorites.toggled.connect(self.filter_tools)
            filters.addWidget(self.search, 1)
            filters.addWidget(self.category)
            filters.addWidget(self.favorites)
            layout.addLayout(filters)
            splitter = QtWidgets.QSplitter(QtCore.Qt.Orientation.Horizontal)
            self.list = QtWidgets.QListWidget()
            self.list.setAccessibleName("Discovered tools")
            self.list.currentItemChanged.connect(self.select_tool)
            splitter.addWidget(self.list)
            detail = QtWidgets.QWidget()
            d = QtWidgets.QVBoxLayout(detail)
            d.setContentsMargins(0, 0, 0, 0)
            self.metadata = QtWidgets.QLabel("Choose a tool to inspect its source and dependencies.")
            self.metadata.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            self.metadata.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse |
                QtCore.Qt.TextInteractionFlag.TextSelectableByKeyboard)
            self.metadata.setWordWrap(True)
            d.addWidget(self.metadata)
            self.source = QtWidgets.QPlainTextEdit()
            self.source.setReadOnly(True)
            self.source.setAccessibleName("Tool source code")
            self.source.setFont(QtGui.QFont("Consolas", 10))
            d.addWidget(self.source, 1)
            splitter.addWidget(detail)
            splitter.setSizes([310, 570])
            layout.addWidget(splitter, 1)
            actions = QtWidgets.QGridLayout()
            self.review = QtWidgets.QPushButton("Mark reviewed")
            self.approve = QtWidgets.QPushButton("Allow execution…")
            self.favorite = QtWidgets.QPushButton("Add favorite")
            self.run = QtWidgets.QPushButton("Run selected…")
            self.revoke = QtWidgets.QPushButton("Revoke permission")
            for index, (button, callback) in enumerate(((self.review, self.mark_reviewed), (self.approve, self.allow),
                                     (self.favorite, self.toggle_favorite), (self.run, self.run_selected),
                                     (self.revoke, self.revoke_selected))):
                button.clicked.connect(callback)
                actions.addWidget(button, index // 2, index % 2)
            layout.addLayout(actions)
            self.result = QtWidgets.QPlainTextEdit()
            self.result.setReadOnly(True)
            self.result.setMaximumHeight(120)
            self.result.setAccessibleName("Execution result and errors")
            layout.addWidget(self.result)
            shortcut = QtGui.QShortcut(QtGui.QKeySequence("Ctrl+F"), self)
            shortcut.activated.connect(self.search.setFocus)
            self.rescan()

        def fail(self, error):
            self.result.setPlainText(str(error))

        def confirm(self, title, text):
            return QtWidgets.QMessageBox.question(self, title, text,
                QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
                QtWidgets.QMessageBox.StandardButton.No) == QtWidgets.QMessageBox.StandardButton.Yes

        def open_registry(self):
            try:
                from toolvault.maya_native.maya_shelf import open_catalog
                result = open_catalog()
                if result.created:
                    if not result.instance_id:
                        raise RuntimeError("ToolVault created catalog without an ownership identity")
                    self._owns_catalog = True
                    self._catalog_instance = result.instance_id
                self.result.setPlainText(result.message)
            except Exception as error:
                self.fail(error)

        def _close_owned_catalog(self):
            if self._owns_catalog:
                try:
                    from toolvault.maya_native.maya_shelf import close_owned_catalog
                    from toolvault.maya_native.launcher import LaunchStatus
                    result = close_owned_catalog(self._catalog_instance)
                    if result.status not in {LaunchStatus.CLOSED, LaunchStatus.NOT_OWNED}:
                        raise RuntimeError("ToolVault owned catalog cleanup failed: " + result.message)
                    self._owns_catalog = False
                    self._catalog_instance = None
                except Exception as error:
                    self.fail(error)
                    print("ToolVault: owned catalog cleanup failed; panel remains open")
                    return False
            return True

        def reject(self):
            # Escape uses reject(), which can hide a QDialog without closeEvent.
            if self._close_owned_catalog():
                global _panel
                if _panel is self:
                    _panel = None
                super().reject()

        def closeEvent(self, event):
            if not self._close_owned_catalog():
                event.ignore()
                return
            super().closeEvent(event)

        def choose_root(self):
            path = QtWidgets.QFileDialog.getExistingDirectory(self, "Choose trusted local scripts folder")
            if path and self.confirm("Trust folder", "Trust this folder for discovery?\n" + path +
                    "\nFiles will remain blocked from execution until separately reviewed and allowed."):
                try:
                    self.library.trust_root(Path(path), confirmed=True)
                    self.rescan()
                except Exception as error:
                    self.fail(error)

        def rescan(self):
            try:
                self.tools = self.library.discover() if self.library.root else []
                self.root_label.setText(str(self.library.root or "No trusted folder selected"))
                selected = self.category.currentText()
                self.category.blockSignals(True)
                self.category.clear()
                self.category.addItems(["All categories"] + sorted({t.category for t in self.tools}))
                self.category.setCurrentText(selected if selected else "All categories")
                self.category.blockSignals(False)
                self.filter_tools()
            except Exception as error:
                self.tools = []
                self.filter_tools()
                self.fail(error)

        def filter_tools(self, *_):
            previous = self.current.tool_id if self.current else None
            self.list.clear()
            query = self.search.text().casefold()
            for tool in self.tools:
                if query not in (tool.name + " " + tool.description + " " + tool.relative_path).casefold():
                    continue
                if self.category.currentText() not in ("", "All categories", tool.category):
                    continue
                if self.favorites.isChecked() and not tool.favorite:
                    continue
                item = QtWidgets.QListWidgetItem(("[Favorite] " if tool.favorite else "") + tool.name +
                    "\n" + tool.language.upper() + " · " + tool.category + " · " + tool.status)
                item.setData(QtCore.Qt.ItemDataRole.UserRole, tool.tool_id)
                pix = QtGui.QPixmap(22, 22)
                pix.fill(QtGui.QColor("#83d9cb" if tool.language == "python" else "#ffcc79"))
                item.setIcon(QtGui.QIcon(pix))
                self.list.addItem(item)
                if tool.tool_id == previous:
                    self.list.setCurrentItem(item)
            if self.list.currentItem() is None:
                self.select_tool(None)

        def inspected(self):
            if self.current is None:
                raise ValueError("Select a tool first")
            dependencies = available_dependencies(self.current.dependencies, cmds)
            return self.library.inspect(self.current.tool_id, maya_version=self.version,
                                        available_dependencies=dependencies)

        def select_tool(self, item, *_):
            self.current = None
            self.source.clear()
            self.metadata.setText("Select a tool. Discovery does not grant execution permission.")
            for button in (self.review, self.approve, self.favorite, self.run, self.revoke):
                button.setEnabled(False)
            if item is None:
                return
            try:
                tool_id = item.data(QtCore.Qt.ItemDataRole.UserRole)
                self.current = next(t for t in self.tools if t.tool_id == tool_id)
                self.current = self.inspected()
                t = self.current
                self.metadata.setText(f"{t.name}\n{t.language.upper()} · {t.category} · {t.status}\n"
                    f"{t.description}\nMaya: {t.maya_min} – {t.maya_max}; current {self.version}\n"
                    f"Dependencies: {', '.join(t.dependencies) or 'none declared'}\n"
                    f"Tool ID: {t.tool_id}\nSHA-256: {t.digest}\n" + "\n".join(t.issues))
                self.source.setPlainText(t.source)
                self.review.setEnabled(not t.issues)
                self.approve.setEnabled(t.reviewed and not t.issues)
                self.favorite.setEnabled(t.reviewed and not t.issues)
                self.favorite.setText("Remove favorite" if t.favorite else "Add favorite")
                self.run.setEnabled(t.approved and not t.issues)
                self.revoke.setEnabled(t.reviewed or t.approved)
            except Exception as error:
                self.fail(error)

        def mark_reviewed(self):
            try:
                t = self.current
                if self.confirm("Review source", "Confirm you have reviewed the displayed source and metadata.\n"
                        "Static checks do not establish safety.\n" + t.relative_path + "\n" + t.digest):
                    self.library.review(t.tool_id, t.digest, confirmed=True)
                    self.rescan()
            except Exception as error:
                self.fail(error)

        def allow(self):
            try:
                t = self.current
                if self.confirm("Allow execution in Maya", "Allow this exact reviewed version? It will have Maya's full permissions.\n"
                        + t.relative_path + "\n" + t.digest):
                    self.library.approve(t.tool_id, t.digest, confirmed=True, maya_version=self.version,
                        available_dependencies=available_dependencies(t.dependencies, cmds))
                    self.rescan()
            except Exception as error:
                self.fail(error)

        def toggle_favorite(self):
            try:
                self.library.set_favorite(self.current.tool_id, not self.current.favorite)
                self.rescan()
            except Exception as error:
                self.fail(error)

        def revoke_selected(self):
            try:
                self.library.revoke(self.current.tool_id)
                self.rescan()
            except Exception as error:
                self.fail(error)

        def run_selected(self):
            try:
                t = self.current
                if not self.confirm("Run selected tool", f"Run {t.name} now in Maya?\n{t.relative_path}\n{t.digest}"):
                    return
                self.run.setEnabled(False)
                result = self.library.execute(t.tool_id, execute_source, maya_version=self.version,
                    available_dependencies=available_dependencies(t.dependencies, cmds), expected_digest=t.digest)
                text = ("PASS: " if result.ok else "FAIL: ") + result.message
                self.result.setPlainText(text + "\n" + result.output + "\n" + result.error)
                print("ToolVault: " + text)
                self.rescan()
                return result
            except Exception as error:
                self.fail(error)

    _panel = Panel()
    _panel.show()
    return _panel


def invoke(tool_id):
    """Shelf/hotkey/pie contract: select a stable ID, then request confirmation.

    Bind only a tool ID, never source text or a file path. Permission is rechecked
    at the moment of execution. The active profile must already be configured.
    """
    if not isinstance(tool_id, str) or not re.fullmatch(r"[0-9a-f]{64}", tool_id):
        raise ValueError("A stable ToolVault tool ID is required")
    instance = show()
    instance.search.clear()
    instance.favorites.setChecked(False)
    instance.category.setCurrentIndex(0)
    instance.rescan()
    from PySide6.QtCore import Qt
    for index in range(instance.list.count()):
        item = instance.list.item(index)
        if item.data(Qt.ItemDataRole.UserRole) == tool_id:
            instance.list.setCurrentItem(item)
            if instance.current is None or not instance.current.approved or instance.current.issues:
                raise ValueError("Selected tool is not currently allowed; inspect and approve it in ToolVault")
            return instance.run_selected()
    raise ValueError("Tool is absent from the configured trusted root")
