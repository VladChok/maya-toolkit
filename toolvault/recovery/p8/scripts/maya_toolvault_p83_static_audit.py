"""ToolVault P8.3: static/read-only source and destination audit. Never imports vendor code."""
import argparse, ast, collections, datetime, hashlib, json, os, re
from pathlib import Path

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--manifest',required=True)
    ap.add_argument('--preflight',required=True)
    args=ap.parse_args()
    m=json.loads(Path(args.manifest).read_text(encoding='utf-8-sig'))
    p=json.loads(Path(args.preflight).read_text(encoding='utf-8-sig'))
    if m.get('schema')!='maya_toolvault_p8_source_manifest_v0.1' or p.get('schema') not in ('maya_toolvault_p82_preflight_v0.2',):
        raise SystemExit('STOP: unexpected input schema')
    if str(m.get('root','')).casefold()!=r'<LOCAL_PATH>':
        raise SystemExit('STOP: unexpected source root')
    files=p.get('files',[])
    if len(files)!=302 or p.get('duplicate_destinations') or any(x.get('status') not in ('NEW','NEW_NO_MANIFEST_HASH') for x in files):
        raise SystemExit('STOP: P8.2 counts/statuses differ from expected clean preflight')
    report={'schema':'maya_toolvault_p83_static_audit_v0.1','policy':'READ_ONLY_NO_INSTALL_NO_VENDOR_EXECUTION',
            'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'input_files':len(files),'packages':{},'issues':[],'warnings':[], 'decision':'REVIEW_REQUIRED'}
    all_paths={str(Path(x['destination'])).casefold() for x in files}
    root=Path(m['root'])
    for x in files:
        pkg=x['package']; info=report['packages'].setdefault(pkg,{'files':0,'python_files':0,'imports':{},'syntax_errors':[],'unverified_manifest_hashes':0})
        info['files']+=1
        src=Path(x['source']); dest=Path(x['destination'])
        try: src.relative_to(root)
        except ValueError: report['issues'].append({'type':'SOURCE_OUTSIDE_CLEAN','path':str(src)});continue
        if src.is_symlink() or any(parent.is_symlink() for parent in list(src.parents) if parent!=root and root in parent.parents):
            report['issues'].append({'type':'SOURCE_SYMLINK','path':str(src)});continue
        if not src.is_file():report['issues'].append({'type':'SOURCE_MISSING','path':str(src)});continue
        actual=sha(src)
        if actual!=x.get('source_actual_sha256'):
            report['issues'].append({'type':'SOURCE_CHANGED_SINCE_P82','path':str(src)});continue
        if not x.get('manifest_hash_present'): info['unverified_manifest_hashes']+=1
        if x.get('manifest_hash_present') and actual!=x.get('source_manifest_sha256'):
            report['issues'].append({'type':'MANIFEST_HASH_MISMATCH','path':str(src)})
        if dest.exists() or dest.is_symlink(): report['issues'].append({'type':'DESTINATION_NOW_EXISTS','path':str(dest)})
        if any(parent.is_symlink() for parent in dest.parents):report['issues'].append({'type':'DESTINATION_PARENT_SYMLINK','path':str(dest)})
        if src.suffix.lower()=='.py':
            info['python_files']+=1
            try:
                tree=ast.parse(src.read_bytes(),filename=str(src))
                names=[]
                for n in ast.walk(tree):
                    if isinstance(n,ast.Import): names.extend(a.name for a in n.names)
                    elif isinstance(n,ast.ImportFrom): names.append('.'*n.level+(n.module or ''))
                info['imports'][str(src.relative_to(root))]=sorted(set(names))
            except (SyntaxError,UnicodeError,ValueError) as e:
                info['syntax_errors'].append({'file':str(src.relative_to(root)),'error':str(e)[:250]})
    if report['issues']:report['decision']='BLOCKED'
    output=Path(os.environ.get('TEMP',str(Path.home())))/('maya_toolvault_p83_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.json')
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('P8.3 report:',output)
    for pkg,info in report['packages'].items():
        print(pkg,':',info['files'],'files,',info['python_files'],'Python,',len(info['syntax_errors']),'syntax errors,',info['unverified_manifest_hashes'],'without P8 hash')
    print('Issues:',len(report['issues']),'Decision:',report['decision'])
    print('READ ONLY: no installation or vendor code execution.')
if __name__=='__main__':main()
