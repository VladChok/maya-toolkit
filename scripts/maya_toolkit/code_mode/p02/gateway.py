"""P02 local MCP facade; no HTTP server or production registration."""
import argparse
import json
import sys
from pathlib import Path

from ..core import Fault, OPS, encoded, schema
from .audit import AuditStore
from ..mock import MockBridge
from .engine import Engine

TOOLS = [
    dict(name='forge_p02_execute', description='Finite bounded dataflow with sticky findings and opaque detail handles.',
         inputSchema={'type': 'object', 'properties': {'program': {'type': 'object'}}, 'required': ['program'], 'additionalProperties': False}),
    dict(name='forge_p02_details', description='Page exact stored results from this session and scene generation only.',
         inputSchema={'type': 'object', 'properties': {'ref': {'type': 'string'}, 'offset': {'type': 'integer', 'minimum': 0},
            'limit': {'type': 'integer', 'minimum': 1, 'maximum': 128},
            'where': {'type':'object'},
            'fields': {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 16}},
            'required': ['ref'], 'additionalProperties': False}),
    dict(name='forge_p02_schema', description='Discover read capabilities and finite reducer contracts.',
         inputSchema={'type': 'object', 'properties': {'name': {'type': 'string'}}, 'required': ['name'], 'additionalProperties': False}),
]


class Gateway:
    def __init__(self, engine, source='MOCK_NOT_MAYA'):
        self.engine, self.source = engine, source

    def handle(self, request):
        if not isinstance(request, dict) or request.get('jsonrpc') != '2.0':
            return dict(jsonrpc='2.0', id=None, error=dict(code=-32600, message='Invalid request'))
        if 'id' not in request: return None
        ident, method = request['id'], request.get('method')
        params = request.get('params', {})
        if not isinstance(params, dict):
            return dict(jsonrpc='2.0', id=ident, error=dict(code=-32602, message='Invalid params'))
        if method == 'initialize':
            result = dict(protocolVersion='2025-06-18', capabilities={'tools': {}},
                          serverInfo={'name': 'forge-code-mode-p02', 'version': '0.2.0'})
        elif method == 'ping': result = {}
        elif method == 'tools/list':
            result = dict(tools=[dict(t, description='['+self.source+'; PRODUCTION HOLD] '+t['description']) for t in TOOLS])
        elif method == 'tools/call':
            try:
                name, args = params.get('name'), params.get('arguments')
                if not isinstance(args, dict): raise Fault('ARGUMENT_SHAPE')
                if name == 'forge_p02_execute' and set(args) == {'program'}:
                    data = self.engine.execute(args['program'])
                elif name == 'forge_p02_details' and 'ref' in args and set(args) <= {'ref', 'offset', 'limit', 'fields', 'where'}:
                    data = self.engine.fetch(**args)
                elif name == 'forge_p02_schema' and set(args) == {'name'}:
                    from .schema import describe
                    data = describe(args['name'], self.engine.allowed)
                else: raise Fault('UNKNOWN_TOOL_OR_ARGUMENTS')
                result = dict(content=[dict(type='text', text=encoded(data).decode())], isError=False)
            except Exception as exc:
                code = str(exc) if isinstance(exc, Fault) else 'P02_UNCONFIRMED'
                result = dict(content=[dict(type='text', text=encoded(dict(status='ERROR', execution_complete=False, code=code)).decode())], isError=True)
        else:
            return dict(jsonrpc='2.0', id=ident, error=dict(code=-32601, message='Method not found'))
        return dict(jsonrpc='2.0', id=ident, result=result)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--audit-root', required=True)
    p.add_argument('--snapshot')
    args = p.parse_args()
    data = None
    if args.snapshot:
        path = Path(args.snapshot)
        if path.stat().st_size > 8*1024*1024: raise Fault('SNAPSHOT_LIMIT')
        data = json.loads(path.read_text(encoding='utf8'))
    audit = AuditStore(args.audit_root)
    engine = Engine(MockBridge(data), audit, identity=lambda: ('offline-session', 'fixed-snapshot'))
    gateway = Gateway(engine, source='RECORDED_NOT_LIVE' if args.snapshot else 'MOCK_NOT_MAYA')
    try:
        while True:
            line = sys.stdin.buffer.readline(32770)
            if not line: break
            if len(line) > 32768: break
            try: reply = gateway.handle(json.loads(line))
            except (ValueError, RecursionError):
                reply = dict(jsonrpc='2.0', id=None, error=dict(code=-32700, message='Parse error'))
            if reply is not None:
                sys.stdout.buffer.write(encoded(reply)+b'\n'); sys.stdout.buffer.flush()
    finally:
        engine.close(); audit.close()


if __name__ == '__main__': main()
