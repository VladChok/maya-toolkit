"""Painter startup plugin for local VI ID Painter requests."""

import os
from pathlib import Path
import sys
import time
import uuid

import substance_painter as sp
from PySide6 import QtCore, QtGui


SCRIPTS = str(Path(__file__).resolve().parents[3])
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

from VIIDPainter import painter_sync, protocol


class Receiver:
    def __init__(self):
        self.root = protocol.bridge_root()
        self.project = None
        self.token = None
        self.actions = []
        for label, callback in (("Connect VI ID Painter", self.connect),
                                ("Disconnect VI ID Painter", self.disconnect)):
            action = QtGui.QAction(label, sp.ui.get_main_window())
            action.triggered.connect(callback)
            sp.ui.add_action(sp.ui.ApplicationMenu.Edit, action)
            self.actions.append(action)
        self.timer = QtCore.QTimer(sp.ui.get_main_window())
        self.timer.setInterval(750)
        self.timer.timeout.connect(self.poll)

    def project_signature(self):
        return str(sp.project.get_uuid()), sp.project.file_path()

    def connect(self):
        if not sp.project.is_open() or sp.project.is_busy():
            sp.logging.warning("VI ID Painter: open the target project and wait for it to finish loading.")
            return
        try:
            self.disconnect()
            self.project = self.project_signature()
            self.token = uuid.uuid4().hex
            (self.root / self.token).mkdir(parents=True)
            self.heartbeat()
            self.timer.start()
            sp.logging.info(f"VI ID Painter connected: {sp.project.name() or 'Untitled'}")
        except Exception as error:
            self.disconnect()
            sp.logging.error(f"VI ID Painter could not connect: {error}")

    def heartbeat(self):
        protocol.write_json(self.root / "connection.json", {
            "schema": protocol.SCHEMA, "token": self.token, "heartbeat": time.time(),
            "project_id": self.project[0], "project_name": sp.project.name() or "Untitled",
            "project_path": self.project[1] or "",
            "painter": sp.application.version(), "pid": os.getpid(),
            "texture_sets": [texture.name() for texture in sp.textureset.all_texture_sets()],
        })

    def disconnect(self):
        self.timer.stop()
        if self.token:
            try:
                protocol.write_json(self.root / self.token / "closed.json", {"closed": time.time()})
            except OSError:
                pass
        self.project = None
        self.token = None

    def poll(self):
        try:
            if not sp.project.is_open() or self.project_signature() != self.project:
                self.disconnect()
                return
            if sp.project.is_busy():
                return
            active = protocol.connection(self.root)
            if active["token"] != self.token:
                self.disconnect()
                return
            self.heartbeat()
            session = self.root / self.token
            requests = sorted((path for path in session.iterdir() if protocol.is_id(path.name)
                               and path.is_dir()), key=lambda path: path.stat().st_mtime)
            for request in requests:
                if not (request / "reply.json").exists():
                    self.receive(request)
                    break
        except protocol.Conflict:
            # A long busy period may expire our heartbeat while we still own the connection.
            try:
                recorded = protocol.read_json(self.root / "connection.json", max_size=8192)
                if recorded.get("token") == self.token:
                    self.heartbeat()
                else:
                    self.disconnect()
            except OSError:
                self.disconnect()
        except Exception as error:
            sp.logging.error(f"VI ID Painter receiver: {error}")
            self.disconnect()

    def receive(self, request):
        try:
            data = protocol.read_json(request / "request.json", max_size=8192)
            if (data["schema"] != protocol.SCHEMA or data["token"] != self.token
                    or data["project_id"] != self.project[0]):
                raise protocol.Conflict("This request targets a different Painter project session.")
            result = painter_sync.apply_bundle(request)
            reply = {"status": "applied", **result}
            sp.logging.info(f"VI ID Painter synchronized: {result['texture_set']}")
            for warning in result["warnings"]:
                sp.logging.warning(warning)
        except Exception as error:
            reply = {"status": "error", "message": str(error)}
            if isinstance(error, protocol.Conflict) and error.faces:
                reply["faces"] = error.faces[:1000]
                if len(error.faces) > 1000:
                    reply["message"] += " Select Errors lists the first 1,000 faces."
            sp.logging.error(f"VI ID Painter: {error}")
        protocol.write_json(request / "reply.json", reply)

    def close(self):
        self.disconnect()
        self.timer.deleteLater()
        for action in self.actions:
            sp.ui.delete_ui_element(action)


receiver = None


def start_plugin():
    global receiver
    receiver = Receiver()


def close_plugin():
    global receiver
    if receiver:
        receiver.close()
        receiver = None
