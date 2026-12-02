"""Launch only an owned isolated Maya GUI. Existing Job Object containment, no new RPC."""
import argparse
import ctypes
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools/code_mode_vendor'))
from process_tree import Tree


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def maya_pids():
    class Entry(ctypes.Structure):
        _fields_=[('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),('heap',ctypes.c_size_t),
                  ('module',w.DWORD),('threads',w.DWORD),('parent',w.DWORD),('priority',w.LONG),
                  ('flags',w.DWORD),('exe',w.WCHAR*260)]
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD]; k.CreateToolhelp32Snapshot.restype=w.HANDLE
    k.Process32FirstW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)]; k.Process32FirstW.restype=w.BOOL
    k.Process32NextW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)]; k.Process32NextW.restype=w.BOOL
    k.CloseHandle.argtypes=[w.HANDLE]; k.CloseHandle.restype=w.BOOL
    handle=k.CreateToolhelp32Snapshot(2,0)
    if handle==ctypes.c_void_p(-1).value: raise ctypes.WinError(ctypes.get_last_error())
    found=[]
    try:
        entry=Entry(); entry.size=ctypes.sizeof(entry)
        ok=k.Process32FirstW(handle,ctypes.byref(entry))
        while ok:
            if entry.exe.lower()=='maya.exe': found.append(entry.pid)
            ok=k.Process32NextW(handle,ctypes.byref(entry))
    finally: k.CloseHandle(handle)
    return sorted(found)


def listeners(pids):
    raw=subprocess.check_output(['netstat','-ano','-p','tcp'],text=True)
    return sorted(' '.join(line.split()) for line in raw.splitlines()
                  if line.split() and line.split()[-1] in {str(p) for p in pids} and 'LISTENING' in line)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--maya',required=True,type=Path)
    parser.add_argument('--maya-sha256',required=True)
    parser.add_argument('--maya-scripts',required=True,type=Path)
    parser.add_argument('--discovery',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--user-license-context',action='store_true',
                        help='Use normal OS LOCALAPPDATA for existing Autodesk licensing; Maya profile stays isolated')
    args=parser.parse_args()
    if os.name!='nt' or args.maya.name.lower()!='maya.exe' or sha(args.maya)!=args.maya_sha256:
        raise RuntimeError('PINNED_WINDOWS_MAYA_REQUIRED')
    out=args.output.resolve(); out.mkdir(parents=True,exist_ok=False)
    for name in ('profile','local','temp','workspace','bridge-copy'): (out/name).mkdir()
    before_pids=maya_pids(); before_listeners=listeners(before_pids)
    discovery=json.loads(args.discovery.read_text())['installed_files']
    pins={}
    for name in ('mesh_scout_maya.py','mesh_scout_receiver.py','mesh_scout_recovery.py'):
        source=args.maya_scripts/name; pins[name]=sha(source)
        if pins[name]!=discovery['maya/'+name]['sha256']: raise RuntimeError('INSTALLED_SOURCE_PIN_CHANGED')
        shutil.copyfile(source,out/'bridge-copy'/name)
    request=out/'request.json'
    request.write_text(json.dumps(dict(output=str(out),bridge_copy=str(out/'bridge-copy'))))
    # Operator-only fixed bootstrap. Not a tool request, not an arbitrary-code RPC.
    code='import sys; sys.path.insert(0, '+repr(str(ROOT/'scripts'))+'); from maya_toolkit.code_mode.p032.ui_qa import start; start('+repr(str(request))+')'
    bootstrap=out/'bootstrap.mel'
    bootstrap.write_text('python('+json.dumps(code)+');\n',encoding='utf8')
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(
        ('MAYA','PYTHON','QT_','MTOA','ARNOLD','OCIO','MESHSCOUT','BLENDER'))}
    env.update(MAYA_APP_DIR=str(out/'profile'),LOCALAPPDATA=str(out/'local'),
               TEMP=str(out/'temp'),TMP=str(out/'temp'),MAYA_SKIP_USERSETUP_PY='1',
               MAYA_DISABLE_CIP='1',MAYA_DISABLE_CER='1',PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
    if args.user_license_context:
        # Normal authorized licensing, not a credential copy or license bypass.
        # MAYA_APP_DIR, temp, startup hooks and plugin preferences stay isolated.
        env['LOCALAPPDATA']=os.environ['LOCALAPPDATA']
    child=tree=None
    samples=[]
    try:
        with (out/'process.log').open('xb') as log:
            child=subprocess.Popen([str(args.maya),'-noAutoloadPlugins','-noHome','-log',str(out/'maya.log'),
                                    '-script',str(bootstrap)],cwd=out/'workspace',env=env,stdout=log,stderr=log,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
            tree=Tree(child,memory_limit=8*1024**3,process_limit=1)
            (out/'GO.json').write_text(json.dumps(dict(child_pid=child.pid)))
            deadline=time.monotonic()+180
            while child.poll() is None and time.monotonic()<deadline:
                owned=listeners([child.pid]); samples.append(dict(monotonic=time.monotonic(),listeners=owned))
                # Maya GUI itself may bind internal ports. It must never start a
                # commandPort or replace production listeners; retain every sample.
                if any(':17556 ' in s or ':17557 ' in s or ':45000 ' in s or ':50007 ' in s for s in owned):
                    raise RuntimeError('OWNED_PRODUCTION_PORT_COLLISION')
                time.sleep(.5)
            if child.poll() is None: raise RuntimeError('OWNED_UI_DEADLINE')
    finally:
        if tree: tree.close()
        if child is not None and child.poll() is None: child.kill(); child.wait(timeout=10)
        after_pids=maya_pids(); after_listeners=listeners(before_pids)
        after={name:sha(args.maya_scripts/name) for name in pins}
        receipt=dict(child_pid=None if child is None else child.pid,returncode=None if child is None else child.returncode,
                     maya_sha256=sha(args.maya),before_maya_pids=before_pids,after_maya_pids=after_pids,
                     working_pids_preserved=all(p in after_pids for p in before_pids),
                     original_listeners_before=before_listeners,original_listeners_after=after_listeners,
                     original_listeners_preserved=before_listeners==after_listeners,
                     installed_sources_before=pins,installed_sources_after=after,
                     installed_sources_unchanged=pins==after,child_gone=child is not None and child.pid not in after_pids,
                     memory_limit_bytes=8*1024**3,process_limit=1,timeout_seconds=180,
                     license_context='EXISTING_OS_USER' if args.user_license_context else 'ISOLATED_LOCALAPPDATA',
                     working_bridge='NOT_CONTACTED',user_scenes='NOT_OPENED',production='HOLD')
        (out/'host-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
        (out/'listener-samples.json').write_text(json.dumps(samples,indent=2)+'\n')
    result=json.loads((out/'ui-result.json').read_text()) if (out/'ui-result.json').is_file() else dict(status='HOLD',error='NO_UI_RESULT')
    if result.get('error')=='NO_UI_RESULT' and 'ADLSDK_STATUS_LICENSE_CHECKOUT_ERROR' in (out/'process.log').read_text(errors='replace'):
        result.update(blocker='ADLSDK_STATUS_LICENSE_CHECKOUT_ERROR',ui_bootstrap='NOT_REACHED',
                      autonomous_timer='NOT_VERIFIED')
    (out/'attempt-result.json').write_text(json.dumps(result,indent=2)+'\n')
    if result['status']!='PASS' or child.returncode!=0 or pins!=after or not receipt['original_listeners_preserved']:
        raise RuntimeError('UI_QA_HOLD_SEE_EVIDENCE: '+json.dumps(result))
    print(json.dumps(result,indent=2))


if __name__=='__main__': main()
