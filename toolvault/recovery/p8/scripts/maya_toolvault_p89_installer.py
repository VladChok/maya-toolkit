#!/usr/bin/env python3
"""P8.9 review candidate. Default preflight; install requires explicit opt-in.
No vendor code is executed or native plugins loaded. Windows only.
"""
import argparse, hashlib, json, os, sys, tempfile, uuid
from pathlib import Path, PureWindowsPath
from datetime import datetime, timezone

EXPECTED = {'PlugIt':291, 'ziRail':10, 'Quick Copy Paste':1}
CLEAN = PureWindowsPath(r'<LOCAL_PATH>')
CONFIRM = 'I AUTHORIZE MAYA TOOLVAULT INSTALL'

def now(): return datetime.now(timezone.utc).isoformat()
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def inside(c,p):
    c,p=PureWindowsPath(c),PureWindowsPath(p)
    return c!=p and p in c.parents
def no_links(path):
    return not any(p.is_symlink() for p in (path,*path.parents))
def write_json(path,obj,exclusive=False):
    path=Path(path)
    if not no_links(path):raise RuntimeError('JOURNAL_SYMLINK')
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with temp.open('xb') as f:
            b=json.dumps(obj,indent=2,ensure_ascii=False).encode('utf-8')
            f.write(b);f.flush();os.fsync(f.fileno())
        if exclusive:
            # Hard link creates destination exclusively, refusing to overwrite existing journals.
            os.link(temp,path)
        else:
            if not path.is_file() or path.is_symlink():raise RuntimeError('JOURNAL_MISSING_OR_LINK')
            os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()

def load_plan(staging,maya):
    d=json.loads(Path(staging).read_text(encoding='utf-8-sig'))
    if d.get('schema')!='maya_toolvault_p85_transaction_draft_v0.1' or d.get('policy')!='READ_ONLY_NO_INSTALL' or d.get('install_authorized') is not False or d.get('installer_present') is not False or d.get('rollback_executed') is not False:
        raise RuntimeError('STAGING_CONTRACT_INVALID')
    if set(d.get('packages',{}))!=set(EXPECTED):raise RuntimeError('PACKAGE_SET_INVALID')
    root=PureWindowsPath(maya)/'2026'; seen=set(); out={}
    for name,count in EXPECTED.items():
        block=d['packages'][name];entries=block.get('entries',[])
        if block.get('state')!='STAGED_READ_ONLY' or block.get('issues')!={} or block.get('checked')!=count or block.get('files')!=count or len(entries)!=count:
            raise RuntimeError('PACKAGE_CONTRACT_INVALID:'+name)
        out[name]=[]
        for e in entries:
            src=PureWindowsPath(e.get('source',''));dst=PureWindowsPath(e.get('destination',''));h=e.get('sha256','')
            if e.get('operation')!='CREATE_ONLY' or e.get('rollback')!='DELETE_ONLY_IF_SHA256_MATCHES' or len(h)!=64 or any(x not in '0123456789abcdef' for x in h):raise RuntimeError('ENTRY_CONTRACT_INVALID')
            if not inside(src,CLEAN):raise RuntimeError('SOURCE_OUTSIDE_CLEAN')
            if not (inside(dst,root/'scripts') or dst.parent==root/'plug-ins'):raise RuntimeError('DEST_OUTSIDE_MAYA')
            if name=='PlugIt' and not inside(dst,root/'scripts'/'PlugIt'):raise RuntimeError('PLUGIT_BAD_PATH')
            if name=='Quick Copy Paste' and dst!=root/'scripts'/'idTools.py':raise RuntimeError('QUICK_COPY_BAD_PATH')
            if name=='ziRail' and not (inside(dst,root/'scripts') or dst.parent==root/'plug-ins'):raise RuntimeError('ZIRAIL_BAD_PATH')
            key=str(dst).casefold()
            if key in seen:raise RuntimeError('DUPLICATE_DEST')
            seen.add(key);out[name].append({'source':str(src),'destination':str(dst),'sha256':h})
    return out

def verify(entries):
    problems=[]
    for i,e in enumerate(entries):
        src,dst=Path(e['source']),Path(e['destination'])
        try:
            if not no_links(src):raise RuntimeError('SOURCE_LINK')
            if not src.is_file():raise RuntimeError('SOURCE_MISSING')
            if sha(src)!=e['sha256']:raise RuntimeError('SOURCE_HASH')
            if not no_links(dst):raise RuntimeError('DEST_PARENT_LINK')
            if dst.exists() or dst.is_symlink():raise RuntimeError('DEST_EXISTS')
            # Existing parent file, not directory, would prevent installation.
            for p in dst.parents:
                if p.exists() and not p.is_dir():raise RuntimeError('PARENT_NOT_DIR')
        except (OSError,RuntimeError) as exc:problems.append({'index':i,'reason':str(exc) if isinstance(exc,RuntimeError) else type(exc).__name__})
    return problems

def safe_dir(path):
    if not no_links(path):raise RuntimeError('DIRECTORY_LINK')
    path.mkdir(parents=True,exist_ok=True)
    if not no_links(path):raise RuntimeError('DIRECTORY_LINK_AFTER_CREATE')

def install(entries,journal):
    # Journal is exclusively created before any Maya destination writes.
    j={'schema':'maya_toolvault_p89_journal_v0.1','state':'IN_PROGRESS','created_utc':now(),
       'entries':[],'target_root':str(Path(entries[0]['destination']).parents[1])}
    write_json(journal,j,exclusive=True)
    try:
        for e in entries:
            src,dst=Path(e['source']),Path(e['destination'])
            if not no_links(src) or not src.is_file() or sha(src)!=e['sha256']:raise RuntimeError('SOURCE_CHANGED')
            if not no_links(dst) or dst.exists() or dst.is_symlink():raise RuntimeError('DEST_CONFLICT')
            safe_dir(dst.parent)
            if not no_links(dst) or dst.exists() or dst.is_symlink():raise RuntimeError('DEST_CONFLICT_AFTER_MKDIR')
            record={'destination':str(dst),'sha256':e['sha256'],'state':'INTENT'}
            j['entries'].append(record);write_json(journal,j)
            # Exclusive create: no overwrite; journal INTENT precedes creation.
            with dst.open('xb') as out,src.open('rb') as inp:
                for chunk in iter(lambda:inp.read(1024*1024),b''):out.write(chunk)
                out.flush();os.fsync(out.fileno())
            if sha(dst)!=e['sha256']:raise RuntimeError('COPY_HASH_MISMATCH')
            record['state']='CREATED';write_json(journal,j)
        j['state']='COMMITTED';write_json(journal,j)
    except BaseException:
        j['state']='INTERRUPTED'
        try:write_json(journal,j)
        except Exception:pass
        raise
    return len(j['entries'])

def rollback(journal,root):
    j=json.loads(Path(journal).read_text(encoding='utf-8'))
    if j.get('schema')!='maya_toolvault_p89_journal_v0.1' or j.get('state') not in ('COMMITTED','INTERRUPTED','IN_PROGRESS','ROLLBACK_PARTIAL'):
        raise RuntimeError('INVALID_JOURNAL_OR_STATE')
    root=PureWindowsPath(root)/'2026'; removed=0;skipped=[]
    for e in reversed(j['entries']):
        dst=PureWindowsPath(e['destination']);p=Path(e['destination'])
        if not (inside(dst,root/'scripts') or dst.parent==root/'plug-ins'):
            raise RuntimeError('ROLLBACK_OUTSIDE_MAYA')
        if e.get('state') not in ('INTENT','CREATED') or not no_links(p) or not p.is_file() or sha(p)!=e.get('sha256'):
            skipped.append(str(dst));continue
        p.unlink();removed+=1
    j['state']='ROLLED_BACK' if not skipped else 'ROLLBACK_PARTIAL'
    j['rollback_utc']=now();j['rollback_removed']=removed;j['rollback_skipped']=skipped
    write_json(journal,j)
    return removed,len(skipped)

def main():
    p=argparse.ArgumentParser(description='P8.9 candidate installer. DEFAULT PREFLIGHT. No auto-run in Maya.')
    p.add_argument('command',nargs='?',choices=['preflight','install','rollback'],default='preflight')
    p.add_argument('--staging');p.add_argument('--maya-dir',default=str(Path.home()/'Documents'/'maya'))
    p.add_argument('--package',choices=list(EXPECTED));p.add_argument('--journal')
    p.add_argument('--confirm',default='');p.add_argument('--report')
    a=p.parse_args()
    if os.name!='nt':raise SystemExit('BLOCKED: WINDOWS_REQUIRED')
    if a.command in ('preflight','install'):
        if not a.staging or not a.package:raise SystemExit('BLOCKED: --staging and --package required')
        plan=load_plan(a.staging,a.maya_dir);entries=plan[a.package]
        problems=verify(entries)
        if a.command=='install':
            if a.confirm!=CONFIRM:raise SystemExit('BLOCKED: EXPLICIT_INSTALL_AUTHORIZATION_REQUIRED')
            if problems:raise SystemExit('BLOCKED: PREFLIGHT_FAILED '+str(problems[:5]))
            if not a.journal:raise SystemExit('BLOCKED: --journal required')
            jp=Path(a.journal)
            # Keep journals outside the Maya target tree and source CLEAN.
            if inside(str(PureWindowsPath(jp)),PureWindowsPath(a.maya_dir)) or inside(str(PureWindowsPath(jp)),CLEAN):raise SystemExit('BLOCKED: JOURNAL_LOCATION')
            safe_dir(jp.parent)
            if jp.exists() or jp.is_symlink():raise SystemExit('BLOCKED: JOURNAL_EXISTS')
            count=install(entries,jp)
            result={'command':'install','state':'COMMITTED','files':count,'journal':str(jp)}
        else:
            result={'command':'preflight','package':a.package,'files':len(entries),'issues':problems,'decision':'READY_FOR_REVIEW_NOT_INSTALL' if not problems else 'BLOCKED','install_executed':False}
    else:
        if not a.journal or a.confirm!='I AUTHORIZE MAYA TOOLVAULT ROLLBACK':raise SystemExit('BLOCKED: ROLLBACK_REQUIRES_JOURNAL_AND_CONFIRMATION')
        removed,skipped=rollback(a.journal,a.maya_dir)
        result={'command':'rollback','removed':removed,'skipped':skipped,'decision':'COMPLETE' if not skipped else 'PARTIAL_REVIEW_REQUIRED'}
    result['schema']='maya_toolvault_p89_result_v0.1';result['created_utc']=now()
    if a.report:
        rp=Path(a.report);safe_dir(rp.parent)
        if rp.exists() or rp.is_symlink():raise SystemExit('BLOCKED: REPORT_EXISTS')
        write_json(rp,result,exclusive=True)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
