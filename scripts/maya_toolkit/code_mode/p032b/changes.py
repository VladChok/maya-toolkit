"""Exact, bounded diagnostics. Equality still uses the entire oracle."""
import hashlib
import json


def first_changes(before, after, limit=16):
    changes = []
    def visit(left, right, path):
        if len(changes) >= limit or left == right:
            return
        if isinstance(left, dict) and isinstance(right, dict):
            for key in sorted(left.keys() | right.keys()):
                if key not in left or key not in right:
                    changes.append(dict(path=path + [key], kind="added" if key in right else "removed"))
                else:
                    visit(left[key], right[key], path + [key])
                if len(changes) >= limit:
                    return
        elif isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)) and len(left) == len(right):
            for index, (a, b) in enumerate(zip(left, right)):
                visit(a, b, path + [index])
                if len(changes) >= limit:
                    return
        else:
            def brief(value):
                if type(value) in (int, float, bool) or value is None:
                    return value
                return dict(type=type(value).__name__, sha256=hashlib.sha256(
                    json.dumps(value, sort_keys=True).encode()).hexdigest())
            changes.append(dict(path=path, before=brief(left), after=brief(right)))
    visit(before, after, [])
    return changes
