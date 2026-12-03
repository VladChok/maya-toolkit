"""Bounded, durable no-replay state machine for an isolated owned executor.

No sockets, Maya imports, arbitrary code, model-selected paths or production mode.
The journal path and fixed handlers are trusted operator constructor arguments.
"""
import copy
import hashlib
import json
import os
import re
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from .registry import Registry, VERSION, Denied

TERMINAL = frozenset(('COMPLETED', 'FAILED', 'CANCELLED'))
STATES = TERMINAL | {'ACCEPTED', 'QUEUED', 'RUNNING', 'UNKNOWN'}
TRANSITIONS = {
    'ACCEPTED': {'QUEUED', 'UNKNOWN'},
    'QUEUED': {'RUNNING', 'CANCELLED', 'FAILED', 'UNKNOWN'},
    'RUNNING': {'COMPLETED', 'FAILED', 'UNKNOWN'},
    'UNKNOWN': {'COMPLETED', 'FAILED'},  # only original in-flight worker, never replay
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def identifier(value):
    try:
        if type(value) is not str or str(uuid.UUID(value)) != value:
            raise ValueError()
    except (ValueError, AttributeError, TypeError):
        raise Denied('INVALID_ID') from None
    return value


@dataclass(frozen=True)
class Principal:
    """Authenticated by the owning adapter, never reconstructed from request fields."""
    session_id: str
    client_id: str

    def __post_init__(self):
        identifier(self.session_id)
        identifier(self.client_id)


@dataclass(frozen=True)
class Baseline:
    session_id: str
    scene_id: str
    revision: int
    bridge_generation: str
    fingerprint: str

    def __post_init__(self):
        for value in (self.session_id, self.scene_id, self.bridge_generation):
            identifier(value)
        if (type(self.revision) is not int or self.revision < 0
                or type(self.fingerprint) is not str or not re.fullmatch('[a-f0-9]{64}', self.fingerprint)):
            raise Denied('INVALID_BASELINE')

    def wire(self):
        return dict(vars(self))


class Journal:
    """Single-owner local journal. Exclusive sidecar prevents two executors owning it.

    Hash chain detects accidental corruption, not a malicious local administrator.
    fsync precedes every state publication/dispatch. Incomplete tail fails closed.
    No automatic lock stealing or lost-record pruning; operator review is required.
    """
    def __init__(self, path):
        self.path = Path(path)
        self.guard = Path(str(self.path) + '.owner')
        self._claim()
        self.last, self.sequence, self.records = '0' * 64, 0, {}
        try:
            if self.path.exists():
                if self.path.stat().st_size > 64 * 1024**2:
                    raise Denied('JOURNAL_LIMIT')
                raw = self.path.read_bytes()
                if raw and not raw.endswith(b'\n'):
                    raise Denied('JOURNAL_INCOMPLETE')
                for line in raw.splitlines():
                    item = json.loads(line)
                    checksum = item.pop('sha256')
                    if (item['previous'] != self.last or item['sequence'] != self.sequence + 1
                            or checksum != digest(item)):
                        raise Denied('JOURNAL_CORRUPT')
                    row = item['record']
                    if row['state'] not in STATES:
                        raise Denied('JOURNAL_STATE')
                    self._validate_loaded(row)
                    self.records[row['request']['request_id']] = row
                    self.last, self.sequence = checksum, item['sequence']
                if len(self.records) > 256:
                    raise Denied('RECORD_LIMIT')
            self._finish_open()
        except BaseException:
            self._abort_open()
            raise

    def _claim(self):
        self.fd = os.open(str(self.guard), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)

    def _validate_loaded(self, row):
        if row['payload_sha256'] != digest(row['request']):
            raise Denied('JOURNAL_PAYLOAD')

    def _finish_open(self):
        pass

    def _abort_open(self):
        self.close()

    def append(self, row):
        if self.fd is None:
            raise Denied('JOURNAL_CLOSED')
        item = dict(previous=self.last, sequence=self.sequence + 1, record=copy.deepcopy(row))
        checksum = digest(item)
        raw = canonical(dict(item, sha256=checksum)) + b'\n'
        if len(raw) > 262144 or (self.path.stat().st_size if self.path.exists() else 0) + len(raw) > 64*1024**2:
            raise Denied('JOURNAL_LIMIT')
        with self.path.open('ab', buffering=0) as target:
            if target.write(raw) != len(raw):
                raise OSError('SHORT_JOURNAL_WRITE')
            os.fsync(target.fileno())
        self.last, self.sequence = checksum, item['sequence']
        self.records[row['request']['request_id']] = copy.deepcopy(row)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
            self.guard.unlink()


class Executor:
    def __init__(self, journal, baseline, handlers, *, isolated=False, clock=time.monotonic,
                 authorize_dispatch=None):
        self.registry = Registry(isolated=isolated)
        self.journal, self.baseline, self.handlers, self.clock = journal, baseline, dict(handlers), clock
        self.authorize_dispatch = authorize_dispatch
        self.lock = threading.RLock()
        self.rows, self.queue, self.active, self.held = copy.deepcopy(journal.records), [], None, False
        # Reopening a journal NEVER reconstructs dispatchable queue items.
        for row in list(self.rows.values()):
            if row['state'] not in TERMINAL and row['state'] != 'UNKNOWN':
                self._change(row, 'UNKNOWN', reason='EXECUTOR_RESTART_UNCONFIRMED')
        self.held = any(row['state'] == 'UNKNOWN' for row in self.rows.values())

    def _save(self, row):
        try:
            self.journal.append(row)
        except BaseException:
            self.held = True
            raise
        self.rows[row['request']['request_id']] = copy.deepcopy(row)
        return copy.deepcopy(row)

    def _change(self, row, state, **fields):
        if state not in TRANSITIONS.get(row['state'], set()):
            raise Denied('INVALID_STATE_TRANSITION')
        updated = dict(row, state=state, **fields)
        return self._save(updated)

    def _owned(self, request_id, principal):
        identifier(request_id)
        row = self.rows.get(request_id)
        if row is None:
            raise Denied('REQUEST_NOT_FOUND_NO_REPLAY_AUTHORITY')
        r = row['request']
        if r['session_id'] != principal.session_id or r['client_id'] != principal.client_id:
            raise Denied('REQUEST_OWNER_MISMATCH')
        return row

    def submit(self, request, principal):
        with self.lock:
            if self.held:
                raise Denied('EXECUTOR_HELD')
            expected = {'request_id', 'client_id', 'session_id', 'scene_id', 'revision',
                        'bridge_generation', 'fingerprint', 'registry_version', 'operation',
                        'arguments', 'timeout_seconds'}
            if type(request) is not dict or set(request) != expected or len(canonical(request)) > 8192:
                raise Denied('REQUEST_SCHEMA_OR_LIMIT')
            identifier(request['request_id'])
            Baseline(**{key: request[key] for key in Baseline.__dataclass_fields__})
            self.registry.validate(request['operation'], request['arguments'], request['registry_version'])
            if (request['client_id'] != principal.client_id or request['session_id'] != principal.session_id
                    or type(request['timeout_seconds']) not in (int, float)
                    or not 0 < request['timeout_seconds'] <= 30):
                raise Denied('REQUEST_AUTH_OR_DEADLINE')
            # Resolve duplicates BEFORE current-scene validation. Original receipt remains available.
            if request['request_id'] in self.rows:
                old = self._owned(request['request_id'], principal)
                if old['payload_sha256'] != digest(request):
                    raise Denied('DUPLICATE_ID_DIFFERENT_PAYLOAD')
                return copy.deepcopy(old)
            if any(request[k] != v for k, v in self.baseline().wire().items()):
                raise Denied('STALE_SCENE_SESSION_OR_GENERATION')
            if len(self.rows) >= 256 or len(self.queue) >= 16:
                raise Denied('EXECUTOR_LIMIT')
            row = dict(request=copy.deepcopy(request), payload_sha256=digest(request),
                       state='ACCEPTED', cancel_requested=False, reason=None, result=None,
                       checks='NOT_RUN', preservation='NOT_CHECKED')
            row = self._save(row)
            row = self._change(row, 'QUEUED')
            self.queue.append((request['request_id'], self.clock() + request['timeout_seconds']))
            return row

    def status(self, request_id, principal):
        with self.lock:
            return copy.deepcopy(self._owned(request_id, principal))

    def timeout(self, request_id, principal):
        with self.lock:
            row = self._owned(request_id, principal)
            if row['state'] in ('QUEUED', 'RUNNING'):
                row = self._change(row, 'UNKNOWN', reason='TIMEOUT_NOT_CANCELLED')
                self.queue = [(k, t) for k, t in self.queue if k != request_id]
            return copy.deepcopy(row)

    def cancel(self, request_id, principal):
        with self.lock:
            row = self._owned(request_id, principal)
            if row['state'] == 'QUEUED':
                row = self._change(row, 'CANCELLED', reason='REMOVED_BEFORE_DISPATCH')
                self.queue = [(k, t) for k, t in self.queue if k != request_id]
            elif row['state'] in ('RUNNING', 'UNKNOWN'):
                row = self._save(dict(row, cancel_requested=True, reason='CANCEL_NOT_CONFIRMED'))
            return copy.deepcopy(row)

    def _invoke(self, request):
        handler = self.handlers.get(request['operation'])
        if handler is None:
            raise Denied('NO_ISOLATED_HANDLER')
        return handler()

    def _finish(self, current, before, after, result, error):
        if after != before:
            return self._change(current, 'FAILED', reason='PRESERVATION_OR_BASELINE_CHANGED',
                                checks='INCOMPLETE', preservation='FAILED', result=None)
        return self._change(current, 'FAILED' if error else 'COMPLETED',
                            reason=error, result=None if error else result,
                            checks='INCOMPLETE' if error else 'COMPLETE', preservation='PASS')

    def run_next(self):
        """Trusted fixed main-thread callback only. Never callable via a new RPC."""
        if threading.current_thread() is not threading.main_thread():
            raise Denied('MAIN_THREAD_REQUIRED')
        with self.lock:
            if self.held:
                raise Denied('EXECUTOR_HELD')
            if self.active is not None or not self.queue:
                return None
            request_id, deadline = self.queue.pop(0)
            row = self.rows[request_id]
            if self.clock() >= deadline:
                return self._change(row, 'UNKNOWN', reason='QUEUE_DEADLINE_NO_DISPATCH')
            try:
                before = self.baseline().wire()
            except Exception:
                self.held = True
                raise Denied('BASELINE_UNAVAILABLE') from None
            if any(row['request'][k] != v for k, v in before.items()):
                return self._change(row, 'FAILED', reason='BASELINE_CHANGED_BEFORE_DISPATCH', checks='NOT_RUN')
            if self.authorize_dispatch is not None and not self.authorize_dispatch(row['request']):
                return self._change(row, 'FAILED', reason='GRANT_NO_LONGER_VALID', checks='NOT_RUN')
            row = self._change(row, 'RUNNING')  # durable BEFORE invocation
            self.active = request_id
        result, error = None, None
        try:
            result = self._invoke(row['request'])
            if len(canonical(result)) > 131072:
                raise Denied('RESULT_LIMIT')
        except Exception as exc:
            code = str(exc)
            error = code if isinstance(exc, Denied) and re.fullmatch('[A-Z0-9_]{1,96}', code) else 'HANDLER_FAILED'
        try:
            with self.lock:
                current = self.rows[request_id]
                try:
                    after = self.baseline().wire()
                except Exception:
                    self.held = True
                    return self._change(current, 'UNKNOWN', reason='BASELINE_UNAVAILABLE', checks='INCOMPLETE')
                return self._finish(current, before, after, result, error)
        finally:
            with self.lock:
                self.active = None


def request_for(baseline, principal, operation='diagnostics.snapshot', *, request_id=None, timeout=3):
    return dict(baseline.wire(), request_id=request_id or str(uuid.uuid4()), client_id=principal.client_id,
                registry_version=VERSION, operation=operation, arguments={}, timeout_seconds=timeout)
