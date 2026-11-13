"""Minimal MCP stdio gateway, 2024-11-05 / 2025-03-26 / 2025-06-18.

Deliberately no network listener or Maya import. Trusted hosts can reuse Gateway
with their existing authenticated transport and main-thread dispatcher.
"""
import argparse
import json
import sys
from pathlib import Path

from .core import Executor, Fault, OPS, PROGRAM_SCHEMA, encoded, schema, search
from .mock import MockBridge

PROTOCOLS = ('2024-11-05', '2025-03-26', '2025-06-18')


def object_schema(properties, required):
    return dict(type='object', properties=properties, required=required, additionalProperties=False)


TOOLS = [
    dict(name='forge_search', description='Find admitted read-only operations; schemas loaded separately.',
         inputSchema=object_schema({'query': {'type': 'string', 'maxLength': 128}}, ['query'])),
    dict(name='forge_describe', description='Load one exact operation schema.',
         inputSchema=object_schema({'name': {'type': 'string', 'enum': list(OPS)}}, ['name'])),
    dict(name='forge_call', description='Read one operation; unbatched benchmark route.',
         inputSchema=object_schema({'name': {'type': 'string', 'enum': list(OPS)}}, ['name'])),
    dict(name='forge_execute', description='Run a finite read-only dataflow program; only final JSON is returned.',
         inputSchema=object_schema({'program': PROGRAM_SCHEMA}, ['program'])),
]


class Gateway:
    def __init__(self, executor, source='INJECTED_BRIDGE_UNVERIFIED'):
        self.executor = executor
        self.source = source

    def handle(self, message):
        if not isinstance(message, dict) or message.get('jsonrpc') != '2.0':
            return dict(jsonrpc='2.0', id=None, error=dict(code=-32600, message='Invalid request'))
        ident, method = message.get('id'), message.get('method')
        if 'id' not in message:
            return None  # notifications, including initialized/cancelled, carry no work
        try:
            params = message.get('params', {})
            if not isinstance(params, dict):
                raise Fault('PARAMS_SHAPE')
            if method == 'initialize':
                requested = params.get('protocolVersion')
                result = dict(protocolVersion=requested if requested in PROTOCOLS else PROTOCOLS[-1],
                              capabilities={'tools': {'listChanged': False}},
                              serverInfo={'name': 'forge-code-mode-p01', 'version': '0.1.0'})
            elif method == 'ping':
                result = {}
            elif method == 'tools/list':
                result = dict(tools=[dict(tool, description='['+self.source+'; PRODUCTION HOLD] '+tool['description'],
                    annotations=dict(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False))
                    for tool in TOOLS])
            elif method == 'tools/call':
                name, args = params.get('name'), params.get('arguments', {})
                required = 'program' if name == 'forge_execute' else 'query' if name == 'forge_search' else 'name'
                if not isinstance(args, dict) or set(args) != {required}:
                    raise Fault('ARGUMENT_SHAPE')
                try:
                    if name == 'forge_execute':
                        data = self.executor.execute(args['program'])
                    elif name == 'forge_search':
                        data = search(args['query'])
                    elif name == 'forge_describe':
                        data = schema(args['name'])
                    elif name == 'forge_call':
                        # Reuse the same budgets/audit path, without a second capability route.
                        op = args['name']
                        schema(op)
                        from .single import single
                        data = single(self.executor, op)
                    else:
                        raise Fault('UNKNOWN_TOOL')
                    result = dict(content=[dict(type='text', text=encoded(data).decode())], isError=False)
                except Exception as exc:
                    code = str(exc) if isinstance(exc, Fault) else 'BRIDGE_FAILED'
                    result = dict(content=[dict(type='text', text=encoded(dict(status='ERROR', code=code,
                                  complete=False)).decode())], isError=True)
            else:
                return dict(jsonrpc='2.0', id=ident, error=dict(code=-32601, message='Method not found'))
            return dict(jsonrpc='2.0', id=ident, result=result)
        except (Fault, TypeError, KeyError) as exc:
            return dict(jsonrpc='2.0', id=ident, error=dict(code=-32602, message='Invalid params'))


class Audit:
    def __init__(self, path, max_bytes=64*1024*1024):
        # Operator-selected path only, never supplied by an MCP message.
        self.file = Path(path).open('xb')
        self.max_bytes, self.used = max_bytes, 0

    def __call__(self, value):
        raw = encoded(value) + b'\n'
        if self.used + len(raw) > self.max_bytes:
            raise Fault('AUDIT_LIMIT')
        self.file.write(raw)
        self.file.flush()
        self.used += len(raw)

    def close(self):
        self.file.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--audit', required=True)
    parser.add_argument('--snapshot', help='Operator-selected recorded operation results; NOT a live Maya connection')
    args = parser.parse_args()
    data = None
    if args.snapshot:
        path = Path(args.snapshot)
        if path.stat().st_size > 8*1024*1024:
            raise Fault('SNAPSHOT_LIMIT')
        data = json.loads(path.read_text(encoding='utf8'))
    audit = Audit(args.audit)
    gateway = Gateway(Executor(MockBridge(data), audit),
                      source='RECORDED_SNAPSHOT_NOT_LIVE' if args.snapshot else 'MOCK_NOT_MAYA')
    try:
        while True:
            line = sys.stdin.buffer.readline(16386)
            if not line:
                break
            if len(line) > 16384:
                # Terminate this stdio session: never parse a suffix of an oversized request.
                break
            try:
                reply = gateway.handle(json.loads(line))
            except (ValueError, RecursionError):
                reply = dict(jsonrpc='2.0', id=None, error=dict(code=-32700, message='Parse error'))
            if reply is not None:
                sys.stdout.buffer.write(encoded(reply) + b'\n')
                sys.stdout.buffer.flush()
    finally:
        audit.close()


if __name__ == '__main__':
    main()
