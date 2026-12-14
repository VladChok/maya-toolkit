"""Local owner commands for a B1 session. Adds one explicit grant to the B0 command mailbox."""
import json
import os
import time
import uuid

from ...p031.reconciliation import identifier
from ..contract import OPERATIONS, fields, require
from ..install import plain, save_new
from . import EDITION
from .contract import CAPABILITIES

MARKER = 'b1-session.json'
GRANTS = {'grant-inspect':('scene.inspect',), 'grant-model':OPERATIONS, 'grant-assembly':CAPABILITIES}
ACTIONS = (*GRANTS, 'revoke', 'stop')


def submit(folder, action, *, timeout=12):
    marker = plain(folder/MARKER)
    require(action in ACTIONS and marker.is_file() and json.loads(marker.read_bytes()) == {'edition':EDITION}
            and not (folder/'launch.json').exists(), 'LIVE_ASSEMBLY_SESSION_REQUIRED')
    rid = str(uuid.uuid4())
    pending = plain(folder/('owner-'+rid+'.tmp'))
    save_new(pending,dict(id=rid,action=action))
    try:
        os.link(pending,plain(folder/'owner-command.json'))
    finally:
        pending.unlink()
    end = time.monotonic()+timeout
    ack = plain(folder/('owner-'+rid+'.json'))
    while time.monotonic() < end:
        try:
            return json.loads(ack.read_bytes())
        except (FileNotFoundError, PermissionError, json.JSONDecodeError):
            time.sleep(.05)  # absent, or the host is still writing it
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
