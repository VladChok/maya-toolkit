"""Reproduce the EXISTING orphan-lock gap. No Maya, Bridge, sockets or runtime patch.

Only spawned Python children can be killed. Output is synthetic local evidence.
This is NOT a v2 recovery implementation or a licensed native crash proof.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
BASELINE = '648de2d4cae297ae4ebd549b4619a28c8c1c1ab2'
sys.path.insert(0, str(ROOT / 'scripts'))
from maya_toolkit.code_mode.p031.reconciliation import Journal, Executor, Baseline, Principal, request_for, digest
from maya_toolkit.code_mode.p031.registry import Denied


def durable(path, data):
    with path.open('wb', buffering=0) as target:
        target.write(data)
        os.fsync(target.fileno())


def child(folder, phase):
    baseline = Baseline(str(uuid.uuid4()), str(uuid.uuid4()), 0, str(uuid.uuid4()), 'a' * 64)
    principal = Principal(baseline.session_id, str(uuid.uuid4()))
    def handler():
        durable(folder / 'invoked', b'one synthetic handler invocation\n')
        if phase == 'RUNNING':
            durable(folder / 'barrier', b'RUNNING')
            while True:
                time.sleep(.02)
        return {'synthetic': True}
    journal = Journal(folder / 'journal.jsonl')
    engine = Executor(journal, lambda: baseline, {'diagnostics.snapshot': handler}, isolated=True)
    engine.submit(request_for(baseline, principal), principal)
    if phase != 'QUEUED':
        engine.run_next()
    durable(folder / 'barrier', phase.encode())
    while True:
        time.sleep(.02)


def verify_chain(path):
    previous, sequence, last = '0' * 64, 0, None
    raw = path.read_bytes()
    assert raw.endswith(b'\n'), 'partial tail'
    for line in raw.splitlines():
        item = json.loads(line)
        checksum = item.pop('sha256')
        assert item['previous'] == previous and item['sequence'] == sequence + 1
        assert digest(item) == checksum, 'chain mismatch'
        previous, sequence, last = checksum, item['sequence'], item['record']
    return last, sequence


def kernel_child(folder):
    import msvcrt
    with (folder / 'stable.lock').open('r+b') as handle:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        durable(folder / 'lock-barrier', b'OWNED')
        while True:
            time.sleep(.02)


def kernel_probe(folder):
    if os.name != 'nt':
        return {'status': 'NOT_RUN', 'reason': 'WINDOWS_ONLY'}
    import msvcrt
    case = folder / 'kernel-primitive'
    case.mkdir()
    lock = case / 'stable.lock'
    lock.write_bytes(b'0')
    original_identity = lock.stat().st_ino
    process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--lock-child', '--out', str(case)],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 10
        while not (case / 'lock-barrier').is_file():
            if process.poll() is not None or time.monotonic() > deadline:
                raise RuntimeError('KERNEL_CHILD_BARRIER_FAILED')
            time.sleep(.02)
        with lock.open('r+b') as contender:
            try:
                msvcrt.locking(contender.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                denied = True
            else:
                msvcrt.locking(contender.fileno(), msvcrt.LK_UNLCK, 1)
                raise AssertionError('Kernel lock contender admitted')
        process.kill()
        process.wait(timeout=10)
        with lock.open('r+b') as recovered:
            msvcrt.locking(recovered.fileno(), msvcrt.LK_NBLCK, 1)
            msvcrt.locking(recovered.fileno(), msvcrt.LK_UNLCK, 1)
        assert lock.stat().st_ino == original_identity and lock.read_bytes() == b'0'
        return {'status': 'WINDOWS_CRT_BYTE_LOCK_PRIMITIVE_PASS', 'live_contender_denied': denied,
                'acquired_after_owned_child_hard_kill': True, 'same_lock_file_object': True,
                'lock_file_unlinked': False, 'production_fencing_or_maya_recovery': 'NOT_IMPLEMENTED'}
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)


def probe(parent):
    runtime_pins = {}
    for name in ('reconciliation.py', 'registry.py'):
        relative = 'scripts/maya_toolkit/code_mode/p031/' + name
        raw = (ROOT / relative).read_bytes().replace(b'\r\n', b'\n')
        original = subprocess.check_output(['git', 'show', BASELINE + ':' + relative], cwd=ROOT)
        if raw != original:
            raise RuntimeError('PROOF_HOLD: baseline runtime bytes changed: ' + name)
        runtime_pins[relative] = hashlib.sha256(raw).hexdigest()
    folder = Path(tempfile.mkdtemp(prefix='p036-', dir=parent))
    cases = []
    for phase in ('QUEUED', 'RUNNING', 'COMPLETED'):
        case = folder / phase.lower()
        case.mkdir()
        process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--child', phase, '--out', str(case)],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            deadline = time.monotonic() + 10
            while not (case / 'barrier').is_file():
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError('OWNED_CHILD_BARRIER_FAILED')
                time.sleep(.02)
            try:
                contender = Journal(case / 'journal.jsonl')
            except FileExistsError:
                second_owner_denied = True
            else:
                contender.close()
                raise AssertionError('Concurrent second owner admitted')
            process.kill()  # Popen retains only the exact process this test created.
            process.wait(timeout=10)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
        journal = case / 'journal.jsonl'
        guard = case / 'journal.jsonl.owner'
        before = hashlib.sha256(journal.read_bytes()).hexdigest()
        row, records = verify_chain(journal)
        assert row['state'] == phase
        invoked = int((case / 'invoked').is_file())
        assert invoked == (0 if phase == 'QUEUED' else 1)
        assert guard.exists(), 'existing implementation no longer has expected orphan gap'
        try:
            reopened = Journal(journal)
        except FileExistsError:
            refused = True
        else:
            reopened.close()
            raise AssertionError('Unexpected lock bypass: update design proof before claiming recovery')
        assert hashlib.sha256(journal.read_bytes()).hexdigest() == before
        # Forensic copy has a NEW path/owner; never unlink the original orphan.
        forensic = case / 'forensic.jsonl'
        forensic.write_bytes(journal.read_bytes())
        inspected = Journal(forensic)
        calls = []
        try:
            request = row['request']
            baseline = Baseline(**{key: request[key] for key in Baseline.__dataclass_fields__})
            engine = Executor(inspected, lambda: baseline,
                              {'diagnostics.snapshot': lambda: calls.append('unexpected')}, isolated=True)
            recovered = engine.rows[request['request_id']]['state']
            assert recovered == ('COMPLETED' if phase == 'COMPLETED' else 'UNKNOWN')
            try:
                engine.run_next()
            except Denied as error:
                assert str(error) == 'EXECUTOR_HELD'
            assert not calls
        finally:
            inspected.close()
        bad_cases = []
        for name, raw in [('incomplete', journal.read_bytes() + b'{"torn":'),
                          ('corrupt', journal.read_bytes().replace(b'"sequence":1', b'"sequence":9', 1))]:
            bad = case / (name + '.jsonl')
            bad.write_bytes(raw)
            try:
                invalid = Journal(bad)
            except Denied:
                assert bad.read_bytes() == raw
                bad_cases.append(name)
            else:
                invalid.close()
                raise AssertionError('Damaged journal accepted')
        cases.append({'barrier': phase, 'chain_valid': True, 'records': records,
                      'synthetic_invocations_before_crash': invoked, 'post_crash_replay': 0,
                      'orphan_owner_present': True, 'existing_reopen_refused': refused,
                      'second_live_owner_denied': second_owner_denied,
                      'forensic_copy_state': recovered, 'forensic_copy_native_replay': len(calls),
                      'damaged_copies_fail_closed_without_truncation': bad_cases,
                      'original_journal_bytes_preserved': True, 'journal_sha256': before})
    summary = {'schema': 'p036-crash-gap-proof/0.1', 'status': 'EXISTING_CRASH_GAP_REPRODUCED',
               'runtime_source_sha': BASELINE, 'runtime_sha256_git_lf': runtime_pins,
               'production_admission': 'DENIED', 'native_maya_test': 'NOT_RUN',
               'new_lock_recovery_implementation': 'NOT_IMPLEMENTED', 'cases': cases,
               'windows_lock_primitive': kernel_probe(folder)}
    (folder / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps({'summary': str(folder / 'summary.json'), **summary}))


if __name__ == '__main__':
    if sys.flags.optimize:
        raise SystemExit('PROOF_HOLD: assertions must be enabled; remove -O/PYTHONOPTIMIZE')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--child', choices=('QUEUED', 'RUNNING', 'COMPLETED'))
    parser.add_argument('--lock-child', action='store_true')
    args = parser.parse_args()
    if args.lock_child:
        kernel_child(args.out)
    elif args.child:
        child(args.out, args.child)
    else:
        args.out.mkdir(parents=True, exist_ok=True)
        probe(args.out)
