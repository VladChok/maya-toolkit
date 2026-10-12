"""Offline-only runner with deadline admission gate and permanent INCOMPLETE latch.

Cooperative stop prevents subsequent cases. An admitted uncooperative Python
thread may remain alive: no forced thread termination or native cleanup claim.
No tests are executed by imports or static validation.
"""
import argparse
import io
import json
from pathlib import Path
import threading
import sys
import time
import unittest
from .schema import require, integer

OFFLINE_CAP_SECONDS = 300


class BoundedLog(io.StringIO):
    def __init__(self):
        super().__init__()
        self.size = 0

    def write(self, value):
        incoming = len(value.encode("utf-8"))
        require(self.size + incoming <= 25 * 1024 * 1024, "log_cap")
        self.size += incoming
        return super().write(value)


class AdmissionClosed(RuntimeError):
    """Raised before unittest enters a case whose admission is revoked."""


class DeadlineResult(unittest.TextTestResult):
    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner
        owner._install_result(self)

    def startTest(self, test):
        # startTest is the serialized unittest case-admission boundary.
        # No lock is held across setUp/test body/tearDown or blocking fixture code.
        with self.owner.lock:
            self.owner._admit_locked(self)
            super().startTest(test)
            self.owner._tests_started += 1


class OfflineRunner:
    """A timeout is permanent for this runner; the default runner is process-local."""
    def __init__(self):
        self.lock = threading.RLock()
        self._incomplete = False
        self._running = False
        self._status = "NOT_RUN"
        self._reason = ""
        self._worker = None
        self._result = None
        self._tests_started = 0
        self._counts = {}
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._done = threading.Event()

    @property
    def state(self):
        with self.lock:
            return self._status

    def _latch_locked(self, reason):
        if not self._incomplete:
            self._reason = reason
        self._incomplete = True
        self._status = "INCOMPLETE"
        self._stop.set()
        if self._result is not None:
            self._result.stop()
        self._wake.set()

    def _install_result(self, result):
        with self.lock:
            self._result = result
            if self._incomplete or self._stop.is_set():
                result.stop()

    def _admit_locked(self, result):
        if self._incomplete or self._stop.is_set():
            result.stop()
            raise AdmissionClosed("runner_INCOMPLETE")
        if self._clock() >= self._deadline:
            self._latch_locked("hard_deadline")
            result.stop()
            raise AdmissionClosed("hard_deadline")

    def enforce_deadline(self):
        """Watchdog operation; injected clocks are FAKE regression fixtures only."""
        with self.lock:
            if self._running and self._clock() >= self._deadline:
                self._latch_locked("hard_deadline")
            return self._incomplete

    def _report_locked(self):
        return dict(self._counts, status=self._status, reason=self._reason,
                    tests_started=self._tests_started, layer="FAKE", runtime_pass=False,
                    worker_outstanding=self._worker is not None and self._worker.is_alive(),
                    next_case_allowed=not self._incomplete,
                    forced_thread_termination=False)

    def run(self, seconds=OFFLINE_CAP_SECONDS, *, suite_factory=None, clock=time.monotonic_ns):
        require(sys.implementation.name == "cpython" and "mayapy" not in sys.executable.lower(),
                "ordinary_CPython_only")
        integer(seconds, "offline_cap", 1)
        require(seconds <= OFFLINE_CAP_SECONDS, "offline_cap")
        with self.lock:
            if self._incomplete:
                return self._report_locked()
            if self._running:
                self._latch_locked("concurrent_runner_invocation")
                return self._report_locked()
            self._running = True
            self._clock = clock
            self._deadline = clock() + seconds * 1_000_000_000
            self._status = "RUNNING"
            self._reason = ""
            self._result = None
            self._counts = {}
            self._tests_started = 0
            self._wake.clear()
            self._done.clear()

        def default_suite():
            # Explicit experiment-only modules, not production test discovery.
            from . import test_models, test_qa_regressions
            suite = unittest.TestSuite()
            for module in (test_models, test_qa_regressions):
                suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
            return suite

        def worker():
            try:
                suite = (default_suite if suite_factory is None else suite_factory)()
                runner = unittest.TextTestRunner(
                    stream=BoundedLog(), verbosity=0,
                    resultclass=lambda *args, **kwargs: DeadlineResult(
                        *args, owner=self, **kwargs))
                result = runner.run(suite)
                with self.lock:
                    self._counts = {"tests": result.testsRun,
                                    "failures": len(result.failures), "errors": len(result.errors)}
                    if clock() >= self._deadline:
                        self._latch_locked("hard_deadline")
                    elif not self._incomplete:
                        self._status = ("MODEL_TESTS_OK" if result.wasSuccessful()
                                        else "MODEL_TESTS_FAILED")
            except AdmissionClosed:
                with self.lock:
                    self._latch_locked("hard_deadline")
            except BaseException as error:
                with self.lock:
                    self._latch_locked("worker_error")
                    self._counts = {"error_type": type(error).__name__}
            finally:
                self._done.set()
                self._wake.set()

        with self.lock:
            # Concurrent rejected invocation may have latched after initialization.
            if self._incomplete:
                return self._report_locked()
            self._worker = threading.Thread(target=worker, name="g4-offline-models", daemon=True)
            try:
                self._worker.start()
            except BaseException:
                self._latch_locked("worker_start_failure")
                return self._report_locked()
        remaining = max(0, (self._deadline - clock()) / 1_000_000_000)
        self._wake.wait(remaining)
        self.enforce_deadline()
        with self.lock:
            if not self._incomplete and not self._done.is_set():
                self._latch_locked("hard_deadline")
            should_join = not self._incomplete and self._done.is_set()
        if should_join:
            remaining = max(0, (self._deadline - clock()) / 1_000_000_000)
            self._worker.join(remaining)
        with self.lock:
            if not self._incomplete:
                if self._worker.is_alive() or clock() >= self._deadline:
                    self._latch_locked("worker_exit_not_timely")
                else:
                    self._running = False
            return self._report_locked()


# No reset API. Repeated calls after timeout cannot create a new worker or suite.
_DEFAULT_RUNNER = OfflineRunner()


def run_offline(seconds=OFFLINE_CAP_SECONDS, *, suite_factory=None, clock=time.monotonic_ns):
    return _DEFAULT_RUNNER.run(seconds, suite_factory=suite_factory, clock=clock)


class CampaignClock:
    """Schedule model for future 44 cases. It cannot execute their callbacks."""
    def __init__(self, t0_ns):
        integer(t0_ns, "campaign_t0")
        self.t0 = t0_ns
        self.setup_deadline = t0_ns + 120_000_000_000
        self.campaign_deadline = t0_ns + 1_000_000_000_000
        self.case_deadline = None
        self.closed = set()
        self.stopped = False
        self.setup_complete = False
        self.last_now = t0_ns
        self.case_started = None
        matrix = json.loads(Path(__file__).with_name("test-matrix.json").read_text(encoding="utf-8"))
        self.ordered_ids = tuple(c["id"] for c in matrix["cases"])
        require(len(self.ordered_ids) == len(set(self.ordered_ids)) == 44, "inventory")

    def complete_setup(self, now_ns):
        integer(now_ns, "setup_now")
        require(not self.setup_complete and not self.stopped, "setup_state")
        if not self.t0 <= now_ns <= self.setup_deadline:
            self.stopped = True
            return False
        self.setup_complete = True
        self.last_now = now_ns
        return True

    def begin(self, case_id, now_ns):
        integer(now_ns, "campaign_now")
        require(self.setup_complete and not self.stopped and self.case_deadline is None,
                "campaign_STOP_or_outstanding")
        require(now_ns >= self.last_now, "campaign_time_order")
        require(len(self.closed) < 44 and case_id == self.ordered_ids[len(self.closed)], "case_order")
        require(case_id not in self.closed, "no_retries")
        require(self.t0 <= now_ns < self.campaign_deadline, "campaign_deadline")
        self.case_id = case_id
        self.case_started = now_ns
        self.last_now = now_ns
        self.case_deadline = min(now_ns + 20_000_000_000, self.campaign_deadline)

    def finish(self, now_ns, independently_clean, expected_result, evidence_complete):
        integer(now_ns, "campaign_now")
        require(self.case_deadline is not None, "case_not_started")
        safe = (self.case_started <= now_ns <= self.case_deadline and independently_clean is True
                and expected_result is True and evidence_complete is True)
        self.closed.add(self.case_id)
        self.last_now = now_ns
        self.case_deadline = None
        if not safe:
            self.stopped = True
        return safe

    def execute_real(self):
        raise RuntimeError("44-case Windows campaign NOT AUTHORIZED; backend NOT IMPLEMENTED")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("offline", "real-windows"), required=True)
    parser.add_argument("--deadline-seconds", type=int, default=OFFLINE_CAP_SECONDS)
    args = parser.parse_args()
    if args.mode != "offline":
        parser.error("real Windows execution remains blocked")
    result = run_offline(args.deadline_seconds)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "MODEL_TESTS_OK" else 2


if __name__ == "__main__":
    raise SystemExit(main())
