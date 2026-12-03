"""Local MCP entry point. Connection details come exclusively from the selected owner session."""
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p031.reconciliation import canonical, identifier
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.v1.client import SessionClient
from maya_toolkit.code_mode.v1.contract import API, GROUPS, KINDS, SECTIONS, fields
from maya_toolkit.code_mode.v1.plans import ScenePlans

UID = {'type':'string','format':'uuid'}
def obj(props):
    return dict(type='object',properties=props,required=list(props),additionalProperties=False)


def tool(name, description, properties):
    return dict(name='forge_'+name,description=description,inputSchema=obj(properties))


def edit_schema(kind):
    props = {'kind':{'const':kind}}
    if kind != 'primitive.create':
        props['object'] = UID
    if kind in ('primitive.create','object.rename'):
        props['name'] = {'type':'string','pattern':'^Forge_[A-Za-z][A-Za-z0-9_]{0,39}$'}
    if kind == 'primitive.create':
        props['shape'] = {'enum':['cube','plane']}
    if kind == 'material.assign':
        props['group'] = {'enum':list(GROUPS)}
    if kind in ('transform.set','uv.translate'):
        key,n,bound = ('xyz',3,1000) if kind == 'transform.set' else ('duv',2,1)
        props[key] = dict(type='array',minItems=n,maxItems=n,items=dict(type='number',minimum=-bound,maximum=bound))
    return obj(props)


TOOLS = [
    tool('plan','Run the P02 read/filter/select/aggregate/compare language on live named sections.',
         dict(program={'type':'object'})),
    tool('details','Page a result retained by a plan in the same scene revision.',
         dict(ref={'type':'string'},offset=dict(type='integer',minimum=0),limit=dict(type='integer',minimum=1,maximum=16))),
    tool('health','Inspect the current grant, binding, queue and hold state.',{}),
    tool('inspect','Read compact totals or an exact page from a named scene inspection.',dict(
        request_id=UID, section={'enum':['summary',*SECTIONS]},offset=dict(type='integer',minimum=0,maximum=4096),
        limit=dict(type='integer',minimum=1,maximum=16))),
    tool('validate','Validate geometry, UV and expected material of an owned mesh.',dict(request_id=UID,object=UID)),
    tool('preview','Dry-run a typed modeling operation on an owned fixture.',dict(request_id=UID,
         edit={'oneOf':[edit_schema(k) for k in KINDS]})),
    tool('apply','Consume a verified preview once, bound to its scene fingerprint.',dict(request_id=UID, preview=UID)),
    tool('status','Reconcile a recorded intent without submitting it again.',dict(request_id=UID)),
    tool('cancel','Cancel a queued request or inspect the running cancellation receipt.',dict(request_id=UID)),
    tool('disconnect','Revoke this client and release its grant.',{}),
]
DEFINITIONS = {t['name']:t for t in TOOLS}


def call(client, name, args, plans=None):
    if name not in DEFINITIONS:
        raise Denied('CAPABILITY')
    fields(args, DEFINITIONS[name]['inputSchema']['required'])
    if name == 'forge_plan':
        return plans.execute(args['program'])
    if name == 'forge_details':
        if type(args['limit']) is not int or not 1 <= args['limit'] <= 16:
            raise Denied('PAGE_BOUNDS')
        return plans.details(args)
    if name == 'forge_health':
        return client.health()
    if name == 'forge_disconnect':
        return client.wire('disconnect',{})
    rid = identifier(args['request_id'])
    if name == 'forge_status':
        return client.observe(client.stored(rid))
    if name == 'forge_cancel':
        row = client.receipt('cancel',client.stored(rid))
        return {k:row[k] for k in ('request_id','state','reason')}
    op = {'forge_inspect':'scene.inspect','forge_validate':'object.validate','forge_preview':'model.preview',
          'forge_apply':'model.apply'}[name]
    payload = args['edit'] if name == 'forge_preview' else {k:v for k,v in args.items() if k != 'request_id'}
    return client.action(op,payload,rid)


def serve(folder):
    client = SessionClient(folder)
    plans = ScenePlans(client)
    try:
        messages(client, plans)
    finally:
        plans.close()


def messages(client, plans, *, definitions=None):
    offered=DEFINITIONS if definitions is None else definitions
    while True:
        line = sys.stdin.buffer.readline(32770)
        if not line or len(line) > 32768:
            return
        rid = None
        try:
            req = json.loads(line)
            if not isinstance(req,dict) or req.get('jsonrpc') != '2.0':
                raise ValueError()
            if 'id' not in req:
                continue
            rid, method = req['id'], req.get('method')
            if method == 'initialize':
                data = dict(serverInfo=dict(name='forge-v1',version='1.0.0'), protocolVersion='2025-06-18',
                            capabilities={'tools':{}})
            elif method == 'ping':
                data = {}
            elif method == 'tools/list':
                data = dict(tools=list(offered.values()))
            elif method == 'tools/call':
                try:
                    params = req['params']
                    if params['name'] not in offered:
                        raise Denied('CAPABILITY')
                    value = call(client, params['name'],params['arguments'],plans)
                    data = dict(isError=False,content=[dict(type='text',text=canonical(value).decode())])
                except Exception as exc:
                    code = str(exc) if isinstance(exc,(Fault,Denied)) and re.fullmatch('[A-Z0-9_]{1,96}',str(exc)) else 'UNCONFIRMED'
                    data = dict(isError=True,content=[dict(type='text',text=canonical(dict(error=code)).decode())])
            else:
                raise LookupError()
            reply = dict(jsonrpc='2.0',id=rid,result=data)
        except (ValueError,KeyError,TypeError,LookupError,RecursionError) as exc:
            reply = dict(jsonrpc='2.0',id=rid,error=dict(code=-32601 if type(exc) is LookupError else -32600,
                                                        message='Invalid method or message'))
        sys.stdout.buffer.write(canonical(reply)+b'\n')
        sys.stdout.buffer.flush()


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[2] != 'serve':
        raise SystemExit('usage: mcp.py SESSION_DIRECTORY serve')
    serve(Path(sys.argv[1]))
