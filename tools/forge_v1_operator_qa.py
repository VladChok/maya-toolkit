"""Exercise the same live host and owner commands documented for an isolated user session."""
import argparse
import json
from pathlib import Path
import sys
import time
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.v1.client import SessionClient
from maya_toolkit.code_mode.v1.install import exclusive,save_new
from maya_toolkit.code_mode.v1.operator import submit


def check(ok):
    if not ok:
        raise ValueError('OPERATOR_QA_FAILED')


def run(folder):
    deadline = time.monotonic()+80
    while not (folder/'p04-port.json').exists() and time.monotonic()<deadline:
        time.sleep(.2)
    proof = dict(empty_initial_grant=not (folder/'codex-grant.private').exists())
    try:
        check(submit(folder,'grant-inspect')['state']=='DONE')
        first = SessionClient(folder)
        ctx = first.context()
        check(submit(folder,'grant-model')['state']=='ACTIVE_GRANT')
        try:
            first.action('model.preview',dict(kind='primitive.create',shape='cube',name='Forge_Operator'),str(uuid.uuid4()))
        except Fault as exc:
            proof['scope_denied'] = str(exc)=='HOLD_CAPABILITY'
        else:
            raise RuntimeError('INSPECTION_GRANT_ALLOWED_WRITE')
        try:
            with exclusive(folder/'profile'):
                raise RuntimeError('SECOND_INSTALLER')
        except Denied as exc:
            proof['lease_denied'] = str(exc)=='QUEUE_OWNER_PRESENT'
        check(submit(folder,'revoke')['state']=='DONE')
        try:
            first.health()
        except Fault as exc:
            proof['revoked'] = str(exc)=='HOLD_AUTH'
        else:
            raise RuntimeError('OLD_GRANT')
        check(submit(folder,'grant-model')['state']=='DONE')
        second = SessionClient(folder)
        proof['fresh_principal'] = first.principal != second.principal
        rid = str(uuid.uuid4())
        args = dict(section='summary',offset=0,limit=1)
        report = second.action('scene.inspect',args,rid)
        reconnected = SessionClient(folder)
        proof['stable_binding'] = ctx == reconnected.context() and report==reconnected.action('scene.inspect',args,rid)
        check(report['state']=='COMPLETED' and all(proof.values()))
        check(second.wire('disconnect',{})['disconnected'])
        save_new(folder/'operator-qa.json',proof)
    finally:
        check(submit(folder,'stop')['state']=='DONE')
    print(json.dumps(proof))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('session',type=Path)
    run(p.parse_args().session.resolve())
