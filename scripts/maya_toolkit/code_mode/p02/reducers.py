"""Finite, deterministic reducers: exact integer statistics and literal fields."""
import copy
import re

from ..core import Fault, encoded

PREDICATES = {'eq', 'ne', 'ge', 'gt', 'le', 'lt', 'in', 'nonempty'}


def field(value):
    if not isinstance(value, str) or not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,63}', value):
        raise Fault('FIELD_DENIED')
    return value


def rows(value):
    if not isinstance(value, list) or len(value) > 4096 or any(not isinstance(r, dict) for r in value):
        raise Fault('ROWS_REQUIRED')
    return value


def filter_spec(spec):
    if not isinstance(spec,dict):raise Fault('FILTER_SPEC')
    predicate=spec.get('predicate')
    wanted={'field','predicate'} | (set() if predicate=='nonempty' else {'value'})
    if set(spec)!=wanted or predicate not in PREDICATES:raise Fault('FILTER_SPEC')
    field(spec['field'])
    if predicate=='in' and (not isinstance(spec['value'],list) or len(spec['value'])>64):
        raise Fault('FILTER_SET_LIMIT')
    if predicate!='nonempty' and len(encoded(spec['value']))>2048:raise Fault('FILTER_VALUE_LIMIT')


def test(value, predicate, wanted):
    if predicate == 'nonempty':
        return bool(value)
    if predicate in ('gt', 'ge', 'lt', 'le'):
        if type(value) not in (int, float) or type(wanted) not in (int, float):
            raise Fault('NUMERIC_PREDICATE_REQUIRED')
        return {'gt': value > wanted, 'ge': value >= wanted,
                'lt': value < wanted, 'le': value <= wanted}[predicate]
    if predicate == 'in':
        if not isinstance(wanted, list) or len(wanted) > 64:
            raise Fault('FILTER_SET_LIMIT')
        return any(type(value) is type(v) and value == v for v in wanted)
    equal = type(value) is type(wanted) and value == wanted
    return equal if predicate == 'eq' else not equal


def apply(op, inputs, spec):
    if op == 'filter':
        source = rows(inputs[0]); key = spec['field']
        if any(key not in r for r in source): raise Fault('MISSING_FIELD')
        return [r for r in source if test(r[key], spec['predicate'], spec.get('value'))]
    if op == 'select':
        source = rows(inputs[0]); keys = spec['fields']
        if any(any(key not in r for key in keys) for r in source): raise Fault('MISSING_FIELD')
        return [{key: r[key] for key in keys} for r in source]
    if op == 'aggregate':
        source = rows(inputs[0]); key = spec['field']
        values = [r.get(key) for r in source]
        # Never round large integers or silently accumulate floating point error.
        if any(type(v) is not int or abs(v) > 2**63-1 for v in values):
            raise Fault('EXACT_INTEGER_REQUIRED')
        return dict(count=len(values), field=key, sum=sum(values),
                    min=min(values) if values else None, max=max(values) if values else None,
                    numeric_policy='EXACT_INTEGER', empty=not values)
    if op == 'compare':
        left, right = (rows(v) for v in inputs); key = spec['key']
        def indexed(source):
            answer = {}
            for r in source:
                if key not in r or type(r[key]) not in (str, int): raise Fault('COMPARE_KEY')
                ident = encoded(r[key]).decode()
                if ident in answer: raise Fault('AMBIGUOUS_COMPARE_KEY')
                answer[ident] = r
            return answer
        a, b = indexed(left), indexed(right)
        missing_left, missing_right = sorted(b.keys()-a.keys()), sorted(a.keys()-b.keys())
        changed = sorted(k for k in a.keys() & b.keys() if encoded(a[k]) != encoded(b[k]))
        return dict(equal=not (missing_left or missing_right or changed),
                    left_count=len(a), right_count=len(b), changed_count=len(changed),
                    added_count=len(missing_left), removed_count=len(missing_right),
                    changed_keys=[a[k][key] for k in changed],
                    added_keys=[b[k][key] for k in missing_left],
                    removed_keys=[a[k][key] for k in missing_right])
    raise Fault('REDUCER_DENIED')


class Findings:
    """Sticky source ledger: filtering/projection can never erase source errors.

    Counts deduplicate repeated observations by (tool, subject, UV-set, code).
    This is an inspection finding ledger, never an interpretation of arbitrary text.
    """
    def __init__(self):
        self.issues, self.unavailable = {}, {}

    def observe(self, tool, source):
        seen_subjects = set()
        for i, row in enumerate(rows(source)):
            subject = str(row.get('path', row.get('node', row.get('id', i))))
            prefix = (tool, subject, str(row.get('set', '')))
            if prefix in seen_subjects: raise Fault('AMBIGUOUS_SOURCE_ID')
            seen_subjects.add(prefix)
            def issue(code, amount=1):
                if not isinstance(code, str) or not re.fullmatch('[A-Z][A-Z0-9_]{0,63}', code):
                    raise Fault('FINDING_CODE_INVALID')
                k = prefix+(code,)
                self.issues[k] = max(self.issues.get(k, 0), amount)
            errors = row.get('errors', [])
            if not isinstance(errors, list) or len(errors) > 64: raise Fault('FINDINGS_LIMIT')
            for code in errors: issue(code)
            for key, code in (('unmapped_faces', 'UNMAPPED_FACES'),
                              ('nonfinite_uvs', 'NONFINITE_UV'), ('unassigned_faces', 'UNASSIGNED_FACES')):
                n = row.get(key, 0)
                if type(n) is not int or n < 0: raise Fault('FINDING_COUNT_INVALID')
                if n: issue(code, n)
            status = row.get('status')
            if status in ('MISSING', 'ERROR', 'FAILED'): issue('STATUS_'+status)
            if status in ('UNRESOLVED', 'NOT_CHECKED', 'UNKNOWN', 'PARTIAL'):
                self.unavailable[prefix+('status',)] = status
            if row.get('overlap') == 'NOT_CHECKED':
                self.unavailable[prefix+('overlap',)] = 'NOT_CHECKED'
            if row.get('complete') is False:
                self.unavailable[prefix+('complete',)] = 'PARTIAL'
            if len(self.issues) > 16384 or len(self.unavailable) > 16384:
                raise Fault('FINDINGS_LIMIT')

    def summary(self):
        codes, unknown = {}, {}
        for key, count in self.issues.items(): codes[key[-1]] = codes.get(key[-1], 0)+count
        for key, status in self.unavailable.items():
            name = key[-1]+':'+status
            unknown[name] = unknown.get(name, 0)+1
        if len(codes) > 64 or len(unknown) > 64: raise Fault('FINDINGS_LIMIT')
        return dict(findings=codes, finding_subjects=len(self.issues),
                    unavailable_checks=unknown, checks_complete=not self.unavailable,
                    count_policy='deduplicate tool/subject/set/code; maximum observed count')
