"""Benign synthetic self-process fixture; external supervisor must own its handle.

No process creation, IPC authentication, files, oplocks, ETW or instrumentation.
Ordinary CPython only. Must not run before a separate execution grant.
"""
import json
import os
import sys
import time


def main():
    if sys.implementation.name != "cpython" or "mayapy" in sys.executable.lower():
        raise RuntimeError("ordinary pinned CPython required")
    # PID is informational, not a process-instance or cleanup authority.
    # Birth/image/token/retained-handle attestations belong to external supervisor.
    t0 = time.monotonic_ns()
    result = {"version": 1, "layer": "SYNTHETIC", "pid_informational": os.getpid(),
              "start_monotonic_ns": t0, "process_authority": "EXTERNAL_ATTESTATION_REQUIRED",
              "payload": sum(i * i for i in range(64)), "native_pending_proven": False,
              "receipt_authentication": "NOT_APPLICABLE",
              "end_monotonic_ns": time.monotonic_ns()}
    if result["end_monotonic_ns"] - t0 > 1_000_000_000:
        return 2
    # One bounded record; external independent bounded drain/deadline is required.
    sys.stdout.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
