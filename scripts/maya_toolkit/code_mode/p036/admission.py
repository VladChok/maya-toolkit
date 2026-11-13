"""Only the trusted local host can create a grant for a selected scene."""
from dataclasses import dataclass
import hashlib
import re
import secrets
import time

from ..core import Fault
from ..p031.reconciliation import Baseline, Principal, identifier
from ..p031.registry import Denied, OPERATIONS, VERSION
from ..p033.client import OwnedClient

API = 'forge-read/1'
SCOPE = 'HOST_SELECTED_ISOLATED_FIXTURE'


@dataclass(frozen=True)
class Grant:
    principal: Principal
    scene: str
    generation: str
    operations: frozenset
    expires: float
    proof: bytes


class Authority:
    """Installed policy is empty by default. The local operator supplies the allowlist."""
    capabilities = OPERATIONS
    def __init__(self, engine, context, allowed=(), *, clock=time.monotonic, directory=None):
        self.engine, self.context, self.clock = engine, context, clock
        self.directory = directory
        self.allowed = frozenset(allowed)
        if not self.allowed.issubset(self.capabilities):
            raise Denied('HOLD_CAPABILITY')
        self.grants = {}
        self.digests = {}
        self.epochs = {}

    def issue(self, client_id, operations, *, ttl=120, credential=None):
        identifier(client_id)
        ops = frozenset(operations)
        if not ops or not ops <= self.allowed or type(ttl) is not int or not 1 <= ttl <= 900:
            raise Denied('HOLD_GRANT_SCOPE')
        with self.engine.lock:
            ctx = self.context()
            if self.directory is not None:
                self.directory.authenticate(client_id,credential)
            epoch = (ctx.session_id, ctx.scene_id, ctx.bridge_generation)
            if self.epochs.get(client_id) == epoch or (client_id not in self.epochs and len(self.epochs) >= 128):
                raise Denied('HOLD_GRANT_IDENTITY')
            self.revoke(client_id)
            secret = secrets.token_urlsafe(32)
            key = hashlib.sha256(secret.encode('ascii')).digest()
            owner = Principal(ctx.session_id, client_id)
            self.grants[client_id] = Grant(owner, ctx.scene_id, ctx.bridge_generation, ops, self.clock()+ttl, key)
            self.digests[key] = client_id
            self.epochs[client_id] = epoch
            return secret, owner

    def revoke(self, client_id):
        with self.engine.lock:
            grant = self.grants.pop(client_id, None)
            if grant:
                del self.digests[grant.proof]

    def revoke_client(self, client_id):
        with self.engine.lock:
            if self.directory is not None:
                self.directory.revoke(client_id)
            self.revoke(client_id)

    def active(self, grant, ctx):
        return bool(grant and self.clock() < grant.expires and grant.principal.session_id == ctx.session_id
                    and grant.scene == ctx.scene_id and grant.generation == ctx.bridge_generation
                    and (self.directory is None or self.directory.enabled(grant.principal.client_id)))

    def dispatch_allowed(self, request):
        # Caller holds the executor lock through the durable RUNNING transition.
        grant = self.grants.get(request['client_id'])
        return self.active(grant, self.context()) and request['operation'] in grant.operations


class HostReadAPI:
    api_version = API

    def __init__(self, authority):
        self.authority = authority

    def handle(self, name, envelope):
        if (type(envelope) is not dict or set(envelope) != {'ticket', 'body'}
                or type(envelope['body']) is not dict or type(envelope['ticket']) is not str
                or not re.fullmatch('[a-zA-Z0-9_-]{43}', envelope['ticket'])):
            raise Denied('HOLD_AUTH')
        auth, body = self.authority, envelope['body']
        with auth.engine.lock:
            key = hashlib.sha256(envelope['ticket'].encode('ascii')).digest()
            grant = auth.grants.get(auth.digests.get(key))
            if not grant or self.authority.clock() >= grant.expires:
                raise Denied('HOLD_AUTH')
            ctx = auth.context()
            if not auth.active(grant, ctx):
                raise Denied('HOLD_GRANT_EPOCH')
            if name == 'context' and not body:
                return dict(schema=API, scope=SCOPE, context=ctx.wire(), registry_version=VERSION,
                            client_id=grant.principal.client_id, operations=sorted(grant.operations))
            try:
                if name == 'submit' and type(body.get('operation')) is str and body['operation'] in grant.operations:
                    if any(body.get(k) != v for k,v in ctx.wire().items()):
                        raise Denied('STALE_SCENE_SESSION_OR_GENERATION')
                    row = auth.engine.submit(body, grant.principal)
                elif name in ('cancel', 'status') and set(body) == {'request_id'}:
                    row = auth.engine.status(body['request_id'], grant.principal)
                    source = row['request']
                    if source['operation'] not in grant.operations or any(source[k] != v for k,v in ctx.wire().items()):
                        raise Denied('RECEIPT_SCOPE')
                    if name == 'cancel':
                        row = auth.engine.cancel(body['request_id'], grant.principal)
                else:
                    raise Denied('CAPABILITY')
            except Denied as exc:
                raise Denied('HOLD_' + str(exc)) from None
            req = row['request']
            return dict(schema=API, request_id=req['request_id'], operation=req['operation'],
                        binding={k:req[k] for k in (*Baseline.__dataclass_fields__, 'client_id')},
                        **{k:row[k] for k in ('state','payload_sha256','reason','result','checks','preservation')})


class HostClient(OwnedClient):
    schema = API

    def context(self):
        reply = self.wire('context', {})
        context = Baseline(**reply['context'])
        ops = reply.get('operations')
        if (context.session_id != self.principal.session_id or reply.get('client_id') != self.principal.client_id
                or reply.get('scope') != SCOPE or reply.get('registry_version') != VERSION
                or type(ops) is not list or not ops or not set(ops) <= OPERATIONS.keys()):
            raise Fault('RPC_CONTEXT')
        return context
