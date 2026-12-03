"""Owner-operated Live preview. This qualification build admits only the private staging site."""
from importlib.machinery import NamespaceLoader
import hashlib
import json
import os
from pathlib import Path
import sys
import threading
import time


MANIFEST = "f4b1dc1e0642e38111dced92025e8978bd5bea129bf294aa68f3cd66f0542d37"
WINDOW = "forgeReviewedLivePreview"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect(ticket):
    import maya.cmds as cmds
    require(threading.current_thread() is threading.main_thread() and not cmds.about(batch=True), "MAYA_GUI_REQUIRED")
    profile = Path(cmds.internalVar(userAppDir=True)).resolve()
    root = Path(ticket["site"]).resolve(strict=True)
    room = profile.parent
    require(profile.name == "profile" and room.name.startswith("FORGE-P042-compat-") and
            room.parent == Path.home() / "AppData/Local" and root.parts[-3:] == ("FORGE-Pilot-Stage", "apps", "FORGE")
            and root.is_relative_to(room.parent), "PRIVATE_QUALIFICATION_ONLY")
    scene = Path(cmds.file(q=True, sceneName=True)).absolute()
    require(scene == Path(ticket["scene"]) and scene.parent == room / "workspace" and
            not cmds.file(q=True, modified=True) and digest(scene) == ticket["scene_sha256"], "SCENE_CHANGED")
    require(os.getpid() == ticket["identity"]["pid"] and time.time() < ticket["expires"], "WRONG_TARGET_OR_EXPIRED")
    edition = root / "releases/2.2.2-rc.1"
    manifest = edition / "manifest.json"
    require(digest(manifest) == MANIFEST and json.loads((root/"state.json").read_bytes())["active"] ==
            dict(version="2.2.2-rc.1", manifest=MANIFEST), "EDITION")
    pins = json.loads(manifest.read_bytes())["files"]
    tools = edition / "tools"
    from stat import FILE_ATTRIBUTE_REPARSE_POINT
    def plain(path):
        return all(not p.lstat().st_file_attributes & FILE_ATTRIBUTE_REPARSE_POINT for p in (path, *path.parents))
    ns = sys.modules.get("forge_live")
    spec = getattr(ns, "__spec__", None)
    locations = getattr(spec, "submodule_search_locations", None)
    directory = tools / "forge_live"
    require(isinstance(getattr(spec, "loader", None), NamespaceLoader) and ns.__loader__ is spec.loader
            and spec.origin is None and getattr(ns, "__file__", None) is None and ns.__path__ is locations
            and list(locations) and all(Path(p) == directory for p in locations) and plain(directory), "NAMESPACE")
    cohort_path = directory / "cohort.json"
    require(digest(cohort_path) == pins["tools/forge_live/cohort.json"], "COHORT")
    cohort = json.loads(cohort_path.read_bytes())
    expected = {}
    for rel, pin in pins.items():
        if rel.endswith(".py") and (rel.startswith("tools/forge_live/") or rel in ("tools/forge_installation.py", "tools/forge_pilot_setup.py")):
            expected[rel[6:-3].replace("/", ".")] = (edition / rel, pin)
    for folder, files in ((profile / "scripts", cohort["receiver"]), (room / "runtime", cohort["companion"])):
        for rel, pin in files.items():
            expected[rel[:-3].replace("/", ".").removesuffix(".__init__")] = (folder / rel, pin)
    # Verify the entire private Pillow tree against the accepted cohort before trusting a loaded path.
    deps = Path(json.loads((room/"host.json").read_bytes())["dependencies"])
    inventory = {p.relative_to(deps).as_posix():digest(p) for p in deps.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    require(hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest() == cohort["pillow_tree"], "PILLOW_TREE")
    verified = []
    for name, module in tuple(sys.modules.items()):
        if name == "PIL" or name.startswith("PIL."):
            file = Path(module.__file__)
            require(file.is_relative_to(deps / "PIL") and plain(file) and file.relative_to(deps).as_posix() in inventory, "PILLOW_ORIGIN")
        elif name in expected:
            path, pin = expected[name]
            require(Path(module.__file__) == path and plain(path) and digest(path) == pin, "MODULE_" + name)
        elif name.startswith(("forge_live.", "operator_host.", "ui.")):
            raise ValueError("UNREVIEWED_MODULE_" + name)
        else:
            continue
        verified.append(name)
    from forge_live import extension
    from forge_live.windows import process_identity
    require(process_identity(os.getpid()) == ticket["identity"] and extension._installed is None, "PROCESS_OR_LIVE_CHANGED")
    bridge = sys.modules["mesh_scout_maya"]
    receiver = bridge._STATE["receiver"]
    service = getattr(receiver, "_p04_companion", None)
    require(service is not None, "OPEN_REVIEWED_COMPANION_FIRST")
    extension.verified_sources(root, bridge, service)
    return root, scene, verified


def preview(ticket):
    from PySide6 import QtCore, QtWidgets
    from maya import OpenMayaUI
    from shiboken6 import wrapInstance

    root, scene, verified = inspect(ticket)
    parent = wrapInstance(int(OpenMayaUI.MQtUtil.mainWindow()), QtWidgets.QWidget)
    require(parent.findChild(QtWidgets.QWidget, WINDOW) is None, "PREVIEW_ALREADY_OPEN")
    from uuid import UUID
    nonce = str(UUID(ticket["nonce"]))
    # Cancelling the preview consumes this invitation as well.
    (scene.parent.parent / ("entry-" + nonce + ".used")).touch(exist_ok=False)
    from forge_live import extension

    class Panel(QtWidgets.QWidget):
        owned = None

        def activate(self):
            inspect(ticket)
            self.owned = extension.enable(root)
            self.ready.setEnabled(False)
            self.status.setText("Live включён. Запрос чтения ожидается отдельно в Operator.")

        def closeEvent(self, event):
            if self.owned and extension._installed is self.owned:
                try:
                    extension.disable()
                except Exception as error:
                    self.status.setText(str(error))
                    event.ignore()
                    return
            super().closeEvent(event)

        def activate_from_panel(self):
            try:
                self.activate()
            except Exception as error:
                self.status.setText("Остановлено · " + str(error))

        def keyPressEvent(self, event):
            if event.key() == QtCore.Qt.Key_Escape:
                self.close()
            else:
                super().keyPressEvent(event)

    panel = Panel(parent, QtCore.Qt.Window)
    panel.setObjectName(WINDOW)
    panel.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    panel.setWindowTitle("FORGE · Подключение")
    layout = QtWidgets.QVBoxLayout(panel)
    layout.addWidget(QtWidgets.QLabel(f"Maya {os.getpid()}\n{scene}\nПроверено загруженных модулей: {len(verified)}"))
    panel.status = QtWidgets.QLabel("Доступ закрыт.")
    layout.addWidget(panel.status)
    panel.ready = QtWidgets.QPushButton("Включить Live")
    panel.ready.setAutoDefault(False)
    panel.ready.clicked.connect(panel.activate_from_panel)
    layout.addWidget(panel.ready)
    cancel = QtWidgets.QPushButton("Закрыть подключение")
    cancel.setAutoDefault(False)
    cancel.clicked.connect(panel.close)
    layout.addWidget(cancel)
    panel.show()
    return panel
