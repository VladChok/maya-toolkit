"""Local operator commands for an isolated profile. No HTTP or MCP grant route."""
import json
import os
import time
import uuid

from ..p031.reconciliation import identifier
from .contract import fields, require
from .install import plain, save_new

ACTIONS = ('grant-inspect','grant-model','revoke','stop')


def submit(folder, action, *, timeout=12):
    require(action in ACTIONS and json.loads(plain(folder/'request.json').read_bytes()).get('v1_mode')=='v1-session'
            and not (folder/'launch.json').exists(), 'LIVE_MANUAL_SESSION_REQUIRED')
    rid = str(uuid.uuid4())
    pending = plain(folder/('owner-'+rid+'.tmp'))
    save_new(pending,dict(id=rid,action=action))
    # Publish without replacing any other operator's pending request.
    try:
        os.link(pending,plain(folder/'owner-command.json'))
    finally:
        pending.unlink()
    end = time.monotonic()+timeout
    ack = plain(folder/('owner-'+rid+'.json'))
    while time.monotonic()<end:
        if ack.exists():
            return json.loads(ack.read_bytes())
        time.sleep(.05)
    return dict(id=rid,state='UNKNOWN',receipt=ack.name)


def consume(folder):
    command = plain(folder/'owner-command.json')
    if not command.exists():
        return None
    request = json.loads(command.read_bytes())
    fields(request,('id','action'))
    rid = identifier(request['id'])
    require(request['action'] in ACTIONS,'OPERATOR_ACTION')
    claimed = plain(folder/('owner-'+rid+'.claimed'))
    require(not claimed.exists(), 'DUPLICATE_OPERATOR_COMMAND')
    command.rename(claimed)
    return request['action'],rid


def acknowledge(folder,rid,state):
    save_new(plain(folder/('owner-'+identifier(rid)+'.json')),dict(id=rid,state=state))
