"""P03 sector: the same authored shells through A (Maya Python API) and B (lab FORGE P02 preview/apply).

Controller (owner only, Python 3.13):  py -3.13 -I -B sector_test.py <shells.json> <label> [--plan]
--plan validates, splits into P02-sized packets and prints the plan. It writes nothing and starts no process.
Without --plan every packet runs A then B, each in its own disposable mayapy scene inside the P02 isolation
(Windows Job, private profile, witness, pins). Output: modeler-lab-p03/sector/<label>. Child mode (--child) is
entered only by the controller under the private mayapy.
"""
from pathlib import Path
import sys,os,json,hashlib,time,re

HERE=Path(__file__).resolve().parent
BENCH=HERE.parent
P02=BENCH/'modeler_p02'
TASK=HERE.parents[2]
LAB=TASK/'modeler-lab-p03'
SECTOR=LAB/'sector'
TEMP=LAB/'temp'
EMPTY=hashlib.sha256(b'["empty",20260300]').hexdigest()
CHILD_SECONDS=180
POINT_TOL=1e-6
CONVEX_TOL=1e-6


def path_setup():
    for p in (str(BENCH),str(P02)):
        if p not in sys.path:
            sys.path.insert(0,p)


path_setup()
from prepare import require,inspect,encode,sha,LIMITS,g  # noqa: E402  (P02, read only)
from art_units import normalized  # noqa: E402
normalized()


def frame_of(label,index,source):
    return sha(encode(dict(scope='P03_SECTOR',label=label,packet=index,source=source)))


def check_shell(i,s):
    """Per-shell contract of the P03 input: convex, outward, triangles/quads, normalized."""
    require(type(s) is dict and set(s)=={'vertices','faces','rgb'},'SHELL_%d_FIELDS'%i)
    require(type(s['faces']) is list and s['faces'] and all(type(f) is list and len(f) in (3,4) for f in s['faces']),
            'SHELL_%d_TRI_QUAD'%i)
    try:
        inspect(dict(frame='0'*64,observation='P03 shell',shells=[s]),'0'*64)
    except (ValueError,g.MeshError) as e:
        raise ValueError('SHELL_%d_%s'%(i,e)) from None
    pts=[[float(x) for x in p] for p in s['vertices']]
    normals,_=g.faces_geometry(pts,s['faces'])
    for f,n in zip(s['faces'],normals):
        o=pts[f[0]]
        require(max(g.dot(g.sub(p,o),n) for p in pts)<=CONVEX_TOL,'SHELL_%d_NOT_CONVEX'%i)
    return sum(len(f)-2 for f in s['faces'])


def plan(shells,label,source):
    """Greedy split in input order. Each packet passes the unchanged P02 inspect() limits."""
    require(type(shells) is list and shells,'INPUT')
    for i,s in enumerate(shells):
        check_shell(i,s)
    ids=[tuple(sorted(map(tuple,s['vertices']))) for s in shells]
    require(len(set(ids))==len(ids),'DUPLICATE_SHELL')
    packets,cur=[],[]

    def fits(rows):
        n=len(packets)
        try:
            inspect(dict(frame=frame_of(label,n,source),observation=f'P03 sector {label} packet {n}',shells=rows),
                    frame_of(label,n,source))
            return True
        except ValueError as e:
            require(str(e) in ('SHELLS','TRIANGLES','SIZE','EXPANDED_SIZE'),'PACK_'+str(e))
            return False
    for i,s in enumerate(shells):
        if cur and fits(cur+[s]):
            cur.append(s)
            continue
        if cur:
            packets.append(cur)
        require(fits([s]),'SHELL_%d_EXCEEDS_PACKET'%i)
        cur=[s]
    packets.append(cur)
    out=[]
    for n,rows in enumerate(packets):
        f=frame_of(label,n,source)
        proposal=dict(frame=f,observation=f'P03 sector {label} packet {n}',shells=rows)
        data=inspect(proposal,f)
        out.append(dict(proposal=proposal,geometry=data['geometry_sha256'],triangles=data['triangles']))
    require(sum(len(p['proposal']['shells']) for p in out)==len(shells),'SPLIT')
    return out


def load(argv):
    require(len(argv) in (2,3) and (len(argv)==2 or argv[2]=='--plan'),'USAGE: <shells.json> <label> [--plan]')
    src=Path(argv[0]).resolve()
    require(src.is_file(),'INPUT_FILE')
    label=argv[1]
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,47}',label) is not None,'LABEL')
    raw=src.read_bytes()
    return src,raw,label,json.loads(raw),len(argv)==3


# ---------------- controller (Python 3.13) ----------------

def controller_pins():
    import isolated
    pins=isolated.checks()
    pins.update({p.relative_to(BENCH).as_posix():isolated.pin(p) for p in (HERE/'sector_test.py',P02/'isolated.py')})
    return pins


def run_native(out,arm,proposal,frame,label,index):
    """isolated.run with the output moved under modeler-lab-p03/sector and this file as the child entry."""
    import subprocess
    from isolated import private,save,pin,read,probe,maya_pids,listeners,Witness,private_environment,Tree
    STAGE=private.STAGE
    require(out.is_relative_to(SECTOR) and out.resolve()==out and arm in ('A','B'),'ROOT')
    validated=inspect(proposal,frame)
    before=controller_pins()
    out.mkdir()
    for name in ('temp','profile/2026/prefs'):
        (out/name).mkdir(parents=True)
    save(out/'preflight.json',probe(STAGE,out/'probe'))
    save(out/'request.json',dict(scope='P03_SECTOR',arm=arm,label=label,packet=index,proposal=proposal,frame=frame,
        pins=before,geometry_sha256=validated['geometry_sha256']))
    peers=sorted(maya_pids())
    sockets=listeners(peers)
    w=Witness(out,peers)
    env=private_environment(STAGE,out)
    for name in ('OPENAI_API_KEY','CODEX_API_KEY','ANTHROPIC_API_KEY'):
        env.pop(name,None)
    proc=tree=None
    start=time.monotonic()
    try:
        require(w.sample(),'PEERS')
        with (out/'sdk.log').open('xb') as log:
            proc=subprocess.Popen([str(STAGE/'bin/mayapy.exe'),str(HERE/'sector_test.py'),'--child'],cwd=out,env=env,
                stdin=subprocess.PIPE,stdout=log,stderr=log,creationflags=subprocess.DETACHED_PROCESS)
            tree=Tree(proc,memory_limit=8*1024**3,process_limit=14)
            w.begin(tree)
            proc.stdin.write((pin(out/'request.json')+'\n').encode())
            proc.stdin.close()
            while proc.poll() is None:
                require(time.monotonic()-start<CHILD_SECONDS and w.sample(tree.handle) and not listeners([proc.pid]),
                        'TIME_OR_PEER')
                time.sleep(.35)
    finally:
        try:
            if proc and proc.stdin and not proc.stdin.closed:
                proc.stdin.close()
            if tree:
                w.cleanup(tree)
            if proc:
                proc.wait(timeout=10)
            record=dict(child_gone=bool(proc and proc.poll() is not None),peers_preserved=w.sample(),
                        peer_listeners_preserved=sockets==listeners(peers),pins_preserved=controller_pins()==before)
            save(out/'closure.json',record)
        finally:
            w.close()
    wall=round((time.monotonic()-start)*1000)
    require(proc.returncode==0 and all(record.values()) and (out/'native.json').is_file(),'SDK_FAILED')
    result=read(out/'native.json')
    require(result['request']==pin(out/'request.json') and result['status']=='PASS'
        and result['export']==pin(out/'Result.ma') and result['geometry']==validated['geometry_sha256']
        and all(result[k] for k in ('undo','redo','identity','reopen')),'RESULT')
    return result,wall


def against_input(meshes,proposal):
    worst=0.0
    require(len(meshes)==len(proposal['shells']),'COUNT')
    for m,s in zip(meshes,proposal['shells']):
        require(m['rgb']==s['rgb'] and len(m['vertices'])==len(s['vertices']),'INPUT_READBACK')
        worst=max([worst]+[abs(a-b) for p,q in zip(m['vertices'],s['vertices']) for a,b in zip(p,q)])
    require(worst<=POINT_TOL,'INPUT_POINTS')
    return worst


def compare_ab(a,b,proposal):
    """Readback of A and B against each other and against the authored input. UUIDs must differ (new scenes)."""
    ma,mb=a['meshes'],b['meshes']
    require(len(ma)==len(mb)==len(proposal['shells']),'AB_COUNT')
    point=0.0
    for x,y in zip(ma,mb):
        require(x['triangles']==y['triangles'] and x['rgb']==y['rgb'],'AB_TOPOLOGY')
        require(len(x['vertices'])==len(y['vertices']),'AB_VERTICES')
        point=max([point]+[abs(p-q) for u,v in zip(x['vertices'],y['vertices']) for p,q in zip(u,v)])
        require(x['mesh']==y['mesh'],'AB_MESH_SHA')
        require(not set(x['ids'])&set(y['ids']),'AB_SHARED_UUID')
    require(point<=POINT_TOL,'AB_POINTS')
    return dict(status='MATCH',shells=len(ma),triangles=sum(len(m['triangles']) for m in ma),max_ab_point=point,
                max_input_point_A=against_input(ma,proposal),max_input_point_B=against_input(mb,proposal),
                mesh_sha256=[m['mesh'] for m in ma])


def preview(folder,proposal,frame,label,index):
    """Lab FORGE P02 preview: validated geometry bound to a one-shot envelope; nothing is written to a scene."""
    import uuid
    from isolated import save,pin
    t=time.perf_counter()
    path=folder/'B-proposal.json'
    save(path,proposal)
    h=inspect(proposal,frame)['geometry_sha256']
    env=dict(preview=str(uuid.uuid4()),label=label,packet=index,frame=frame,scene=EMPTY,sha256=h,payload=pin(path))
    require(len(encode(env))<=1024,'ENVELOPE')
    save(folder/'B-preview.json',env)
    return env,round((time.perf_counter()-t)*1000,3)


def apply_checks(folder,env,frame):
    """Lab FORGE P02 apply admission: exact preview id, unchanged payload, same frame and empty target scene."""
    from isolated import read,pin
    t=time.perf_counter()
    require(read(folder/'B-preview.json')==env and env['scene']==EMPTY and env['frame']==frame
            and pin(folder/'B-proposal.json')==env['payload'],'STALE_PREVIEW')
    norm=read(folder/'B-proposal.json')
    require(inspect(norm,frame)['geometry_sha256']==env['sha256'],'PREVIEW_MISMATCH')
    return norm,round((time.perf_counter()-t)*1000,3)


def controller(argv):
    import msvcrt
    src,raw,label,shells,only_plan=load(argv)
    source=sha(raw)
    packets=plan(shells,label,source)
    summary=[dict(packet=n,shells=len(p['proposal']['shells']),triangles=p['triangles'],geometry=p['geometry'])
             for n,p in enumerate(packets)]
    if only_plan:
        print(json.dumps(dict(status='PLAN_ONLY',label=label,input_sha256=source,shells=len(shells),
              limits=LIMITS,packets=summary,output=str(SECTOR/label)),indent=1))
        return
    from isolated import save,pin
    require(TEMP.is_dir(),'TEMP_DIR')
    os.environ['TEMP']=os.environ['TMP']=str(TEMP)
    for k in ('OPENAI_API_KEY','CODEX_API_KEY','ANTHROPIC_API_KEY'):
        os.environ.pop(k,None)
    SECTOR.mkdir(exist_ok=True)
    with (SECTOR/'serial.lock').open('a+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        root=SECTOR/label
        root.mkdir()
        (root/'input.json').write_bytes(raw)
        pins=controller_pins()
        save(root/'plan.json',dict(label=label,input=str(src),input_sha256=source,pins=pins,packets=summary,
             limits=LIMITS,order='per packet A then B, one fresh mayapy scene each'))
        rows=[]
        try:
            for n,p in enumerate(packets):
                folder=root/('packet-%02d'%n)
                folder.mkdir()
                proposal,frame=p['proposal'],p['proposal']['frame']
                a,wall_a=run_native(folder/'A','A',proposal,frame,label,n)
                env,ms_preview=preview(folder,proposal,frame,label,n)
                norm,ms_apply=apply_checks(folder,env,frame)
                b,wall_b=run_native(folder/'B','B',norm,frame,label,n)
                cmp=compare_ab(a,b,proposal)
                require(a['reopen_digest']==b['reopen_digest'],'REOPEN_AB')
                cmp['reopen_digest']=a['reopen_digest']
                row=dict(packet=n,compare=cmp,
                    A=dict(wall_ms=wall_a,native=pin(folder/'A/native.json'),export=a['export'],timing=a['timing'],depths=a['depths']),
                    B=dict(wall_ms=wall_b,native=pin(folder/'B/native.json'),export=b['export'],timing=b['timing'],depths=b['depths'],
                           preview=env['preview'],preview_ms=ms_preview,apply_admission_ms=ms_apply))
                save(folder/'compare.json',row)
                rows.append(row)
                print('packet',n,'shells',cmp['shells'],'tri',cmp['triangles'],'A ms',wall_a,'B ms',wall_b,
                      'A apply',a['timing']['apply_ms'],'B apply',b['timing']['apply_ms'],flush=True)
        except BaseException as e:
            save(root/'held.json',dict(status='HOLD',reason=repr(e)[:500],completed=len(rows),packets=len(packets)))
            raise
        require(controller_pins()==pins,'PIN_DRIFT')
        total=lambda arm,k: round(sum(r[arm]['timing'][k] for r in rows),3)
        save(root/'summary.json',dict(status='PASS',label=label,input_sha256=source,shells=len(shells),packets=len(rows),
            triangles=sum(r['compare']['triangles'] for r in rows),
            totals={arm:dict(wall_ms=sum(r[arm]['wall_ms'] for r in rows),
                **{k:total(arm,k) for k in ('apply_ms','undo_redo_ms','export_ms','reopen_ms')}) for arm in 'AB'},
            rows={('packet-%02d'%r['packet']):pin(root/('packet-%02d'%r['packet'])/'compare.json') for r in rows},
            pins=pins))
        print('PASS',label,len(rows),'packets',pin(root/'summary.json'),flush=True)


# ---------------- child (private mayapy only) ----------------

class Timed:
    """Delegates maya.cmds for native_work and times the batch command, Undo and Redo separately."""
    def __init__(self,cmds,log):
        self._c,self._log=cmds,log

    def __getattr__(self,name):
        fn=getattr(self._c,name)
        if name not in ('labVisualBatch','undo','redo'):
            return fn

        def call(*a,**k):
            t=time.perf_counter()
            try:
                return fn(*a,**k)
            finally:
                self._log.append((name,round((time.perf_counter()-t)*1000,3)))
        return call


def child():
    root=Path.cwd()
    stage=Path('D:/Agents/codex/forge-recovery-58-r01/maya-stage')
    if not (Path(sys.executable).resolve()==stage/'bin/mayapy.exe' and
            Path(os.environ['MAYA_APP_DIR']).resolve()==root/'profile' and root.is_relative_to(SECTOR)
            and getattr(sys.modules.get('sitecustomize'),'FORGE_BIND_GUARD',False)):
        raise RuntimeError('ISOLATION')
    auth=sys.stdin.buffer.readline().strip().decode()
    request=(root/'request.json').read_bytes()
    if not auth or hashlib.sha256(request).hexdigest()!=auth:
        raise RuntimeError('NOT_ADMITTED')
    req=json.loads(request)
    require(all(sha((BENCH/n).read_bytes())==v for n,v in req['pins'].items()),'PINS')
    arm=req['arm']
    require(arm in ('A','B') and req['scope']=='P03_SECTOR','SCOPE')
    data=inspect(req['proposal'],req['frame'])
    require(data['geometry_sha256']==req['geometry_sha256'],'DIGEST')
    timing={}
    t=time.perf_counter()
    import maya.standalone
    maya.standalone.initialize(name='python')
    timing['init_ms']=round((time.perf_counter()-t)*1000,3)
    try:
        import maya.cmds as c
        import native_work as work

        def verify_profile():
            require(c.about(batch=True) and c.about(apiVersion=True)==20260300 and c.undoInfo(q=True,state=True)
                and c.currentUnit(q=True,linear=True)=='cm' and c.upAxis(q=True,axis=True)=='y'
                and Path(c.internalVar(userAppDir=True)).resolve()==root/'profile'
                and not c.optionVar(q='SafeModeAllowedlistPaths')
                and getattr(sys.modules['sitecustomize'],'FORGE_BIND_GUARD',False),'PROFILE')
        verify_profile()
        plugin=P02/'lab_batch_plugin.py'
        t=time.perf_counter()
        c.loadPlugin(str(plugin),quiet=True)
        timing['plugin_ms']=round((time.perf_counter()-t)*1000,3)
        require(Path(c.pluginInfo(plugin.stem,q=True,path=True)).resolve()==plugin,'PLUGIN')
        verify_profile()
        require(not c.ls(type='mesh') and not c.file(q=True,sceneName=True),'EMPTY')
        meshes=data['meshes']
        out={'status':'PASS','api':c.about(apiVersion=True),'arm':arm,'request':auth,'geometry':req['geometry_sha256'],
             'label':req['label'],'packet':req['packet']}
        log=[]
        work.c=Timed(c,log)
        t=time.perf_counter()
        out.update(work.execute(meshes,arm))
        timing['execute_ms']=round((time.perf_counter()-t)*1000,3)
        work.c=c
        names=[n for n,_ in log]
        require(names==['labVisualBatch','undo','redo','undo','redo'],'TIMED_SEQUENCE')
        timing.update(apply_ms=log[0][1],undo_ms=[ms for n,ms in log if n=='undo'],redo_ms=[ms for n,ms in log if n=='redo'],
                      undo_redo_ms=round(sum(ms for _,ms in log[1:]),3))
        def sample():
            import maya.api.OpenMaya as om
            result=[]
            for i in range(len(meshes)):
                names=om.MSelectionList()
                names.add('|Art_%02d|Art_%02dShape'%(i,i))
                node=names.getDagPath(0)
                result.append(work.tx.read(om,om.MFnDagNode(node).parent(0),node.node())['geometry'])
            return result
        original=sample()
        path=root/'Result.ma'
        require(not path.exists(),'OUTPUT')
        t=time.perf_counter()
        c.file(path.as_posix(),exportAll=True,type='mayaAscii',preserveReferences=True)
        timing['export_ms']=round((time.perf_counter()-t)*1000,3)
        out['export']=sha(path.read_bytes())
        c.file(new=True,force=True)
        t=time.perf_counter()
        c.file(path.as_posix(),open=True,force=True,executeScriptNodes=False)
        timing['open_ms']=round((time.perf_counter()-t)*1000,3)
        back=work.snapshot(meshes)
        timing['reopen_ms']=round((time.perf_counter()-t)*1000,3)
        require([r['ids'] for r in back]==[r['ids'] for r in out['meshes']],'REOPEN_ID')
        require(all(a['rgb']==b['rgb'] and a['triangles']==b['triangles'] for a,b in zip(back,out['meshes'])),'REOPEN')
        out['reopen_mesh_equal']=[a['mesh']==b['mesh'] for a,b in zip(back,out['meshes'])]
        out['reopen_max_point']=max(abs(p-q) for a,b in zip(back,out['meshes'])
                                    for u,v in zip(a['vertices'],b['vertices']) for p,q in zip(u,v))
        after=sample()
        deltas={}
        for i,(g,h) in enumerate(zip(original,after)):
            for key in g:
                if g[key]==h[key]:continue
                require(key in ('points','normals','u','v'),'DIFFERENT_'+key)
                flatten=lambda rows:[n for r in rows for n in r] if key in ('points','normals') else rows
                a,b=flatten(g[key]),flatten(h[key])
                require(len(a)==len(b),'SIZE')
                err=max(abs(x-y) for x,y in zip(a,b))
                require(err<=1e-6,'REOPEN_PRECISION')
                precision=7 if key in ('u','v') else 6
                deltas.setdefault(str(i),{})[key]=dict(max_abs=err,rounded_changes=sum(round(x,precision)!=round(y,precision) for x,y in zip(a,b)))
        out['reopen_deltas']=deltas
        out['reopen_digest']=sha(encode(after))
        verify_profile()
        out.update(reopen=True,trust='EMPTY',closed_scene=True,timing=timing)
        c.file(new=True,force=True)
        with (root/'native.json').open('xb') as f:
            f.write(encode(out))
    finally:
        maya.standalone.uninitialize()


if __name__=='__main__':
    if sys.argv[1:]==['--child']:
        import traceback
        try:
            child()
        except BaseException:
            traceback.print_exc()
            raise
    else:
        controller(sys.argv[1:])
