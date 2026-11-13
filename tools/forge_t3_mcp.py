"""Small stdio MCP view for local models. The reviewed V1 client owns every actual operation."""
import hashlib
import json
from pathlib import Path
import re
import sys
import uuid

# Use exactly the V1 package installed in the selected disposable profile.
def bind(folder):
    release=folder/'profile/forge-v1/releases/1.0.0'
    sys.path.insert(0,str(release/'scripts'))
    from maya_toolkit.code_mode.v1.client import SessionClient
    from maya_toolkit.code_mode.v1.install import root_for,verify
    root=root_for(folder/'profile')
    if verify(root,json.loads((root/'active.json').read_bytes()))!=release:
        raise ValueError('EDITION')
    return SessionClient(folder)


def obj(props):
    return dict(type='object',properties=props,required=list(props),additionalProperties=False)


def tool(name,description,props):
    return dict(name=name,description=description,inputSchema=obj(props))


XY=dict(type='array',items=dict(type='number',minimum=-1000,maximum=1000),minItems=3,maxItems=3)
STR=dict(type='string')
STEPS=('create_cube','move','assign_material','validate')
TOOLS=[
    tool('health','List this client grant and the session, scene and generation.',{}),
    tool('inspect','Inspect compact scene totals and texture findings.',{}),
    tool('plan','Record your ordered modeling plan after inspecting the fixture. This only records intent.',
         dict(steps=dict(type='array',minItems=1,maxItems=4,uniqueItems=True,items={'enum':list(STEPS)}))),
    tool('preview_create','Dry-run one named cube in this fixture.',dict(name={'enum':['Forge_T3Cube']})),
    tool('preview_move','Dry-run setting an owned cube translation (Maya local XYZ).',dict(object=STR,xyz=XY)),
    tool('preview_material','Dry-run assigning the existing fixture material to an owned cube.',dict(object=STR)),
    tool('apply','Commit an original preview once. Pass the exact returned preview handle.',dict(preview=STR)),
    tool('validate','Read back the owned object and verify its material, UV and geometry.',dict(object=STR)),
    tool('status','Look up an original receipt after uncertainty. Pass its original handle.',dict(handle=STR))
]
CATALOG={t['name']:t for t in TOOLS}


class View:
    def __init__(self,client):
        self.client=client
        self.aliases=client.ledger/'t3-handles'
        self.aliases.mkdir(exist_ok=True)
        self.namespace=uuid.UUID(client.principal.client_id)

    def resolve(self,label,prefix):
        if type(label) is not str or not re.fullmatch(prefix+r'_[0-9a-f]{16}',label):
            raise ValueError('UNKNOWN_HANDLE')
        path=self.aliases/label
        if not path.is_file():
            raise ValueError('UNKNOWN_HANDLE')
        return json.loads(path.read_bytes())['id']

    def handle(self,value,prefix):
        label=prefix+'_'+hashlib.sha256(value.encode()).hexdigest()[:16]
        data=json.dumps({'id':value}).encode()
        try:
            with (self.aliases/label).open('xb') as fp:
                fp.write(data)
                fp.flush()
                import os
                os.fsync(fp.fileno())
        except FileExistsError:
            if (self.aliases/label).read_bytes()!=data:
                raise ValueError('HANDLE_CONFLICT')
        return label

    def dispatch(self,name,args):
        from maya_toolkit.code_mode.p031.reconciliation import digest
        if name not in CATALOG or type(args) is not dict or set(args)!=set(CATALOG[name]['inputSchema']['required']):
            raise ValueError('DENIED_SCHEMA')
        if name=='health':
            data=self.client.health()
            return {k:data[k] for k in ('scope','operations','held','queued','context')}
        if name=='plan':
            from maya_toolkit.code_mode.v1.install import save_new
            steps=args['steps']
            if (type(steps) is not list or not 1<=len(steps)<=4 or any(v not in STEPS for v in steps)
                    or len(set(steps))!=len(steps) or steps[-1]!='validate'):
                raise ValueError('INVALID_PLAN')
            health=self.client.health()
            if 'model.apply' not in health['operations']:
                raise ValueError('INSPECTION_GRANT_ONLY')
            ctx=health['context']
            inspected=self.aliases/'inspection'
            if not inspected.is_file() or json.loads(inspected.read_bytes())!=ctx:
                raise ValueError('INSPECT_SCENE_BEFORE_PLAN')
            path=self.aliases/'plan'
            plan=dict(steps=steps,context=ctx)
            if path.exists():
                if json.loads(path.read_bytes())!=plan:
                    raise ValueError('EXISTING_PLAN')
            else:
                save_new(path,plan)
            return dict(planned=steps,executed=False)
        if name=='status':
            rid=self.resolve(args['handle'],'receipt')
            return self.compact(self.client.observe(self.client.stored(rid)),rid)
        if name=='inspect':
            op,params='scene.inspect',dict(section='summary',offset=0,limit=1)
        elif name=='apply':
            op,params='model.apply',dict(preview=self.resolve(args['preview'],'preview'))
        elif name=='preview_create':
            if args['name']!='Forge_T3Cube':
                raise ValueError('FIXTURE_CUBE_NAME')
            op,params='model.preview',dict(kind='primitive.create',shape='cube',name=args['name'])
        else:
            obj_id=self.resolve(args['object'],'object')
            if name=='validate':
                op,params='object.validate',dict(object=obj_id)
            elif name=='preview_move':
                op,params='model.preview',dict(kind='transform.set',object=obj_id,xyz=args['xyz'])
            else:
                op,params='model.preview',dict(kind='material.assign',object=obj_id,group='fixture')
        if op=='model.preview':
            step={'primitive.create':'create_cube','transform.set':'move','material.assign':'assign_material'}[params['kind']]
            path=self.aliases/'plan'
            if not path.is_file() or step not in json.loads(path.read_bytes())['steps']:
                raise ValueError('RECORD_PLAN_FIRST')
        # A canonical edit preview can be retraced in the same revision. Apply always
        # derives its identity from the original preview only, even after the scene changes.
        if op=='model.apply':
            key='apply/'+params['preview']
        else:
            key=digest(dict(context=self.client.context().wire(),op=op,arguments=params))
        rid=str(uuid.uuid5(self.namespace,key))
        row=self.client.action(op,params,rid)
        if name=='inspect' and row['state']=='COMPLETED':
            from maya_toolkit.code_mode.v1.install import save_new
            # The exact context captured in the durable request is the one observed by this read.
            req=self.client.stored(rid)
            ctx={k:req[k] for k in ('session_id','scene_id','revision','bridge_generation','fingerprint')}
            marker=self.aliases/('inspection-'+str(uuid.uuid4()))
            save_new(marker,ctx)
            marker.replace(self.aliases/'inspection')
        return self.compact(row,rid)

    def compact(self,row,rid):
        out=dict(state=row['state'],receipt=self.handle(rid,'receipt'))
        if row['state']!='COMPLETED':
            out.update(reason=row.get('reason'),instruction='Stop. Use status on the same receipt.')
            return out
        value=row['result']
        if value.get('dry_run'):
            preview=self.handle(rid,'preview')
            out.update(preview=preview,dry_run=True,kind=value['edit']['kind'],
                       stage='PREVIEW_ONLY',changed_scene=False,
                       next_call={'name':'maya_apply','arguments':{'preview':preview}})
        elif value.get('verified'):
            observed=value['observed']
            out.update(object=self.handle(value['object'],'object'),verified=True,name=observed['name'],
                       xyz=observed['xyz'],groups=observed['groups'])
        elif 'object' in value:
            out.update({k:value[k] for k in ('name','xyz','groups','faces','vertices','assigned_faces','findings',
                                             'uv_sets','shells','unchecked')})
            out['object']=self.handle(value['object'],'object')
        else:
            out.update(value)
        return out


def serve(folder):
    view=View(bind(folder))
    while True:
        line=sys.stdin.buffer.readline(32770)
        if not line or len(line)>32768:
            return
        ident=None
        try:
            req=json.loads(line)
            if not isinstance(req,dict) or req.get('jsonrpc')!='2.0':
                raise ValueError()
            if 'id' not in req:
                continue
            ident=req['id']
            method=req.get('method')
            if method=='initialize':
                result=dict(protocolVersion='2025-06-18',serverInfo=dict(name='forge-v1-t3',version='1.0'),
                            capabilities={'tools':{}})
            elif method=='tools/list':
                result=dict(tools=TOOLS)
            elif method=='ping':
                result={}
            elif method=='tools/call':
                try:
                    params=req['params']
                    data=view.dispatch(params['name'],params['arguments'])
                    error=False
                except Exception as exc:
                    code=str(exc)
                    data=dict(error=code if re.fullmatch('[A-Z0-9_]{1,96}',code) else 'UNCONFIRMED')
                    error=True
                result=dict(isError=error,content=[dict(type='text',text=json.dumps(data,separators=(',',':')))])
            else:
                raise LookupError()
            reply=dict(jsonrpc='2.0',id=ident,result=result)
        except (ValueError,KeyError,TypeError,LookupError,RecursionError):
            reply=dict(jsonrpc='2.0',id=ident,error=dict(code=-32600,message='Invalid request'))
        sys.stdout.buffer.write(json.dumps(reply).encode()+b'\n')
        sys.stdout.buffer.flush()


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('usage: forge_t3_mcp.py SESSION')
    serve(Path(sys.argv[1]).resolve())
