"""Terminate only a child fixture worker. Recover the SAME journal under a new OS lease."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Principal, Executor, request_for, digest
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p037.journal import RecoverableJournal


def child(folder, at):
    binding = Baseline(str(uuid.uuid4()), str(uuid.uuid4()), 0, str(uuid.uuid4()), 'a'*64)
    owner = Principal(binding.session_id, str(uuid.uuid4()))
    journal = RecoverableJournal(folder/'receipts')
    def ready():
        print(json.dumps(dict(request=request, owner=journal.owner_id, at=at)), flush=True)
        sys.stdin.buffer.read(1)
        raise RuntimeError('FIXTURE_TERMINATION_REQUIRED')
    def native():
        with (folder/'invocations').open('xb', buffering=0) as log:
            log.write(b'1')
            os.fsync(log.fileno())
        if at == 'RUNNING':
            ready()
        return {'value':7}
    engine = Executor(journal, lambda:binding, {'diagnostics.snapshot':native}, isolated=True)
    request = request_for(binding, owner)
    engine.submit(request, owner)
    if at != 'QUEUED':
        engine.run_next()
    if at == 'CANCELLED':
        raise RuntimeError('UNEXPECTED_FIXTURE')
    ready()


def proof(folder):
    results = {}
    for state in ('QUEUED', 'RUNNING', 'COMPLETED'):
        run = folder/state
        run.mkdir(parents=True, exist_ok=False)
        proc = subprocess.Popen([sys.executable,'-I','-B',__file__,str(run),'--child',state],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            msg = json.loads(proc.stdout.readline(8192))
            try:
                contender = RecoverableJournal(run/'receipts')
            except Denied as exc:
                if str(exc) != 'QUEUE_OWNER_PRESENT':
                    raise
            else:
                contender.close()
                raise RuntimeError('TWO_WRITERS')
            proc.kill()
            proc.wait(timeout=8)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=8)
            proc.stdin.close()
            proc.stdout.close()
        request = msg['request']
        owner = Principal(request['session_id'], request['client_id'])
        baseline = Baseline(**{k:request[k] for k in Baseline.__dataclass_fields__})
        journal = RecoverableJournal(run/'receipts')
        if journal.recovered_owner != msg['owner']:
            raise RuntimeError('LOST_OWNER_UNCONFIRMED')
        calls = []
        engine = Executor(journal, lambda:baseline, {'diagnostics.snapshot':lambda:calls.append(1)}, isolated=True)
        try:
            observed = engine.status(request['request_id'],owner)['state']
            if observed != ('COMPLETED' if state == 'COMPLETED' else 'UNKNOWN'):
                raise RuntimeError('RECOVERY_STATE')
            if state != 'COMPLETED':
                try:
                    engine.submit(request, owner)
                except Denied as exc:
                    if str(exc) != 'EXECUTOR_HELD':
                        raise
                else:
                    raise RuntimeError('UNKNOWN_REPLAY')
            else:
                if engine.submit(request, owner)['result'] != {'value':7}:
                    raise RuntimeError('TERMINAL_RECEIPT')
                engine.run_next()
            prior_calls = int((run/'invocations').exists())
            if engine.queue or calls or prior_calls != int(state != 'QUEUED'):
                raise RuntimeError('REEXECUTION')
            results[state] = dict(observed=observed, live_contender='DENIED', orphan_detected=True,
                                  original_invocations=prior_calls, new_invocations=len(calls),
                                  original_request_id=request['request_id'], original_owner=msg['owner'],
                                  successor_owner=journal.owner_id, worker_returncode=proc.returncode)
        finally:
            journal.close()
        again = RecoverableJournal(run/'receipts')
        try:
            if again.recovered_owner or again.records[request['request_id']]['state'] != observed:
                raise RuntimeError('CLEAN_REOPEN')
        finally:
            again.close()
    return results


def recover_native(folder):
    marker = json.loads((folder/'dispatch-crash.json').read_bytes())
    request = json.loads((folder/'client-intent.json').read_bytes())
    baseline = Baseline(**{k:request[k] for k in Baseline.__dataclass_fields__})
    principal = Principal(request['session_id'],request['client_id'])
    path = folder/'request-audit.jsonl'
    journal = RecoverableJournal(path)
    try:
        rid = request['request_id']
        if (journal.recovered_owner != marker['owner_id'] or marker['request_id'] != rid
                or journal.records[rid]['state'] != 'RUNNING'):
            raise RuntimeError('NATIVE_CRASH_LINEAGE')
        callbacks = []
        engine = Executor(journal,lambda:baseline,{'geometry.inspect':lambda:callbacks.append(1)},isolated=True)
        status = engine.status(rid,principal)
        try:
            engine.submit(request,principal)
        except Denied as exc:
            if str(exc)!='EXECUTOR_HELD':
                raise
        else:
            raise RuntimeError('REPLAY_AFTER_MAYA_DEATH')
        before = json.loads((folder/'preservation-before.json').read_bytes())
        predeath = json.loads((folder/'before-process-death.json').read_bytes())
        file_pins = {name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in marker['file_pins']}
        events = [json.loads(l) for l in (folder/'ui-events.jsonl').read_bytes().splitlines()]
        native = [e for e in events if e['event']=='wire_native_read']
        states = [json.loads(l)['record']['state'] for l in path.read_bytes().splitlines()]
        if (file_pins!=marker['file_pins'] or before!=predeath or digest(before)!=marker['baseline']
                or status['state']!='UNKNOWN' or status['result'] is not None or callbacks or engine.queue
                or states!=['ACCEPTED','QUEUED','RUNNING','UNKNOWN'] or len(native)!=1
                or not native[0]['main_thread'] or native[0]['pid']!=marker['pid']):
            raise RuntimeError('NATIVE_CRASH_EVIDENCE')
        return dict(request_id=rid,states=states,original_native_reads=1,successor_native_reads=0,
                    recovered_same_journal=True,orphan_detected=True,pins_after_death=file_pins,
                    predeath_snapshots_equal=True,postdeath_in_memory_oracle='UNAVAILABLE')
    finally:
        journal.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    parser.add_argument('--child', choices=('QUEUED','RUNNING','COMPLETED'))
    args = parser.parse_args()
    if args.child:
        child(args.folder,args.child)
    else:
        result = proof(args.folder)
        (args.folder/'proof.json').write_text(json.dumps(result, indent=2))
        print(json.dumps(result))
