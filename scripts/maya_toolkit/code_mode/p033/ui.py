"""One disposable GUI, original MTimerMessage, one bounded P04 HTTP service."""
import concurrent.futures
import hashlib
import inspect
import json
import os
from pathlib import Path
import threading
import time
import uuid

from ..core import Fault
from ..maya_adapter import MayaBridge
from ..p031.reconciliation import Baseline, Executor, Journal, digest
from ..p032.hook import ReadQueueHook
from ..p032b.ui import StableHost
from .client import OwnedClient
from .service import RESERVED, ReadRoutes, start_owned
from .wire_fault import BeforeAck, lose_submit_response

_owner = None


class WireHost(StableHost):
    def setup(self):
        self.service = None
        self.scene_handles = []
        super().setup()
        import maya.api.OpenMaya as om
        for msg in (om.MSceneMessage.kAfterNew, om.MSceneMessage.kAfterOpen):
            self.scene_handles.append(om.MSceneMessage.addCallback(msg, self.changed_scene))
        self.frozen = None

    def changed_scene(self, *args):
        self.scene = str(uuid.uuid4())
        self.revision += 1
        self.frozen = None

    def baseline(self):
        if threading.current_thread() is not threading.main_thread():
            return self.cached_context()
        snapshot = self.oracle()
        fingerprint = digest(snapshot)
        if self.frozen is not None and self.frozen != fingerprint:
            self.revision += 1
        self.frozen = fingerprint
        self.cached_baseline = Baseline(self.session, self.scene, self.revision,
            str(uuid.uuid5(uuid.UUID(self.session), str(self.bridge._STATE["generation"]))), fingerprint)
        return self.cached_baseline

    def cached_context(self):
        if self.frozen is None:
            from ..p031.registry import Denied
            raise Denied("HOLD_SCENE_TRANSITION")
        return self.cached_baseline

    def native(self, operation):
        frames = inspect.stack(context=0)
        if (threading.current_thread() is not threading.main_thread() or not any(
            f.function == "dispatch" and Path(f.filename).resolve() == Path(self.bridge.__file__).resolve()
            for f in frames)):
            raise RuntimeError("ORIGINAL_MAIN_THREAD_DISPATCH_REQUIRED")
        self.native_calls.append(operation)
        self.log("wire_native_read", operation=operation, generation=self.bridge._STATE["generation"])
        tools = {"scene.inspect": ("scene.nodes",), "geometry.inspect": ("scene.topology",),
                 "uv.inspect": ("uv.sets", "uv.metrics"), "material.inspect": ("material.assignments", "texture.status")}
        if operation == "diagnostics.snapshot":
            return dict(api=20260300, fixture_only=True, overlap="NOT_CHECKED")
        return {name:self.reader_bridge(name, {}) for name in tools[operation]}

    def open_journal(self):
        return Journal(self.out / "request-audit.jsonl")

    def configure_host(self, before_bind, bound_port):
        self.hook = ReadQueueHook(self.original_tick, self.engine)
        self.bridge._tick = self.hook
        route_class = BeforeAck if type(self) is WireHost else ReadRoutes
        routes = route_class(self.engine, self.cached_context, before_bind=before_bind, bound=bound_port)
        self.owned_routes = routes
        self.service, origin, token = start_owned(self.out / "p04-copy", routes)
        self.clients = []
        for _ in range(2):
            ticket, principal = routes.issue_client()
            self.clients.append(OwnedClient(self.service, origin, token, ticket, principal))

    def start_requests(self):
        if not self.settled():
            return
        self.baseline()
        self.initial = self.oracle()
        self.save("preservation-before.json", self.initial)
        self.reader_bridge = MayaBridge(self.out)
        self.journal = self.open_journal()
        from ..p031.registry import OPERATIONS
        handlers = {op:(lambda op=op:self.native(op)) for op in OPERATIONS}
        self.engine = self.make_engine(handlers)
        import sitecustomize
        def before_bind(server):
            if server.server_address != ("127.0.0.1", 0):
                raise RuntimeError("OWNED_EPHEMERAL_P04_REQUIRED")
            self.log('p04_before_bind',utc_ns=time.time_ns(),address=server.server_address)
            sitecustomize.allow_owned_service(server.socket)
        def bound_port(server):
            port = server.server_address[1]
            if port in RESERVED:
                raise RuntimeError("RESERVED_PORT_DENIED")
            # P04 calls listen only after server_bind returns.
            port_file = self.out / "p04-port.tmp"
            port_file.write_text(json.dumps(dict(pid=os.getpid(), port=port)))
            port_file.replace(self.out / "p04-port.json")
            self.log('p04_registration_published',utc_ns=time.time_ns(),address=server.server_address)
        self.configure_host(before_bind, bound_port)
        self.checks = {}
        self.scene_test_requested = threading.Event()
        self.scene_test_done = threading.Event()
        self.worker_error = None
        self.last_context_refresh = time.monotonic()
        self.worker = threading.Thread(target=self.run_client, daemon=True)
        self.phase = "WIRE"
        self.deadline = time.monotonic() + 80
        self.worker.start()

    def make_engine(self, handlers):
        return Executor(self.journal, self.baseline, handlers, isolated=True)

    def client_work(self):
        a,b = self.clients
        original = a.context()
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            left = pool.submit(a.read, "geometry.inspect")
            right = pool.submit(b.read, "uv.inspect")
            self.checks["geometry"], self.checks["uv"] = left.result(), right.result()
        self.checks["materials"] = a.read("material.inspect")
        self.checks["nodes"] = a.read("scene.inspect")
        req = a.request("diagnostics.snapshot")
        self.checks["wire_loss"] = lose_submit_response(a, req, self.owned_routes)
        self.log("connection_reset_before_ack", request_id=req["request_id"], submit_count=1)
        try:
            b.wire("status", {"request_id":req["request_id"]})
        except Fault as exc:
            if str(exc) != "HOLD_REQUEST_OWNER_MISMATCH":
                raise
        else:
            raise RuntimeError("FOREIGN_RECEIPT")
        end = time.monotonic() + 10
        while a.receipt("status", req)["state"] != "COMPLETED":
            if time.monotonic() > end:
                raise RuntimeError("ORIGINAL_COMPLETION_MISSING")
            time.sleep(.05)
        self.checks["wire_loss"]["reconciled_by"] = "status"
        self.checks["wire_loss"]["terminal_state"] = "COMPLETED"
        self.checks.update(two_independent_tickets=True, cross_owner="DENIED", lost_ack="STATUS_RESOLVED")
        self.scene_test_requested.set()
        if not self.scene_test_done.wait(42):
            raise RuntimeError("SCENE_EPOCH_TEST_DEADLINE")
        current = a.context()
        if current.scene_id == original.scene_id or current.revision <= original.revision:
            raise RuntimeError("SCENE_EPOCH_REUSED")
        try:
            a.receipt("submit", a.request("geometry.inspect", baseline=original))
        except Fault as exc:
            if "STALE_SCENE" not in str(exc):
                raise
        else:
            raise RuntimeError("PREVIOUS_SCENE_ADMITTED")
        self.checks["old_receipt_after_reopen"] = a.receipt("status", req)["state"]
        self.checks["post_reopen_geometry"] = a.read("geometry.inspect")
        self.checks["host_epochs"] = [original.scene_id, current.scene_id]

    def run_client(self):
        try:
            self.client_work()
        except Exception as exc:
            self.worker_error = str(exc)

    def poll(self):
        if self.phase not in ("WIRE", "WIRE_DONE"):
            return super().poll()
        if self.phase == "WIRE_DONE":
            return
        try:
            now = time.monotonic()
            if now - self.last_context_refresh >= .45 and not self.scene_test_requested.is_set():
                self.baseline()
                self.last_context_refresh = now
            if self.worker.is_alive():
                if self.scene_test_requested.is_set() and not self.scene_test_done.is_set():
                    if not getattr(self,"reopened",False):
                        self.reopen_fixture()
                    elif self.settled():
                        self.initial = self.oracle()
                        self.save("reopen-before.json", self.initial)
                        self.baseline()
                        self.scene_test_done.set()
                if time.monotonic() > self.deadline:
                    raise RuntimeError("WIRE_QA_DEADLINE")
                return
            if self.worker_error:
                raise RuntimeError(self.worker_error)
            self.save("wire-checks.json", self.checks)
            self.verify_work()
            after = self.oracle()
            self.save("preservation-after.json", after)
            final_pins = {}
            for path in self.file_pins:
                try:
                    final_pins[path] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
                except OSError as exc:
                    final_pins[path] = {"error": type(exc).__name__}
            self.save("final-file-pins.json", final_pins)
            if after != self.initial or final_pins != self.file_pins:
                raise RuntimeError("PRESERVATION_FAILED")
            self.result.update(status="PASS", idle_ticks=self.idle_ticks, native_calls=self.native_calls,
                               preservation="PASS", initial=digest(self.initial), final=digest(after),
                               preservation_intervals=2 if self.scene_test_done.is_set() else 1)
            self.phase = "WIRE_DONE"
        except Exception as exc:
            self.result.update(status="HOLD", error=str(exc), phase=self.phase)
        self.save("ui-result.json", self.result)
        self.log("wire_finished", status=self.result["status"])
        self.monitor.stop()
        self.quit_host(0 if self.result["status"] == "PASS" else 2)

    def reopen_fixture(self):
        import maya.cmds as cmds
        if self.oracle() != self.initial:
            raise RuntimeError("FIRST_INTERVAL_CHANGED")
        self.save("before-reopen.json", self.initial)
        self.log("first_read_interval_preserved", fingerprint=digest(self.initial))
        # A real A -> untitled -> A sequence, outside both preservation intervals.
        cmds.file(new=True, force=True)
        cmds.file(str(self.scene_file), open=True, force=True, executeScriptNodes=False, prompt=False)
        if self.plugin_node and not cmds.objExists(self.plugin_node+".payload"):
            # Autodesk's solver is non-storable. Rebuild only that test fixture,
            # between the two read-only intervals, and record the discontinuity.
            self.setup_plugin(cmds)
            self.log("fixture_plugin_recreated_between_intervals")
        self.sample_hash = self.sampled_tick = None
        self.reopened = True

    def verify_work(self):
        if len(self.native_calls) != 6 or self.checks["old_receipt_after_reopen"] != "COMPLETED":
            raise RuntimeError("WIRE_REPLAY_OR_MISSING_READ")
        topology = self.checks["geometry"]["scene.topology"]
        expected = {name:len(data["topology"][0]) for name,data in self.initial["meshes"].items()}
        if {r["path"]:r["polygons"] for r in topology} != expected:
            raise RuntimeError("NATIVE_GEOMETRY_MISMATCH")
        statuses = {r["status"] for r in self.checks["materials"]["texture.status"]}
        if statuses != {"PRESENT", "MISSING"}:
            raise RuntimeError("TEXTURE_FINDING_MISMATCH")

    def on_exit(self, *args):
        if self.service:
            self.service.close()
        import maya.api.OpenMaya as om
        for handle in self.scene_handles:
            om.MMessage.removeCallback(handle)
        return super().on_exit(*args)


def schedule(request, cls):
    from PySide6 import QtCore
    def begin():
        global _owner
        _owner = cls(request)
    QtCore.QTimer.singleShot(1500, begin)


def start(request):
    schedule(request, WireHost)
