"""Offline unittest runner with absolute watchdog cap. Real campaign is disabled.

This file has not been executed under the implementation-only grant.
A timed-out daemon worker is not cleaned or certified: INCOMPLETE and no next run.
There is no native creation/termination/cleanup authority in this runner.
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

def run_offline(seconds=OFFLINE_CAP_SECONDS):
    require(sys.implementation.name == "cpython" and "mayapy" not in sys.executable.lower(),
            "ordinary_CPython_only")
    integer(seconds, "offline_cap", 1)
    require(seconds <= OFFLINE_CAP_SECONDS, "offline_cap")
    done = threading.Event()
    result_box = {}
    deadline = time.monotonic_ns() + seconds * 1_000_000_000

    def worker():
        try:
            # Explicit experiment-local tests; no production Native/CI discovery.
            from . import test_models
            suite = unittest.defaultTestLoader.loadTestsFromModule(test_models)
            sink = BoundedLog()
            result = unittest.TextTestRunner(stream=sink, verbosity=0).run(suite)
            result_box.update(status="MODEL_TESTS_OK" if result.wasSuccessful() else "MODEL_TESTS_FAILED",
                              tests=result.testsRun, failures=len(result.failures),
                              errors=len(result.errors))
        except BaseException as error:
            result_box.update(status="INCOMPLETE", error_type=type(error).__name__)
        finally:
            done.set()

    thread = threading.Thread(target=worker, name="g4-offline-models", daemon=True)
    thread.start()
    remaining = max(0, (deadline - time.monotonic_ns()) / 1_000_000_000)
    completed = done.wait(remaining)
    timely = completed and time.monotonic_ns() <= deadline
    if not timely:
        return {"status": "INCOMPLETE", "reason": "hard_deadline",
                "worker_outstanding": thread.is_alive(), "next_case_allowed": False,
                "layer": "FAKE", "runtime_pass": False}
    return dict(result_box, layer="FAKE", runtime_pass=False,
                worker_outstanding=False, deadline_seconds=seconds)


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
