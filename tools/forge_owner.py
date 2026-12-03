"""Owner entry point for the reviewed V1 in a fresh private Windows Maya fixture."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import sys
import time
import uuid

TOOLS=Path(__file__).resolve().parent
ROOT=TOOLS.parent
sys.path[:0]=[str(TOOLS),str(ROOT/'scripts')]
from code_mode_p032b_run import BRIDGE_PINS,run
from code_mode_p032b_stage import MAYA,PINS,prepare,validate,sha
from maya_toolkit.code_mode.p033.service import P04_PINS
from maya_toolkit.code_mode.v1.install import exclusive, plain, root_for, save_new
from maya_toolkit.code_mode.v1.operator import submit
from forge_owner_acceptance import accept,check_closure,wait_file
from forge_t3 import PROMPT, capabilities, run as t3_test
from forge_client_builds import BASELINE, PROFILES, OLLAMA_VERSIONS, builds, inspect_profile
from forge_t3_cases import PROMPTS

BASE='054721b6c4a20f3663315f78d25ec3d9f25cea3a'
BASE_RUNTIME_SHA='a5f816ec3a2779dfc2456e13dde07934677cac382f67bf1caa7d30a81df6a13e'
WORK=Path(os.environ.get('USERPROFILE',''))/'Documents/Codex/forge-v1-owner'


def find_stage(work,override):
    if override:
        return plain(override)
    if os.environ.get('FORGE_MAYA_STAGE'):
        return plain(os.environ['FORGE_MAYA_STAGE'])
    previous=ROOT.parent/'p032b/private-maya-v2'
    if previous.is_dir():
        return plain(previous)
    stage=work/'private-maya'
    if not stage.exists():
        prepare(stage)
    return stage


def runtime_digest(root):
    package=root/'scripts/maya_toolkit/code_mode'
    paths=[p for p in package.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc']
    paths.extend(root/'scripts/maya_toolkit'/n for n in ('__init__.py','asset_paths.py'))
    # These Git text files may be checked out with CRLF on Windows. The vendor
    # process-tree module and all installed Maya payloads retain exact byte pins.
    normalized_launchers={'code_mode_p032_ui_qa.py','code_mode_p032a_launch.py','code_mode_p032b_stage.py',
                          'code_mode_p032b_probe.py','code_mode_p032b_site.py','code_mode_p032b_run.py',
                          'forge_process_witness.py'}
    paths.extend(root/'tools'/n for n in normalized_launchers)
    paths.append(root/'tools/code_mode_vendor/process_tree.py')
    hashes={}
    for p in paths:
        raw=plain(p).read_bytes()
        if p.parent==root/'tools' and p.name in normalized_launchers:
            raw=raw.replace(b'\r\n',b'\n')
        hashes[p.relative_to(root).as_posix()]=hashlib.sha256(raw).hexdigest()
    return hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def check_runtime(root):
    actual=runtime_digest(root)
    if actual!=BASE_RUNTIME_SHA:
        raise RuntimeError('Client requalification runtime differs from pinned candidate')
    return actual


def check_install(stage,bridge,companion):
    validate(stage)
    pins={}
    for folder,mapping in ((MAYA,PINS),(bridge,BRIDGE_PINS),(companion,P04_PINS)):
        for name,expected in mapping.items():
            actual=sha(folder/name)
            if actual!=expected:
                raise RuntimeError('Installed component changed: '+name)
            pins[name]=actual
    return pins


def configure_codex(folder):
    home=folder/'owner-codex-home'
    home.mkdir()
    mcp=folder/'profile/forge-v1/releases/1.0.0/scripts/maya_toolkit/code_mode/v1/mcp.py'
    settings=('[mcp_servers.forge_v1]\ncommand = '+json.dumps(sys.executable)+'\nargs = '+
              json.dumps(['-I','-B',str(mcp),str(folder),'serve'])+'\nstartup_timeout_sec = 30\ntool_timeout_sec = 30\n')
    (home/'config.toml').write_text(settings,encoding='utf8')


def recover_owner_session(folder):
    from maya_toolkit.code_mode.v1.recovery import inspect_offline
    if (folder/'request-audit.jsonl').is_file():
        return inspect_offline(folder)
    # V1 creates the data file only at first admission. Revoke offline even when
    # the ledger is absent. Never reconstruct a receipt or infer an execution result.
    from maya_toolkit.code_mode.p036.identity import ClientDirectory
    with exclusive(folder/'profile'):
        if not (folder/'request-audit.jsonl.lease').is_file() or not (folder/'client-authority.sqlite').is_file():
            raise RuntimeError('EXISTING_SESSION_REQUIRED')
        directory=ClientDirectory(folder)
        try:
            directory.revoke_all()
        finally:
            directory.close()
        (folder/'codex-grant.private').unlink(missing_ok=True)
        return dict(clients='REVOKED',ledger='ABSENT',outcome='UNCONFIRMED',recovery_dispatches=0,held=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',nargs='?',default='start',
                   choices=('preflight','start','accept','t3','t3-test','claude-check','grant-model','revoke','stop','recover','info'))
    p.add_argument('--session',type=Path,help='Specific session, or destination for a new start')
    p.add_argument('--root',type=Path,default=WORK)
    p.add_argument('--stage',type=Path)
    p.add_argument('--qa-viewport',action='store_true',help='Consume wheel events in the disposable automated QA viewport.')
    p.add_argument('--client-profile', choices=PROFILES, default=BASELINE,
                   help='Installed binary pins for preflight, accept, t3, t3-test or grant-model.')
    p.add_argument('--scenario',choices=tuple(PROMPTS),help='Run one expanded local T3 acceptance case, A through E.')
    args=p.parse_args()
    if args.action=='claude-check' and 'claude' not in builds(args.client_profile):
        p.error('Select the client profile with a pinned Claude Code binary.')
    if args.action=='preflight':
        rows = inspect_profile(args.client_profile)
        try:
            model = capabilities()
            service_ok = model['version'] == OLLAMA_VERSIONS[args.client_profile]
        except (OSError, http.client.HTTPException, RuntimeError, ValueError, KeyError) as exc:
            model = dict(error=type(exc).__name__)
            service_ok = False
        ok = service_ok and all(row['status']=='MATCH' for row in rows.values())
        print(json.dumps(dict(profile=args.client_profile, components=rows, ollama=model,
                              runtime_sha256=check_runtime(ROOT), status='PASS' if ok else 'HOLD')))
        return 0 if ok else 2
    if args.scenario and args.action not in ('t3-test','t3'):
        p.error('--scenario applies to t3 or t3-test')
    work=plain(args.root)
    work.mkdir(parents=True,exist_ok=True)
    pointer=work/'latest.json'
    if args.action=='start':
        runtime_pin=check_runtime(ROOT)
        bridge=Path.home()/'Documents/maya/2026/scripts'
        companion=Path(os.environ['LOCALAPPDATA'])/'MeshScout/forge-p04/p04'
        stage=find_stage(work,args.stage)
        pins=check_install(stage,bridge,companion)
        folder=plain(args.session or work/('session-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8])).resolve()
        if folder.exists():
            raise SystemExit('Use an unused session directory.')
        pending=work/('latest-'+uuid.uuid4().hex+'.tmp')
        save_new(pending,dict(session=str(folder)))
        os.replace(pending,pointer)
        print('Disposable Maya session: '+str(folder),flush=True)
        print('In another terminal run Start-FORGE-V1.cmd accept, t3 or t3-test on this fresh host. For manual Codex use grant-model.',flush=True)
        result=run(stage,folder,bridge,'v1-session',companion,qualification_viewport=args.qa_viewport)
        save_new(folder/'owner-pins.json',dict(base=BASE,runtime_sha256=runtime_pin,installed=pins))
        return result
    folder=plain(args.session or Path(json.loads(pointer.read_bytes())['session'])).resolve()
    if args.action not in ('info','recover'):
        wait_file(folder/'p04-port.json')
    if args.action=='info' and not (folder/'profile').is_dir():
        print(json.dumps(dict(session=str(folder),running=False,grant=False)))
        return 0
    root_for(folder/'profile')
    if args.action=='claude-check':
        from forge_claude_check import run as claude_check
        claude_check(folder,profile=args.client_profile)
        return 0
    if args.action=='accept':
        accept(folder,build=builds(args.client_profile)['codex'])
        return 0
    if args.action in ('t3','t3-test'):
        prompt=PROMPTS[args.scenario] if args.scenario else PROMPT
        if args.action=='t3':
            print(prompt)
            prompt=input('T3 > ').strip() or prompt
        try:
            t3_test(folder,prompt,case=args.scenario,profile=args.client_profile)
        finally:
            end=submit(folder,'stop')
            if end['state']!='DONE':
                raise RuntimeError('STOP_UNCONFIRMED')
        if args.scenario:
            from forge_t3_stability import check_snapshots
            proof=check_snapshots(folder,args.scenario)
            save_new(folder/'stability-native.json',proof)
        else:
            proof=check_closure(folder)
        print(json.dumps(proof))
        return 0
    if args.action=='recover':
        print(json.dumps(recover_owner_session(folder)))
        return 0
    if args.action=='info':
        print(json.dumps(dict(session=str(folder),running=(folder/'p04-port.json').exists()
                              and not (folder/'launch.json').exists(),grant=(folder/'codex-grant.private').exists())))
        return 0
    result=submit(folder,args.action)
    if (args.action=='grant-model' and result['state']=='DONE' and not (folder/'owner-codex-home').exists()):
        configure_codex(folder)
        print('CODEX_HOME for this session: '+str(folder/'owner-codex-home'))
        path,pin = builds(args.client_profile)['codex']
        if path.is_file() and sha(path)==pin:
            print('Codex executable: '+str(path))
    print(json.dumps(result))
    return 0 if result['state']=='DONE' else 2


if __name__=='__main__':
    sys.exit(main())
