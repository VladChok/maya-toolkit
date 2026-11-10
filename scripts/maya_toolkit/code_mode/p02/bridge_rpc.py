"""Prepared client for the installed FORGE P04 RPC; never starts any listener.

Wire is the existing exact session/job/source/receipt contract. The adapter has
no geometry fallback: installed RPC lacks these capabilities. Live activation
is deliberately absent. Tests inject a fresh isolated P04 service.
"""
import copy
import hmac
import http.client
import json
import re
import time

from ..core import Fault, encoded

FIELDS = ('session_id', 'job_uuid', 'source_glb_sha256', 'receipt_sha256')


def binding(value):
    if not isinstance(value, dict) or set(value) != set(FIELDS): raise Fault('RPC_BINDING')
    for key in FIELDS:
        pattern = '[a-f0-9-]{36}' if key.endswith(('id', 'uuid')) else '[a-f0-9]{64}'
        if not isinstance(value[key], str) or not re.fullmatch(pattern, value[key]): raise Fault('RPC_BINDING')
    import uuid
    for key in ('session_id', 'job_uuid'):
        if str(uuid.UUID(value[key])) != value[key]: raise Fault('RPC_BINDING')
    return dict(value)


class HttpTransport:
    def __init__(self, *, origin, token, port=17557, timeout=3, owned_test_service=None):
        if not isinstance(origin, str) or not re.fullmatch('chrome-extension://[a-p]{32}', origin): raise Fault('RPC_ORIGIN')
        if not isinstance(token, str) or not re.fullmatch('[A-Za-z0-9_-]{32,128}', token): raise Fault('RPC_AUTH')
        if type(port) is not int or not 1 <= port <= 65535 or not 0 < timeout <= 3: raise Fault('RPC_BUDGET')
        self._origin, self._token, self._port, self._timeout = origin, token, port, timeout
        self._owned=owned_test_service

    def __call__(self, operation, payload):
        if operation not in ('status', 'inspect', 'cancel'): raise Fault('RPC_OPERATION')
        if operation!='status':
            # A boolean on P04Client can never authorize the installed listener.
            # Dispatch requires the actual locally owned disposable Service object.
            owner=self._owned
            if (owner is None or self._port in (17556,17557,45000,50007)
                    or owner.server.server_port!=self._port
                    or owner.server.server_address[0]!='127.0.0.1' or not owner.thread.is_alive()):
                raise Fault('PRODUCTION_DISPATCH_HOLD')
        raw = encoded(payload)
        if len(raw) > 1024: raise Fault('RPC_REQUEST_LIMIT')
        connection = http.client.HTTPConnection('127.0.0.1', self._port, timeout=self._timeout)
        try:
            connection.request('POST', '/v1/forge/'+operation, body=raw,
                headers={'Host': '127.0.0.1:'+str(self._port), 'Origin': self._origin,
                         'Authorization': 'Bearer '+self._token, 'Content-Type': 'application/json'})
            response = connection.getresponse()
            data = response.read(131073)
            if len(data) > 131072: raise Fault('RPC_RESPONSE_LIMIT')
            if response.status != 200: raise Fault('RPC_REJECTED_'+str(response.status))
            return json.loads(data)
        except Fault:
            raise
        except (TimeoutError, OSError, http.client.HTTPException, ValueError) as exc:
            raise Fault('RPC_TRANSPORT_UNCONFIRMED') from exc
        finally:
            connection.close()


class P04Client:
    def __init__(self, transport, expected_binding, audit, *, isolated_dispatch=False, clock=time.monotonic):
        self._transport, self._binding, self._audit = transport, binding(expected_binding), audit
        self._isolated, self._clock = isolated_dispatch, clock
        self.state = 'NEW'

    def _call(self, operation):
        payload = dict(self._binding)
        if operation == 'status': payload.pop('receipt_sha256')
        self._audit(dict(event='rpc_request', operation=operation, binding=payload))
        start=self._clock()
        value = self._transport(operation, payload)
        if self._clock()-start>=3:
            self.state='UNCERTAIN'
            raise Fault('RPC_TIMEOUT_UNCONFIRMED')
        if not isinstance(value, dict): raise Fault('RPC_RESPONSE_SHAPE')
        if value.get('status') not in ('READY', 'RUNNING', 'PASS', 'HOLD'): raise Fault('RPC_STATUS')
        for key in self._binding:
            if not isinstance(value.get(key), str) or not hmac.compare_digest(value[key], self._binding[key]):
                self.state = 'REVOKED'
                raise Fault('RPC_SESSION_MISMATCH')
        if value.get('status') == 'PASS' and (value.get('scope') != 'READ_ONLY_DIAGNOSTIC_ONLY'
                or value.get('asset_acceptance') != 'NOT_VERIFIED'):
            raise Fault('RPC_SCOPE_MISMATCH')
        self._audit(dict(event='rpc_reply', operation=operation, result=value))
        return copy.deepcopy(value)

    def status(self):
        if self.state == 'REVOKED': raise Fault('RPC_SESSION_REVOKED')
        value = self._call('status')
        if value['status'] in ('PASS', 'HOLD') and self.state != 'NEW': self.state = 'TERMINAL'
        return value

    def inspect(self):
        # Trusted QA host policy only; no MCP parameter/flag can grant dispatch.
        if not self._isolated: raise Fault('PRODUCTION_DISPATCH_HOLD')
        if self.state != 'NEW': raise Fault('RPC_ALREADY_ATTEMPTED')
        self.state = 'UNCERTAIN'  # Missing ACK never permits redispatch.
        reply = self._call('inspect')
        self.state = 'ACTIVE' if reply['status'] == 'RUNNING' else 'TERMINAL'
        return reply

    def cancel(self):
        if not self._isolated or self.state not in ('ACTIVE', 'UNCERTAIN'):
            raise Fault('RPC_NO_OWNED_REQUEST')
        return self._call('cancel')

    def read_capability(self, operation, arguments):
        # Current P04 returns a sealed diagnostic summary, not a scene read RPC.
        # Never turn operation names into commandPort/Python or reinterpret status.
        raise Fault('INSTALLED_RPC_READ_CAPABILITY_UNAVAILABLE')
