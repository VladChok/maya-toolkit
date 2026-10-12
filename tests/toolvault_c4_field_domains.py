"""C.4-I0.2.2 field-domain controls; expected type rules are test-owned, not validator verdicts.

Enumerate representative JSON paths from complete payloads. Every domain challenge uses immutable serialized
member bytes, actual ZIPs and an independent CLI subprocess. Repeated slots/OSes with the same domain share a
representative; all distinct profile/privacy/HTTP keys remain separate. No new frozen test identity is added.
"""
import copy
import hashlib
import json
import os
from pathlib import Path

MISSING = object()
KINDS = (('null', None), ('boolean', False), ('integer', 1), ('float', 1.0),
         ('string', 'wrong-domain'), ('array', []), ('object', {}), ('missing', MISSING))


def fields(policy):
    """Yield (scope, concrete path, expected type, missing verdict). Values do not set the verdict oracle."""
    records = policy.synthetic_records()
    seen = set()

    def walk(scope, path, value, normalized=None):
        normalized = path if normalized is None else normalized
        signature = (scope, normalized)
        duplicate = signature in seen
        if duplicate and not isinstance(value, (dict, list)):
            return
        seen.add(signature)
        # The numeric JSON domains follow manifest/threshold and W3 producer meanings.
        key = str(path[-1]) if path else ''
        domain = ('object' if isinstance(value, dict) else 'array' if isinstance(value, list)
                  else 'boolean' if isinstance(value, bool) else 'number' if key == 'seconds'
                  or 'samples' in path else 'integer' if isinstance(value, int) else 'string')
        if key == 'value' and 'values' in path:
            domain = policy.THRESHOLDS['metrics'][path[-2]]['value_type']
        missing = 'FAIL'
        if scope == 'payload' and len(path) == 2 and key in ('results', 'constituents', 'environment'):
            missing = 'NOT_COMPLETE'
        if scope == 'payload' and len(path) == 3 and path[1] == 'constituents':
            missing = 'NOT_COMPLETE'
        if scope == 'payload' and len(path) == 3 and path[1] == 'environment' and key != 'head':
            missing = 'NOT_COMPLETE'
        if 'results' in path and len(path) > 3:
            if key in ('warmup', 'values', 'max_json_body_bytes') or 'values' in path and isinstance(value, dict):
                missing = 'NOT_COMPLETE'
            if 'samples' in path and isinstance(path[-1], int):
                missing = 'NOT_COMPLETE'
        if not duplicate:
            yield scope, path, domain, missing
        if isinstance(value, dict):
            for k, v in value.items():
                yield from walk(scope, (*path, k), v, (*normalized, k))
        elif isinstance(value, list):
            # Gate rows share one schema. HTTP checks retain each observation kind.
            for i, v in enumerate(value):
                if key == 'checks':
                    norm = (*normalized, i)
                else:
                    norm = (*normalized, '*')
                yield from walk(scope, (*path, i), v, norm)

    for n in (0, 2):
        yield from walk('payload', (n,), records[n])
    yield from walk('payload', (1, 'constituents', 'windows_only'), records[1]['constituents']['windows_only'])
    env, _ = policy.package(records)
    # workflow/event/job name have no decision use or declared scalar domain; recorded as questions, not invented.
    for key in ('envelope', 'version', 'synthetic', 'repository', 'head_sha', 'collector', 'runs', 'jobs', 'artifacts'):
        if key == 'collector':
            yield from walk('envelope', (key,), env[key])
        elif key in ('runs', 'jobs', 'artifacts'):
            yield 'envelope', (key,), 'array', 'FAIL'
            for i, item in enumerate(env[key][:1]):
                yield 'envelope', (key, i), 'object', 'FAIL'
                for k,v in item.items():
                    if k not in ('workflow', 'event') and not (key == 'jobs' and k == 'name'):
                        yield from walk('envelope', (key, i, k), v)
        else:
            yield from walk('envelope', (key,), env[key])
    inv = json.loads((policy.CI / 'toolvault_required_tests.v5.json').read_text(encoding='utf-8'))
    for key in ('version', 'required_count', 'browser_count', 'browser_modules', 'required', 'required_sha256', 'windows_only'):
        yield from walk('inventory', (key,), inv[key])


def cases(policy):
    sources = {'payload': policy.synthetic_records(), 'envelope': policy.package(policy.synthetic_records())[0],
               'inventory': json.loads((policy.CI / 'toolvault_required_tests.v5.json').read_text(encoding='utf-8'))}
    for scope, path, domain, missing in fields(policy):
        base = sources[scope]
        original = base
        for key in path:
            original = original[key]
        # Array element omission is not object key omission, but tests sample completeness explicitly.
        for name, value in KINDS:
            if name == domain or domain == 'number' and name in ('integer', 'float'):
                continue
            if name == 'missing' and len(path) == 1 and scope == 'payload':
                continue
            if name == 'missing' and isinstance(path[-1], int) and 'samples' not in path:
                continue
            # is_count requires integer rather than any numerically equal float. Booleans challenge both 0 and 1.
            if name == 'float' and isinstance(original, (int, bool)):
                value = float(original)
            if name == 'integer' and isinstance(original, bool):
                value = int(original)
            yield scope, path, domain, name, value, missing if name == 'missing' else 'FAIL'

    for os_index in (0, 1):
        for label, outcome in (('unknown_string','unknown'), ('empty_string',''), ('not_run_string','NOT_RUN')):
            yield 'payload', (os_index,'constituents','suite','results',0,'outcome'), 'suite_outcome', label, outcome, 'FAIL'
    for label, kind in (('unknown_kind','unknown'), ('fixture_kind','fixture'), ('subtest_kind','subtest'), ('empty_kind','')):
        yield 'payload', (1,'constituents','windows_only','results',0,'kind'), 'windows_kind', label, kind, 'FAIL'


def assign(doc, path, value):
    parent = doc
    for key in path[:-1]:
        parent = parent[key]
    if value is MISSING:
        if isinstance(parent, list):
            parent.pop(path[-1])
        else:
            del parent[path[-1]]
    else:
        parent[path[-1]] = copy.deepcopy(value)


def package_bytes(policy, records):
    # Preserve original binding while mutating payload suite/OS and versions: packaging is not an accidental oracle.
    env, _ = policy.package(policy.synthetic_records())
    blobs = []
    for n, record in enumerate(records):
        art = env['artifacts'][n]
        raw = policy.payload_bytes(record)
        member = art['members'][0]
        blob = policy.make_zip([(member['path'], raw)])
        member.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
        art.update(zip_sha256=hashlib.sha256(blob).hexdigest(), zip_bytes=len(blob))
        blobs.append((f'artifact-{n}.zip', blob))
    return env, blobs


def exercise_domains(test):
    import threading
    import zipfile
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import ExitStack
    from tests import test_toolvault_c4_acceptance_policy as policy
    base = policy.synthetic_records()
    template, original_blobs = policy.package(base)
    original_inventory = json.loads((policy.CI / 'toolvault_required_tests.v5.json').read_text(encoding='utf-8'))
    lock = threading.Lock()
    with ExitStack() as resources:
        destination = os.environ.get('TOOLVAULT_C4_DOMAIN_EVIDENCE_DIR')
        bundle = ledger = None
        if destination:
            destination = Path(destination)
            destination.mkdir(parents=True, exist_ok=False)
            bundle = resources.enter_context(zipfile.ZipFile(destination / 'inputs.zip', 'x', zipfile.ZIP_DEFLATED))
            ledger = resources.enter_context((destination / 'results.jsonl').open('x', encoding='utf-8'))

        def run(item):
            n, (scope, path, domain, kind, value, expected) = item
            label = f'{scope}:{".".join(map(str,path))}:{kind}'
            records = list(base)
            env, blobs = copy.deepcopy(template), list(original_blobs)
            inventory = None
            if scope == 'payload':
                index = path[0]
                records[index] = copy.deepcopy(base[index])
                assign(records, path, value)
                if domain == 'suite_outcome':
                    from collections import Counter
                    suite = records[index]['constituents']['suite']
                    suite['counts'] = dict(Counter(r['outcome'] for r in suite['results']))
                elif domain == 'windows_kind':
                    for row in records[index]['constituents']['windows_only']['results']:
                        row['kind'] = value
                art = env['artifacts'][index]
                member = art['members'][0]
                raw = policy.payload_bytes(records[index])
                blob = policy.make_zip([(member['path'], raw)])
                member.update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
                art.update(zip_sha256=hashlib.sha256(blob).hexdigest(), zip_bytes=len(blob))
                blobs[index] = (blobs[index][0], blob)
            elif scope == 'envelope':
                assign(env, path, value)
            else:
                inventory = copy.deepcopy(original_inventory)
                assign(inventory, path, value)
            code, out = test.run_cli(records, envelope=env, archives=blobs, stale_out=True, inventory=inventory)
            if bundle is not None:
                row = {'index':n,'label':label,'scope':scope,'path':list(path),'domain':domain,
                       'expected':expected,'exit_code':code,'output':out}
                with lock:
                    prefix = f'{n:04d}/'
                    bundle.writestr(prefix+'case.json',json.dumps(row))
                    bundle.writestr(prefix+'envelope.json',json.dumps(env))
                    for name,blob in blobs:
                        bundle.writestr(prefix+name,blob)
                    if inventory is not None:
                        bundle.writestr(prefix+'inventory.json',json.dumps(inventory))
                    ledger.write(json.dumps(row)+'\n')
                    ledger.flush()
            return label, path, code, out, expected

        # Separate CLI processes with isolated temporary inputs; assertions stay on the unittest thread.
        with ThreadPoolExecutor(max_workers=4) as pool:
            for label, path, code, out, expected in pool.map(run, enumerate(cases(policy))):
                with test.subTest(label):
                    test.assertEqual((code,out['verdict']), (1,expected), (label,out['problems'][:5]))
                    test.assertFalse(any('malformed input:' in p for p in out['problems']), (label,out['problems'][:5]))
                    test.assertTrue(any(token in p.lower() for token in diagnostic_tokens(path) for p in out['problems']),
                                    (label,diagnostic_tokens(path),out['problems'][:5]))


def diagnostic_tokens(path):
    """Test-owned field spellings used by the frozen/expanded diagnostic interface."""
    if len(path) == 1 and isinstance(path[0], int):
        return ('record/version',)
    key = path[-1] if not isinstance(path[-1], int) else path[-2]
    aliases = {
        'source_sha': ('source sha',), 'constituents': ('constituent',), 'verdict': ('verdict', 'not a pass'), 'files': ('files', 'paths'), 'members': ('members','member'), 'datasets': ('datasets','dataset identities'), 'samples': ('samples','sample count'), 'observed': ('observed','observation'), 'github_run': ('github_run','run'), 'version': ('version','envelope v1'), 'runs': ('runs','run list'), 'jobs': ('jobs','job list'), 'artifacts': ('artifacts','artifact list'), 'manifest_sha256': ('manifest version/hash',), 'thresholds_sha256': ('threshold contract version/hash',), 'manifest_version': ('manifest version', 'manifest_version'),
        'thresholds_version': ('threshold contract version', 'thresholds_version'), 'head_sha': ('head',), 'head': ('sha', 'head'),
        'assertion_failures': ('failed assertions',), 'warmup': ('warm-up', 'warmup'),
        'max_json_body_bytes': ('json body',), 'preview_status': ('preview status', 'preview_status'),
        'preview_source_revision': ('preview_source_revision', 'source revision'),
        'catalog_fingerprint': ('fingerprint',), 'self_control': ('self-control',),
        'input_identities': ('input identity',), 'runtime_identities': ('runtime identity',),
        'dataset_sha256': ('dataset identity',), 'recipe_sha256': ('recipe/dataset identity',),
        'surfaces': ('privacy surface',), 'assertions': ('assertion',), 'evidence_class': ('evidence class',), 'public_control': ('public control',), 'results': ('results', 'report', 'raw result', 'result #'),
        'browser_modules': ('browser_modules', 'browser_count'), 'value': ('value', 'unknown keys'),
    }
    if key in ('items', 'bytes') and 'surfaces' in path:
        return ('items/bytes', str(path[-2]).lower())
    if key == 'source-python':
        return ('fingerprint',)
    if key in ('linux', 'windows'):
        return ('os',)
    if key == 'test' and 'skipped_by_kind' in path:
        return ('skipped_by_kind',)
    if isinstance(path[-1], int) and key in ('runs','jobs','artifacts'):
        return (str(key)[:-1]+' entry',)
    if isinstance(path[-1], int) and key == 'members':
        return ('member',)
    return aliases.get(key, (str(key).lower(),))

