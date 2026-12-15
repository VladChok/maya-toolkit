"""One serial, bounded native attempt inside the existing private stage."""
import sys,os,json,time,subprocess,shutil,threading,traceback
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
sys.path[:0]=[str(HERE.parent),str(REPO/'tools'),str(REPO/'scripts')]
from modeler_lab import plan, admitted
from modeler_lab.plan import require,pin,save,LAB
from first_assembly_hold.guard import require_closed_profile
from code_mode_p032b_run import Tree, maya_pids, listeners, probe, private_environment
from forge_process_witness import Witness
from forge_owner import check_install, runtime_digest
STAGE=Path('D:/Agents/codex/forge-recovery-58-r01/maya-stage')
BRIDGE=Path.home()/'Documents/maya/2026/scripts'
P04=Path(os.environ['LOCALAPPDATA'])/'MeshScout/forge-p04/p04'
NATIVE=LAB/'native'
R4=REPO.parent.parent/'forge-astra-r4-58/repo/benchmarks/astra_pilot'
BASE='98750c918265f51d3bc090307b7ec91efe8aa90092c61e9b75dcdeded90fee52'


def read(p):
    return json.loads(p.read_bytes())


def checks():
    require(shutil.disk_usage('D:/').free>42*1024**3 and shutil.disk_usage('C:/').free>5*1024**3,'STORAGE')
    check_install(STAGE,BRIDGE,P04)
    require(runtime_digest(REPO)==read(HERE.parent/'first_assembly/plan.json')['runtime'],'RUNTIME')
    require(pin(LAB/'pair-03/plan.json')==BASE,'BASE')
    old=read(LAB/'pair-03/plan.json')
    updated=plan.contract()
    for group,name in [('mesh_backend','host.py'),('mesh_backend','transaction.py'),('mesh_backend','geometry.py'),('controller','host.py')]:
        old['common'][group][name]=updated[group][name]
    require(old==plan.spec() and pin(HERE/'native-plan.json')==plan.digest(plan.encode(old)+b'\n'),'DRIFT')
    return {f.name:pin(f) for f in HERE.glob('*.py')}


def client(ws):
    sys.path.insert(0,str(R4))
    import route
    ws.mkdir()
    with patch.object(route,'EMPTY',ws):
        return route.Server()


def handshake(n):
    from modeler_lab.astra import bind
    print('CHECK',checks(),flush=True)
    for arm in 'AB':
        ws=NATIVE/('preflight-'+n+arm)
        server=client(ws)
        rec={}
        try:
            from modeler_native.shared import catalog
            from modeler_lab import astra
            with patch.object(astra,'catalog',catalog):
                bind(server,arm,ws,rec)
        finally:
            rec['exit']=server.close()
            save(ws.with_suffix('.json'),rec)
        require(rec['exit']==0,'CODEX_EXIT')
        print(arm,rec['model'],rec['effort'],rec['dynamic_tools'],rec['used_percent'],flush=True)


def worker(out):
    require(sys.stdin.buffer.readline()==b'CONTAINED_GO\n','JOB')
    env=private_environment(STAGE,out)
    p=subprocess.Popen([str(STAGE/'bin/maya.exe'),'-noAutoloadPlugins','-proj',str(out/'workspace'),
        '-log',str(out/'maya.log'),'-script',str(out/'bootstrap.mel')],cwd=out/'workspace',env=env,
        creationflags=subprocess.CREATE_NO_WINDOW)
    save(out/'GO.json',dict(child_pid=p.pid))
    return p.wait()


def trial(out,permit,key,proof):
    server=None
    try:
        server=client(out/'empty')
        from modeler_native.shared import control
        log=control(admitted.controller_side,server,out/'empty',out.parent,out.name,permit,key,proof)
        require(log['status']=='REVIEW_REQUIRED','TRIAL')
        (out/'done').touch(exist_ok=False)
    except BaseException:
        (out/'controller-error.txt').write_text(traceback.format_exc(),encoding='utf8')
        (out/'cancel').touch()
    finally:
        save(out/'client-exit.json',dict(exit=server.close() if server else None))


def execute(mode,n):
    pins=checks()
    visual=mode=='V'
    q=mode in ('Q','V')
    arm='B' if q else mode
    require(n.isdigit() and len(n)==2 and mode in ('V','Q','A','B'),'ARGS')
    root=LAB/(('views-' if visual else 'qual-' if q else 'run-')+n)
    resuming=mode=='B' and n=='04'
    if resuming:
        from modeler_native.resume import check,ROOT
        plan.prepare(root)
        check(root)
        # Only a reference to the actual closed A session. Never create a synthetic A trial.
        save(root/'A/closed.json',dict(external='run-02/A/closed.json',sha256=pin(ROOT/'A/closed.json')))
    elif mode!='B':
        plan.prepare(root)
    else:
        plan.verify(root)
    out=root/arm
    if not q:
        prior=read(NATIVE/'qualified.json')
        require(prior['status']=='PASS' and prior['plan']==pin((ROOT if resuming else root)/'plan.json')
                and prior['plugin']==pin(HERE.parent/'modeler_mesh/modeler_mesh_plugin.py'),'UNQUALIFIED')
    plugin=HERE.parent/('modeler_mesh/modeler_mesh_plugin.py' if arm=='B' else 'modeler_lab/direct_plugin.py')
    for name in ('profile/2026/prefs','temp','workspace'):
        (out/name).mkdir(parents=True)
    (out/'profile/2026/prefs/userPrefs.mel').write_text('optionVar -version 3;\noptionVar -cat "Applications" -iv "commandportOpenByDefault" 0;\noptionVar -cat "Security" -iv "SafeModeExecUserSetupScript" 0;\n')
    save(out/'probe.json',probe(STAGE,out/'pre-gui'))
    peers=sorted(maya_pids())
    w=Witness(out,peers)
    initial=listeners(peers)
    key=os.urandom(32)
    permit=dict(arm=arm,capture_only=visual,qualification=q,scope='DISPOSABLE_MODELER_LAB',plan_sha256=pin(root/'plan.json'),
        manual_once=True,deadline=time.monotonic()+(310 if visual else 780 if q else 1620),plugin_sha256=pin(plugin),
        stage=str(STAGE),driver=pins)
    save(out/'permit.json',permit)
    code='import sys; sys.dont_write_bytecode=True; sys.path[:0]='+repr([str(HERE.parent),str(REPO/'scripts')])+'; from modeler_native.gui import start; start('+repr(str(out))+')'
    (out/'bootstrap.mel').write_text('python('+json.dumps(code)+');\n')
    tree=process=control=None
    result=dict(status='HOLD',arm=mode)
    try:
        require(w.sample() and set(peers)==set(maya_pids()),'PEERS')
        with (out/'worker.log').open('xb') as log:
            process=subprocess.Popen([sys.executable,'-I','-B',str(Path(__file__).resolve()),'worker',str(out)],
                env=dict(os.environ,P01_SESSION=key.hex()),stdin=subprocess.PIPE,stdout=log,stderr=log,
                creationflags=subprocess.DETACHED_PROCESS)
            tree=Tree(process,memory_limit=8*1024**3,process_limit=14)
            w.begin(tree)
            process.stdin.write(b'CONTAINED_GO\n')
            process.stdin.close()
            pid=None
            prompt=False
            deadline=time.monotonic()+(280 if visual else 720)
            while process.poll() is None:
                require(w.sample(tree.handle),'PEER_GONE')
                if not pid and (out/'GO.json').exists():
                    pid=read(out/'GO.json')['child_pid']
                    w.identify_host(tree,pid,STAGE/'bin/maya.exe')
                if pid:
                    require(not listeners([pid]),'UNEXPECTED_LISTENER')
                if not prompt and (out/'prompt-1.json').is_file():
                    print('MANUAL LOAD ONLY',plugin.name,pid,flush=True)
                    prompt=True
                if not q and not control and (out/'ready.json').exists():
                    require(pid and prompt,'OWNERSHIP')
                    proof=dict(read(out/'ready.json'),peers_preserved=w.sample(tree.handle))
                    deadline=permit['deadline']
                    control=threading.Thread(target=trial,args=(out,permit,key,proof),daemon=True)
                    control.start()
                    print('ADMITTED',arm,flush=True)
                if (out/'ui-result.json').is_file():
                    deadline=min(deadline,time.monotonic()+40)
                require(time.monotonic()<deadline,'HOST_TIMEOUT')
                time.sleep(.18)
            if control:
                control.join(timeout=20)
                require(not control.is_alive(),'CLIENT_TIMEOUT')
    except BaseException:
        (out/'cancel').touch()
        (out/'launcher-error.txt').write_text(traceback.format_exc(),encoding='utf8')
        raise
    finally:
        try:
            if tree:
                w.cleanup(tree)
            if process:
                process.wait(timeout=10)
            result.update(child_gone=bool(w.host and not w.host.alive()),peers_preserved=w.sample(),
                peer_listeners_preserved=initial==listeners(peers),pins_preserved=checks()==pins,
                grant_absent=(out/'ui-result.json').exists() and read(out/'ui-result.json')['revoked'],
                client_closed=q or ((out/'client-exit.json').exists() and read(out/'client-exit.json')['exit']==0))
            result['returncode']=process.returncode
            if (not (out/'launcher-error.txt').exists() and process.returncode==0
                    and read(out/'ui-result.json')['status']=='PASS'
                    and all(v is True for k,v in result.items() if k not in ('status','arm','returncode'))):
                result['status']='PASS'
            save(out/'launch.json',result)
            print(result,flush=True)
        finally:
            w.close()
    require(process.returncode==0 and read(out/'ui-result.json')['status']=='PASS' and
        all(v is True for k,v in result.items() if k not in ('status','arm','returncode')),'CLOSURE')
    require_closed_profile(out/'profile')
    if visual:
        from modeler_lab import capture,qa
        view=out/'view-1'
        require(len(capture.frames(view))==8,'VIEWS')
        qa.assess(view,read(view/'evaluated.json'))
        save(out/'views-pass.json',dict(arm='V',status='PASS',files={f.name:pin(f) for f in view.iterdir()}))
    elif q:
        from modeler_lab.capture import frames
        require(read(out/'qualification.json')['cycles']==2 and len(frames(out/'view-1'))==8,'QUAL')
        save(NATIVE/'qualified.json',dict(status='PASS',name=root.name,plugin=pin(plugin),plan=pin(root/'plan.json')))
    else:
        require(read(out/'trial.json')['status']=='REVIEW_REQUIRED' and pin(out/'Result.ma')==read(out/'export.json')['sha256'],'RESULT')
        admitted.verify_exit(root,arm,result)
    print('PASS',mode,n,flush=True)


if __name__=='__main__':
    for k in ('OPENAI_API_KEY','CODEX_API_KEY'):
        os.environ.pop(k,None)
    mode,n=sys.argv[1:]
    if mode=='worker':
        sys.exit(worker(Path(n)))
    if mode=='auth':
        handshake(n)
    else:
        import msvcrt
        with (NATIVE/'native.lock').open('a+b') as lock:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            execute(mode,n)
