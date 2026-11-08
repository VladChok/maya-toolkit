"""In-memory OFFLINE recording tests for the reused V1 review/allow sequence.

There is no real executor parameter, Maya import, environment override or runtime
gate switch. The only accepted executor is the built-in literal source recorder.
Production panel actions remain disabled independently of these test records.
"""
from __future__ import annotations
from contextlib import contextmanager
import threading
from .projection import ProjectionError
from .vendor import local_library_v1 as v1
from toolvault.managed_p13 import library as p13


class BindingError(ValueError):
    pass


class OfflineRecordingExecutor:
    """Captures source text; never compiles, imports, evaluates or invokes it."""
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, language, source, filename):
        self.calls.append({"language": language, "source": source, "filename_private": filename})
        if self.fail:
            raise RuntimeError("Injected offline recorder failure; source was not executed")
        return "RECORDED_NOT_EXECUTED"


class OfflineReviewSession:
    runtime_kind = "OFFLINE_RECORDING_ONLY"

    def __init__(self, reader, recorder, *, maya_version="2026.3", gui_thread_check=None):
        if type(recorder) is not OfflineRecordingExecutor:
            raise BindingError("Only the built-in offline source recorder is accepted; no real executor")
        self.reader, self.recorder, self.maya_version = reader, recorder, maya_version
        self.gui_thread_check = gui_thread_check or (lambda: threading.current_thread() is threading.main_thread())
        self._records, self._epoch = {}, None

    @contextmanager
    def _current(self, action_id, *, require_supported=True):
        try:
            with self.reader._validated() as (view, state, state_sha):
                epoch = (view.library_id, state["generation"], state_sha)
                if epoch != self._epoch:
                    self._records.clear()
                    self._epoch = epoch
                info, fresh = self.reader._inspect_locked(view, state, state_sha, action_id, self.maya_version, ())
                record = self._records.get(action_id)
                if record and record["binding_sha256"] != info["binding_sha256"]:
                    self._records.clear(); record = None
                unsupported = [reason for reason in info["hold_reasons"] if reason != "REAL_MAYA_HOLD"]
                if require_supported and unsupported:
                    self._records.clear()
                    raise BindingError("; ".join(unsupported))
                yield info, fresh, record
        except BindingError:
            self._records.clear()
            raise
        except (ProjectionError, v1.LibraryError, p13.LibraryError, OSError, TypeError, KeyError, RecursionError, MemoryError) as exc:
            self._records.clear()
            raise BindingError("Read-only source binding unavailable; all offline records revoked") from exc

    @staticmethod
    def _receipt(status, info):
        return {"status": status, "simulated": True, "runtime": "NOT_RUN", "production_policy": "DENY",
                "approval": "NOT_GRANTED", "action_id": info["action_id"], "binding_sha256": info["binding_sha256"]}

    def review(self, action_id, *, confirmed=False):
        if confirmed is not True:
            raise BindingError("Explicit offline source-review confirmation is required")
        with self._current(action_id) as (info, engine, previous):
            engine.review(engine.tool_id, info["v1_digest"], confirmed=True)
            self._records[action_id] = {"binding_sha256": info["binding_sha256"], "engine": engine,
                                       "reviewed": True, "allowed": False}
            result = self._receipt("OFFLINE_REVIEW_RECORDED", info)
        return result

    def allow(self, action_id, *, confirmed=False):
        if confirmed is not True:
            raise BindingError("Separate offline allow confirmation is required")
        with self._current(action_id) as (info, fresh, record):
            if not record or not record["reviewed"]:
                raise BindingError("Review the exact current binding first")
            engine = record["engine"]
            engine.approve(engine.tool_id, info["v1_digest"], confirmed=True, maya_version=self.maya_version, available_dependencies=())
            record["allowed"] = True
            result = self._receipt("OFFLINE_ALLOW_RECORDED", info)
        return result

    def record(self, action_id, *, confirmed=False):
        if confirmed is not True:
            raise BindingError("Explicit confirmation is required even for offline recording")
        if self.gui_thread_check() is not True:
            raise BindingError("Offline GUI-thread contract check failed")
        with self._current(action_id) as (info, fresh, record):
            if not record or not record["allowed"]:
                raise BindingError("Current binding has no offline allow record")
            engine = record["engine"]
            # Reused original V1 execute; callback is a recorder, never an executor.
            receipt = engine.execute(engine.tool_id, self.recorder, maya_version=self.maya_version,
                                     available_dependencies=(), expected_digest=info["v1_digest"])
            result = self._receipt("RECORDED_NOT_EXECUTED" if receipt.ok else "OFFLINE_RECORDING_ERROR", info)
            result["recording_count"] = len(self.recorder.calls)
            if not receipt.ok:
                result["recording_error"] = "Offline recorder failed; payload was not executed"
        return result

    def state(self, action_id):
        with self._current(action_id, require_supported=False) as (info, fresh, record):
            return {"reviewed": bool(record and record["reviewed"]), "allowed": bool(record and record["allowed"]),
                    "production_approved": False, "runtime": "NOT_RUN", "binding_sha256": info["binding_sha256"]}

    def revoke_all(self):
        self._records.clear()
