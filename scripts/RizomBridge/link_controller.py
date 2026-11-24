"""Asynchronous, single-flight Maya-side control of the SDK worker."""
import json
import os
from pathlib import Path
import sys

try:
    from PySide6 import QtCore
except ImportError:
    from PySide2 import QtCore


class LinkController(QtCore.QObject):
    def __init__(self, parent):
        super().__init__(parent)
        self.callback = None
        self.pending = b""
        self.buffer = bytearray()
        self.process = QtCore.QProcess(self)
        self.process.started.connect(self.send)
        self.process.readyReadStandardOutput.connect(self.read_reply)
        self.process.readyReadStandardError.connect(self.process.readAllStandardError)
        self.process.finished.connect(self.exited)
        self.process.errorOccurred.connect(self.process_error)
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.timeout)

    def request(self, exe, operation, callback, **parameters):
        if self.callback is not None:
            raise RuntimeError("A RizomUV Link operation is already running.")
        self.callback = callback
        self.pending = (json.dumps({"op": operation, **parameters}) + "\n").encode("utf-8")
        self.timer.start(18000 if operation == "ensure" else 7000)
        if self.process.state() == QtCore.QProcess.NotRunning:
            self.buffer.clear()
            interpreter = Path(sys.executable).with_name("mayapy.exe" if os.name == "nt" else "mayapy")
            self.process.start(str(interpreter), [str(Path(__file__).with_name("link_worker.py")), exe])
        else:
            self.send()

    def send(self):
        if self.pending:
            self.process.write(self.pending)
            self.pending = b""

    def read_reply(self):
        self.buffer.extend(self.process.readAllStandardOutput().data())
        while b"\n" in self.buffer:
            line, _, remainder = self.buffer.partition(b"\n")
            self.buffer = bytearray(remainder)
            try:
                reply = json.loads(line)
            except (TypeError, ValueError):
                continue
            if isinstance(reply, dict) and "ok" in reply:
                self.finish(reply)

    def finish(self, reply):
        self.timer.stop()
        callback, self.callback = self.callback, None
        self.pending = b""
        if callback:
            callback(reply)

    def timeout(self):
        self.process.kill()
        self.finish({"ok": False, "error": "RizomUVLink did not answer before the deadline. Try Run again."})

    def process_error(self, error):
        if error == QtCore.QProcess.FailedToStart:
            self.finish({"ok": False, "error": self.process.errorString()})

    def exited(self, *_):
        if self.callback:
            self.finish({"ok": False, "error": "The RizomUVLink worker exited unexpectedly."})
