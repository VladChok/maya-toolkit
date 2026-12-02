"""Proposed child-only extension seam, invoked by the original owned timer.

No recovery mailbox dispatch, transport, arbitrary source or native thread pool.
"""
import threading


class ReadQueueHook:
    def __init__(self, original_tick, executor):
        self.original_tick, self.executor = original_tick, executor
        self.enabled, self.calls = True, 0

    def __call__(self, elapsed, last, data=None):
        if threading.current_thread() is not threading.main_thread():
            raise RuntimeError('MAIN_THREAD_REQUIRED')
        self.original_tick(elapsed, last, data)
        if not self.enabled:
            return None
        self.calls += 1
        return self.executor.run_next()

    def close(self):
        self.enabled = False
