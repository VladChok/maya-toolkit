#!/usr/bin/env python3
"""ToolVault P8.5: read-only transaction staging and rollback design. NO INSTALL."""
import argparse, collections, datetime, hashlib, json, os, tempfile
from pathlib import Path

SOURCE_ROOT = Path(r'<LOCAL_PATH>')
PACKAGES = ('PlugIt', 'ziRail', 'Quick Copy Paste')

def sha256(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
    return h.hexdigest()

def norm(p): return os.path.normcase(os.path.abspath(str(p)))
def within(p, root):
    try: return os.path.commonpath([norm(p),norm(root)]) == norm(root)
    except ValueError: return False

def symlink_in_path(p):
    p=Path(p)
    while True:
        if p.is_symlink(): return True
        if p==p.parent: return False
        p=p.parent

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--preflight',required=True)
    a.add_argument('--plan',required=True)
    a.add_argument('--maya-dir',required=True)
    args=a.parse_args()
    pre=json.loads(Path(args.preflight).read_text(encoding='utf-8-sig'))
    plan=json.loads(Path(args.plan).read_text(encoding='utf-8-sig'))
    if pre.get('schema')!='maya_toolvault_p82_preflight_v0.2' or plan.get('schema')!='maya_toolvault_p84_install_plan_v0.1': raise SystemExit('STOP: schema mismatch')
    if plan.get('install_authorized') is not False or plan.get('blockers'): raise SystemExit('STOP: unsafe plan')
    target=Path(args.maya_dir)/'2026'
    if norm(target)!=norm(pre.get('target_2026','')) or norm(Path(args.maya_dir))!=norm(plan.get('maya_user_dir','')): raise SystemExit('STOP: Maya root mismatch')
    rows=pre.get('files',[])
    if len(rows)!=302: raise SystemExit('STOP: unexpected row count')
    results={}
    seen=set()
    for pkg in PACKAGES:
        selected=[r for r in rows if r.get('package')==pkg]
        issues=[]; entries=[]
        for r in selected:
            src,dst=Path(r['source']),Path(r['destination'])
            if not within(src,SOURCE_ROOT) or not within(dst,target): issues.append('OUT_OF_SCOPE');continue
            if norm(dst) in seen: issues.append('DUPLICATE_TARGET');continue
            seen.add(norm(dst))
            if symlink_in_path(src) or symlink_in_path(dst): issues.append('SYMLINK');continue
            if not src.is_file(): issues.append('SOURCE_MISSING');continue
            actual=sha256(src)
            expected=r.get('source_actual_sha256')
            if not expected or actual.lower()!=expected.lower(): issues.append('SOURCE_CHANGED');continue
            if r.get('manifest_hash_present') and actual.lower()!=str(r.get('source_manifest_sha256','')).lower(): issues.append('MANIFEST_MISMATCH');continue
            if dst.exists(): issues.append('DESTINATION_EXISTS');continue
            entries.append({'source':str(src),'destination':str(dst),'sha256':actual,'operation':'CREATE_ONLY','rollback':'DELETE_ONLY_IF_SHA256_MATCHES'})
        expected_count=plan.get('packages',{}).get(pkg,{}).get('files')
        if expected_count!=len(selected): issues.append('PLAN_COUNT_MISMATCH')
        results[pkg]={'files':len(selected),'checked':len(entries),'issues':dict(collections.Counter(issues)),'state':'BLOCKED' if issues else 'STAGED_READ_ONLY','entries':entries}
    out={'schema':'maya_toolvault_p85_transaction_draft_v0.1','policy':'READ_ONLY_NO_INSTALL','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(), 'install_authorized':False,'installer_present':False,'rollback_executed':False,'note':'Transaction blueprint only. No file operations in Maya. Rollback would remove only own created files after hash verification; never delete existing files.', 'packages':results}
    path=Path(tempfile.gettempdir())/('maya_toolvault_p85_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')
    path.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print('P8.5 report:',path)
    for name,x in results.items(): print(name, x['state'],x['checked'],'/',x['files'],x['issues'])
    print('NO INSTALLATION PERFORMED')

if __name__=='__main__': main()
