from ..core import Fault, OPS, schema


def describe(name, allowed):
    if not isinstance(name, str): raise Fault('SCHEMA_NAME')
    if name == 'search':
        return dict(reads=sorted(allowed), reducers=['filter', 'select', 'aggregate', 'compare'])
    if name in OPS and name in allowed: return schema(name)
    if name == 'program':
        return dict(version=2, max_steps=64, max_rows=4096,
                    shape={'version': 2, 'steps': 'ordered list; only preceding IDs may be inputs', 'returns': '1..8 step IDs'},
                    steps={
                        'read': {'id': 'name', 'op': 'read', 'tool': 'admitted capability ID'},
                        'filter': {'id': 'name', 'op': 'filter', 'inputs': ['source'],
                                   'spec': {'field': 'literal field', 'predicate': 'eq/ne/ge/gt/le/lt/in/nonempty', 'value': 'literal; omit for nonempty'}},
                        'select': {'id': 'name', 'op': 'select', 'inputs': ['source'], 'spec': {'fields': ['literal fields']}},
                        'aggregate': {'id': 'name', 'op': 'aggregate', 'inputs': ['source'], 'spec': {'field': 'integer field'}},
                        'compare': {'id': 'name', 'op': 'compare', 'inputs': ['left', 'right'], 'spec': {'key': 'unique field'}}},
                    policy='all source findings sticky; details are opaque session-bound handles; no code or paths')
    raise Fault('SCHEMA_UNKNOWN')
