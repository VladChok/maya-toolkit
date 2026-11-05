"""Install the FORGE external artist entry point into an authenticated QA copy of a Maya profile."""
import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

COPY = 'ProfileCopy.json'
INSTALL = '2026/Forge_Artist_RC'
START = 'start.py'
VERBS = {'inspect','diagnose','preserve','repair','export','status','rollback','resume','verify',
         'verify-diagnostic','open-copy','inspect-received'}


def check(condition, code):
    if not condition:
        raise ValueError('HOLD_'+code)


def local(value):
    path=Path(value)
    check(path.is_absolute() and '..' not in path.parts and not str(path).startswith(('\\\\','//')), 'LOCAL_PATH')
    if os.name=='nt':
        check(ctypes.windll.kernel32.GetDriveTypeW(path.anchor) in (2,3,6), 'LOCAL_DRIVE')
    for parent in (*reversed(path.parents),path):
        if parent != Path(parent.anchor):
            check(':' not in parent.name and not parent.name.endswith((' ','.')) and not parent.is_reserved(),'LOCAL_NAME')
        try:
            info=parent.lstat()
        except FileNotFoundError:
            continue
        check(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&0x400,'LINK_PATH')
    return path


def overlap(a,b):
    return a.is_relative_to(b) or b.is_relative_to(a)


def live_roots():
    result=[Path.home()/'Documents'/'maya']
    if os.name=='nt':
        buf=ctypes.create_unicode_buffer(32768)
        check(ctypes.windll.shell32.SHGetFolderPathW(None,5,None,0,buf)==0,'DOCUMENTS_LOCATION')
        result.append(Path(buf.value)/'maya')
    if os.environ.get('MAYA_APP_DIR'):
        result.append(local(os.environ['MAYA_APP_DIR']))
    return result


def safe_workspace(root, source):
    check(all(not overlap(root,p) for p in [source,*live_roots()]),'WORKING_PROFILE')


def hashfile(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def write(path, value):
    with path.open('x',encoding='utf8',newline='\n') as stream:
        json.dump(value,stream,indent=2,allow_nan=False)
    return hashfile(path)


def read(path, pin):
    with local(path).open('rb') as stream:
        raw=stream.read(16*1024**2+1)
    check(len(raw)<=16*1024**2 and hashlib.sha256(raw).hexdigest()==pin,'PIN '+path.name)
    return json.loads(raw)


def inventory(root, *, profile=False, installed=False, copy=None):
    """Hash every file and empty directory in scope. Never follow junctions or share writable hard links."""
    check(local(root).is_dir(),'MISSING_DIRECTORY')
    pending=[root]
    entries={}
    while pending:
        for entry in pending.pop().iterdir():
            name=entry.relative_to(root).as_posix()
            if profile and entry.parent==root and (name.casefold()=='projects' or name.isdigit() and name!='2026'):
                continue
            if installed and name==INSTALL:
                continue
            info=entry.lstat()
            check(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&0x400,'LINK_MEMBER')
            check(len(entries)<100000,'FILE_COUNT')
            if stat.S_ISDIR(info.st_mode):
                entries[name]=None
                if copy: (copy/name).mkdir()
                pending.append(entry)
            else:
                check(stat.S_ISREG(info.st_mode),'REGULAR_FILE')
                if copy:
                    with entry.open('rb') as src,(copy/name).open('xb') as dst:
                        while block:=src.read(1024*1024): dst.write(block)
                    entries[name]=hashfile(copy/name)
                else:
                    entries[name]=hashfile(entry)
    return entries


def clone(source,qa):
    source,qa=map(local,(source,qa))
    safe_workspace(qa,source)
    check((source/'2026'/'prefs').is_dir() and not (source/INSTALL).exists(),'PROFILE_OR_COLLISION')
    qa.mkdir(exist_ok=False)
    backup,profile=qa/'backup',qa/'profile'
    backup.mkdir();profile.mkdir()
    initial=inventory(source,profile=True,copy=backup)
    check(inventory(source,profile=True)==initial and inventory(backup,copy=profile)==initial
          and inventory(profile)==initial,'PROFILE_CHANGED_DURING_COPY')
    facts=dict(schema='forge-qa-copy/1',source=str(source),qa=str(qa),entries=initial)
    return dict(status='QA_COPY_VERIFIED',copy_sha256=write(qa/COPY,facts),files=sum(v is not None for v in initial.values()))


def detect(candidate=None):
    choices=[]
    if candidate: choices.append(('operator',local(candidate)))
    if os.name=='nt':
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\Autodesk\Maya\2026\Setup\InstallPath') as k:
                choices.append(('registry',Path(winreg.QueryValueEx(k,'MAYA_INSTALL_LOCATION')[0])/'bin'/'maya.exe'))
        except FileNotFoundError:
            pass
        choices.append(('ProgramFiles',Path(os.environ['ProgramFiles'])/'Autodesk/Maya2026/bin/maya.exe'))
    rows=[]
    for kind,exe in choices:
        exe=local(exe);mayapy=local(exe.with_name('mayapy.exe'))
        if exe.name.casefold()=='maya.exe' and exe.is_file() and mayapy.is_file():
            rows.append(dict(method=kind,maya=str(exe),mayapy=str(mayapy),maya_sha256=hashfile(exe),mayapy_sha256=hashfile(mayapy)))
    check(rows,'NO_MAYA_2026_EXECUTABLE')
    return rows


def runtime(toolkit, config, rc_pin, config_pin):
    toolkit,config=map(local,(toolkit,config))
    check(toolkit.name=='maya-toolkit','RC_LAYOUT')
    release=toolkit.parent;manifest=read(release/'RC02_Manifest.json',rc_pin)
    check(manifest.keys()=={'schema','files'} and manifest['schema']=='forge-internal-rc/2','RC_MANIFEST')
    contents={k:v for k,v in inventory(release).items() if v is not None}
    check(contents.pop('RC02_Manifest.json')==rc_pin and contents==manifest['files'],'RC_CONTENTS')
    cfg=read(config,config_pin)
    maya=local(cfg['mayapy']);blender=local(cfg['blender']);jobs=local(cfg['jobs'])
    check(not overlap(config,release),'CONFIG_IN_RELEASE')
    check(not overlap(jobs,release) and not overlap(jobs,config),'JOBS_LOCATION')
    check(maya.name.lower()=='mayapy.exe' and blender.name.lower()=='blender.exe','HOST_EXECUTABLE')
    maya_exe=local(maya.with_name('maya.exe'))
    check(hashfile(maya)==cfg['mayapy_sha256'] and hashfile(maya_exe)==cfg['maya_exe_sha256'] and hashfile(blender)==cfg['blender_sha256'],'EXECUTABLE_DIGEST')
    check(local(cfg['mesh_scout'])==release/'mesh-scout' and all((toolkit/name).is_dir() for name in ('scripts','tests'))
          and (release/'mesh-scout/p09/payload/maya/mesh_scout_forge.py').is_file(),'RC_TOOLKIT_AND_SCOUT')
    roots={'dependencies':local(cfg['dependencies'])}
    native_site=maya.parents[1]/'Python/Lib/site-packages'
    roots['maya_numpy']=local(native_site/'numpy')
    for name in ('numpy','PIL'):
        spec=importlib.util.find_spec(name)
        check(spec is not None and spec.origin is not None,'CONTROLLER_DEPENDENCY '+name)
        roots['controller_'+name]=local(Path(spec.origin).parent)
    for name,base in [('maya_numpy',native_site),('controller_numpy',roots['controller_numpy'].parent),
                      ('controller_pillow',roots['controller_PIL'].parent)]:
        libs=base/('pillow.libs' if name=='controller_pillow' else 'numpy.libs')
        if libs.exists(): roots[name+'_libs']=local(libs)
    check(all(not overlap(tree,protected) for tree in (release,config,*roots.values()) for protected in live_roots()),'HOST_IN_WORKING_PROFILE')
    check((toolkit/'tools/forge_artist/artist.py').is_file() and (toolkit/'tools/forge_install/qa_install.py').is_file(), 'INCOMPLETE_RELEASE')
    check(all(not overlap(jobs,p) for p in [*roots.values(),maya.parent,blender.parent,*live_roots()]),'JOBS_LOCATION')
    check({entry.name for entry in roots['dependencies'].iterdir()}=={'PIL'} and
          (roots['dependencies']/'PIL/__init__.py').is_file(),'PINNED_PIL_REQUIRED')
    return dict(schema='forge-qa-runtime/1',rc_manifest_sha256=rc_pin,toolkit=str(toolkit),config=str(config),config_sha256=config_pin,
                controller=str(local(sys.executable)),controller_sha256=hashfile(Path(sys.executable)),
                installer_sha256=manifest['files']['maya-toolkit/tools/forge_install/qa_install.py'],
                trees={k:inventory(v) for k,v in roots.items()})


def safe_artifacts(qa,copy_pin,lock,lock_pin,*,uninstall):
    qa,lock=map(local,(qa,lock))
    facts=read(qa/COPY,copy_pin);source=local(facts['source']);safe_workspace(qa,source)
    check(facts['schema']=='forge-qa-copy/1' and local(facts['qa'])==qa,'COPY_IDENTITY')
    record=read(lock,lock_pin);check(record.get('schema')=='forge-qa-runtime/1','RUNTIME_LOCK')
    if uninstall: return facts,record,None
    check(record==runtime(Path(record['toolkit']),Path(record['config']),record['rc_manifest_sha256'],record['config_sha256']),'CHANGED_RUNTIME')
    cfg=read(Path(record['config']),record['config_sha256']);jobs=local(cfg['jobs'])
    protected=(source,qa)
    check(all(not overlap(jobs,p) for p in protected) and not overlap(jobs,lock),'JOBS_IN_PROFILE')
    check(all(not overlap(path,p) for path in (Path(record['toolkit']).parent,Path(record['config']),lock)
              for p in protected),'CODE_OR_CONFIG_IN_PROFILE')
    return facts,record,cfg


def wrapper(qa,copy_pin,lock,lock_pin,record):
    script=Path(record['toolkit'])/'tools/forge_install/qa_install.py'
    pin=record['installer_sha256']
    fixed=['-I','-B',str(script),'run','--qa',str(qa),'--copy-pin',copy_pin,'--lock',str(lock),'--lock-pin',lock_pin,'--']
    return ("# Generated for this QA profile copy. Run with the reviewed Python controller.\n"
            "from pathlib import Path\nimport hashlib, subprocess, sys\n"
            f"if Path(sys.executable) != Path({record['controller']!r}) or hashlib.sha256(Path({str(script)!r}).read_bytes()).hexdigest() != {pin!r}:\n"
            "    raise SystemExit('HOLD_INSTALLER_OR_CONTROLLER')\n"
            f"raise SystemExit(subprocess.call([sys.executable, *{fixed!r}, *sys.argv[1:]]))\n").encode('utf8')


def verify_copy(qa,facts,*,installed=False):
    check(inventory(qa/'backup')==facts['entries'] and inventory(qa/'profile',installed=installed)==facts['entries'],
          'BACKUP_OR_COPIED_PROFILE_CHANGED')


def native_probe(qa,record,cfg):
    scratch=Path(tempfile.mkdtemp(prefix='runtime-',dir=qa))
    for name in ('profile','local','workspace','temp','blender'): (scratch/name).mkdir()
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','MAYA','MTOA','ARNOLD','OCIO','QT_','BLENDER','MESHSCOUT'))}
    env.update(MAYA_APP_DIR=str(scratch/'profile'),MAYA_SKIP_USERSETUP_PY='1',MAYA_DISABLE_CIP='1',MAYA_DISABLE_CER='1',
               PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',LOCALAPPDATA=str(scratch/'local'),TEMP=str(scratch/'temp'),TMP=str(scratch/'temp'),
               BLENDER_USER_RESOURCES=str(scratch/'blender'))
    root=Path(record['toolkit']);probe=root/'tools/forge_install/probe.py'
    probe_config=scratch/'host.json'
    probe_pin=write(probe_config,cfg)
    check(hashfile(local(cfg['mayapy']))==cfg['mayapy_sha256'],'EXECUTABLE_DIGEST')
    cmd=[cfg['mayapy'],'-I','-B',str(probe),str(scratch),str(root),str(probe_config),probe_pin]
    with (scratch/'mayapy.log').open('x') as log:
        child=subprocess.run(cmd,cwd=scratch/'workspace',env=env,stdout=log,stderr=subprocess.STDOUT,timeout=120)
    check(child.returncode==0 and (scratch/'Probe.json').is_file(),'NATIVE_QA_PROBE '+str(scratch/'mayapy.log'))
    return json.loads((scratch/'Probe.json').read_bytes())


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    d=sub.add_parser('detect');d.add_argument('--maya',type=Path)
    c=sub.add_parser('clone');c.add_argument('--source',required=True,type=Path);c.add_argument('--qa',required=True,type=Path)
    l=sub.add_parser('lock');l.add_argument('--toolkit',required=True,type=Path);l.add_argument('--config',required=True,type=Path);l.add_argument('--out',required=True,type=Path);l.add_argument('--rc-pin',required=True);l.add_argument('--config-pin',required=True)
    for name in ('install','uninstall','run'):
        item=sub.add_parser(name);item.add_argument('--qa',type=Path,required=True);item.add_argument('--copy-pin',required=True)
        item.add_argument('--lock',type=Path,required=True);item.add_argument('--lock-pin',required=True)
        if name=='run':item.add_argument('arguments',nargs=argparse.REMAINDER)
    a=p.parse_args(argv)
    if a.action=='detect': return dict(candidates=detect(a.maya))
    if a.action=='clone': return clone(a.source,a.qa)
    if a.action=='lock':
        target=local(a.out);check(all(not target.is_relative_to(path) for path in [*live_roots(),local(a.toolkit).parent]),'LOCK_LOCATION')
        return dict(status='LOCK_WRITTEN',lock_sha256=write(target,runtime(a.toolkit,a.config,a.rc_pin,a.config_pin)))
    qa,lock=local(a.qa),local(a.lock)
    facts,record,cfg=safe_artifacts(qa,a.copy_pin,lock,a.lock_pin,uninstall=a.action=='uninstall')
    target=local(qa/'profile'/INSTALL);raw=wrapper(qa,a.copy_pin,lock,a.lock_pin,record)
    if a.action=='install':
        verify_copy(qa,facts);check(not target.exists(),'EXISTING_INSTALL')
        probe=native_probe(qa,record,cfg)
        with tempfile.TemporaryDirectory(dir=qa) as temp:
            prepared=Path(temp)/'adapter';prepared.mkdir();(prepared/START).write_bytes(raw)
            prepared.rename(target)
            check(inventory(target)=={START:hashlib.sha256(raw).hexdigest()},'CHANGED_INSTALLATION')
        return dict(status='INSTALLED_IN_QA_COPY',launcher=str(target/START),probe=probe)
    check(inventory(target)=={START:hashlib.sha256(raw).hexdigest()},'CHANGED_INSTALLATION')
    if a.action=='uninstall':
        verify_copy(qa,facts,installed=True)
        quarantine=Path(tempfile.mkdtemp(dir=qa));removed=quarantine/'installer'
        target.rename(removed)
        if inventory(removed)!={START:hashlib.sha256(raw).hexdigest()}:
            removed.rename(target);quarantine.rmdir();raise ValueError('HOLD_CHANGED_INSTALLATION')
        (removed/START).unlink();removed.rmdir();quarantine.rmdir();verify_copy(qa,facts)
        return dict(status='ROLLED_BACK_TO_PROFILE_BACKUP')
    args=a.arguments[1:] if a.arguments[:1]==['--'] else a.arguments
    check(args and args[0] in VERBS and not any(arg.startswith('--config') for arg in args), 'ARTIST_ARGUMENTS')
    artist=Path(record['toolkit'])/'tools/forge_artist/artist.py'
    return subprocess.call([record['controller'],'-I','-B',str(artist),'--config',record['config'],'--config-sha256',record['config_sha256'],*args],cwd=artist.parent)


if __name__=='__main__':
    try:
        reply=main()
        if isinstance(reply,int): raise SystemExit(reply)
        print(json.dumps(reply))
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.TimeoutExpired) as exc:
        print(json.dumps(dict(status='HOLD',reason=str(exc))),file=sys.stderr);raise SystemExit(2)
