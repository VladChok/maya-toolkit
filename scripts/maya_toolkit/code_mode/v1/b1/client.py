"""B1 session client. Same durable intent ledger and status-only reconciliation as B0."""
import os

from ...core import Fault
from ...p031.reconciliation import Baseline, canonical, identifier
from ..client import SessionClient
from ..contract import require
from ..plans import ScenePlans
from . import EDITION
from .contract import CAPABILITIES, Registry

WIRE_LIMIT = 1024  # P04 request body limit, unchanged


class SessionB1(SessionClient):
    def __init__(self, folder):
        super().__init__(folder)
        self.registry = Registry()

    def health(self):
        reply = self.wire('context',{})
        ctx = Baseline(**reply['context'])
        require(ctx.session_id == self.principal.session_id and self.principal.client_id == reply['client_id']
                and reply.get('scope') == 'DISPOSABLE_SCENE' and reply.get('registry_version') == EDITION
                and set(reply.get('operations',[])) <= set(CAPABILITIES), 'RPC_CONTEXT')
        return reply

    def replay(self, op, args, rid):
        req = self.stored(rid)
        require(req['operation'] == op and req['arguments'] == args, 'REQUEST_ID_COLLISION')
        return self.observe(req)

    def action(self, op, args, rid):
        self.registry.validate(op,args,EDITION)
        path = self.ledger/identifier(rid)
        if path.exists():
            return self.replay(op,args,rid)
        req = dict(self.context().wire(), client_id=self.principal.client_id, request_id=rid,
                   registry_version=EDITION, operation=op, arguments=args, timeout_seconds=20)
        # Check the size before the intent exists: a request that cannot be sent must not burn its ID.
        if len(canonical(dict(ticket=self.ticket,body=req))) > WIRE_LIMIT:
            raise Fault('REQUEST_LIMIT')
        try:
            with path.open('xb') as fp:
                fp.write(canonical(req))
                fp.flush()
                os.fsync(fp.fileno())
        except FileExistsError:
            return self.replay(op,args,rid)
        try:
            ack = self.receipt('submit',req)
        except Fault as exc:
            if str(exc) != 'RPC_TRANSPORT_UNCONFIRMED':
                raise
            return self.observe(req)
        return self.observe(req, ack)


class ScopeTap:
    """Passes a Plan's reads through and keeps the hierarchy page metadata that Plan rows drop."""
    def __init__(self, client):
        self.client, self.scope = client, None
        self.folder, self.principal, self.context = client.folder, client.principal, client.context

    def action(self, op, args, rid):
        receipt = self.client.action(op,args,rid)
        if args.get('section') == 'hierarchy' and receipt['state'] == 'COMPLETED':
            scope = receipt['result']['provenance']
            if self.scope not in (None,scope):
                raise Fault('PAGE_DRIFT')
            self.scope = scope
        return receipt


class PlansB1(ScenePlans):
    def __init__(self, client):
        super().__init__(ScopeTap(client))

    def execute(self, program):
        self.client.scope = None
        result = super().execute(program)
        return result if self.client.scope is None else dict(result, reference_provenance=self.client.scope)
