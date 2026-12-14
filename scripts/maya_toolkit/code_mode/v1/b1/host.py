"""Assembly admission on top of the B0 queue, journal, preview consumption and HOLD rules."""
from ..contract import require
from ..host import ControlAPI, FixtureAuthority, FixtureExecutor
from . import EDITION
from .contract import ASSEMBLY, ASSEMBLY_GRANT, CAPABILITIES, Registry, is_assembly, plan_digest


class AuthorityB1(FixtureAuthority):
    capabilities = CAPABILITIES

    def dispatch_allowed(self, request):
        if not super().dispatch_allowed(request):
            return False
        return (not self.engine.assembly_request(request)
                or ASSEMBLY_GRANT in self.grants[request['client_id']].operations)


def complete(result, plan):
    """The native receipt must name every planned object once, in plan order."""
    try:
        return (result['kind'] == ASSEMBLY and result['plan_sha256'] == plan_digest(plan)
                and [o['observed']['name'] for o in result['objects']] == [i['name'] for i in plan['items']]
                and len({o['object'] for o in result['objects']}) == len(plan['items']))
    except (KeyError, TypeError):
        return False


class ExecutorB1(FixtureExecutor):
    def __init__(self, journal, baseline, native):
        super().__init__(journal, baseline, native)
        self.registry = Registry()
        native.before_write = self.before_write

    def assembly_request(self, request):
        args = request.get('arguments')
        if type(args) is not dict:
            return False
        if request.get('operation') == 'model.apply' and type(args.get('preview')) is str:
            row = self.rows.get(args['preview'])
            args = row['request']['arguments'] if row else None
        return is_assembly(args)

    def submit(self, request, principal):
        with self.lock:
            if type(request) is dict and self.assembly_request(request):
                # Without a bound authority the assembly kind stays closed.
                require(self.authorize_dispatch is not None
                        and self.authorize_dispatch(dict(request, client_id=principal.client_id)), 'CAPABILITY')
            return super().submit(request, principal)

    def before_write(self, rid, fingerprint):
        """Called on the main thread after all native prechecks and immediately before the first mutation."""
        with self.lock:
            row = self.rows[rid]
            require(self.active == rid and row['state'] == 'RUNNING' and not row['cancel_requested'],
                    'STOPPED_BEFORE_WRITE')
            require(self.authorize_dispatch is not None and self.authorize_dispatch(row['request']),
                    'GRANT_NO_LONGER_VALID')
            require(row['request']['fingerprint'] == fingerprint, 'BASELINE_CHANGED_BEFORE_WRITE')

    def _invoke(self, req):
        if req['operation'] == 'model.apply' and self.assembly_request(req):
            preview = self.rows[req['arguments']['preview']]
            require(preview['result'].get('plan_sha256') == plan_digest(preview['request']['arguments']),
                    'PREVIEW_PLAN_CHANGED')
        return super()._invoke(req)

    def _finish(self, row, before, after, result, error):
        req = row['request']
        if not error and req['operation'] == 'model.apply' and self.assembly_request(req):
            if not complete(result, self.rows[req['arguments']['preview']]['request']['arguments']):
                result, error = None, 'VERIFICATION_FAILED'
        return super()._finish(row, before, after, result, error)


class ControlB1(ControlAPI):
    """Same P04 routes and wire schema. The registry version keeps B0 and B1 clients apart."""
    def handle(self, name, envelope):
        reply = super().handle(name, envelope)
        if name == 'context':
            reply['registry_version'] = EDITION
        return reply
