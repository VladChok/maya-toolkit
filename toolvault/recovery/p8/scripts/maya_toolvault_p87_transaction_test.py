#!/usr/bin/env python3
"""P8.7: transaction engine SANDBOX TEST ONLY. No real Maya install switch."""
import argparse, hashlib, json, os, tempfile, uuid
from pathlib import Path, PureWindowsPath
from datetime import datetime, timezone

COUNTS = {'PlugIt':291, 'ziRail':10, 'Quick Copy Paste':1}
CLEAN = PureWindowsPath(r'<LOCAL_PATH>')

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def inside(child,parent):
    return PureWindowsPath(parent) in PureWindowsPath(child).parents

def validate(data,maya_dir):
    if data.get('schema')!='maya_toolvault_p85_transaction_draft_v0.1' or data.get('policy')!='READ_ONLY_NO_INSTALL' or data.get('install_authorized') is not False: raise ValueError('Invalid P8.5 contract')
    pkgs=data.get('packages',{})
    if set(pkgs)!=set(COUNTS):raise ValueError('Package set mismatch')
    root=PureWindowsPath(maya_dir)/'2026'
    seen=set(); results={}
    for name,count in COUNTS.items():
        block=pkgs[name]; entries=block.get('entries',[])
        if len(entries)!=count or block.get('checked')!=count or block.get('files')!=count or block.get('issues')!={} or block.get('state')!='STAGED_READ_ONLY':raise ValueError('Invalid package: '+name)
        for e in entries:
            src=PureWindowsPath(e['source']); dst=PureWindowsPath(e['destination']); h=e['sha256']
            if not inside(src,CLEAN) or not (inside(dst,root/'scripts') or dst.parent==root/'plug-ins'):raise ValueError('Path outside allowed roots')
            if name=='PlugIt' and not inside(dst,root/'scripts'/'PlugIt'):raise ValueError('PlugIt destination mismatch')
            if name=='Quick Copy Paste' and dst!=root/'scripts'/'idTools.py':raise ValueError('Quick Copy destination mismatch')
            if name=='ziRail' and not (inside(dst,root/'scripts') or dst.parent==root/'plug-ins'):raise ValueError('ziRail destination mismatch')
            if e.get('operation')!='CREATE_ONLY' or e.get('rollback')!='DELETE_ONLY_IF_SHA256_MATCHES' or len(h)!=64 or any(c not in '0123456789abcdef' for c in h):raise ValueError('Invalid operation/hash')
            if str(dst).casefold() in seen:raise ValueError('Duplicate destination')
            seen.add(str(dst).casefold())
        results[name]=count
    return results

def check_real(data,package):
    rows=[]
    for e in data['packages'][package]['entries']:
        src,dst=Path(e['source']),Path(e['destination']); status='READY'
        if not src.is_file() or src.is_symlink():status='SOURCE_MISSING_OR_LINK'
        elif sha(src)!=e['sha256']:status='SOURCE_HASH_MISMATCH'
        elif dst.exists() or dst.is_symlink():status='DEST_EXISTS'
        elif any(p.is_symlink() for p in dst.parents if p.exists()):status='PARENT_SYMLINK'
        rows.append(status)
    return rows

def journal_write(path,obj):
    temp=path.with_name(path.name+'.tmp')
    with open(temp,'x',encoding='utf-8') as f:
        json.dump(obj,f,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(temp,path)

def install_sandbox(root,package,count):
    root.mkdir(parents=True,exist_ok=False)
    source=root/'source';target=root/'maya';source.mkdir();target.mkdir()
    journal=root/'journal.json';j={'schema':'p87_sandbox_journal_v1','package':package,'state':'IN_PROGRESS','entries':[]}
    journal_write(journal,j)
    for i in range(count):
        payload=('P87 SANDBOX TEST %s %s'%(package,i)).encode()
        src=source/('item_%04d.dat'%i);src.write_bytes(payload)
        dst=target/('item_%04d.dat'%i)
        if dst.exists():raise RuntimeError('Sandbox collision')
        # Journal INTENT before create, to allow crash recovery
        j['entries'].append({'destination':str(dst),'sha256':hashlib.sha256(payload).hexdigest(),'status':'INTENT'})
        journal_write(journal,j)
        with dst.open('xb') as f:f.write(payload);f.flush();os.fsync(f.fileno())
        if sha(dst)!=j['entries'][-1]['sha256']:raise RuntimeError('Post-copy hash mismatch')
        j['entries'][-1]['status']='CREATED';journal_write(journal,j)
    j['state']='COMMITTED';journal_write(journal,j)
    return journal

def rollback_sandbox(journal,root):
    j=json.loads(journal.read_text(encoding='utf-8')); removed=0; skipped=0
    for e in reversed(j['entries']):
        dst=Path(e['destination'])
        if root not in dst.parents:raise RuntimeError('Rollback outside sandbox')
        if dst.is_symlink() or not dst.is_file() or sha(dst)!=e['sha256']:
            skipped+=1;continue
        dst.unlink();removed+=1
    return removed,skipped

def main():
    p=argparse.ArgumentParser(description='P8.7 sandbox transaction test, NEVER installs into Maya')
    p.add_argument('--staging',required=True);p.add_argument('--maya-dir',default=str(Path.home()/'Documents'/'maya'))
    p.add_argument('--package',choices=list(COUNTS),default='PlugIt');p.add_argument('--report')
    a=p.parse_args();data=json.loads(Path(a.staging).read_text(encoding='utf-8-sig'))
    validated=validate(data,a.maya_dir)
    result={'schema':'maya_toolvault_p87_sandbox_test_v0.1','created_utc':datetime.now(timezone.utc).isoformat(),'mode':'SANDBOX_ONLY','install_executed':False,'package':a.package,'validated_packages':validated,'issues':[]}
    if os.name!='nt':result['real_target_read_only_check']='NOT_RUN_NON_WINDOWS'
    else:
        states=check_real(data,a.package)
        result['real_target_read_only_check']={'READY':states.count('READY'),'other':{x:states.count(x) for x in set(states) if x!='READY'}}
        if states.count('READY')!=COUNTS[a.package]:result['issues'].append('REAL_PREFLIGHT_NOT_READY')
    with tempfile.TemporaryDirectory(prefix='maya_toolvault_p87_') as t:
        sandbox=Path(t)/('test_'+uuid.uuid4().hex)
        j=install_sandbox(sandbox,a.package,COUNTS[a.package]);result['sandbox_created']=len(json.loads(j.read_text())['entries'])
        removed,skipped=rollback_sandbox(j,sandbox)
        result['sandbox_rollback_removed']=removed;result['sandbox_rollback_skipped']=skipped
        if removed!=COUNTS[a.package] or skipped:result['issues'].append('SANDBOX_ROLLBACK_FAILED')
    result['decision']='SANDBOX_TEST_PASSED_NOT_INSTALL_AUTHORIZED' if not result['issues'] else 'REVIEW_REQUIRED'
    report=Path(a.report) if a.report else Path(os.environ.get('TEMP',tempfile.gettempdir()))/'maya_toolvault_p87_sandbox_test.json'
    report.parent.mkdir(parents=True,exist_ok=True);report.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='validated_packages'},indent=2));print('REPORT:',report)
if __name__=='__main__':main()
