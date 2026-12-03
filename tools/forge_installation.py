"""FORGE P02 bootstrap ABI 1. Install and operate only an isolated integration layout."""
import argparse
import ctypes
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import uuid
import zipfile

ABI = 1
SCOPE = 'ISOLATED_INTEGRATION'
PILOT = 'OWNED_DISPOSABLE_PILOT'
PROFILE = 'p011-codex-0173'
VERSION = re.compile(r'[0-9]+\.[0-9]+\.[0-9]+(?:-rc\.[0-9]+)?\Z')
PIN = re.compile(r'[0-9a-f]{64}\Z')


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def plain(path):
    path=Path(os.path.abspath(path))
    for item in (*reversed(path.parents),path):
        if os.path.lexists(item):
            meta=item.lstat()
            check(not item.is_symlink() and not (getattr(meta,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
                  'LINK_DENIED')
    return path


def sha(path):
    with plain(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def read(path):
    return json.loads(plain(path).read_bytes())


def write(path, value):
    temp=plain(path.parent/(uuid.uuid4().hex+'.pending'))
    with temp.open('xb') as fp:
        fp.write((json.dumps(value,sort_keys=True,indent=2)+'\n').encode())
        fp.flush()
        os.fsync(fp.fileno())
    os.replace(temp,plain(path))


def local_pilot():
    # Use the account's registered Known Folder, including redirects. A client
    # environment variable cannot designate an additional permanent destination.
    buf=ctypes.create_unicode_buffer(260)
    check(ctypes.windll.shell32.SHGetFolderPathW(None,0x1c,None,0,buf)==0 and buf.value,'LOCAL_APP_DATA_UNAVAILABLE')
    return Path(buf.value)/'FORGE'


def permanent_kind(root):
    if root==Path('E:/apps/FORGE'):return 'PERMANENT_E'
    if os.name=='nt' and root==local_pilot():return 'PERMANENT_USER'
    return None


def pilot_root(root):
    return bool(permanent_kind(root)) or (
        root.is_relative_to(Path.home()) and tuple(n.casefold() for n in root.parts[-3:])==
        ('forge-pilot-stage','apps','forge'))


def layout(path):
    root=plain(path)
    if not pilot_root(root):
        check(root.name.casefold()=='forge' and root.parent.name.casefold()=='forge-p02-qa','ISOLATED_LAYOUT_REQUIRED')
    blocked=[Path.home()/'Documents/maya']
    permanent=[Path('E:/apps/FORGE')]
    if os.name=='nt':permanent.append(local_pilot())
    blocked.extend(p for p in permanent if root!=p)
    blocked.extend(Path(os.environ[n]) for n in ('MAYA_APP_DIR','MAYA_LOCATION') if os.environ.get(n))
    check(all(not root.is_relative_to(p.resolve()) for p in blocked),'WORKING_INSTALLATION_DENIED')
    return root


def initialize(path):
    root=layout(path)
    check(not pilot_root(root),'VERIFIED_PILOT_SETUP_REQUIRED')
    if root.exists():
        return identity(root)
    root.parent.mkdir(parents=True,exist_ok=True)
    staging=plain(root.parent/('init-'+uuid.uuid4().hex))
    staging.mkdir()
    for name in ('releases','sessions','settings'):
        (staging/name).mkdir()
    script=Path(__file__).resolve()
    shim=script.with_name('FORGE.cmd')
    if not shim.is_file():
        shim=script.parents[1]/'FORGE.cmd'
    shutil.copyfile(script,staging/'forge_installation.py')
    shutil.copyfile(shim,staging/'FORGE.cmd')
    write(staging/'identity.json',dict(scope=SCOPE,abi=ABI,root=str(root),id=str(uuid.uuid4())))
    write(staging/'state.json',dict(active=None,history=[],generation=0))
    (staging/'lifecycle.lock').write_bytes(b'0')
    staging.rename(root)
    return identity(root)


def site_key(root):
    key=hashlib.sha256(str(root).casefold().encode()).hexdigest()
    return r'Software\FORGE\PilotSites'+'\\'+key


def site_record(root):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,site_key(root)) as k:
            value,kind=winreg.QueryValueEx(k,'VerifiedInstallation')
    except FileNotFoundError:
        return None
    check(kind==winreg.REG_SZ,'SITE_TRUST_RECORD')
    return json.loads(value)


def directory_id(path):
    stat=plain(path).stat()
    check(stat.st_ino!=0,'DIRECTORY_ID_UNAVAILABLE')
    return [stat.st_dev,stat.st_ino]


def identity(root,*,directory=None):
    layout(root)
    folder=root if directory is None else plain(directory)
    marker=read(folder/'identity.json')
    scope=PILOT if pilot_root(root) else SCOPE
    check(Path(marker['root'])==root and marker['scope']==scope and marker['abi']==ABI,'LAYOUT_IDENTITY')
    if scope==PILOT:
        record=site_record(root)
        check(record and Path(record['root'])==root and record['id']==marker['id'] and
              record['kind']==(permanent_kind(root) or 'STAGING') and record['directory']==directory_id(folder)
              and record['bootstrap']==marker['bootstrap'],'EXTERNAL_SITE_BINDING')
        check(set(marker['bootstrap'])==set(PILOT_BOOT) and
              all(sha(folder/n)==v for n,v in marker['bootstrap'].items()),'PILOT_BOOTSTRAP_CHANGED')
    return marker


PILOT_BOOT=('forge_installation.py','forge_pilot_setup.py','FORGE.cmd','FORGE Operator.pyw')


@contextmanager
def lifecycle(root):
    import msvcrt
    from contextlib import nullcontext
    guard=nullcontext()
    if pilot_root(root):
        identity(root)
        # -I omits the script directory. Resolve the lock from the verified
        # bootstrap even when rollback runs before an edition is imported.
        sys.path.insert(0,str(root))
        from forge_pilot_setup import site_lock
        guard=site_lock(root)
    with guard:
        identity(root)
        if pilot_root(root):
            from forge_pilot_setup import require_site
            require_site(root)
        with plain(root/'lifecycle.lock').open('r+b') as lock:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)


def valid_name(name):
    path=PurePosixPath(name)
    check(not path.is_absolute() and path.as_posix()==name and
          all(re.fullmatch(r'[A-Za-z0-9_.-]+',s) and s not in ('.','..') and not s.endswith('.') and
              not os.path.isreserved(s) for s in path.parts) and path.parts, 'PACKAGE_PATH')
    return path


def manifest(info,scope=SCOPE):
    check(info['abi']==ABI and info['scope']==scope and VERSION.fullmatch(info['version']) and
          re.fullmatch(r'[0-9a-f]{40}',info['source']) and info['profile']==PROFILE and
          info['maya_api']==20260300 and info['transport']=='forge-control/1','PACKAGE_ABI')
    files=info['files']
    if scope==PILOT:
        check('tools/forge_operator.py' in files and set(info['bootstrap'])==set(PILOT_BOOT) and
              all(PIN.fullmatch(pin) for pin in info['bootstrap'].values()),'PILOT_EDITION')
    check(0<len(files)<=1000 and len({n.casefold() for n in files})==len(files) and
          {'tools/forge_p02_session.py','tools/forge_p02_native.py','tools/forge_owner.py'}<=set(files),'PACKAGE_FILES')
    for n,d in files.items():
        valid_name(n)
        check(PIN.fullmatch(d) and n.casefold()!='manifest.json','PACKAGE_HASH')
    return info


def edition(root, target, *, directory=None):
    check(isinstance(target,dict) and VERSION.fullmatch(target['version']) and PIN.fullmatch(target['manifest']),'EDITION_POINTER')
    folder=plain((root if directory is None else directory)/'releases'/target['version'])
    check(sha(folder/'manifest.json')==target['manifest'],'EDITION_MANIFEST_CHANGED')
    scope=PILOT if pilot_root(root) else SCOPE
    info=manifest(read(folder/'manifest.json'),scope)
    if scope==PILOT:
        check(info['bootstrap']==identity(root,directory=directory)['bootstrap'],'PILOT_BOOTSTRAP_ABI')
        approved=site_record(root)['editions'].get(info['version'])
        check(approved and approved['manifest']==target['manifest'],'UNAPPROVED_EDITION')
    actual={p.relative_to(folder).as_posix():sha(p) for p in folder.rglob('*') if plain(p).is_file() and p!=folder/'manifest.json'}
    check(info['version']==target['version'] and actual==info['files'],'EDITION_PAYLOAD_CHANGED')
    return folder


def idle(root):
    for entry in plain(root/'sessions').iterdir():
        if not entry.is_dir():
            continue
        result=plain(entry/'result.json')
        check(result.is_file() and read(result).get('state') in ('CLOSED','RECOVERED'),'SESSION_ACTIVE_OR_HELD')


def switch(root, state, target, operation):
    if state['active']==target:
        return state
    audit=dict(previous=state['active'],active=target,operation=operation)
    value=dict(active=target,history=[*state['history'],audit],generation=state['generation']+1)
    write(root/'state.json',value)
    return value


def update(root, package, expected):
    check(PIN.fullmatch(expected or ''),'EXPLICIT_PACKAGE_SHA256_REQUIRED')
    with lifecycle(root), plain(package).open('rb') as src:
        check(hashlib.file_digest(src,'sha256').hexdigest()==expected,'PACKAGE_SHA256_MISMATCH')
        src.seek(0)
        idle(root)
        state=read(root/'state.json')
        if state['active']:
            edition(root,state['active'])
        with zipfile.ZipFile(src) as z:
            entries=z.infolist()
            check(len(entries)<=1001 and sum(e.file_size for e in entries)<=64*1024**2,'PACKAGE_SIZE')
            names=[e.filename for e in entries]
            check(names.count('manifest.json')==1 and len(names)==len(set(n.casefold() for n in names)),'PACKAGE_MEMBERS')
            raw=z.read('manifest.json')
            scope=PILOT if pilot_root(root) else SCOPE
            info=manifest(json.loads(raw),scope)
            if scope==PILOT:
                check(info['bootstrap']==identity(root)['bootstrap'],'PILOT_BOOTSTRAP_ABI')
            check(set(names)==set(info['files'])|{'manifest.json'},'PACKAGE_INVENTORY')
            target=dict(version=info['version'],manifest=hashlib.sha256(raw).hexdigest())
            if scope==PILOT:
                approved=site_record(root)['editions'].get(info['version'])
                check(approved and approved['manifest']==target['manifest'],'UNAPPROVED_EDITION')
            dest=plain(root/'releases'/info['version'])
            if dest.exists():
                for name,pin in info['files'].items():
                    with z.open(name) as member:
                        check(hashlib.file_digest(member,'sha256').hexdigest()==pin,'PACKAGE_PAYLOAD_CHANGED')
            else:
                staging=plain(root/'releases'/('staging-'+uuid.uuid4().hex))
                staging.mkdir()
                for name in names:
                    out=plain(staging/valid_name(name))
                    out.parent.mkdir(parents=True,exist_ok=True)
                    with out.open('xb') as f:
                        f.write(z.read(name))
                        f.flush()
                        os.fsync(f.fileno())
                    if name!='manifest.json':
                        check(sha(out)==info['files'][name],'PACKAGE_PAYLOAD_CHANGED')
                staging.rename(dest)
            edition(root,target)
        return switch(root,state,target,'ACTIVATE')


def rollback(root):
    with lifecycle(root):
        idle(root)
        state=read(root/'state.json')
        check(state['history'] and state['history'][-1]['active']==state['active'],'ROLLBACK_HISTORY')
        if pilot_root(root) and state['active']:edition(root,state['active'])
        prior=state['history'][-1]['previous']
        if prior:
            edition(root,prior)
        return switch(root,state,prior,'ROLLBACK')


def session_dir(root, sid):
    check(str(uuid.UUID(sid))==sid,'SESSION_ID')
    return plain(root/'sessions'/sid)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('action',choices=('init','install','update','rollback','status','preflight','start','grant-read',
                        'config','connect','revoke','stop','recover','logs','inspect','receipt','ui','overview'))
    parser.add_argument('--package',type=Path)
    parser.add_argument('--sha256')
    parser.add_argument('--stage',type=Path)
    parser.add_argument('--session')
    parser.add_argument('--peer')
    parser.add_argument('--client',choices=('codex','claude','t3','local'))
    parser.add_argument('--request')
    parser.add_argument('--grant',help=argparse.SUPPRESS)
    args=parser.parse_args(argv)
    root=layout(args.root)
    if args.action=='init':
        return initialize(root)
    identity(root)
    if pilot_root(root):
        sys.path.insert(0,str(root))
        from forge_pilot_setup import require_site
        require_site(root)
    if args.action in ('install','update'):
        check(not pilot_root(root),'USE_VERIFIED_PILOT_KIT')
        check(args.package,'PACKAGE_REQUIRED')
        return update(root,args.package,args.sha256)
    if args.action=='rollback':
        return rollback(root)
    state=read(root/'state.json')
    target=state['active']
    if args.action=='status' and not args.session:
        if target: edition(root,target)
        return dict(scope=identity(root)['scope'],active=target,generation=state['generation'],default='DISCONNECTED',
                    sessions=sorted(p.name for p in (root/'sessions').iterdir() if p.is_dir()),production='HOLD')
    if args.session:
        folder=session_dir(root,args.session)
        binding=read(folder/'session.json')
        check(binding['layout']==identity(root)['id'] and binding['id']==args.session,'WRONG_SESSION')
        target=binding['edition']
    release=edition(root,target)
    # Import only the selected, hash-verified edition. Installed startup never needs a source checkout.
    sys.path[:0]=[str(release/'tools'),str(release/'scripts')]
    if args.action in ('ui','overview'):
        check(pilot_root(root),'PILOT_EDITION_REQUIRED')
        from forge_operator import show,overview
        return show(root) if args.action=='ui' else overview(root,state)
    from forge_p02_session import operate
    return operate(root,target,args)


if __name__=='__main__':
    try:
        result=main()
        if result is not None:
            print(json.dumps(result,ensure_ascii=False))
    except Exception as exc:
        print(json.dumps(dict(state='HOLD',reason=str(exc)),ensure_ascii=False))
        sys.exit(2)
