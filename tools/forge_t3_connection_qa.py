"""Exercise repeat-ID, conflicting intent, fresh connection and explicit denial on one owned live V1 fixture."""
import argparse
import json
from pathlib import Path
import uuid

from forge_owner_acceptance import check, check_closure, load, wait_file
from forge_v1_verify import receipts
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.v1.client import SessionClient
from maya_toolkit.code_mode.v1.install import save_new
from maya_toolkit.code_mode.v1.operator import submit


def run(folder):
    wait_file(folder/'p04-port.json')
    def owner(cmd):
        check(submit(folder,cmd)['state']=='DONE','OWNER_'+cmd)
    def denial(fn,code):
        try:
            fn()
        except Fault as exc:
            check(str(exc)==code,'EXPECTED_'+code)
            return code
        raise RuntimeError('UNEXPECTED_ACCESS')
    owner('grant-inspect')
    try:
        client=SessionClient(folder)
        ctx=client.health()
        uid=str(uuid.uuid4())
        payload=dict(section='summary',offset=0,limit=1)
        original=client.action('scene.inspect',payload,uid)
        check(original['state']=='COMPLETED','READ')
        request=client.stored(uid)
        fresh=SessionClient(folder)
        check(fresh.action('scene.inspect',payload,uid)==original,'RECONNECT')
        # Only resubmit a read after the original state is conclusively COMPLETED.
        # UNKNOWN would never enter this branch.
        exact=fresh.receipt('submit',request)
        check(exact['state']=='COMPLETED' and exact['result']==original['result'],'SAME_ID')
        collision=denial(lambda:fresh.wire('submit',dict(request,arguments=dict(section='uv',offset=0,limit=1))),
                         'HOLD_DUPLICATE_ID_DIFFERENT_PAYLOAD')
        unsupported=denial(lambda:fresh.wire('submit',dict(request,request_id=str(uuid.uuid4()),operation='geometry.bevel')),
                           'HOLD_CAPABILITY')
        check(fresh.wire('disconnect',{})['disconnected'],'DISCONNECT')
        disconnected=denial(fresh.health,'HOLD_AUTH')
        owner('revoke')
        owner('grant-inspect')
        later=SessionClient(folder)
        check(ctx['client_id']!=later.health()['client_id'],'FRESH_GRANT')
        foreign=denial(lambda:later.wire('status',dict(request_id=uid)),'HOLD_REQUEST_OWNER_MISMATCH')
        owner('revoke')
        revoked=denial(later.health,'HOLD_AUTH')
    finally:
        owner('stop')
    result=verify(folder,dict(request_id=uid,original=original['state'],duplicate=exact['state'],
             reconnect=True,collision=collision,unsupported=unsupported,disconnected=disconnected,revoked=revoked,
             foreign_owner=foreign))
    save_new(folder/'connection-qa.json',result)
    print('PASS: one native dispatch, original result on reconnect and duplicate, changed intent and obsolete grants denied.')


def verify(folder, recorded=None):
    proof=recorded or load(folder/'connection-qa.json')
    uid=proof['request_id']
    restore=check_closure(folder)
    rows=receipts(folder/'request-audit.jsonl')
    events=[json.loads(l) for l in (folder/'ui-events.jsonl').read_bytes().splitlines()]
    dispatch=[e for e in events if e['event']=='v1_dispatch']
    check(set(rows)=={uid} and len(dispatch)==1 and dispatch[0]['request_id']==uid and dispatch[0]['main_thread'],
          'DUPLICATE_DISPATCH')
    check(proof['original']==proof['duplicate']==rows[uid]['state']=='COMPLETED' and proof['reconnect']
          and proof['collision']=='HOLD_DUPLICATE_ID_DIFFERENT_PAYLOAD' and proof['unsupported']=='HOLD_CAPABILITY'
          and proof['disconnected']==proof['revoked']=='HOLD_AUTH' and proof['foreign_owner']=='HOLD_REQUEST_OWNER_MISMATCH',
          'CONTROL_RECEIPTS')
    return dict(proof,native_dispatches=1,undo=restore['snapshot_sha256'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('session',type=Path)
    run(p.parse_args().session.resolve())
