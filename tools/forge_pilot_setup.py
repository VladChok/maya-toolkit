"""Plan, install, retire or restore a FORGE owned-session pilot. Windows Python 3.13."""
import argparse
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import hashlib
import io
import json
import os
from pathlib import Path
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
        try: yield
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
    base.check(info['files']=={n:digest(v) for n,v in data.items() if n!='kit.json'},'KIT_FILES')
    for n in base.PILOT_BOOT:
        base.check(base.sha(HERE/n)==info['files'][n],'EXTRACTED_BOOTSTRAP_CHANGED')
    with zipfile.ZipFile(io.BytesIO(data['release.zip'])) as z:
        base.check(len(z.infolist())<=1001 and sum(e.file_size for e in z.infolist())<=64*1024**2,'PACKAGE_SIZE')
        release=base.manifest(json.loads(z.read('manifest.json')),base.PILOT)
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


def audit_acl(path):
    script="""$a=[IO.Directory]::GetAccessControl($env:FORGE_ACL_PATH)
$me=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$rules=@($a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])|ForEach-Object {
    @{sid=$_.IdentityReference.Value; rights=[long]$_.FileSystemRights; allow=($_.AccessControlType -eq 'Allow')}
})
@{owner=$a.GetOwner([Security.Principal.SecurityIdentifier]).Value; me=$me; rules=$rules}|ConvertTo-Json -Compress -Depth 4"""
    data=json.loads(powershell(script,path))
    trusted={data['me'],'S-1-5-18','S-1-5-32-544','S-1-3-0'}
    # Includes generic WRITE/ALL, create/delete child, delete and change permissions.
    writes=0x500d0156
    writable=sorted({r['sid'] for r in data['rules'] if r['allow'] and r['sid'] not in trusted and r['rights'] & writes})
    return dict(owner_trusted=data['owner'] in trusted,other_writers=writable,
                private_to_owner=all(not r['allow'] or r['sid'] in trusted for r in data['rules']))


def private_directory(path):
    path.mkdir()
    powershell("""$me=[Security.Principal.WindowsIdentity]::GetCurrent().User
$a=New-Object Security.AccessControl.DirectorySecurity
$a.SetAccessRuleProtection($true,$false)
$a.SetOwner($me)
foreach ($s in @($me.Value,'S-1-5-18','S-1-5-32-544')) {
 $sid=New-Object Security.Principal.SecurityIdentifier($s)
 $rule=New-Object Security.AccessControl.FileSystemAccessRule($sid,'FullControl','ContainerInherit,ObjectInherit','None','Allow')
 $a.AddAccessRule($rule)
}
[IO.Directory]::SetAccessControl($env:FORGE_ACL_PATH,$a)""",path)
    acl=audit_acl(path)
    base.check(acl['owner_trusted'] and acl['private_to_owner'],'PRIVATE_DIRECTORY_ACL')


def plan(root,info,size):
    base.check(base.pilot_root(base.layout(root)) and root.parent.is_dir(),'PILOT_PARENT_REQUIRED')
    acl=audit_acl(root.parent)
    issues=[]
    if acl['other_writers'] or not acl['owner_trusted']:issues.append('PARENT_ACL_ALLOWS_REPLACEMENT')
    occupied='ABSENT'
    if root.exists():
        try:
            base.identity(root)
            occupied='FORGE_PILOT'
            a=audit_acl(root)
            if not a['private_to_owner'] or not a['owner_trusted']:issues.append('PILOT_ACL')
        except (OSError,ValueError,KeyError):
            occupied='FOREIGN'; issues.append('OCCUPIED_TARGET')
    required=64*1024**2+3*size
    free=shutil.disk_usage(root.parent).free
    if free<required:issues.append('FREE_SPACE')
    if not os.access(root.parent,os.W_OK):issues.append('PARENT_NOT_WRITABLE')
    return dict(target=str(root),target_kind='PROPOSED_LIVE' if root==LIVE else 'STAGING',occupied=occupied,
                source=info['source'],version=info['version'],release_sha256=info['files']['release.zip'],
                parent_acl=acl,required_bytes=required,free_bytes=free,neighbors=len(list(root.parent.iterdir())),
                settings_policy='private settings; existing profiles untouched',issues=issues,state='HOLD' if issues else 'READY')


def deploy(root,kit,expected,authorize):
    info,data,size=verified_kit(kit,expected)
    with site_lock(root):
        report=plan(root,info,size)
        base.check(not report['issues'],','.join(report['issues']))
        base.check(root!=LIVE or authorize,'OWNER_AND_FRIDAY_AUTHORIZATION_REQUIRED')
        if not root.exists():
            staging=base.plain(root.parent/('FORGE.install-'+uuid.uuid4().hex))
            private_directory(staging)
            for n in ('settings','releases','sessions'): (staging/n).mkdir()
            for n in base.PILOT_BOOT: (staging/n).write_bytes(data[n])
            (staging/'lifecycle.lock').write_bytes(b'0')
            base.write(staging/'identity.json',dict(id=str(uuid.uuid4()),abi=base.ABI,scope=base.PILOT,root=str(root),
                       bootstrap={n:info['files'][n] for n in base.PILOT_BOOT}))
            base.write(staging/'state.json',dict(active=None,history=[],generation=0))
            staging.rename(root)
        marker=base.identity(root)
        base.check(marker['bootstrap']=={n:info['files'][n] for n in base.PILOT_BOOT},'BOOTSTRAP_CHANGE_REQUIRES_NEW_KIT_REVIEW')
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
    base.check(root!=LIVE or authorize,'OWNER_AND_FRIDAY_AUTHORIZATION_REQUIRED')
    with site_lock(root):
        with base.lifecycle(root):
            base.idle(root)
            state=base.read(root/'state.json')
            if state['active']:base.edition(root,state['active'])
        # The process-wide site mutex still excludes every lifecycle writer.
        # Release the byte-range lock before hashing its file on Windows.
        hashes=inventory(root)
        name='FORGE.backup-'+uuid.uuid4().hex
        receipt=base.plain(root.parent/(name+'.json'))
        base.write(receipt,dict(root=str(root),backup=name,files=hashes))
        root.rename(base.plain(root.parent/name))
        return dict(state='ARCHIVED',receipt=str(receipt),sha256=base.sha(receipt),files=len(hashes))


def restore(root,receipt,expected,authorize):
    base.check(root!=LIVE or authorize,'OWNER_AND_FRIDAY_AUTHORIZATION_REQUIRED')
    with site_lock(root):
        base.check(not root.exists() and base.plain(receipt).parent==root.parent and base.sha(receipt)==expected,'RESTORE_TARGET_OR_PIN')
        data=base.read(receipt)
        import re
        base.check(data['root']==str(root) and re.fullmatch(r'FORGE\.backup-[0-9a-f]{32}',data['backup']) and
                   receipt.name==data['backup']+'.json','BACKUP_BINDING')
        folder=base.plain(root.parent/data['backup'])
        base.check(inventory(folder)==data['files'],'BACKUP_CHANGED')
        acl=audit_acl(root.parent)
        base.check(acl['owner_trusted'] and not acl['other_writers'] and audit_acl(folder)['private_to_owner'],'RESTORE_ACL')
        folder.rename(root)
        return dict(state='RESTORED',identity=base.identity(root)['id'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('plan','install','uninstall','restore'))
    p.add_argument('--root',type=Path,default=LIVE)
    p.add_argument('--kit',type=Path)
    p.add_argument('--sha256',required=False)
    p.add_argument('--receipt',type=Path)
    p.add_argument('--owner-and-friday-approved',action='store_true')
    a=p.parse_args();root=base.layout(a.root)
    base.check(base.pilot_root(root),'PILOT_LAYOUT_REQUIRED')
    if a.action=='uninstall':return retire(root,a.owner_and_friday_approved)
    if a.action=='restore':return restore(root,a.receipt,a.sha256,a.owner_and_friday_approved)
    if a.action=='install':return deploy(root,a.kit,a.sha256,a.owner_and_friday_approved)
    info,_,size=verified_kit(a.kit,a.sha256)
    return plan(root,info,size)


if __name__=='__main__':
    try: print(json.dumps(main(),ensure_ascii=True))
    except Exception as exc:
        print(json.dumps(dict(state='HOLD',reason=str(exc))))
        sys.exit(2)
