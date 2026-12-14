"""B1 session client for the B1.1 registry version. Intent ledger and status reconciliation are inherited."""
import os

from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.reconciliation import Baseline, canonical, identifier
from maya_toolkit.code_mode.v1.b1.client import SessionB1, WIRE_LIMIT
from maya_toolkit.code_mode.v1.b1.contract import CAPABILITIES
from maya_toolkit.code_mode.v1.contract import require
from . import EDITION
from .host import RegistryB11


class SessionB11(SessionB1):
    def __init__(self, folder):
        super().__init__(folder)
        self.registry = RegistryB11()

    # `health` and `action` repeat SessionB1 because B1 reads its edition from a module constant.

    def health(self):
        reply = self.wire('context',{})
        ctx = Baseline(**reply['context'])
        require(ctx.session_id == self.principal.session_id and self.principal.client_id == reply['client_id']
                and reply.get('scope') == 'DISPOSABLE_SCENE' and reply.get('registry_version') == EDITION
                and set(reply.get('operations',[])) <= set(CAPABILITIES), 'RPC_CONTEXT')
        return reply

    def action(self, op, args, rid):
        self.registry.validate(op,args,EDITION)
        path = self.ledger/identifier(rid)
        if path.exists():
            return self.replay(op,args,rid)
        req = dict(self.context().wire(), client_id=self.principal.client_id, request_id=rid,
                   registry_version=EDITION, operation=op, arguments=args, timeout_seconds=20)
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
