"""Local operator recovery of a dead session. Never opens Maya or replays a request."""
import hashlib
import json
from pathlib import Path

from ..p031.reconciliation import Baseline, Principal, digest
from ..p031.registry import Denied
from ..p036.identity import ClientDirectory
from ..p037.journal import RecoverableJournal
from .contract import require
from .host import FixtureExecutor
from .install import exclusive


def inspect_offline(folder):
    """After the host releases its lease, seal unfinished receipts and invalidate all old grants."""
    folder = Path(folder)
    with exclusive(folder/'profile'):
        require((folder/'request-audit.jsonl').is_file() and (folder/'client-authority.sqlite').is_file(),
                'EXISTING_SESSION_REQUIRED')
        journal = RecoverableJournal(folder/'request-audit.jsonl')
        try:
            engine = FixtureExecutor(journal,None,None)
            unknown = [r['request']['request_id'] for r in engine.rows.values() if r['state']=='UNKNOWN']
            directory = ClientDirectory(folder)
            try:
                directory.revoke_all()
            finally:
                directory.close()
            (folder/'codex-grant.private').unlink(missing_ok=True)
            return dict(requests=len(engine.rows),unknown=unknown,held=engine.held,recovered_owner=journal.recovered_owner,
                        clients='REVOKED',recovery_dispatches=0)
        finally:
            journal.close()


def recover(folder):
    folder = Path(folder)
    with exclusive(folder/'profile'):
        journal = RecoverableJournal(folder/'request-audit.jsonl')
        directory = None
        try:
            marker = json.loads((folder/'dispatch-crash.json').read_bytes())
            req = json.loads((folder/'client-intent.json').read_bytes())
            rid = req['request_id']
            require(marker['owner_id']==journal.recovered_owner and marker['request_id']==rid
                    and journal.records[rid]['state']=='RUNNING','CRASH_LINEAGE')
            before = json.loads((folder/'preservation-before.json').read_bytes())
            at_death = json.loads((folder/'before-process-death.json').read_bytes())
            effect = marker['computed']
            require(digest(before)==effect['before'] and digest(at_death)==effect['after']
                    and len(at_death['meshes'])==len(before['meshes'])+1, 'WRITE_WITNESS')
            require(all(hashlib.sha256((folder/name).read_bytes()).hexdigest()==h
                        for name,h in marker['file_pins'].items()),'SAVED_FIXTURE_DRIFT')
            base = Baseline(**{k:req[k] for k in Baseline.__dataclass_fields__})
            executor = FixtureExecutor(journal,lambda:base,None)
            who = Principal(req['session_id'],req['client_id'])
            row = executor.status(rid,who)
            require(row['state']=='UNKNOWN' and executor.held and not executor.queue, 'RECOVERY_UNSAFE')
            try:
                executor.submit(req,who)
            except Denied as exc:
                require(str(exc)=='EXECUTOR_HELD','RECOVERY_DENIAL')
            else:
                raise RuntimeError('REQUEST_REPLAY')
            require(executor.run_next() is None, 'REPLAY')
            events = [json.loads(x) for x in (folder/'ui-events.jsonl').read_bytes().splitlines()]
            require(sum(e.get('request_id')==rid and e['event']=='v1_dispatch' for e in events)==1, 'INVOCATION_COUNT')
            directory = ClientDirectory(folder)
            directory.revoke_all()
            grant = folder/'codex-grant.private'
            if grant.exists():
                grant.unlink()
            return dict(request_id=rid,state=row['state'],held=True,original_dispatches=1,recovery_dispatches=0,
                        local_effect_verified=True,original_fixture_intact=True)
        finally:
            if directory:
                directory.close()
            journal.close()
