"""Plan, install, retire or restore a FORGE owned-session pilot. Windows Python 3.13."""
import argparse
from contextlib import contextmanager
from contextlib import ExitStack
import ctypes
from ctypes import wintypes
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import forge_installation as base

LIVE=Path('E:/apps/FORGE')
KIT_FILES={*base.PILOT_BOOT,'release.zip','GUIDE.md','kit.json'}
TOP={*base.PILOT_BOOT,'identity.json','state.json','lifecycle.lock','settings','sessions','releases'}


@contextmanager
def pinned_parents(root):
    # Hold the existing path components against rename while making a lifecycle
    # change. The final directory itself must remain movable for retire/restore.
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateFileW
    create.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,
                     wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    create.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    with ExitStack() as held:
        for parent in reversed(root.parents):
            handle=create(str(parent),0x80,3,None,3,0x02200000,None)
            if handle==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
            held.callback(kernel.CloseHandle,handle)
            base.plain(parent)
        yield


@contextmanager
def site_lock(root):
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    create=kernel.CreateMutexW
    create.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
    create.restype=wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    kernel.ReleaseMutex.argtypes=kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    key=hashlib.sha256(str(root).casefold().encode()).hexdigest()
    handle=create(None,False,'Local\\FORGE-Pilot-'+key)
    if not handle: raise ctypes.WinError(ctypes.get_last_error())
    try:
        base.check(kernel.WaitForSingleObject(handle,0) in (0,128),'PILOT_BUSY')
        try:
            with pinned_parents(root):yield
        finally: kernel.ReleaseMutex(handle)
    finally: kernel.CloseHandle(handle)


def verified_kit(kit,expected):
    base.check(base.PIN.fullmatch(expected or ''),'TRUSTED_KIT_SHA256_REQUIRED')
    with base.plain(kit).open('rb') as fp:
        base.check(hashlib.file_digest(fp,'sha256').hexdigest()==expected,'KIT_DIGEST')
        fp.seek(0)
        with zipfile.ZipFile(fp) as z:
            base.check(len(z.infolist())==len(KIT_FILES) and set(z.namelist())==KIT_FILES and
                       sum(e.file_size for e in z.infolist())<=80*1024**2,'KIT_INVENTORY')
            data={n:z.read(n) for n in z.namelist()}
    digest=lambda b:hashlib.sha256(b).hexdigest()
    info=json.loads(data['kit.json'])
    info['kit_sha256']=expected
    base.check(info['files']=={n:digest(v) for n,v in data.items() if n!='kit.json'},'KIT_FILES')
    if HERE!=base.plain(kit):
        for n in base.PILOT_BOOT:
            base.check(base.sha(HERE/n)==info['files'][n],'EXTRACTED_BOOTSTRAP_CHANGED')
    with zipfile.ZipFile(io.BytesIO(data['release.zip'])) as z:
        base.check(len(z.infolist())<=1001 and sum(e.file_size for e in z.infolist())<=64*1024**2,'PACKAGE_SIZE')
        manifest_bytes=z.read('manifest.json')
        release=base.manifest(json.loads(manifest_bytes),base.PILOT)
        info['release_manifest']=digest(manifest_bytes)
        base.check(release['source']==info['source'] and release['version']==info['version'] and
                   release['bootstrap']=={n:info['files'][n] for n in base.PILOT_BOOT},'KIT_SOURCE_BINDING')
        base.check(len(z.infolist())==1+len(release['files']) and set(z.namelist())=={'manifest.json',*release['files']},
                   'PACKAGE_INVENTORY')
        for n,pin in release['files'].items(): base.check(digest(z.read(n))==pin,'PACKAGE_PAYLOAD_CHANGED')
        size=sum(e.file_size for e in z.infolist())
    return info,data,size


def powershell(script,path):
    env={**os.environ,'FORGE_ACL_PATH':str(path)}
    exe=Path(os.environ['SYSTEMROOT'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    return subprocess.check_output([str(exe),'-NoProfile','-NonInteractive','-Command',
        "$ErrorActionPreference='Stop';"+script],env=env,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)


def acl_rows(paths):
    # One OS read per named component. No directory enumeration or ACL writes.
    script="""$paths=ConvertFrom-Json $env:FORGE_ACL_PATH
$me=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$rows=@(foreach ($p in $paths) {
 $a=if ([IO.Directory]::Exists($p)) {[IO.Directory]::GetAccessControl($p)} else {[IO.File]::GetAccessControl($p)}
 $raw=New-Object Security.AccessControl.RawSecurityDescriptor($a.GetSecurityDescriptorBinaryForm(),0)
 $rules=@(foreach ($ace in $raw.DiscretionaryAcl) {
  if (([int]$ace.AceFlags -band 8) -ne 0) {continue}
  if ($ace -isnot [Security.AccessControl.CommonAce] -or $ace.IsCallback) {throw 'UNSUPPORTED_EFFECTIVE_ACE'}
  @{sid=$ace.SecurityIdentifier.Value; rights=[long]$ace.AccessMask; type=$ace.AceQualifier.ToString()}
 })
 @{owner=$a.GetOwner([Security.Principal.SecurityIdentifier]).Value; null_dacl=($null -eq $raw.DiscretionaryAcl); rules=$rules}
})
@{me=$me;rows=$rows}|ConvertTo-Json -Compress -Depth 6"""
    return json.loads(powershell(script,json.dumps([str(p) for p in paths],ensure_ascii=True)))


SYSTEM_OWNERS={'S-1-5-18','S-1-5-32-544',
               'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464'}  # TrustedInstaller


def classify_acl(path,row,me,role):
    trusted=SYSTEM_OWNERS|{me}
    owner_trusted=row['owner'] in trusted
    if owner_trusted:trusted.add('S-1-3-4')  # OWNER RIGHTS means this object's actual owner
    # A right to create a sibling alone cannot rename an existing ancestor.
    # DELETE, WRITE_DAC, WRITE_OWNER, DELETE_CHILD and attribute writes can
    # compromise the path. For the install parent, also reject child creation.
    mask=0x500d0156
    if role=='ancestor':
        mask &= ~0x6
        if path==Path(path.anchor):mask &= ~0x10000  # a volume root cannot be unlinked
    outsiders=[v for v in row['rules'] if v['sid'] not in trusted and v['type']=='AccessAllowed']
    writers=[dict(sid=v['sid'],mask=v['rights']&mask) for v in outsiders if v['rights']&mask]
    private=role in ('root','bootstrap')
    known=all(v['type'] in ('AccessAllowed','AccessDenied') for v in row['rules'])
    unsafe=(not known or row['null_dacl'] or not owner_trusted or bool(writers) or (private and bool(outsiders)))
    return dict(path=str(path),role=role,owner=row['owner'],owner_trusted=owner_trusted,
                null_dacl=row['null_dacl'],untrusted_write_grants=writers,untrusted_allow_count=len(outsiders),
                safe=not unsafe)


def site_security(root):
    base.plain(root)
    base.check(ctypes.windll.kernel32.GetDriveTypeW(str(root.anchor))==3,'LOCAL_FIXED_VOLUME_REQUIRED')
    paths=list(reversed(root.parents))
    roles=['ancestor']*(len(paths)-1)+['parent']
    if root.exists():
        paths.append(root);roles.append('root')
        for n in base.PILOT_BOOT:
            file=base.plain(root/n)
            if file.is_file():paths.append(file);roles.append('bootstrap')
    raw=acl_rows(paths)
    rows=[classify_acl(p,r,raw['me'],role) for p,r,role in zip(paths,raw['rows'],roles,strict=True)]
    return dict(components=rows,issues=list(dict.fromkeys(
        {'ancestor':'UNSAFE_ANCESTOR','parent':'PARENT_ACL_ALLOWS_REPLACEMENT',
         'root':'PILOT_ACL','bootstrap':'BOOTSTRAP_ACL'}[r['role']] for r in rows if not r['safe'])))


def require_site(root):
    report=site_security(root)
    base.check(not report['issues'],','.join(report['issues']))
    return report


def parent_access(path):
    # OPEN_EXISTING with directory-create/file-create access checks the current
    # Windows token, including its group denies, without creating either object.
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    open_file=kernel.CreateFileW
    open_file.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
    open_file.restype=wintypes.HANDLE
    h=open_file(str(path),0x6,7,None,3,0x02000000,None)
    if h==ctypes.c_void_p(-1).value:return False
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    kernel.CloseHandle(h)
    return True


def private_directory(path):
    base.check(not base.plain(path).exists(),'OCCUPIED_STAGING')
    powershell("""$me=[Security.Principal.WindowsIdentity]::GetCurrent().User
$a=New-Object Security.AccessControl.DirectorySecurity
$a.SetAccessRuleProtection($true,$false)
foreach ($s in @($me.Value,'S-1-5-18','S-1-5-32-544')) {
 $sid=New-Object Security.Principal.SecurityIdentifier($s)
 $rule=New-Object Security.AccessControl.FileSystemAccessRule($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow')
 $a.AddAccessRule($rule)
}
[IO.Directory]::CreateDirectory($env:FORGE_ACL_PATH,$a)|Out-Null""",path)
    require_site(path)


def store_record(root,record):
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,base.site_key(root),access=winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k,'VerifiedInstallation',0,winreg.REG_SZ,json.dumps(record,sort_keys=True))


def pending_folder(root,record,info):
    pending=record['pending']
    base.check(re.fullmatch(r'FORGE\.install-[0-9a-f]{32}',pending['name']) and
               pending['kit']==info['kit_sha256'],'PENDING_INSTALLATION_KIT')
    folder=base.plain(root.parent/pending['name'])
    base.identity(root,directory=folder)
    require_site(folder)
    return folder


def plan(root,info,size):
    base.check(base.pilot_root(base.layout(root)) and root.parent.is_dir(),'PILOT_PARENT_REQUIRED')
    acl=site_security(root)
    issues=list(acl['issues'])
    record=base.site_record(root)
    occupied='ABSENT'
    if root.exists():
        try:
            marker=base.identity(root)
            state=base.read(root/'state.json')
            if state['active']:base.edition(root,state['active'])
            occupied='FORGE_PILOT'
            if marker['bootstrap']!={n:info['files'][n] for n in base.PILOT_BOOT}:
                issues.append('BOOTSTRAP_CHANGE_REQUIRES_NEW_KIT_REVIEW')
            bound=record['editions'].get(info['version'])
            if bound and bound!=dict(kit=info['kit_sha256'],manifest=info['release_manifest']):
                issues.append('VERSION_ALREADY_BOUND')
            if 'pending' in record and record['pending']['kit']!=info['kit_sha256']:
                issues.append('PENDING_INSTALLATION_KIT')
        except (OSError,ValueError,KeyError):
            occupied='FOREIGN'; issues.append('OCCUPIED_TARGET')
    elif record is not None:
        if 'pending' in record:
            try:
                pending_folder(root,record,info)
                occupied='PENDING_INSTALLATION'
            except (OSError,ValueError,KeyError):issues.append('PENDING_INSTALLATION_REVIEW_REQUIRED')
        else:issues.append('BOUND_DIRECTORY_ABSENT_RESTORE_REQUIRED')
    required=64*1024**2+3*size
    free=shutil.disk_usage(root.parent).free
    if free<required:issues.append('FREE_SPACE')
    can_create=parent_access(root.parent)
    if not can_create:issues.append('PARENT_NOT_WRITABLE')
    return dict(target=str(root),target_kind=base.permanent_kind(root) or 'STAGING',occupied=occupied,
                source=info['source'],version=info['version'],release_sha256=info['files']['release.zip'],
                path_acl=acl,current_token_create=can_create,required_bytes=required,free_bytes=free,
                settings_policy='private settings; existing profiles untouched',issues=issues,state='HOLD' if issues else 'READY')


def deploy(root,kit,expected,authorize):
    info,data,size=verified_kit(kit,expected)
    with site_lock(root):
        report=plan(root,info,size)
        base.check(not report['issues'],','.join(report['issues']))
        base.check(not base.permanent_kind(root) or authorize,'OWNER_AND_FRIDAY_AUTHORIZATION_REQUIRED')
        if report['occupied']=='PENDING_INSTALLATION':
            pending_folder(root,base.site_record(root),info).rename(root)
        elif not root.exists():
            staging=base.plain(root.parent/('FORGE.install-'+uuid.uuid4().hex))
            private_directory(staging)
            for n in ('settings','releases','sessions'): (staging/n).mkdir()
            for n in base.PILOT_BOOT: (staging/n).write_bytes(data[n])
            (staging/'lifecycle.lock').write_bytes(b'0')
            base.write(staging/'identity.json',dict(id=str(uuid.uuid4()),abi=base.ABI,scope=base.PILOT,root=str(root),
                       bootstrap={n:info['files'][n] for n in base.PILOT_BOOT}))
            base.write(staging/'state.json',dict(active=None,history=[],generation=0))
            marker=base.read(staging/'identity.json')
            require_site(staging)
            require_site(root)
            store_record(root,dict(root=str(root),directory=base.directory_id(staging),id=marker['id'],
                         kind=base.permanent_kind(root) or 'STAGING',bootstrap=marker['bootstrap'],editions={},
                         pending=dict(name=staging.name,kit=expected)))
            staging.rename(root)
        marker=base.identity(root)
        base.check(marker['bootstrap']=={n:info['files'][n] for n in base.PILOT_BOOT},'BOOTSTRAP_CHANGE_REQUIRES_NEW_KIT_REVIEW')
        record=base.site_record(root)
        previous=record['editions'].get(info['version'])
        approved=dict(kit=expected,manifest=info['release_manifest'])
        base.check(previous is None or previous==approved,'VERSION_ALREADY_BOUND')
        require_site(root)
        record['editions'][info['version']]=approved
        record.pop('pending',None)
        store_record(root,record)
        # The release bytes just verified stay private, outside the immutable editions.
        import tempfile
        with tempfile.TemporaryDirectory(dir=root/'settings') as temp:
            package=Path(temp)/'release.zip'
            package.write_bytes(data['release.zip'])
            return base.update(root,package,info['files']['release.zip'])


def inventory(folder):
    base.check({p.name for p in folder.iterdir()}==TOP,'UNRECOGNIZED_INSTALLATION_CONTENT')
    return {p.relative_to(folder).as_posix():base.sha(p) for p in folder.rglob('*') if base.plain(p).is_file()}


def retire(root,authorize):
    base.check(not base.permanent_kind(root) or authorize,'OWNER_AND_FRIDAY_AUTHORIZATION_REQUIRED')
    with site_lock(root):
        with base.lifecycle(root):
            base.idle(root)
            state=base.read(root/'state.json')
            if state['active']:base.edition(root,state['active'])
        # The process-wide site mutex still excludes every lifecycle writer.
        # Release the byte-range lock before hashing its file on Windows.
        require_site(root)
        hashes=inventory(root)
        name='FORGE.backup-'+uuid.uuid4().hex
        receipt=base.plain(root.parent/(name+'.json'))
        base.write(receipt,dict(root=str(root),backup=name,files=hashes))
        root.rename(base.plain(root.parent/name))
        return dict(state='ARCHIVED',receipt=str(receipt),sha256=base.sha(receipt),files=len(hashes))


def restore(root,receipt,expected,authorize):
    base.check(not base.permanent_kind(root) or authorize,'OWNER_AND_FRIDAY_AUTHORIZATION_REQUIRED')
    with site_lock(root):
        base.check(not root.exists() and base.plain(receipt).parent==root.parent and base.sha(receipt)==expected,'RESTORE_TARGET_OR_PIN')
        data=base.read(receipt)
        base.check(data['root']==str(root) and re.fullmatch(r'FORGE\.backup-[0-9a-f]{32}',data['backup']) and
                   receipt.name==data['backup']+'.json','BACKUP_BINDING')
        folder=base.plain(root.parent/data['backup'])
        base.check(inventory(folder)==data['files'],'BACKUP_CHANGED')
        require_site(folder)
        require_site(root)
        base.identity(root,directory=folder)
        state=base.read(folder/'state.json')
        if state['active']:base.edition(root,state['active'],directory=folder)
        folder.rename(root)
        return dict(state='RESTORED',identity=base.identity(root)['id'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('plan','install','uninstall','restore'))
    p.add_argument('--root',type=Path,default=base.local_pilot())
    p.add_argument('--kit',type=Path)
    p.add_argument('--sha256',required=False)
    p.add_argument('--receipt',type=Path)
    p.add_argument('--owner-and-friday-approved',action='store_true')
    a=p.parse_args();root=base.layout(a.root)
    base.check(base.pilot_root(root),'PILOT_LAYOUT_REQUIRED')
    if a.kit is None or HERE!=base.plain(a.kit):
        base.check(HERE==root,'USE_EXTERNAL_KIT_VERIFIER')
        base.identity(root)
        require_site(root)
    if a.action=='uninstall':return retire(root,a.owner_and_friday_approved)
    if a.action=='restore':return restore(root,a.receipt,a.sha256,a.owner_and_friday_approved)
    if a.action=='install':return deploy(root,a.kit,a.sha256,a.owner_and_friday_approved)
    info,_,size=verified_kit(a.kit,a.sha256)
    with pinned_parents(root):
        return plan(root,info,size)


if __name__=='__main__':
    try: print(json.dumps(main(),ensure_ascii=True))
    except Exception as exc:
        print(json.dumps(dict(state='HOLD',reason=str(exc))))
        sys.exit(2)
