"""Small stdio MCP view for local models. The reviewed V1 client owns every actual operation."""
import hashlib
import json
from pathlib import Path
import re
import sys
import uuid
from contextlib import contextmanager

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
EXTENDED_STEPS=(*STEPS,'create_plane','rename','translate_uv')
FIXTURE_NAME=dict(type='string',pattern='^Forge_[A-Za-z][A-Za-z0-9_]{0,39}$')
UV=dict(type='array',items=dict(type='number',minimum=-1,maximum=1),minItems=2,maxItems=2)
EXTENDED=dict(CATALOG)
EXTENDED.update({t['name']:t for t in (
    tool('plan','Record the distinct actions needed in your plan. Put validate last. A step can cover several objects.',
         dict(steps=dict(type='array',minItems=1,maxItems=len(EXTENDED_STEPS),uniqueItems=True,
                         items={'enum':list(EXTENDED_STEPS)}))),
    tool('preview_create','Preview one named primitive. The required shape selects cube or plane.',
         dict(name=FIXTURE_NAME,shape={'enum':['cube','plane']})),
    tool('preview_rename','Preview renaming an owned primitive. Its object handle stays the same.',
         dict(object=STR,name=FIXTURE_NAME)),
    tool('preview_uv','Preview a relative map1 UV change. duv is [U,V].',dict(object=STR,duv=UV)),
    tool('preview_move','Preview an absolute XYZ translation of an owned primitive.',dict(object=STR,xyz=XY)),
    tool('preview_material','Preview assignment of the existing test material to every face.',dict(object=STR)),
    tool('validate','Read position, face count, material coverage, UV bounds and findings for one owned object.',dict(object=STR)),
)})


@contextmanager
def editing_slot(aliases):
    """Serialize the per-principal pending-preview marker across reconnecting stdio processes."""
    if sys.platform!='win32':
        import fcntl
    else:
        import msvcrt
    with (aliases/'editing.lock').open('a+b') as fp:
        fp.seek(0)
        try:
            if sys.platform=='win32':
                msvcrt.locking(fp.fileno(),msvcrt.LK_NBLCK,1)
            else:
                fcntl.flock(fp,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            raise ValueError('EDIT_SLOT_BUSY') from None
        try:
            yield
        finally:
            if sys.platform=='win32':
                fp.seek(0)
                msvcrt.locking(fp.fileno(),msvcrt.LK_UNLCK,1)
            else:
                fcntl.flock(fp,fcntl.LOCK_UN)


class View:
    def __init__(self,client,extended=False):
        self.client=client
        self.extended=extended
        self.catalog=EXTENDED if extended else CATALOG
        self.steps=EXTENDED_STEPS if extended else STEPS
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
        if self.extended and name in self.catalog and (name.startswith('preview_') or name=='apply'):
            with editing_slot(self.aliases):
                return self._dispatch(name,args)
        return self._dispatch(name,args)

    def _dispatch(self,name,args):
        from maya_toolkit.code_mode.p031.reconciliation import digest
        if name not in self.catalog or type(args) is not dict or set(args)!=set(self.catalog[name]['inputSchema']['required']):
            raise ValueError('DENIED_SCHEMA')
        if self.extended and (self.aliases/'verify-only').is_file() and name not in ('validate','status'):
            raise ValueError('VERIFICATION_ONLY')
        if name=='health':
            data=self.client.health()
            if self.extended:
                from maya_toolkit.code_mode.v1.install import save_new
                marker=self.aliases/'health-confirmed'
                if not marker.exists():
                    save_new(marker,{k:data['context'][k] for k in ('session_id','scene_id','bridge_generation')})
            return {k:data[k] for k in ('scope','operations','held','queued','context')}
        if name=='plan':
            from maya_toolkit.code_mode.v1.install import save_new
            steps=args['steps']
            if (type(steps) is not list or not 1<=len(steps)<=len(self.steps) or any(v not in self.steps for v in steps)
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
            if self.extended and not (self.aliases/'health-confirmed').is_file():
                raise ValueError('CALL_HEALTH_FIRST')
            op,params='scene.inspect',dict(section='summary',offset=0,limit=1)
        elif name=='apply':
            op,params='model.apply',dict(preview=self.resolve(args['preview'],'preview'))
        elif name=='preview_create':
            if not self.extended and args['name']!='Forge_T3Cube':
                raise ValueError('FIXTURE_CUBE_NAME')
            op,params='model.preview',dict(kind='primitive.create',shape=args['shape'] if self.extended else 'cube',name=args['name'])
        else:
            obj_id=self.resolve(args['object'],'object')
            if name=='validate':
                op,params='object.validate',dict(object=obj_id)
            elif name=='preview_move':
                op,params='model.preview',dict(kind='transform.set',object=obj_id,xyz=args['xyz'])
            elif name=='preview_rename':
                op,params='model.preview',dict(kind='object.rename',object=obj_id,name=args['name'])
            elif name=='preview_uv':
                op,params='model.preview',dict(kind='uv.translate',object=obj_id,duv=args['duv'])
            else:
                op,params='model.preview',dict(kind='material.assign',object=obj_id,group='fixture')
        if op=='model.preview':
            step={'primitive.create':'create_'+params.get('shape',''), 'transform.set':'move',
                  'material.assign':'assign_material','object.rename':'rename','uv.translate':'translate_uv'}[params['kind']]
            path=self.aliases/'plan'
            if not path.is_file() or step not in json.loads(path.read_bytes())['steps']:
                raise ValueError('RECORD_PLAN_FIRST')
            pending=self.aliases/'pending-preview'
            if self.extended and pending.is_file():
                original=json.loads(pending.read_bytes())
                if original['edit']!=params:
                    return dict(state='WAITING_FOR_APPLY',stage='PREVIEW_NOT_ADMITTED',changed_scene=False,
                                instruction='Finish the preceding preview before requesting this edit again.',
                                pending_preview=original['handle'])
        # A canonical edit preview can be retraced in the same revision. Apply always
        # derives its identity from the original preview only, even after the scene changes.
        if op=='model.apply':
            key='apply/'+params['preview']
        else:
            key=digest(dict(context=self.client.context().wire(),op=op,arguments=params))
        rid=str(uuid.uuid5(self.namespace,key))
        row=self.client.action(op,params,rid)
        if self.extended and row['state']=='COMPLETED' and op in ('model.preview','model.apply'):
            from maya_toolkit.code_mode.v1.install import save_new
            pending=self.aliases/'pending-preview'
            if op=='model.preview' and not pending.exists():
                save_new(pending,dict(edit=params,handle=self.handle(rid,'preview'),rid=rid))
            if op=='model.apply' and pending.is_file() and json.loads(pending.read_bytes())['rid']==params['preview']:
                pending.unlink()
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
            if self.extended and value['edit']['kind']=='primitive.create':
                out.update(shape=value['edit']['shape'],name=value['edit']['name'])
        elif value.get('verified'):
            observed=value['observed']
            out.update(object=self.handle(value['object'],'object'),verified=True,name=observed['name'],
                       xyz=observed['xyz'],groups=observed['groups'])
            if self.extended:
                out['uv_bounds']=observed['uv_bounds']
                out.update(readback='APPLY_ACK',validation_pending=True,
                           instruction='If this object is at the requested final state, call maya_validate on its handle before answering. Otherwise continue the requested edits.',
                           validation_call=dict(name='maya_validate',arguments=dict(object=out['object'])))
        elif 'object' in value:
            out.update({k:value[k] for k in ('name','xyz','groups','faces','vertices','assigned_faces','findings',
                                             'uv_sets','shells','unchecked')})
            out['object']=self.handle(value['object'],'object')
            if self.extended:
                out.update(uv_bounds=value['uv_bounds'],uv_count=value['uv_count'],readback='INDEPENDENT_VALIDATION')
        else:
            out.update(value)
        return out


def serve(folder,extended=False):
    view=View(bind(folder),extended)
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
                result=dict(tools=list(view.catalog.values()))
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
                    if view.extended:
                        instructions={'CALL_HEALTH_FIRST':'Call maya_health with {} now, then maya_inspect.',
                                      'INSPECT_SCENE_BEFORE_PLAN':'Call maya_health, then maya_inspect before recording your plan.',
                                      'RECORD_PLAN_FIRST':'Call maya_plan with the steps required by the user before previewing.',
                                      'HOLD_PREVIEW_BASELINE_CHANGED':'The host rejected this stale preview before admission. If the edit is still requested, make a fresh preview for this one object and apply immediately.',
                                      'EDIT_SLOT_BUSY':'Another edit request from this client owns the slot. Wait for that receipt before continuing.',
                                      'UNKNOWN_HANDLE':'Use the exact object or preview handle returned by a previous successful call.'}
                        if code in instructions:
                            data['instruction']=instructions[code]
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
    if len(sys.argv)!=2 and not (len(sys.argv)==3 and sys.argv[2]=='--stability'):
        raise SystemExit('usage: forge_t3_mcp.py SESSION [--stability]')
    serve(Path(sys.argv[1]).resolve(),len(sys.argv)==3)
