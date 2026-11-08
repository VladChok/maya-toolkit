"""Local managed-library desktop host. Qt native channel, never an HTTP mutation API.

Run with ordinary CPython: python -m toolvault.managed_p13.desktop
--library-root ABSOLUTE_OWNED_DIRECTORY [--initialize]. No Maya is imported.
"""
from __future__ import annotations

import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import stat
import sys
import threading
from urllib.parse import urlsplit

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import (QWebEnginePage, QWebEngineProfile,
    QWebEngineSettings, QWebEngineUrlRequestInterceptor)
from PySide6.QtWebEngineWidgets import QWebEngineView

from .library import ManagedLibrary, LibraryError

HERE = Path(__file__).resolve().parent
P12 = HERE.parent / "preview_p12"
MAX_JSON = 16384
CSP = ("default-src 'none'; script-src 'self' qrc:; style-src 'self'; "
       "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
FILES = {
    "/": (HERE / "ui/index.html", "text/html; charset=utf-8"),
    "/p13/app.js": (HERE / "ui/app.js", "text/javascript; charset=utf-8"),
    "/p13/styles.css": (HERE / "ui/styles.css", "text/css; charset=utf-8"),
    "/p12/styles.css": (P12 / "styles.css", "text/css; charset=utf-8"),
    "/p12/tokens.css": (P12 / "tokens.css", "text/css; charset=utf-8"),
    "/p12/assets/engraved-frame.png": (P12 / "assets/engraved-frame.png", "image/png"),
    "/p12/assets/category-illustrations.png": (P12 / "assets/category-illustrations.png", "image/png"),
    "/p12/assets/painted-metal.svg": (P12 / "assets/painted-metal.svg", "image/svg+xml"),
    "/favicon.ico": (None, "image/x-icon"),
}
_NATIVE_FONTS = None


def _native_fonts():
    """Resolve readable native consent fonts, including offscreen test hosts.

    Font files stay in the Windows installation; no font is copied/distributed.
    Explicit registration avoids offscreen Qt's missing default-font fallback.
    """
    global _NATIVE_FONTS
    if _NATIVE_FONTS is not None:
        return _NATIVE_FONTS
    families = {}
    if os.name == "nt":
        font_root = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Fonts"
        for role, filename in (("ui", "segoeui.ttf"), ("mono", "consola.ttf")):
            path = font_root / filename
            if path.is_file():
                font_id = QtGui.QFontDatabase.addApplicationFont(str(path))
                loaded = QtGui.QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
                if loaded:
                    families[role] = loaded[0]
    ui = QtGui.QFont(families.get("ui", "Segoe UI"), 10)
    mono = QtGui.QFont(families.get("mono", families.get("ui", "Consolas")), 10)
    raw = QtGui.QRawFont.fromFont(ui)
    if not raw.isValid() or not all(raw.supportsCharacter(ord(ch)) for ch in "ToolVault ZIP 0123456789"):
        raise RuntimeError("A readable native consent font is unavailable; import is not enabled")
    _NATIVE_FONTS = ui, mono
    return _NATIVE_FONTS


class StaticHandler(BaseHTTPRequestHandler):
    """Exact application assets only; no library files, paths or dynamic API."""
    def log_message(self, *_):
        pass

    def reply(self, status, body=b"", mime="text/plain; charset=utf-8", head=False):
        self.send_response(status)
        for key, value in {"Content-Type": mime, "Content-Length": str(len(body)),
            "Content-Security-Policy": CSP, "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}.items():
            self.send_header(key, value)
        self.end_headers()
        if body and not head:
            self.wfile.write(body)

    def do_GET(self, head=False):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != host or self.headers.get("Origin") not in (None, "http://" + host):
            self.reply(403, head=head)
            return
        if self.path not in FILES:
            self.reply(404, head=head)
            return
        path, mime = FILES[self.path]
        if path is None:
            self.reply(204, head=head)
            return
        try:
            self.reply(200, path.read_bytes(), mime, head)
        except OSError:
            self.reply(503, b"Application asset unavailable", head=head)

    def do_HEAD(self):
        self.do_GET(True)

    def deny_mutation(self):
        self.reply(405, b"Fixed GET/HEAD assets only. Use the native desktop controls.")

    do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = deny_mutation


class RequestGuard(QWebEngineUrlRequestInterceptor):
    def __init__(self, origin, parent=None):
        super().__init__(parent)
        self.origin = origin
        self.denied = []

    def interceptRequest(self, info):
        url = info.requestUrl()
        value = url.toString()
        allowed = (url.scheme() == "qrc" and url.path() == "/qtwebchannel/qwebchannel.js")
        if value.startswith("data:image/png;base64,") and info.resourceType() == info.ResourceType.ResourceTypeImage:
            allowed = True
        if url.scheme() == "http":
            parsed = urlsplit(value)
            allowed = (f"{parsed.scheme}://{parsed.netloc}" == self.origin and (parsed.path or "/") in FILES
                       and not parsed.query and bytes(info.requestMethod()) in (b"GET", b"HEAD"))
        if not allowed:
            self.denied.append({"scheme": url.scheme(), "path": url.path()[:160]})
            info.block(True)


class LockedPage(QWebEnginePage):
    def __init__(self, profile, origin, parent=None):
        super().__init__(profile, parent)
        self.origin = origin

    def acceptNavigationRequest(self, url, kind, is_main_frame):
        parsed = urlsplit(url.toString())
        return (f"{parsed.scheme}://{parsed.netloc}" == self.origin
                and (parsed.path or "/") == "/" and not parsed.query and is_main_frame)

    def createWindow(self, kind):
        return None

    def javaScriptConsoleMessage(self, level, message, line, source):
        # Content is untrusted metadata; do not emit file contents or owner paths.
        if level == self.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            print("ToolVault desktop: a UI error was reported", flush=True)


def _json(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def _metadata(raw, allowed):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_JSON:
        raise ValueError("Metadata is too large")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate metadata field")
            result[key] = value
        return result
    result = json.loads(raw, object_pairs_hook=pairs)
    if not isinstance(result, dict) or set(result) - set(allowed):
        raise ValueError("Unsupported metadata fields")
    return result


def _read_icon_source(path):
    """Read one bounded immutable image snapshot without following linked roots."""
    path = Path(path)
    if not path.is_absolute() or str(path).startswith(("\\\\", "//")):
        raise ValueError("Choose a local absolute image file")
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) != 3:
            raise ValueError("Choose an image on a local fixed drive")
    def check():
        for item in (path, *path.parents):
            info = item.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError("Linked or reparse image paths are not supported")
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 2 * 1024 * 1024:
            raise ValueError("Choose a regular PNG/JPEG image no larger than 2 MiB")
        return info
    before = check()
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise ValueError("Image changed while opening")
        raw = stream.read(2 * 1024 * 1024 + 1)
        after = os.fstat(stream.fileno())
    final = check()
    identity = lambda info: (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    if len(raw) > 2 * 1024 * 1024 or identity(before) != identity(after) or identity(after) != identity(final):
        raise ValueError("Image changed during selection")
    return raw


def _clean_icon(raw):
    source_bytes = QtCore.QByteArray(raw)
    source_buffer = QtCore.QBuffer(source_bytes)
    source_buffer.open(QtCore.QIODevice.OpenModeFlag.ReadOnly)
    reader = QtGui.QImageReader(source_buffer)
    if bytes(reader.format()).lower() not in (b"png", b"jpg", b"jpeg"):
        raise ValueError("Only decoded PNG/JPEG images are supported")
    size = reader.size()
    if not size.isValid() or size.width() > 2048 or size.height() > 2048:
        raise ValueError("Icon dimensions must be at most 2048 × 2048")
    image = reader.read()
    if image.isNull():
        raise ValueError("Image could not be decoded")
    image = image.scaled(256, 256, QtCore.Qt.AspectRatioMode.KeepAspectRatio, QtCore.Qt.TransformationMode.SmoothTransformation)
    clean = QtGui.QImage(image.size(), QtGui.QImage.Format.Format_ARGB32)
    clean.fill(QtCore.Qt.GlobalColor.transparent)
    painter = QtGui.QPainter(clean)
    painter.drawImage(0, 0, image)
    painter.end()
    data = QtCore.QByteArray()
    buffer = QtCore.QBuffer(data)
    buffer.open(QtCore.QIODevice.OpenModeFlag.WriteOnly)
    if not clean.save(buffer, "PNG"):
        raise ValueError("Icon could not be converted")
    buffer.close()
    return bytes(data)


class ZipPreviewDialog(QtWidgets.QDialog):
    """Review immutable core preview bytes; selections never execute a script."""
    def __init__(self, core, preview, parent=None, existing=None):
        super().__init__(parent)
        self.setFont(_native_fonts()[0])
        self.setWindowTitle("Review ZIP — managed copy only")
        self.resize(960, 700)
        self.preview = preview
        layout = QtWidgets.QVBoxLayout(self)
        summary = QtWidgets.QLabel(f"{preview['source_name']}\nArchive SHA-256: {preview['archive_sha256']}\n"
            f"Content SHA-256: {preview['content_sha256']}\nCompatibility: UNKNOWN · execution: DENY")
        summary.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        summary.setWordWrap(True)
        layout.addWidget(summary)
        form = QtWidgets.QFormLayout()
        self.title = QtWidgets.QLineEdit((existing or {}).get("title") or preview.get("title") or "Imported tool")
        self.title.setMaxLength(128)
        self.category = QtWidgets.QComboBox()
        self.category.setEditable(True)
        self.category.addItems(core.list_categories())
        self.category.setCurrentText((existing or {}).get("category") or preview.get("category_suggestion") or "Unsorted")
        self.category.lineEdit().setMaxLength(64)
        form.addRow("Title", self.title)
        form.addRow("Category — editable suggestion", self.category)
        layout.addLayout(form)
        tabs = QtWidgets.QTabWidget()
        if existing:
            previous = next((v for v in existing["versions"] if v["version_id"] == existing["current_version"]), None)
            if previous is None:
                raise ValueError("Current managed version is unavailable")
            old_files = {f["path"]: f["sha256"] for f in previous.get("files", [])}
            new_files = {f["path"]: f["sha256"] for f in preview.get("files", [])}
            compare = QtWidgets.QPlainTextEdit()
            compare.setReadOnly(True)
            compare.setPlainText("CURRENT MANAGED VERSION\n" + str(existing["current_version"])
                + "\nContent SHA-256: " + previous["content_sha256"]
                + "\nEntrypoints: " + _json(previous.get("entrypoints", []))
                + "\n\nNEW CANDIDATE\nContent SHA-256: " + preview["content_sha256"]
                + "\nPossible entrypoints (select explicitly): " + _json(preview.get("entrypoints", []))
                + "\n\nAdded files:\n" + "\n".join(sorted(new_files.keys() - old_files.keys()))
                + "\n\nRemoved files:\n" + "\n".join(sorted(old_files.keys() - new_files.keys()))
                + "\n\nChanged files:\n" + "\n".join(sorted(p for p in old_files.keys() & new_files.keys() if old_files[p] != new_files[p])))
            tabs.addTab(compare, "Current ↔ candidate")
        file_page = QtWidgets.QWidget()
        file_layout = QtWidgets.QVBoxLayout(file_page)
        file_layout.addWidget(QtWidgets.QLabel("Files and hashes. Choose actual Python/MEL entrypoints explicitly below."))
        self.files = QtWidgets.QTreeWidget()
        self.files.setHeaderLabels(["File", "Bytes", "Type", "SHA-256"])
        for item in preview.get("files", []):
            row = QtWidgets.QTreeWidgetItem([item["path"], str(item["size"]), item.get("language") or item.get("role", ""), item["sha256"]])
            self.files.addTopLevelItem(row)
        self.files.setColumnWidth(0, 300)
        file_layout.addWidget(self.files)
        self.entries = QtWidgets.QListWidget()
        self.entries.setAccessibleName("Explicit Python and MEL entrypoint selection")
        for item in preview.get("entrypoints", []):
            row = QtWidgets.QListWidgetItem(f"{item['language'].upper()} · {item['path']}")
            row.setData(QtCore.Qt.ItemDataRole.UserRole, item["path"])
            row.setFlags(row.flags() | QtCore.Qt.ItemFlag.ItemIsUserCheckable)
            row.setCheckState(QtCore.Qt.CheckState.Unchecked)
            self.entries.addItem(row)
        file_layout.addWidget(self.entries)
        tabs.addTab(file_page, "Files / entrypoints")
        text_page = QtWidgets.QWidget()
        text_layout = QtWidgets.QVBoxLayout(text_page)
        self.text_choice = QtWidgets.QComboBox()
        self.text = QtWidgets.QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setFont(_native_fonts()[1])
        for item in preview.get("files", []):
            if item.get("language") in ("python", "mel") or re.search(r"(?:readme|license|copying|notice)|\.(?:md|txt)$", item["path"], re.I):
                self.text_choice.addItem(item["path"])
        def show_text():
            try:
                self.text.setPlainText(core.preview_text(preview["token"], self.text_choice.currentText()))
            except (LibraryError, ValueError, OSError) as error:
                self.text.setPlainText(str(error))
        self.text_choice.currentTextChanged.connect(show_text)
        text_layout.addWidget(self.text_choice)
        text_layout.addWidget(self.text)
        show_text()
        tabs.addTab(text_page, "README / license / source")
        warnings = QtWidgets.QPlainTextEdit()
        warnings.setReadOnly(True)
        warnings.setPlainText("Dependencies (static hints, not installed):\n" + "\n".join(preview.get("dependencies", []))
            + "\n\nWarnings:\n" + "\n".join(preview.get("warnings", []))
            + "\n\nBlocked reasons:\n" + "\n".join(preview.get("blocked_reasons", []))
            + "\n\nNo compatibility or safety approval is granted. No setup.py, .mod, Python or MEL is executed.")
        tabs.addTab(warnings, "Dependencies / restrictions")
        layout.addWidget(tabs, 1)
        if existing:
            note = QtWidgets.QLabel("Update keeps this package's stable identity and your title, category, tags, favorite and icon preferences.")
            note.setWordWrap(True)
            layout.addWidget(note)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        self.install_button = buttons.addButton("Update managed copy" if existing else "Import managed copy", QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
        self.install_button.setEnabled(not preview.get("blocked", False))
        self.install_button.clicked.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def entrypoints(self):
        return [self.entries.item(i).data(QtCore.Qt.ItemDataRole.UserRole) for i in range(self.entries.count())
                if self.entries.item(i).checkState() == QtCore.Qt.CheckState.Checked]

    def accept(self):
        if not self.title.text().strip() or not self.category.currentText().strip():
            QtWidgets.QMessageBox.warning(self, "Required metadata", "Enter a title and category.")
            return
        if not self.entrypoints():
            QtWidgets.QMessageBox.warning(self, "Select entrypoints", "Select at least one reviewed Python or MEL entrypoint. Nothing will be executed.")
            return
        super().accept()


class NativeBridge(QtCore.QObject):
    changed = QtCore.Signal()

    def __init__(self, window, library):
        super().__init__(window)
        self.window, self.library = window, library
        self.busy = False

    def _trusted(self):
        url = self.window.page.url()
        parsed = urlsplit(url.toString())
        if (not self.window.isVisible() or f"{parsed.scheme}://{parsed.netloc}" != self.window.origin
                or (parsed.path or "/") != "/" or parsed.query):
            raise ValueError("Only the visible local ToolVault desktop may use native controls")

    def _call(self, callback, mutation=False, notify=True):
        acquired = False
        try:
            self._trusted()
            if mutation and self.busy:
                raise ValueError("Finish the current native dialog first")
            if mutation:
                self.busy = True
                acquired = True
            value = callback()
            if mutation and notify:
                self.changed.emit()
            return _json({"ok": True, "value": value})
        except (LibraryError, ValueError, OSError, RuntimeError) as error:
            return _json({"ok": False, "error": str(error)[:2000]})
        finally:
            if acquired:
                self.busy = False

    def _confirm(self, title, text):
        message = QtWidgets.QMessageBox(self.window)
        message.setWindowTitle(title)
        message.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        message.setText(text)
        message.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No)
        message.setDefaultButton(QtWidgets.QMessageBox.StandardButton.No)
        return message.exec() == QtWidgets.QMessageBox.StandardButton.Yes

    def _package(self, package_id):
        if not isinstance(package_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", package_id):
            raise ValueError("Select a package from this managed library")
        return self.library.get_package(package_id)

    def _snapshot(self):
        rows = self.library.list_packages()
        for row in rows:
            try:
                raw = self.library.icon_bytes(row["package_id"])
                row["icon_data"] = "data:image/png;base64," + base64.b64encode(_clean_icon(raw)).decode("ascii") if raw else None
            except (LibraryError, ValueError, OSError):
                row["icon_data"] = None
        return {"packages": rows, "categories": self.library.list_categories(),
                "settings": self.library.get_settings(), "execution_policy": "DENY",
                "library_label": self.library.root.name}

    @QtCore.Slot(result=str)
    def snapshot(self):
        return self._call(self._snapshot)

    def _choose_zip(self, package_id=None):
        existing = self._package(package_id) if package_id else None
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self.window,
            "Choose a ZIP update" if existing else "Choose a tool ZIP", "", "ZIP archives (*.zip)")
        if not path:
            return {"cancelled": True}
        preview = self.library.inspect_zip(Path(path))
        dialog = ZipPreviewDialog(self.library, preview, self.window, existing)
        if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
            return {"cancelled": True, "blocked": bool(preview.get("blocked"))}
        package = self.library.install(preview["token"], dialog.title.text().strip(),
            dialog.category.currentText().strip(), dialog.entrypoints(), update_package_id=package_id, confirmed=True)
        return {"package_id": package["package_id"], "deduplicated": package.get("deduplicated", False)}

    @QtCore.Slot(result=str)
    def chooseZip(self):
        return self._call(self._choose_zip, True)

    @QtCore.Slot(str, result=str)
    def chooseUpdate(self, package_id):
        return self._call(lambda: self._choose_zip(package_id), True)

    @QtCore.Slot(str, str, result=str)
    def editPackage(self, package_id, raw):
        def edit():
            self._package(package_id)
            metadata = _metadata(raw, {"title", "category", "description", "tags"})
            if not self._confirm("Save package metadata", "Save the displayed title, category, description and tags? Source files and execution permission will not change."):
                return {"cancelled": True}
            return self.library.edit(package_id, metadata)
        return self._call(edit, True)

    @QtCore.Slot(str, bool, result=str)
    def favorite(self, package_id, value):
        return self._call(lambda: (self._package(package_id), self.library.edit(package_id, {"favorite": bool(value)}))[1], True)

    @QtCore.Slot(str, result=str)
    def addCategory(self, name):
        return self._call(lambda: self.library.add_category(name), True)

    @QtCore.Slot(str, result=str)
    def saveSettings(self, raw):
        return self._call(lambda: self.library.set_settings(_metadata(raw,
            {"query", "category", "collection", "layout", "favoritesOnly", "showDisabled", "selectedId"})), True, False)

    @QtCore.Slot(str, bool, result=str)
    def setEnabled(self, package_id, enabled):
        def change():
            package = self._package(package_id)
            if not self._confirm("Enable package metadata" if enabled else "Disable package", f"{'Enable' if enabled else 'Disable'} {package['title']} in this managed library? Execution remains DENY."):
                return {"cancelled": True}
            return self.library.set_enabled(package_id, bool(enabled))
        return self._call(change, True)

    @QtCore.Slot(str, str, result=str)
    def rollback(self, package_id, version_id):
        def change():
            package = self._package(package_id)
            if not isinstance(version_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", version_id):
                raise ValueError("Select a recorded version")
            version = next((v for v in package["versions"] if v["version_id"] == version_id), None)
            if version is None:
                raise ValueError("Select a recorded version")
            if not self._confirm("Rollback managed version", f"Restore {package['title']} to version {version_id}?\n{version['content_sha256']}\nPreferences are retained. No tool will be executed."):
                return {"cancelled": True}
            return self.library.rollback(package_id, version_id)
        return self._call(change, True)

    @QtCore.Slot(str, result=str)
    def uninstall(self, package_id):
        def remove():
            package = self._package(package_id)
            if not self._confirm("Remove managed package", f"Remove {package['title']} from the active library?\nOnly this managed installation is removed. Original ZIPs, history and preferences are retained."):
                return {"cancelled": True}
            return self.library.uninstall(package_id)
        return self._call(remove, True)

    @QtCore.Slot(str, result=str)
    def chooseIcon(self, package_id):
        def change():
            self._package(package_id)
            path, _ = QtWidgets.QFileDialog.getOpenFileName(self.window, "Choose a package icon", "", "Images (*.png *.jpg *.jpeg)")
            if not path:
                return {"cancelled": True}
            return self.library.set_icon(package_id, _clean_icon(_read_icon_source(path)))
        return self._call(change, True)

    @QtCore.Slot(str, result=str)
    def viewFiles(self, package_id):
        def show():
            package = self._package(package_id)
            dialog = QtWidgets.QDialog(self.window)
            dialog.setWindowTitle("Managed README / license / source — literal text")
            dialog.resize(880, 640)
            layout = QtWidgets.QVBoxLayout(dialog)
            version = QtWidgets.QComboBox()
            for item in package["versions"]:
                version.addItem(item["version_id"])
            version.setCurrentText(package["current_version"])
            member = QtWidgets.QComboBox()
            text = QtWidgets.QPlainTextEdit()
            text.setReadOnly(True)
            text.setFont(_native_fonts()[1])
            def read():
                try:
                    value = self.library.version_text(package_id, version.currentText(), member.currentText())
                    text.setPlainText(value)
                except (LibraryError, ValueError, OSError, UnicodeError) as error:
                    text.setPlainText(str(error))
            def members():
                selected = next(v for v in package["versions"] if v["version_id"] == version.currentText())
                member.clear()
                member.addItems([f["path"] for f in selected["files"] if Path(f["path"]).suffix.lower() in (".py", ".mel", ".txt", ".md", ".json", ".mod")])
                read()
            member.currentTextChanged.connect(read)
            version.currentTextChanged.connect(members)
            layout.addWidget(version)
            layout.addWidget(member)
            layout.addWidget(text)
            buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Close)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            members()
            dialog.exec()
            return {"viewed": True}
        return self._call(show, True, False)

    @QtCore.Slot(result=str)
    def chooseRoot(self):
        def change():
            path = QtWidgets.QFileDialog.getExistingDirectory(self.window, "Choose a managed ToolVault library directory")
            if not path:
                return {"cancelled": True}
            try:
                library = ManagedLibrary(Path(path))
            except LibraryError:
                if not self._confirm("Initialize a managed library", "Initialize this selected empty directory as a ToolVault managed library? Maya profiles and existing project folders are not supported."):
                    return {"cancelled": True}
                library = ManagedLibrary(Path(path), create=True)
            self.library = library
            return {"library_label": self.library.root.name}
        return self._call(change, True)


class DesktopWindow(QtWidgets.QMainWindow):
    def __init__(self, library):
        super().__init__()
        self.setFont(_native_fonts()[0])
        self.setWindowTitle("ToolVault · Managed Library")
        self.resize(1500, 900)
        self.setMinimumSize(560, 560)
        self.setAcceptDrops(False)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), StaticHandler)
        self.server.daemon_threads = True
        self.server_thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .1}, daemon=True)
        self.server_thread.start()
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.view = QWebEngineView(self)
        self.view.setAcceptDrops(False)
        self.profile = QWebEngineProfile(self)
        if not self.profile.isOffTheRecord():
            raise RuntimeError("ToolVault requires an off-the-record WebEngine profile")
        self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
        self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
        self.guard = RequestGuard(self.origin, self.profile)
        self.profile.setUrlRequestInterceptor(self.guard)
        self.page = LockedPage(self.profile, self.origin, self.view)
        self.view.setPage(self.page)
        settings = self.page.settings()
        for attribute in (QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows,
            QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls,
            QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls,
            QWebEngineSettings.WebAttribute.PluginsEnabled):
            settings.setAttribute(attribute, False)
        self.bridge = NativeBridge(self, library)
        self.channel = QWebChannel(self.page)
        self.channel.registerObject("vault", self.bridge)
        self.page.setWebChannel(self.channel)
        self.setCentralWidget(self.view)
        self._closed = False

    def open(self):
        self.show()
        self.view.setUrl(QtCore.QUrl(self.origin + "/"))

    def closeEvent(self, event):
        if self.bridge.busy:
            event.ignore()
            return
        if not self._closed:
            self.server.shutdown()
            self.server.server_close()
            self.server_thread.join(timeout=2)
            self._closed = True
            self.view.stop()
            self.page.setWebChannel(None)
            self.page.deleteLater()
        event.accept()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-root", required=True, type=Path)
    parser.add_argument("--initialize", action="store_true", help="Explicitly mark a new empty managed root")
    args = parser.parse_args(argv)
    if Path(sys.executable).stem.lower() in ("maya", "mayapy"):
        parser.error("Use ordinary desktop CPython, never Maya or mayapy")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([sys.argv[0]])
    try:
        library = ManagedLibrary(args.library_root, create=args.initialize)
    except (LibraryError, ValueError, OSError) as error:
        message = QtWidgets.QMessageBox()
        message.setWindowTitle("ToolVault library unavailable")
        message.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        message.setText(str(error))
        message.setIcon(QtWidgets.QMessageBox.Icon.Critical)
        message.exec()
        return 2
    window = DesktopWindow(library)
    window.open()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
