"""P02 dataflow, bounded memory detail handles and transactional audit."""
import json
import re
import secrets
import threading
import time

from ..core import Fault, OPS, encoded
from . import reducers


def validate(program, allowed):
    if len(encoded(program)) > 32768: raise Fault('REQUEST_LIMIT')
    if not isinstance(program, dict) or set(program) != {'version', 'steps', 'returns'}:
        raise Fault('PROGRAM_SHAPE')
    if type(program['version']) is not int or program['version'] != 2: raise Fault('PROGRAM_VERSION')
    steps, returns = program['steps'], program['returns']
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64: raise Fault('STEP_LIMIT')
    seen, graph = set(), {}
    for s in steps:
        if not isinstance(s, dict): raise Fault('STEP_SHAPE')
        ident, op = s.get('id'), s.get('op')
        if not isinstance(ident, str) or not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,31}', ident) or ident in seen:
            raise Fault('STEP_ID')
        if op == 'read':
            if set(s) != {'id', 'op', 'tool'} or not isinstance(s['tool'], str) or s['tool'] not in allowed:
                raise Fault('CAPABILITY_DENIED')
            dependencies = []
        else:
            if op not in ('filter', 'select', 'aggregate', 'compare'): raise Fault('REDUCER_DENIED')
            if set(s) != {'id', 'op', 'inputs', 'spec'}: raise Fault('STEP_SHAPE')
            dependencies, spec = s['inputs'], s['spec']
            if not isinstance(dependencies, list) or len(dependencies) != (2 if op == 'compare' else 1):
                raise Fault('DEPENDENCY_SHAPE')
            if any(not isinstance(v, str) or v not in seen for v in dependencies): raise Fault('DEPENDENCY_ORDER')
            if not isinstance(spec, dict): raise Fault('SPEC_SHAPE')
            if op == 'filter':
                reducers.filter_spec(spec)
            elif op == 'select':
                if set(spec) != {'fields'} or not isinstance(spec['fields'], list) or not 1 <= len(spec['fields']) <= 16:
                    raise Fault('SELECT_SPEC')
                for f in spec['fields']: reducers.field(f)
                if len(set(spec['fields'])) != len(spec['fields']): raise Fault('DUPLICATE_FIELD')
            else:
                key = 'key' if op == 'compare' else 'field'
                if set(spec) != {key}: raise Fault('REDUCER_SPEC')
                reducers.field(spec[key])
        graph[ident] = dependencies
        seen.add(ident)
    if not isinstance(returns, list) or not 1 <= len(returns) <= 8:
        raise Fault('RETURN_LIMIT')
    if any(not isinstance(v, str) or v not in seen for v in returns) or len(set(returns)) != len(returns):
        raise Fault('RETURN_REFERENCE')
    reachable, stack = set(), list(returns)
    while stack:
        k = stack.pop()
        if k not in reachable: reachable.add(k); stack.extend(graph[k])
    if reachable != seen: raise Fault('UNUSED_STEP')
    return program


class Engine:
    def __init__(self, bridge, audit, *, identity, allowed=tuple(OPS), timeout=10,
                 max_intermediate=64*1024*1024, max_response=16384, max_retained=32*1024*1024,
                 ttl=120, clock=time.monotonic, cancelled=lambda: False):
        if not 0 < timeout <= 30 or not 0 < ttl <= 600: raise Fault('BUDGET_INVALID')
        if not 1024 <= max_response <= 131072 or not 1024 <= max_intermediate <= 128*1024*1024:
            raise Fault('BUDGET_INVALID')
        if not 1024 <= max_retained <= 64*1024*1024: raise Fault('BUDGET_INVALID')
        self.bridge, self.audit, self.identity = bridge, audit, identity
        self.allowed, self.timeout = frozenset(allowed), timeout
        self.max_intermediate, self.max_response, self.max_retained = max_intermediate, max_response, max_retained
        self.ttl, self.clock, self.cancelled = ttl, clock, cancelled
        self.binding = self._current_identity()
        self.session = secrets.token_hex(16)
        self.lock, self.details, self.retained = threading.Lock(), {}, 0
        self.closed = False

    def _current_identity(self):
        value = self.identity()
        if not isinstance(value, tuple) or len(value) != 2 or any(not isinstance(v, str) or not v for v in value):
            raise Fault('IDENTITY_REQUIRED')
        return value

    def _guard(self, deadline=None):
        if self.closed: raise Fault('SESSION_CLOSED')
        if self._current_identity() != self.binding:
            self.details.clear(); self.retained = 0
            raise Fault('STALE_SESSION_SCENE')
        if self.cancelled(): raise Fault('CANCELLED')
        if deadline is not None and self.clock() >= deadline: raise Fault('TIMEOUT')

    def _prune(self):
        now = self.clock()
        for ref, item in list(self.details.items()):
            if now >= item['expires']:
                self.retained -= item['size']; del self.details[ref]

    def execute(self, program):
        # Freeze a caller's mutable program before admission and dispatch.
        if len(encoded(program)) > 32768: raise Fault('REQUEST_LIMIT')
        program = json.loads(encoded(program))
        validate(program, self.allowed)
        if not self.lock.acquire(blocking=False): raise Fault('REQUEST_BUSY')
        run = secrets.token_hex(16)
        try:
            self._guard(); self._prune()
            deadline = self.clock()+self.timeout
            self.audit(dict(event='p02_begin', run=run, binding=self.binding, program=program))
            values, ledger, total, reads = {}, reducers.Findings(), 0, 0
            roots = []
            for s in program['steps']:
                self._guard(deadline)
                if s['op'] == 'read':
                    value = self.bridge(s['tool'], {})
                    reducers.rows(value)
                    ledger.observe(s['tool'], value)
                    roots.append(s['id']); reads += 1
                else:
                    value = reducers.apply(s['op'], [values[k] for k in s['inputs']], s['spec'])
                raw = encoded(value)
                total += len(raw)
                if total > self.max_intermediate: raise Fault('INTERMEDIATE_LIMIT')
                # Detach all host-owned mutable values and reject unsupported JSON types.
                value = json.loads(raw)
                self.audit(dict(event='p02_step', run=run, step=s, result=value, bytes=len(raw)))
                self._guard(deadline)
                values[s['id']] = value
            summary = ledger.summary()
            summary['scope'] = 'all source rows, before reducers; findings survive filters/select'
            pending, new_size, refs = {}, 0, {}
            for key in dict.fromkeys(roots+program['returns']):
                value = values[key]
                size = len(encoded(value)); new_size += size
                if new_size+self.retained > self.max_retained: raise Fault('DETAIL_MEMORY_LIMIT')
                ref = secrets.token_urlsafe(24)
                pending[ref] = dict(value=value, size=size, expires=self.clock()+self.ttl, ledger=summary)
                refs[key] = dict(ref=ref, rows=len(value) if isinstance(value, list) else None, bytes=size)
            result = dict(status='PARTIAL' if not summary['checks_complete'] else
                          'OK_WITH_FINDINGS' if summary['findings'] else 'OK',
                          execution_complete=True, coverage=summary,
                          results={k: values[k] for k in program['returns']}, details=refs,
                          steps=len(values), bridge_reads=reads, reducer_steps=len(values)-reads,
                          detail_ttl_seconds=self.ttl)
            if len(encoded(result)) > self.max_response: raise Fault('RESPONSE_LIMIT')
            self._guard(deadline)
            self.audit(dict(event='p02_commit', run=run, result=result))
            self.details.update(pending); self.retained += new_size
            return result
        except Exception as exc:
            self.audit(dict(event='p02_abort', run=run, code=str(exc) if isinstance(exc, Fault) else type(exc).__name__))
            raise
        finally:
            self.lock.release()

    def fetch(self, ref, *, offset=0, limit=32, fields=None, where=None):
        if not isinstance(ref, str) or type(offset) is not int or type(limit) is not int or offset < 0 or not 1 <= limit <= 128:
            raise Fault('DETAIL_QUERY')
        if fields is not None:
            if not isinstance(fields, list) or not 1 <= len(fields) <= 16: raise Fault('DETAIL_FIELDS')
            for f in fields: reducers.field(f)
        if where is not None:reducers.filter_spec(where)
        if not self.lock.acquire(blocking=False): raise Fault('REQUEST_BUSY')
        try:
            self._guard(); self._prune()
            if ref not in self.details: raise Fault('UNKNOWN_EXPIRED_DETAIL')
            item = self.details[ref]; value = item['value']
            source = value if isinstance(value, list) else [value]
            source_rows=len(source)
            if where is not None:source=reducers.apply('filter',[source],where)
            page = source[offset:offset+limit]
            if fields is not None: page = reducers.apply('select', [page], {'fields': fields})
            next_offset = offset+len(page) if offset+len(page) < len(source) else None
            result = dict(rows=page, total_rows=len(source), next_offset=next_offset,
                          page_complete=next_offset is None, projection=fields,selection=where,source_rows=source_rows,
                          coverage=item['ledger'])
            if len(encoded(result)) > 65536: raise Fault('DETAIL_RESPONSE_LIMIT')
            self._guard()
            self.audit(dict(event='p02_detail', ref=ref, offset=offset, limit=limit, fields=fields,
                            where=where,
                            result=result))
            return json.loads(encoded(result))
        finally:
            self.lock.release()

    def close(self):
        with self.lock:
            self.details.clear(); self.retained = 0
            self.closed = True
