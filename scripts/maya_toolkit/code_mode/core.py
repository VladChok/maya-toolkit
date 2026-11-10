"""Finite dataflow interpreter. No source compilation or ambient capabilities.

The trusted host supplies an existing Bridge callable and an audit writer.
All programs are validated before the first operation; intermediates stay here.
"""
import hashlib
import json
import time
import uuid


class Fault(ValueError):
    pass


def encoded(value):
    try:
        return json.dumps(value, ensure_ascii=True, sort_keys=True,
                          separators=(',', ':'), allow_nan=False).encode('utf8')
    except (TypeError, ValueError, RecursionError) as exc:
        raise Fault('INVALID_JSON') from exc


OPS = {
    'scene.nodes': 'DAG object paths and types; no selection changes',
    'scene.topology': 'Mesh polygon counts, keyed by full DAG path',
    'uv.sets': 'Every UV set name, keyed by mesh',
    'uv.metrics': 'UV shell counts and incomplete/nonfinite assignment findings',
    'material.assignments': 'Per-instance shading groups and lossless face ranges',
    'texture.status': 'File-node existence inside host-bound asset root',
}
GROUPS = {
    'scene': ('scene.nodes', 'scene.topology'),
    'uv': ('uv.sets', 'uv.metrics'),
    'material': ('material.assignments', 'texture.status'),
}

_STR = {'type': 'string'}
_INT = {'type': 'integer', 'minimum': 0}
_STRINGS = {'type': 'array', 'items': _STR}
OUTPUTS = {
    'scene.nodes': {'path': _STR, 'type': _STR},
    'scene.topology': {'path': _STR, 'polygons': _INT},
    'uv.sets': {'path': _STR, 'sets': _STRINGS},
    'uv.metrics': {'path': _STR, 'set': {'type': ['string', 'null']}, 'shells': _INT,
                   'uv_count': _INT, 'unmapped_faces': _INT, 'nonfinite_uvs': _INT,
                   'errors': _STRINGS, 'overlap': {'const': 'NOT_CHECKED'}},
    'material.assignments': {'path': _STR, 'instance': _INT,
        'groups': {'type': 'array', 'items': {'type': 'object', 'properties':
                   {'group': _STR, 'materials': _STRINGS}, 'required': ['group', 'materials']}},
        'face_ranges': {'type': 'array', 'description': 'Lossless [firstFace,lastFace,shadingGroupIndex]; -1 means unassigned',
                        'items': {'type': 'array', 'items': {'type': 'integer'}, 'minItems': 3, 'maxItems': 3}},
        'unassigned_faces': _INT},
    'texture.status': {'node': _STR, 'filename': _STR,
                       'status': {'enum': ['PRESENT', 'MISSING', 'UNRESOLVED']}},
}

PROGRAM_SCHEMA = dict(type='object', additionalProperties=False, required=['version', 'steps', 'returns'],
    properties=dict(version={'const': 1},
        steps=dict(type='array', minItems=1, maxItems=12, items=dict(type='object',
            required=['id', 'op'], additionalProperties=False, properties=dict(
                id=dict(type='string', pattern='^[A-Za-z_][A-Za-z0-9_]*$', maxLength=32),
                op=dict(type='string', enum=list(OPS))))),
        returns=dict(type='object', minProperties=1, maxProperties=3, additionalProperties=False,
            properties={kind: dict(type='array', items={'type': 'string'}, minItems=2, maxItems=2)
                        for kind in GROUPS})))


def schema(name):
    if name not in OPS:
        raise Fault('UNKNOWN_OPERATION')
    return dict(name=name, description=OPS[name], read_only=True, version=1,
                inputSchema=dict(type='object', properties={}, additionalProperties=False),
                outputSchema=dict(type='array', maxItems=256, items=dict(type='object',
                    properties=OUTPUTS[name], required=list(OUTPUTS[name]), additionalProperties=False)))


def search(query):
    if not isinstance(query, str) or len(query) > 128:
        raise Fault('INVALID_QUERY')
    return [dict(name=k, description=v) for k, v in OPS.items()
            if query.lower() in (k + ' ' + v).lower()]


def recipe(kind):
    if kind not in GROUPS:
        raise Fault('UNKNOWN_INSPECTOR')
    return dict(version=1, steps=[dict(id='s'+str(i), op=op) for i, op in enumerate(GROUPS[kind])],
                returns={kind: ['s0', 's1']})


def validate(program):
    if len(encoded(program)) > 16384:
        raise Fault('REQUEST_LIMIT')
    if not isinstance(program, dict) or set(program) != {'version', 'steps', 'returns'}:
        raise Fault('PROGRAM_SHAPE')
    if type(program['version']) is not int or program['version'] != 1:
        raise Fault('PROGRAM_VERSION')
    steps, returns = program['steps'], program['returns']
    if not isinstance(steps, list) or not 1 <= len(steps) <= 12:
        raise Fault('OPERATION_LIMIT')
    ids = {}
    for step in steps:
        if not isinstance(step, dict) or set(step) != {'id', 'op'}:
            raise Fault('STEP_SHAPE')
        name, op = step['id'], step['op']
        if not isinstance(name, str) or not name.isascii() or not name.isidentifier() or len(name) > 32:
            raise Fault('STEP_ID')
        if name in ids or not isinstance(op, str) or op not in OPS:
            raise Fault('UNKNOWN_OR_DUPLICATE_STEP')
        ids[name] = op
    if not isinstance(returns, dict) or not 1 <= len(returns) <= 3:
        raise Fault('RETURN_SHAPE')
    used = []
    for kind, refs in returns.items():
        if kind not in GROUPS or not isinstance(refs, list) or len(refs) != 2:
            raise Fault('RETURN_GROUP')
        if any(not isinstance(ref, str) or ref not in ids for ref in refs):
            raise Fault('UNKNOWN_REFERENCE')
        if tuple(ids[ref] for ref in refs) != GROUPS[kind]:
            raise Fault('SCHEMA_MISMATCH')
        used.extend(refs)
    if set(used) != set(ids):
        raise Fault('UNRETURNED_OPERATION')
    return program


def reduce_group(kind, first, second):
    # No lossy truncation. Raw UV coordinates/face IDs are never requested by P01.
    keys = dict(scene=('objects', 'topology'), uv=('sets', 'metrics'),
                material=('assignments', 'textures'))[kind]
    return dict(zip(keys, (first, second)))


class Executor:
    def __init__(self, bridge, audit, *, timeout=5.0, max_intermediate=2*1024*1024,
                 max_response=128*1024, cancelled=lambda: False, clock=time.monotonic):
        if not 0 < timeout <= 30 or not 1024 <= max_intermediate <= 8*1024*1024:
            raise Fault('INVALID_BUDGET')
        if not 256 <= max_response <= 256*1024:
            raise Fault('INVALID_BUDGET')
        self.bridge, self.audit = bridge, audit
        self.timeout, self.max_intermediate, self.max_response = timeout, max_intermediate, max_response
        self.cancelled, self.clock = cancelled, clock

    def execute(self, program):
        validate(program)
        run_id = uuid.uuid4().hex
        deadline = self.clock() + self.timeout
        values, total = {}, 0
        self.audit(dict(event='begin', run_id=run_id, program=program))
        try:
            for step in program['steps']:
                if self.cancelled():
                    raise Fault('CANCELLED')
                if self.clock() >= deadline:
                    raise Fault('TIMEOUT')
                value = self.bridge(step['op'], {})
                raw = encoded(value)
                total += len(raw)
                if total > self.max_intermediate:
                    raise Fault('INTERMEDIATE_LIMIT')
                if not isinstance(value, list) or len(value) > 256:
                    raise Fault('OPERATION_RESULT_SHAPE')
                self.audit(dict(event='operation', run_id=run_id, step=step,
                                result=value, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
                if self.clock() >= deadline:
                    raise Fault('TIMEOUT')
                values[step['id']] = value
            if self.cancelled():
                raise Fault('CANCELLED')
            result = {kind: reduce_group(kind, *(values[ref] for ref in refs))
                      for kind, refs in program['returns'].items()}
            envelope = dict(status='OK', complete=True, data=result,
                            internal_operations=len(values), intermediate_bytes=total)
            if len(encoded(envelope)) > self.max_response:
                raise Fault('RESPONSE_LIMIT')
            self.audit(dict(event='commit', run_id=run_id, result=envelope))
            return envelope
        except Exception as exc:
            self.audit(dict(event='abort', run_id=run_id, error=type(exc).__name__, message=str(exc)[:256]))
            # No stale/partial success and no automatic retries after ambiguous timeouts.
            raise
