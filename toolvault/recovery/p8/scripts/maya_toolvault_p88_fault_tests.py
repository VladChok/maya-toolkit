#!/usr/bin/env python3
"""P8.8 fault-injection tests. Only creates files in TemporaryDirectory; NEVER installs into Maya."""
import argparse, hashlib, json, os, tempfile, uuid
from pathlib import Path, PureWindowsPath
from datetime import datetime, timezone

EXPECTED={'PlugIt':291,'ziRail':10,'Quick Copy Paste':1}
CLEAN=PureWindowsPath(r'<LOCAL_PATH>')

def digest(data):return hashlib.sha256(data).hexdigest()
def hash_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def atomic_journal(path,obj):
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with temp.open('x',encoding='utf-8') as f:
            json.dump(obj,f,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()
def within(child,parent):return PureWindowsPath(parent) in PureWindowsPath(child).parents

def validate(data,maya):
    if data.get('schema')!='maya_toolvault_p85_transaction_draft_v0.1' or data.get('policy')!='READ_ONLY_NO_INSTALL' or data.get('install_authorized') is not False:raise ValueError('P8.5 contract mismatch')
    if set(data.get('packages',{}))!=set(EXPECTED):raise ValueError('Package set mismatch')
    root=PureWindowsPath(maya)/'2026';seen=set()
    for pkg,n in EXPECTED.items():
        block=data['packages'][pkg]
        if block.get('state')!='STAGED_READ_ONLY' or block.get('issues')!={} or block.get('checked')!=n or block.get('files')!=n or len(block.get('entries',[]))!=n:raise ValueError('Package mismatch: '+pkg)
        for e in block['entries']:
            src,dst=PureWindowsPath(e['source']),PureWindowsPath(e['destination']);h=e.get('sha256','')
            if not within(src,CLEAN):raise ValueError('Source outside CLEAN')
            if not (within(dst,root/'scripts') or dst.parent==root/'plug-ins'):raise ValueError('Target outside Maya 2026 scripts/plug-ins')
            if pkg=='PlugIt' and not within(dst,root/'scripts'/'PlugIt'):raise ValueError('PlugIt path')
            if pkg=='Quick Copy Paste' and dst!=root/'scripts'/'idTools.py':raise ValueError('Quick Copy path')
            if e.get('operation')!='CREATE_ONLY' or e.get('rollback')!='DELETE_ONLY_IF_SHA256_MATCHES' or len(h)!=64 or any(c not in '0123456789abcdef' for c in h):raise ValueError('Bad entry contract')
            k=str(dst).casefold()
            if k in seen:raise ValueError('Duplicate destination')
            seen.add(k)
    return sum(EXPECTED.values())

def install(root,payloads,interrupt_after=None):
    srcdir=root/'source';dstroot=root/'target';srcdir.mkdir(exist_ok=True);dstroot.mkdir(exist_ok=True)
    journal=root/'journal.json';j={'schema':'p88_sandbox_journal_v1','state':'IN_PROGRESS','entries':[]}
    atomic_journal(journal,j)
    for idx,payload in enumerate(payloads):
        src=srcdir/('%03d.bin'%idx);dst=dstroot/('%03d.bin'%idx)
        if not src.exists():src.write_bytes(payload)
        if hash_file(src)!=digest(payload):raise RuntimeError('SOURCE_HASH_MISMATCH')
        if dst.exists() or dst.is_symlink():raise FileExistsError('DEST_EXISTS')
        j['entries'].append({'destination':str(dst),'sha256':digest(payload),'state':'INTENT'})
        atomic_journal(journal,j)
        with dst.open('xb') as f:
            f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
        if hash_file(dst)!=digest(payload):raise RuntimeError('COPY_HASH_MISMATCH')
        j['entries'][-1]['state']='CREATED';atomic_journal(journal,j)
        if interrupt_after==idx+1:raise InterruptedError('SIMULATED_INTERRUPT')
    j['state']='COMMITTED';atomic_journal(journal,j)
    return journal

def rollback(journal,root):
    j=json.loads(journal.read_text(encoding='utf-8'))
    removed=0;skipped=0
    for e in reversed(j['entries']):
        p=Path(e['destination'])
        if root not in p.parents:raise RuntimeError('ROLLBACK_ESCAPE')
        if p.is_symlink() or not p.is_file() or hash_file(p)!=e['sha256']:
            skipped+=1;continue
        p.unlink();removed+=1
    return removed,skipped

def tests():
    outcomes={}
    with tempfile.TemporaryDirectory(prefix='maya_toolvault_p88_') as t:
        base=Path(t)
        # Full commit + safe rollback
        root=base/'normal';root.mkdir();j=install(root,[b'one',b'two']);r,s=rollback(j,root)
        outcomes['commit_and_rollback']=(r,s)==(2,0)
        # Existing destination must never be overwritten
        root=base/'collision';root.mkdir();(root/'target').mkdir();(root/'target'/'000.bin').write_bytes(b'USER DATA')
        try:install(root,[b'new']);blocked=False
        except FileExistsError:blocked=True
        outcomes['existing_file_preserved']=blocked and (root/'target'/'000.bin').read_bytes()==b'USER DATA'
        # Corrupt source before copy (simulate by replacing expected source)
        root=base/'corrupt';root.mkdir();(root/'source').mkdir();(root/'source'/'000.bin').write_bytes(b'CORRUPT')
        try:install(root,[b'EXPECTED']);blocked=False
        except RuntimeError as e:blocked=str(e)=='SOURCE_HASH_MISMATCH'
        outcomes['corrupt_source_blocked']=blocked and not (root/'target'/'000.bin').exists()
        # Interrupted transaction recovers through journal
        root=base/'interrupt';root.mkdir()
        try:install(root,[b'a',b'b',b'c'],interrupt_after=2);interrupted=False
        except InterruptedError:interrupted=True
        r,s=rollback(root/'journal.json',root)
        outcomes['interrupted_transaction_recovered']=interrupted and (r,s)==(2,0) and not list((root/'target').glob('*.bin'))
        # Modified installed file must be preserved on rollback
        root=base/'modified';root.mkdir();j=install(root,[b'original']);(root/'target'/'000.bin').write_bytes(b'USER EDIT')
        r,s=rollback(j,root)
        outcomes['modified_file_preserved']= (r,s)==(0,1) and (root/'target'/'000.bin').read_bytes()==b'USER EDIT'
        # Symlink destination must be blocked; skip if platform does not permit symlink creation
        root=base/'symlink';root.mkdir();(root/'target').mkdir();outside=root/'outside';outside.write_bytes(b'OUTSIDE')
        try:
            (root/'target'/'000.bin').symlink_to(outside)
            try:install(root,[b'new']);blocked=False
            except FileExistsError:blocked=True
            outcomes['symlink_destination_blocked']=blocked and outside.read_bytes()==b'OUTSIDE'
        except (OSError,NotImplementedError):outcomes['symlink_destination_blocked']='SKIPPED_OS_RESTRICTION'
    return outcomes

def main():
    ap=argparse.ArgumentParser(description='P8.8 sandbox-only negative tests. No Maya installation capability.')
    ap.add_argument('--staging',required=True);ap.add_argument('--maya-dir',default=str(Path.home()/'Documents'/'maya'));ap.add_argument('--report')
    a=ap.parse_args();data=json.loads(Path(a.staging).read_text(encoding='utf-8-sig'))
    validated=validate(data,a.maya_dir);results=tests()
    failures=[k for k,v in results.items() if v is False]
    out={'schema':'maya_toolvault_p88_fault_tests_v0.1','created_utc':datetime.now(timezone.utc).isoformat(),'mode':'SANDBOX_ONLY','install_executed':False,'validated_staging_entries':validated,'tests':results,'failures':failures,'decision':'SANDBOX_NEGATIVE_TESTS_PASSED_NOT_INSTALL_AUTHORIZED' if not failures else 'BLOCKED'}
    path=Path(a.report) if a.report else Path(os.environ.get('TEMP',tempfile.gettempdir()))/'maya_toolvault_p88_fault_tests.json'
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(out,indent=2),encoding='utf-8')
    print(json.dumps(out,indent=2));print('REPORT:',path)
if __name__=='__main__':main()
