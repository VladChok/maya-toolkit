"""One OS-leased queue, one owner-scoped preview, one durable write intent."""
import hashlib
import re

from ..p031.reconciliation import Baseline, Executor, digest, identifier
from ..p031.registry import Denied
from ..p036.admission import Authority
from .contract import API, OPERATIONS, Registry, require


class FixtureAuthority(Authority):
    capabilities = OPERATIONS


class FixtureExecutor(Executor):
    def __init__(self, journal, baseline, native):
        super().__init__(journal, baseline, {}, isolated=True)
        self.registry = Registry()
        self.native = native
        self.consumed = {r['request']['arguments']['preview']: rid for rid, r in self.rows.items()
                         if r['request']['operation'] == 'model.apply'}

    def submit(self, request, principal):
        with self.lock:
            if isinstance(request, dict) and request.get('operation') == 'model.apply':
                args = request.get('arguments')
                self.registry.validate('model.apply', args, request.get('registry_version'))
                preview_id = args['preview']
                preview = self._owned(preview_id, principal)
                require(preview['state'] == 'COMPLETED' and preview['request']['operation'] == 'model.preview',
                        'COMPLETED_PREVIEW_REQUIRED')
                require(all(request.get(k) == preview['request'][k] for k in Baseline.__dataclass_fields__),
                        'PREVIEW_BASELINE_CHANGED')
                require(self.consumed.get(preview_id, request.get('request_id')) == request.get('request_id'),
                        'PREVIEW_ALREADY_USED')
                row = super().submit(request, principal)
                self.consumed[preview_id] = row['request']['request_id']
                return row
            return super().submit(request, principal)

    def _invoke(self, req):
        args, op = req['arguments'], req['operation']
        if op == 'model.apply':
            preview = self.rows[args['preview']]['request']
            return self.native.apply(preview['arguments'], req['request_id'], req['client_id'])
        return self.native.read(op, args, req['client_id'])

    def _finish(self, row, before, after, result, error):
        if row['request']['operation'] != 'model.apply':
            return super()._finish(row, before, after, result, error)
        epoch = ('session_id','scene_id','bridge_generation')
        proved = (not error and isinstance(result, dict) and result.get('verified') is True
                  and result.get('after') == after['fingerprint'] and result.get('before') == before['fingerprint']
                  and all(before[k] == after[k] for k in epoch))
        if proved:
            return self._change(row, 'COMPLETED', result=result, checks='COMPLETE', preservation='SCOPED_DELTA')
        if before == after and error != 'ROLLBACK_UNCONFIRMED':
            return self._change(row, 'FAILED', reason=error or 'VERIFICATION_FAILED', checks='INCOMPLETE',
                                preservation='PASS')
        self.held = True
        return self._change(row, 'UNKNOWN', reason='WRITE_OUTCOME_UNCONFIRMED', checks='INCOMPLETE',
                            preservation='UNCONFIRMED', observed=dict(before=before,after=after,error=error))

    def run_next(self):
        if self.held:
            return None
        return super().run_next()

    def timeout(self, request_id, principal):
        with self.lock:
            row = super().timeout(request_id, principal)
            if row['state'] == 'UNKNOWN' and row['request']['operation'] == 'model.apply':
                self.held = True
            return row

    def _change(self, row, state, **fields):
        saved = super()._change(row, state, **fields)
        if state == 'UNKNOWN' and row['request']['operation'] == 'model.apply':
            self.held = True
        return saved


class ControlAPI:
    api_version = API

    def __init__(self, authority):
        self.auth = authority

    def handle(self, name, envelope):
        auth = self.auth
        require(type(envelope) is dict and set(envelope) == {'ticket','body'}
                and type(envelope['ticket']) is str and re.fullmatch(r'[a-zA-Z0-9_-]{43}', envelope['ticket'])
                and type(envelope['body']) is dict, 'HOLD_AUTH')
        body = envelope['body']
        with auth.engine.lock:
            key = hashlib.sha256(envelope['ticket'].encode('ascii')).digest()
            grant = auth.grants.get(auth.digests.get(key))
            ctx = auth.context()
            require(auth.active(grant, ctx), 'HOLD_AUTH')
            who = grant.principal
            if name == 'context' and not body:
                return dict(schema=API, context=ctx.wire(), client_id=who.client_id, operations=sorted(grant.operations),
                            held=auth.engine.held, queued=len(auth.engine.queue), running=auth.engine.active,
                            scope='DISPOSABLE_SCENE', registry_version=API)
            if name == 'disconnect' and not body:
                auth.revoke_client(who.client_id)
                return dict(schema=API, disconnected=True)
            try:
                if name == 'submit':
                    require(body.get('operation') in grant.operations, 'CAPABILITY')
                    row = auth.engine.submit(body, who)
                elif name in ('status','cancel') and set(body) == {'request_id'}:
                    row = auth.engine.status(identifier(body['request_id']), who)
                    req = row['request']
                    require(req['scene_id'] == ctx.scene_id and req['bridge_generation'] == ctx.bridge_generation
                            and req['operation'] in grant.operations, 'RECEIPT_SCOPE')
                    if name == 'cancel':
                        row = auth.engine.cancel(body['request_id'], who)
                else:
                    raise Denied('CONTROL_SCHEMA')
            except Denied as exc:
                raise Denied('HOLD_' + str(exc)) from None
            req = row['request']
            return dict(schema=API, request_id=req['request_id'], operation=req['operation'],
                        binding={k:req[k] for k in (*Baseline.__dataclass_fields__, 'client_id')},
                        **{k:row[k] for k in ('state','payload_sha256','reason','result','checks','preservation')})
