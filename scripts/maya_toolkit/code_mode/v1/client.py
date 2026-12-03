"""A request ID is recorded on local disk before the only possible POST of an intent."""
import json
import os
from pathlib import Path
import time

from ..core import Fault
from ..p031.reconciliation import Baseline, Principal, canonical, digest, identifier
from ..p033.client import OwnedClient
from ..p033.service import RESERVED
from .contract import API, OPERATIONS, Registry, require


class ControlClient(OwnedClient):
    schema = API
    prefix = '/v1/forge/fixture/'
    routes = ('context','submit','status','cancel','disconnect')

    def health(self):
        reply = self.wire('context',{})
        ctx = Baseline(**reply['context'])
        require(ctx.session_id == self.principal.session_id and self.principal.client_id == reply['client_id']
                and reply.get('scope') == 'DISPOSABLE_SCENE' and reply.get('registry_version') == API
                and set(reply.get('operations',[])) <= set(OPERATIONS), 'RPC_CONTEXT')
        return reply

    def context(self):
        return Baseline(**self.health()['context'])


class SessionClient(ControlClient):
    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        cfg = json.loads((self.folder/'codex-grant.private').read_bytes())
        self.origin, self.token, self.ticket = cfg['origin'], cfg['token'], cfg['ticket']
        self.principal = Principal(**cfg['principal'])
        self.port = cfg['port']
        require(type(self.port) is int and 1024 <= self.port <= 65535 and self.port not in RESERVED, 'PORT')
        self.pid = cfg['pid']
        self.binding = cfg['binding']
        self.ledger = self.folder/'client-intents'/self.principal.client_id
        self.ledger.mkdir(parents=True,exist_ok=True)
        self.registry = Registry()

    def available(self):
        return (json.loads((self.folder/'GO.json').read_bytes()) == {'child_pid':self.pid}
                and json.loads((self.folder/'p04-port.json').read_bytes()) == {'pid':self.pid,'port':self.port})

    def context(self):
        ctx = super().context()
        require(all(ctx.wire()[k] == v for k,v in self.binding.items()), 'SESSION_REPLACED')
        return ctx

    def stored(self, rid):
        path = self.ledger/identifier(rid)
        require(path.is_file(), 'NO_LOCAL_INTENT')
        req = json.loads(path.read_bytes())
        require(req['request_id'] == rid and req['client_id'] == self.principal.client_id, 'INTENT_BINDING')
        return req

    def action(self, op, args, rid):
        self.registry.validate(op,args,API)
        path = self.ledger/identifier(rid)
        if path.exists():
            req = self.stored(rid)
            require(req['operation'] == op and req['arguments'] == args, 'REQUEST_ID_COLLISION')
            return self.observe(req)
        ctx = self.context()
        req = dict(ctx.wire(), client_id=self.principal.client_id, request_id=rid, registry_version=API,
                   operation=op, arguments=args, timeout_seconds=20)
        try:
            with path.open('xb') as fp:
                fp.write(canonical(req))
                fp.flush()
                os.fsync(fp.fileno())
        except FileExistsError:
            return self.action(op,args,rid)
        try:
            ack = self.receipt('submit',req)
        except Fault as exc:
            if str(exc) != 'RPC_TRANSPORT_UNCONFIRMED':
                raise
            return self.observe(req)
        return self.observe(req, ack)

    def observe(self, req, ack=None):
        end = time.monotonic()+20
        while True:
            try:
                row = ack or self.receipt('status',req)
            except Fault as exc:
                if str(exc) in ('RPC_TRANSPORT_UNCONFIRMED','HOLD_REQUEST_NOT_FOUND_NO_REPLAY_AUTHORITY'):
                    return dict(request_id=req['request_id'],state='UNKNOWN',reason='STATUS_UNCONFIRMED')
                raise
            if row['state'] not in ('ACCEPTED','QUEUED','RUNNING'):
                return {k:row[k] for k in ('request_id','state','reason','checks','preservation','result')}
            if time.monotonic() >= end:
                return dict(request_id=req['request_id'],state='UNKNOWN',reason='TIMEOUT_NOT_CANCELLED')
            time.sleep(.05)
            ack = None
