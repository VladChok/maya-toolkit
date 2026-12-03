"""Session-bound operator commands for the installed P02 integration release."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'scripts')]

from forge_installation import PROFILE, check, edition, identity, lifecycle, plain, read, session_dir, write
from forge_client_builds import OLLAMA_VERSIONS, builds, inspect_build
from forge_owner import MAYA, check_install, check_runtime, recover_owner_session
from forge_process_witness import Process, process_table
from forge_t3 import capabilities
from maya_toolkit.code_mode.v1.client import SessionClient
from maya_toolkit.code_mode.v1.operator import submit

CLIENTS={'codex':('codex',),'claude':('claude','ollama'),'t3':('t3','t3_server','opencode','ollama'),'local':('ollama',)}
READ_TOOLS=('forge_health','forge_inspect','forge_status')


def proc_id(pid):
    p=Process(pid)
    try:
        return p.identity()
    finally:
        p.close()


def live(ident):
    # Access denied is ambiguous and propagates as HOLD. An absent or reused PID is gone.
    if not ident or ident['pid'] not in process_table():
        return False
    return proc_id(ident['pid'])==ident


def preflight(client):
    names=CLIENTS[client] if client else tuple(builds(PROFILE))
    pins=builds(PROFILE)
    checks={n:inspect_build(*pins[n]) for n in names}
    check(all(v['status']=='MATCH' for v in checks.values()),'CLIENT_BINARY_DRIFT_REQUALIFY')
    result=dict(profile=PROFILE,components=checks,runtime=check_runtime(HERE.parent))
    if 'ollama' in names:
        model=capabilities()
        check(model['version']==OLLAMA_VERSIONS[PROFILE],'LOCAL_SERVICE_DRIFT_REQUALIFY')
        result['model']=model
    return result


def view(folder):
    meta=read(folder/'session.json')
    native=plain(folder/'native')
    result=folder/'result.json'
    if result.is_file():
        return read(result)
    if (native/'launcher-hold.json').is_file():
        return dict(state='HOLD',details=read(native/'launcher-hold.json'),escalation='Preserve logs and supervise natural exit.')
    if not live(meta.get('controller')):
        return dict(state='HOLD',reason='CONTROLLER_NOT_CONFIRMED',escalation='Inspect logs and use offline recovery.')
    if (folder/'operation.json').is_file():
        op=read(folder/'operation.json')
        if op['state'] in ('PENDING','UNKNOWN'):
            return dict(state='HOLD',operation=op,reason='OPERATOR_ACK_UNCONFIRMED')
    if not (native/'p02-ready.json').is_file():
        return dict(state='STARTING')
    host=read(native/'host-identity.json')
    ready=read(native/'p02-ready.json')
    if (native/'ui-result.json').exists():
        ui=read(native/'ui-result.json')
        return dict(state='STOPPING' if ui['status']=='PASS' else 'HOLD',host=host,reason=ui.get('error'))
    check(ready['pid']==host['pid'] and ready['scope']=='scene.inspect' and live(host) and read(native/'GO.json')=={'child_pid':host['pid']} and
          read(native/'p04-port.json')['pid']==host['pid'],'HOST_IDENTITY_UNCONFIRMED')
    grant=plain(native/'codex-grant.private')
    if grant.is_file():
        principal=read(grant)['principal']['client_id']
        binding=read(folder/'grant.json')
        check(binding['id']==principal,'GRANT_BINDING_CHANGED')
        result=dict(state='READ_ONLY',host=host,client=binding['client'],grant=principal)
        window=native/'read-window.json'
        if window.exists():
            timing=read(window)
            check(timing['client']==principal,'GRANT_WINDOW_CHANGED')
            result['expires_at']=timing['expires_at']
        return result
    return dict(state='DISCONNECTED',host=host,native_session=ready['session_id'])


def launch(root,target,args):
    check(args.stage is not None,'PRIVATE_STAGE_REQUIRED')
    stage=plain(args.stage)
    check(stage.is_dir() and not stage.is_relative_to(MAYA) and not MAYA.is_relative_to(stage),
          'PRIVATE_MAYA_COPY_REQUIRED')
    sid=str(uuid.uuid4())
    folder=session_dir(root,sid)
    with lifecycle(root):
        check(read(root/'state.json')['active']==target,'EDITION_CHANGED')
        peers=[]
        if args.peer:
            peer=session_dir(root,args.peer)
            check(read(peer/'session.json')['layout']==identity(root)['id'],'WRONG_PEER_LAYOUT')
            state=view(peer)
            check(state['state']=='DISCONNECTED','SEPARATE_DISCONNECTED_PEER_REQUIRED')
            peers.append(state['host'])
        pids={p for p,(_,name) in process_table().items() if name.casefold()=='maya.exe'}
        check(pids=={p['pid'] for p in peers},'UNAPPROVED_MAYA_OPEN')
        for entry in (root/'sessions').iterdir():
            if args.peer!=entry.name:
                check(view(entry)['state'] in ('CLOSED','RECOVERED'),'ANOTHER_SESSION_ACTIVE_OR_HELD')
        folder.mkdir()
        meta=dict(layout=identity(root)['id'],id=sid,edition=target,stage=str(stage),peers=peers,controller=None)
        write(folder/'session.json',meta)
        with (folder/'controller.log').open('xb') as log:
            process=subprocess.Popen([sys.executable,'-I','-B',str(HERE/'forge_p02_session.py'),str(root),sid],
                                     stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=subprocess.DETACHED_PROCESS)
        meta['controller']=proc_id(process.pid)
        write(folder/'session.json',meta)
    return dict(session=sid,state='STARTING',edition=target,controller=meta['controller'])


def control(root,folder,action,client):
    with lifecycle(root):
        state=view(folder)
        if action=='grant-read':
            check(client in CLIENTS and state['state']=='DISCONNECTED','DISCONNECTED_SESSION_AND_CLIENT_REQUIRED')
            preflight(client)
        else:
            check(state['state'] in ('READ_ONLY','DISCONNECTED'),'OPERATOR_REVIEW_REQUIRED')
        intent=dict(action=action,state='PENDING')
        write(folder/'operation.json',intent)
        cmd='grant-inspect' if action=='grant-read' else action
        ack=submit(folder/'native',cmd)
        if ack['state']=='DONE' and action=='grant-read':
            bound=SessionClient(folder/'native')
            check(bound.available() and bound.health()['operations']==['scene.inspect'],'READ_BINDING_UNCONFIRMED')
            write(folder/'grant.json',dict(id=bound.principal.client_id,client=client))
        write(folder/'operation.json',dict(action=action,**ack))
        check(ack['state']=='DONE','OPERATOR_ACK_UNCONFIRMED')
        return ack


def bound_client(folder, client, grant=None):
    state=view(folder)
    check(state['state']=='READ_ONLY' and state['client']==client and (grant is None or state['grant']==grant),
          'READ_GRANT_REQUIRED')
    conn=SessionClient(folder/'native')
    check(conn.principal.client_id==state['grant'] and conn.available() and conn.principal.session_id==
          read(folder/'native/p02-ready.json')['session_id'] and conn.health()['operations']==['scene.inspect'],'READ_BINDING_UNCONFIRMED')
    return conn


def client_config(root,folder,client,grant):
    entry=[sys.executable,'-I','-B',str(root/'forge_installation.py'),'--root',str(root),'connect',
           '--session',folder.name,'--client',client,'--grant',grant]
    spec=dict(command=entry[0],args=entry[1:])
    # Operator copies the fragment into an isolated client configuration. No global profile is edited.
    if client=='codex':
        return dict(format='toml',text='[mcp_servers.forge]\ncommand = '+json.dumps(entry[0])+'\nargs = '+json.dumps(entry[1:])+'\n')
    if client=='t3':
        return dict(format='opencode.jsonc',config={'mcp':{'servers':{'forge':{'type':'local','command':entry,'codemode':False}}}})
    return dict(format='stdio-mcp-json',config={'mcpServers':{'forge':spec}})


def seal_recovery(folder,report):
    write(folder/'recovery.json',report)
    previous=read(folder/'result.json') if (folder/'result.json').exists() else None
    if report['state']=='RECOVERED' and (previous or {}).get('state')!='RECOVERED':
        write(folder/'result.json',dict(state='RECOVERED',previous=previous))
    return report


def operate(root,target,args):
    action=args.action
    if action=='preflight': return preflight(args.client)
    if action=='start': return launch(root,target,args)
    check(args.session,'EXPLICIT_SESSION_REQUIRED')
    folder=session_dir(root,args.session)
    if action=='logs':
        return dict(session=args.session,controller=str(folder/'controller.log'),processes=str(folder/'native/process-witness.jsonl'),
                    host=str(folder/'native/ui-events.jsonl'),receipts=str(folder/'native/request-audit.jsonl'))
    if action=='status':
        return dict(session=args.session,edition=target,**view(folder))
    if action in ('grant-read','revoke','stop'):
        return control(root,folder,action,args.client)
    if action=='recover':
        with lifecycle(root):
            meta=read(folder/'session.json')
            native=folder/'native'
            check(not live(meta['controller']),'CONTROLLER_STILL_LIVE')
            if (folder/'recovery.json').is_file():
                return seal_recovery(folder,read(folder/'recovery.json'))
            if not (native/'GO.json').exists() and not (native/'host-identity.json').exists():
                witness=native/'process-witness.jsonl'
                if witness.exists():
                    check(not any(json.loads(line)['event']=='before_worker_go' for line in witness.read_bytes().splitlines()),
                          'HOST_START_UNCONFIRMED')
                return seal_recovery(folder,dict(state='RECOVERED',reason='NO_WORKER_GO',replay_count=0))
            check((native/'host-identity.json').is_file() and not live(read(native/'host-identity.json')),'HOST_EXIT_UNCONFIRMED')
            result=recover_owner_session(native)
            known=(native/'launch.json').exists() and read(native/'launch.json')['status']=='PASS'
            state='RECOVERED' if known and not result.get('unknown') and not result.get('held') else 'HOLD'
            return seal_recovery(folder,dict(state=state,proof=result,replay_count=0))
    check(args.client in CLIENTS,'CLIENT_REQUIRED')
    conn=bound_client(folder,args.client,args.grant)
    if action=='config':
        preflight(args.client)
        return client_config(root,folder,args.client,conn.principal.client_id)
    if action=='connect':
        check(args.grant==conn.principal.client_id,'CONFIG_GRANT_REQUIRED')
        preflight(args.client)
        from maya_toolkit.code_mode.v1.mcp import DEFINITIONS,messages
        messages(conn,None,definitions={n:DEFINITIONS[n] for n in READ_TOOLS})
        return None
    if action=='inspect':
        check(args.request and str(uuid.UUID(args.request))==args.request,'REQUEST_ID_REQUIRED')
        # A stored ID is only observed through receipt. Never resubmit on UNKNOWN.
        check(not (conn.ledger/args.request).exists(),'USE_RECEIPT_FOR_EXISTING_ID')
        return conn.action('scene.inspect',dict(section='summary',offset=0,limit=1),args.request)
    check(action=='receipt' and args.request,'REQUEST_ID_REQUIRED')
    return conn.observe(conn.stored(args.request))


def controller(root,sid):
    from code_mode_p032b_run import run
    from forge_p02_supervision import Supervision
    folder=session_dir(root,sid)
    acknowledged=False
    try:
        me=proc_id(os.getpid())
        deadline=time.monotonic()+10
        while True:
            meta=read(folder/'session.json')
            if meta['controller']==me: break
            check(time.monotonic()<deadline,'START_NOT_ACKNOWLEDGED')
            time.sleep(.05)
        acknowledged=True
        check(meta['id']==sid and identity(root)['id']==meta['layout'] and
              edition(root,meta['edition'])==HERE.parent,'CONTROLLER_BINDING')
        native=folder/'native'
        stage=plain(meta['stage'])
        bridge=Path.home()/'Documents/maya/2026/scripts'
        companion=Path(os.environ['LOCALAPPDATA'])/'MeshScout/forge-p04/p04'
        check_runtime(HERE.parent)
        check_install(stage,bridge,companion)
        if meta.get('layout') and identity(root)['scope']=='OWNED_DISPOSABLE_PILOT':
            write(root/'settings/private-stage.json',dict(path=str(stage)))
        policy=Supervision(native,me,meta['peers'])
        rc=run(stage,native,bridge,'v1-session',companion,supervision=policy)
        record=dict(state='CLOSED' if rc==0 else 'HOLD',launch=read(native/'launch.json'))
    except Exception as exc:
        record=dict(state='HOLD',reason=str(exc))
    if not acknowledged:
        return 2
    write(folder/'result.json',record)
    return 0 if record['state']=='CLOSED' else 2


if __name__=='__main__':
    sys.exit(controller(plain(sys.argv[1]),sys.argv[2]))
