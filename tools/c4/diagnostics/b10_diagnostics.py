"""C.4-I0.3 E-01..E-05 diagnostics. No unittest discovery, product edit, retry or forced click.

A supervisor bounds the owned worker/process tree. --samples is a lower development cap;
200 remains the E-01/E-04 target, so lower or interrupted runs are INCOMPLETE.
"""
from __future__ import annotations
import argparse
import ast
import ctypes
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from tools.c4.diagnostics.b10_resources import available_ram, disk_bytes, owned, processes, terminate_worker, GIB
BASE='f006e636958beb8e72950328ecdc611a2b7d3602'
PLAN='12f364b71aa4e9b094722460a837a8d55c6bf3fe'
TARGETS={'E-01':200,'E-02':1,'E-03':1,'E-04':200,'E-05':1}


def save(path,value):
    raw=(json.dumps(value,ensure_ascii=True,indent=1)+'\n').encode();temporary=path.with_suffix(path.suffix+'.new')
    temporary.write_bytes(raw);os.replace(temporary,path)


class Ledger:
    def __init__(self):
        self.lock=threading.Condition();self.events=[];self.local=threading.local();self.connections=0;self.readers=0;self.peak_connections=0;self.peak_readers=0;self.resource_stop=None
    def add(self,type,**fields):
        with self.lock:
            self.events.append({'type':type,'domain':'host','t_ns':time.perf_counter_ns(),'thread':threading.get_ident(),**fields});self.lock.notify_all()
    def counter(self,name,delta):
        with self.lock:
            value=getattr(self,name)+delta;setattr(self,name,value)
            peak='peak_'+name;setattr(self,peak,max(getattr(self,peak),value))
            if value > (64 if name=='connections' else 16):self.resource_stop=name+' limit'
    def slice(self,index):
        with self.lock:return list(self.events[index:])


def original_helpers():
    # Reuse exact original fixture/store code, without importing the decorated browser
    # unittest module (its import probes Chromium outside the diagnostic lifecycle).
    from toolvault.core.inventory_registry import InventoryRegistry,build_registry
    from tests.test_toolvault_registry_catalog_adapter import records,add_evidence,add_packages
    source=(ROOT/'tests/test_toolvault_registry_browser.py').read_text(encoding='utf-8')
    tree=ast.parse(source);tree.body=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in ('_main_records','_SwitchStore')]
    namespace={'InventoryRegistry':InventoryRegistry,'records':records,'add_evidence':add_evidence,'add_packages':add_packages,'contextmanager':contextmanager,'time':time,'threading':threading,'SimpleNamespace':SimpleNamespace}
    exec(compile(tree,'pinned-original-b10-helpers','exec'),namespace)
    return namespace,build_registry,InventoryRegistry


def environment():
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    changed=subprocess.check_output(['git','diff','--name-only',BASE,'--','toolvault','tests','tools/ci'],cwd=ROOT,text=True)
    if changed.strip():raise RuntimeError('diagnostic baseline product/tests/validator differ from accepted source')
    if importlib.metadata.version('playwright')!='1.56.0':raise RuntimeError('requires CI-pinned Playwright 1.56.0')
    return {'diagnostic_sha':sha,'accepted_source_sha':BASE,'plan_source_sha':PLAN,'os':platform.system(),'platform':platform.platform(),'python':platform.python_version(),'sqlite':sqlite3.sqlite_version,'playwright':importlib.metadata.version('playwright'),'github_run':os.environ.get('GITHUB_RUN_ID'),'github_run_attempt':os.environ.get('GITHUB_RUN_ATTEMPT'),'runner':os.environ.get('RUNNER_NAME'),'observer_sha256':hashlib.sha256((Path(__file__).parent/'b10_observer.js').read_bytes()).hexdigest(),'b10_test_blob':subprocess.check_output(['git','rev-parse',BASE+':tests/test_toolvault_registry_browser.py'],cwd=ROOT,text=True).strip(),'product_preserved':True}


class Diagnostic:
    def __init__(self,args):
        self.args=args;self.out=args.out;self.ledger=Ledger();self.results=[];self.failures=0;self.saved_success=set();self.stop=None;self.active=None;self.recovery=None
        self.start=time.perf_counter();self.end=self.start+args.seconds
        self.environment=environment();self.progress(stage='setup')
        namespace,build,registry=original_helpers();original_store=namespace['_SwitchStore'];ledger=self.ledger
        temporary=self.out/'_temporary';temporary.mkdir(exist_ok=True);self.temporary=temporary
        paths={}
        self.fixture_revisions={}
        for name,data in {'main':namespace['_main_records'](),'other':namespace['records'](5)}.items():
            paths[name]=temporary/(name+'.sqlite');build(paths[name],data,generation_id='gen-'+name,root_id='synthetic')
            r=registry(paths[name]);self.fixture_revisions[name]=r.revision;r.close()
        save(self.out/'fixtures.json',{'revisions':self.fixture_revisions,'files':{k:{'bytes':v.stat().st_size,'sha256':hashlib.sha256(v.read_bytes()).hexdigest()} for k,v in paths.items()},'class':'H-SWITCH; genuine synthetic Registry files; original B10 recipes'})
        class Store(original_store):
            @contextmanager
            def pin(store):
                seq=getattr(ledger.local,'seq',None);revision=None
                ledger.add('pin_enter',seq=seq)
                try:
                    with super(Store,store).pin() as pinned:
                        revision=pinned.registry.revision
                        ledger.add('pin_acquired',seq=seq,revision=revision,generation=pinned.registry.generation_id)
                        yield pinned
                finally:ledger.add('pin_released',seq=seq,revision=revision)
        self.store=Store(paths)
        from toolvault.backend.read_api import make_server
        self.server=make_server(0,provider='registry',registry_store=self.store)
        handler=self.server.RequestHandlerClass
        original_get,original_send,original_setup,original_finish=handler.do_GET,handler._send,handler.setup,handler.finish
        def setup(h):
            original_setup(h);ledger.counter('connections',1)
        def finish(h):
            try:return original_finish(h)
            finally:ledger.counter('connections',-1)
        def get(h):
            seq=h.headers.get('X-C4-Diagnostic-Sequence');ledger.local.seq=seq;ledger.counter('readers',1)
            ledger.add('server_request',seq=seq,url=h.path)
            try:return original_get(h)
            finally:ledger.add('server_request_end',seq=seq);ledger.counter('readers',-1)
        def send(h,status,data,head=False):
            seq=getattr(ledger.local,'seq',None)
            ledger.add('server_send_enter',seq=seq,status=status,body=data)
            try:return original_send(h,status,data,head)
            finally:ledger.add('server_send_exit',seq=seq,status=status)
        handler.setup,handler.finish,handler.do_GET,handler._send=setup,finish,get,send
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base=f'http://127.0.0.1:{self.server.server_port}'
        from playwright.sync_api import sync_playwright
        self.playwright=sync_playwright().start();self.browser=self.playwright.chromium.launch(traces_dir=str(temporary/'traces'))
        self.environment['chromium']=self.browser.version;self.environment['browser_executable']=self.playwright.chromium.executable_path
        save(self.out/'environment.json',self.environment)

    def progress(self,**fields):
        save(self.out/'progress.json',{'current':self.active,'completed':len(self.results),'failing_traces':self.failures,'elapsed_seconds':time.perf_counter()-self.start,**fields})
    def check(self):
        if time.perf_counter()>=self.end:self.stop='batch 20-minute/runtime bound'
        if self.failures>=3:self.stop='3 captured failing traces'
        if self.ledger.resource_stop:self.stop=self.ledger.resource_stop
        if self.stop:raise RuntimeError('STOP: '+self.stop)
    def new_page(self,label):
        context=self.browser.new_context(viewport={'width':1280,'height':900})
        context.add_init_script((Path(__file__).parent/'b10_observer.js').read_text(encoding='utf-8-sig').replace('__LABEL__',json.dumps(label)))
        context.tracing.start(screenshots=True,snapshots=True,sources=True)
        page=context.new_page();pending=set()
        def request(r):
            seq=r.headers.get('x-c4-diagnostic-sequence')
            if '/api/v1/' in r.url:pending.add(r)
            self.ledger.add('sdk_request',seq=seq,url=r.url,resource=r.resource_type)
        def done(r):pending.discard(r)
        page.on('request',request);page.on('requestfinished',done);page.on('requestfailed',lambda r:(done(r),self.ledger.add('sdk_request_failed',seq=r.headers.get('x-c4-diagnostic-sequence'),error=r.failure,url=r.url)))
        page.on('response',lambda r:self.ledger.add('sdk_response',seq=r.request.headers.get('x-c4-diagnostic-sequence'),url=r.url,status=r.status))
        page.on('pageerror',lambda error:self.ledger.add('page_error',error=str(error)))
        page.on('console',lambda message:self.ledger.add('console_error',text=message.text) if message.type=='error' else None)
        return context,page,pending
    def switch(self,mode):
        self.store.mode=mode;self.ledger.add('switch_ack',mode=mode,revision=self.fixture_revisions[mode])
    def applied(self,page,stream,revision,timeout=10000):
        page.wait_for_function('([s,r]) => window.__b10?.applied(s,r)',arg=[stream,revision],timeout=timeout)
    def snapshot(self,page):return page.evaluate('window.__b10.snapshot()')
    def ready(self,page,pending,revision):
        self.applied(page,'catalog',revision);self.applied(page,'categories',revision)
        page.wait_for_function('() => window.__b10.pending.size === 0',timeout=10000)
        # SDK completion and the actual server pin-release ledger are independently checked.
        deadline=time.perf_counter()+10
        while pending and time.perf_counter()<deadline:page.wait_for_function('() => window.__b10.pending.size === 0',timeout=1000)
        if pending:raise AssertionError('startup SDK requests still pending')
        snap=self.snapshot(page)
        requests=[next(r for r in reversed(list(snap['requests'].values())) if r['path']==path)
                  for path in ('/api/v1/catalog','/api/v1/categories')]
        assert len(requests)==2 and all(r['status']==200 and r['body']['catalog_revision']==revision for r in requests)
        with self.ledger.lock:
            def released():
                events=list(self.ledger.events)
                return all(any(e['type']=='pin_acquired' and e.get('seq')==r['id'] and e.get('revision')==revision for e in events) and any(e['type']=='pin_released' and e.get('seq')==r['id'] and e.get('revision')==revision for e in events) for r in requests)
            if not self.ledger.lock.wait_for(released,timeout=max(0,deadline-time.perf_counter())):raise AssertionError('both startup server pins/release not proven')
        assert any(r['id']=='family-001' and r['attached'] for r in snap['rows'])
        return {'revision':revision,'request_ids':[r['id'] for r in requests],'server_pins_and_release':True,'json_completed':True,'dom_content_applied':True,'target_attached':True,'no_startup_pending':True,'snapshot':snap}
    def click(self,page):
        self.ledger.add('locator_click_begin',locator='#catalog-list button[role=option] has_text Tool 001 first; default 30s, no force')
        page.locator('#catalog-list button[role=option]').filter(has_text='Tool 001').first.click()
        self.ledger.add('locator_click_return')
    def stale_reload(self,page):
        from playwright.sync_api import expect
        expect(page.locator('#inspector')).to_have_text(re.compile('HTTP 409 · stale_revision'),timeout=5000)
        assert 'Registered package versions' not in page.inner_text('#inspector')
        expect(page.locator('#registry-status')).to_have_text(re.compile('The Registry changed'),timeout=5000)
        self.ledger.add('reload_click_begin');page.click('#reload')
        expect(page.locator('#catalog-state')).to_have_text(re.compile(r'^5 families shown\.$'),timeout=5000)
        expect(page.locator('#inspector')).to_have_text(re.compile(r'Registered package versions \(0\)'),timeout=5000)
    def force(self,page,kind):
        pattern=re.compile(r'/api/v1/'+kind+r'\?');held=[]
        def callback(route):
            held.append((route,time.perf_counter()));self.ledger.add('route_held_before_dispatch',seq=route.request.headers.get('x-c4-diagnostic-sequence'),url=route.request.url)
        page.route(pattern,callback)
        try:
            page.goto(self.base+'/#catalog',timeout=10000)
            other='catalog' if kind=='categories' else 'categories'
            assert len(held)==1,'expected one pre-dispatch route'
            remaining=max(1,int((held[0][1]+10-time.perf_counter())*1000))
            self.applied(page,other,self.fixture_revisions['main'],timeout=remaining)
            assert len(held)==1,'expected one pre-dispatch routed startup request'
            route,started=held[0]
            assert time.perf_counter()-started<10,'route hold exceeded 10-second bound'
            seq=route.request.headers.get('x-c4-diagnostic-sequence')
            assert not any(e['type']=='pin_acquired' and e.get('seq')==seq for e in self.ledger.events),'held request already pinned A: invalid mechanism'
            self.switch('other');route.continue_();held.clear();self.ledger.add('route_released_by_coordinator',seq=seq)
            self.applied(page,kind,self.fixture_revisions['other']) if kind=='catalog' else page.wait_for_function('() => window.__b10 && Object.values(window.__b10.requests).some(r=>r.path==="/api/v1/categories" && r.body)',timeout=10000)
        finally:
            for route,_ in held:
                try:route.continue_();self.ledger.add('route_finally_release',seq=route.request.headers.get('x-c4-diagnostic-sequence'))
                except Exception as error:self.ledger.add('route_finally_error',error=str(error))
            page.unroute(pattern,callback);self.ledger.add('routes_removed')
    def iteration(self,phase,index,retained=None):
        from playwright.sync_api import expect
        self.check();label=f'{phase}.{index:04d}';self.active={'phase':phase,'index':index,'label':label,'stage':'start'};self.progress()
        start_index=len(self.ledger.events);began=time.perf_counter();context=page=pending=None;proof=None;error=None;outcome='PASS';keep=False
        try:
            if retained:context,page,pending=retained;context.tracing.start(screenshots=True,snapshots=True,sources=True)
            else:context,page,pending=self.new_page(label);self.store.mode='main'
            self.active['stage']='navigate';self.progress()
            if phase=='E-01':
                page.goto(self.base+'/#catalog')
                expect(page.locator('#catalog-state')).not_to_have_text('Loading catalog…',timeout=5000)
                # Deliberately no snapshot, RPC, extra wait or readiness barrier here.
                self.ledger.add('original_readiness_return');self.switch('other');self.active['stage']='original_click';self.click(page);self.stale_reload(page)
            elif phase=='E-02':
                self.force(page,'categories')
                expect(page.locator('#catalog-state')).to_have_text(re.compile('revision_mismatch'),timeout=5000)
                expect(page.locator('#registry-status')).to_have_text(re.compile('The Registry changed'),timeout=5000)
                assert page.locator('#catalog-list button[role=option]').count()==0
                snap=self.snapshot(page)
                cat=next(r for r in snap['requests'].values() if r['path']=='/api/v1/catalog')
                cats=next(r for r in snap['requests'].values() if r['path']=='/api/v1/categories')
                assert cat['body']['catalog_revision']==self.fixture_revisions['main'] and cats['body']['catalog_revision']==self.fixture_revisions['other']
                proof={'catalog_A_categories_B':True,'catalog_rows_removed':True,'recovery_has_no_selection_obligation':True};keep=True
            elif phase=='E-03':
                self.force(page,'catalog')
                expect(page.locator('#category-state')).to_have_text(re.compile('revision_mismatch'),timeout=5000)
                self.click(page)
                expect(page.locator('#inspector')).to_have_text(re.compile('Registered package versions'),timeout=5000)
                snap=self.snapshot(page);detail=[r for r in snap['requests'].values() if '/api/v1/tools/' in r['path']][-1]
                assert detail['status']==200 and detail['body']['catalog_revision']==self.fixture_revisions['other']
                proof={'categories_A_catalog_B':True,'detail_B_200':True,'categories_stale':True}
            elif phase=='E-04':
                page.goto(self.base+'/#catalog');proof=self.ready(page,pending,self.fixture_revisions['main'])
                self.ledger.add('proven_ready',request_ids=proof['request_ids'],revision=proof['revision']);self.switch('other');self.active['stage']='ready_click';self.click(page);self.stale_reload(page)
            elif phase=='E-05':
                assert retained is not None,'E-02 page unavailable: recovery INCOMPLETE'
                page.unroute_all();self.ledger.add('E05_routes_removed');self.switch('other');page.click('#reload')
                proof=self.ready(page,pending,self.fixture_revisions['other'])
                assert not any('/api/v1/tools/' in r['path'] for r in self.snapshot(page)['requests'].values()),'E-02/E-05 must not invent a selection obligation'
        except Exception as exc:
            outcome='FAIL';error={'class':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()};keep=False
        finally:
            snapshot=None;references=[]
            if page:
                try:snapshot=self.snapshot(page)
                except Exception as exc:error=error or {'class':'SnapshotFailure','message':str(exc)};outcome='INCOMPLETE'
                if snapshot and snapshot['overflow']:outcome='INCOMPLETE';self.stop='browser observer event bound exceeded'
            save_trace=outcome!='PASS' or phase in ('E-02','E-03','E-05') or phase not in self.saved_success
            if context:
                if save_trace:
                    directory=self.out/'traces';directory.mkdir(exist_ok=True);trace=directory/(label+'.zip');shot=directory/(label+'.png')
                    try:
                        page.screenshot(path=str(shot),full_page=True,timeout=10000);references.append(str(shot.relative_to(self.out)))
                        context.tracing.stop(path=str(trace));references.append(str(trace.relative_to(self.out)))
                        if outcome!='PASS':self.failures+=1
                        else:self.saved_success.add(phase)
                    except Exception as exc:outcome='INCOMPLETE';error=error or {'class':'EvidenceFailure','message':str(exc)};self.stop='mandatory evidence capture incomplete'
                else:context.tracing.stop()
                if not keep:context.close()
            events=self.ledger.slice(start_index)
            record={'phase':phase,'index':index,'label':label,'outcome':outcome,'stage':self.active['stage'],'seconds':time.perf_counter()-began,'error':error,'readiness_proof':proof,'browser':snapshot,'host_events':events,'evidence':references,'clock_rule':'Order within each domain; correlated by seq; browser and host clock values are never subtracted'}
            with (self.out/'iterations.jsonl').open('a',encoding='utf-8') as stream:stream.write(json.dumps(record,ensure_ascii=True)+'\n');stream.flush()
            self.results.append(record);self.active=None
            if self.failures>=3:self.stop='3 captured failing traces'
            self.progress(stage='iteration_complete')
        if keep:return context,page,pending
        return None
    def run(self):
        recovery=None
        try:
            for i in range(1,self.args.samples+1):self.iteration('E-01',i)
            recovery=self.iteration('E-02',1)
            self.iteration('E-03',1)
            for i in range(1,self.args.samples+1):self.iteration('E-04',i)
            if recovery:self.iteration('E-05',1,recovery);recovery=None
        except Exception as exc:self.stop=self.stop or str(exc)
        finally:
            if recovery:recovery[0].close()
            self.browser.close();self.playwright.stop();self.server.shutdown();self.server.server_close();self.thread.join(timeout=10)
            # Verify containment before recursively removing only this worker's temporary files.
            assert self.temporary.resolve().is_relative_to(self.out.resolve())
            shutil.rmtree(self.temporary)
            phases={}
            for phase,target in TARGETS.items():
                rows=[r for r in self.results if r['phase']==phase]
                phases[phase]={'target':target,'completed':len(rows),'pass':sum(r['outcome']=='PASS' for r in rows),'fail':sum(r['outcome']=='FAIL' for r in rows),'incomplete_iterations':sum(r['outcome']=='INCOMPLETE' for r in rows),'target_status':'COMPLETE' if len(rows)==target and all(r['outcome']!='INCOMPLETE' for r in rows) else 'INCOMPLETE'}
            save(self.out/'summary.json',{'environment':self.environment,'phases':phases,'stop':self.stop,'failing_traces':self.failures,'seconds':time.perf_counter()-self.start,'peak_connections':self.ledger.peak_connections,'peak_readers':self.ledger.peak_readers,'fixture_revisions':self.fixture_revisions,'b10_status':'OPEN / DEFERRED P3; diagnostics only'})
            self.progress(stage='finished')


def supervise(args):
    args.out=args.out.resolve();args.out.mkdir(parents=True,exist_ok=False)
    temp=args.out/'_temporary';temp.mkdir();env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONIOENCODING':'utf-8','TEMP':str(temp),'TMP':str(temp),'TMPDIR':str(temp)}
    limit=min(4*GIB,int(available_ram()*.7));start=time.perf_counter();peak=0;stop=None;samples=[]
    save(args.out/'supervisor-start.json',{'source_sha':BASE,'deadline_seconds':args.seconds,'memory_limit_bytes':limit,'available_ram_fraction':.7,'per_process_limit_bytes':int(1.5*GIB),'evidence_limit_bytes':512*1024**2,'temp_artifacts_limit_bytes':2*GIB,'samples':args.samples,'E01_E04_target':200,'max_failing_traces':3})
    with (args.out/'worker-first.log').open('wb') as stream:
        proc=subprocess.Popen([sys.executable,'-B','-m','tools.c4.diagnostics.b10_diagnostics','--worker','--out',str(args.out),'--samples',str(args.samples),'--seconds',str(args.seconds)],cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=os.name!='nt',creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW) if os.name=='nt' else 0)
        try:
            while proc.poll() is None:
                rows=owned(processes(),proc.pid)
                missing=[pid for pid,(_,rss,_) in rows.items() if rss is None]
                rss=sum(row[1] or 0 for row in rows.values());peak=max(peak,rss)
                disk=disk_bytes(args.owned_disk_root or args.out);evidence=disk_bytes(args.out,exclude=temp)
                record={'t_seconds':time.perf_counter()-start,'rss_bytes':rss,'owned_pids':list(rows),'disk_bytes':disk,'evidence_bytes':evidence,'missing_memory_pids':missing};samples.append(record)
                if missing:stop='owned-process memory accounting unavailable'
                elif rss>limit or any((row[1] or 0)>int(1.5*GIB) for row in rows.values()):stop='owned memory bound'
                elif disk>2*GIB or evidence>512*1024**2:stop='owned disk/evidence bound'
                elif time.perf_counter()-start>=args.seconds:stop='supervisor global monotonic deadline'
                if stop:terminate_worker(proc);break
                try:proc.wait(timeout=1)
                except subprocess.TimeoutExpired:pass
        finally:
            if proc.poll() is None:terminate_worker(proc)
    save(args.out/'resources-first.json',{'worker_exit':proc.returncode,'stop':stop,'peak_rss_bytes':peak,'memory_limit_bytes':limit,'seconds':time.perf_counter()-start,'samples':samples})
    if not (args.out/'summary.json').exists():
        progress=json.loads((args.out/'progress.json').read_text()) if (args.out/'progress.json').exists() else None
        save(args.out/'summary.json',{'source_sha':BASE,'diagnostic_sha':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),'status':'INCOMPLETE','stop':stop or 'worker failed before summary','last_progress':progress,'phases':{phase:{'target':target,'target_status':'INCOMPLETE'} for phase,target in TARGETS.items()}})
    print(json.dumps(json.loads((args.out/'summary.json').read_text()),ensure_ascii=True))
    return 1 if stop or proc.returncode!=0 else 0


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True);parser.add_argument('--samples',type=int,default=200);parser.add_argument('--seconds',type=int,default=1200);parser.add_argument('--owned-disk-root',type=Path);parser.add_argument('--worker',action='store_true');args=parser.parse_args()
    if not 1<=args.samples<=200 or not 1<=args.seconds<=1200:parser.error('sample/deadline exceeds approved bounds')
    if args.worker:
        Diagnostic(args).run();return 0
    return supervise(args)
if __name__=='__main__':sys.exit(main())
