"""Minimal-environment GUI preflight and isolated timer run. No license bypass.

Keeps Autodesk licensing/environment intact. Maya profile and startup hooks are
isolated because an ordinary userSetup would activate the production Bridge.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'tools/code_mode_vendor')]
from code_mode_p032_ui_qa import maya_pids,listeners,sha
from process_tree import Tree


def environment(source,out):
    # No blanket prefix removal. PATH, PYTHONPATH, MAYA_MODULE_PATH and licensing
    # settings remain as inherited. Fresh profile prevents production autostart.
    value=dict(source)
    value.update(MAYA_APP_DIR=str(out/'profile'),MAYA_SKIP_USERSETUP_PY='1',
                 TEMP=str(out/'temp'),TMP=str(out/'temp'),PYTHONDONTWRITEBYTECODE='1')
    return value


def env_report(source,child):
    # Names/presence only for vendor/license variables; never report credentials.
    keys=sorted(k for k in set(source)|set(child) if k.upper().startswith(
        ('MAYA','ADSK','ADLM','AUTODESK','FLEX','LM_','PYTHON','QT_')) or k in ('PATH','LOCALAPPDATA','APPDATA','TEMP','TMP'))
    return {k:dict(parent_present=k in source,child_present=k in child,
                   changed=source.get(k)!=child.get(k),
                   removed_by_old_p032=k in source and k.upper().startswith(
                       ('MAYA','PYTHON','QT_','MTOA','ARNOLD','OCIO','MESHSCOUT','BLENDER')))
            for k in keys}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--maya',required=True,type=Path)
    p.add_argument('--maya-sha256',required=True)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--job-processes',type=int,choices=(0,1,8),default=0)
    p.add_argument('--timer-qa',action='store_true')
    p.add_argument('--timer-smoke',action='store_true')
    p.add_argument('--maya-scripts',type=Path)
    p.add_argument('--discovery',type=Path)
    a=p.parse_args()
    if os.name!='nt' or a.maya.name.lower()!='maya.exe' or sha(a.maya)!=a.maya_sha256:
        raise RuntimeError('PINNED_MAYA_REQUIRED')
    out=a.output.resolve(); out.mkdir(parents=True,exist_ok=False)
    for name in ('profile','temp','workspace','bridge-copy'): (out/name).mkdir()
    prefs=out/'profile/2026/prefs'; prefs.mkdir(parents=True)
    # Autodesk ships new profiles with default commandPort enabled. Disable only
    # in this new QA profile before startup; never touch the user's preferences.
    (prefs/'userPrefs.mel').write_text('//Maya Preference 2026 (Release 1)\n'
                                     'optionVar -version 3;\n'
                                     '// Applications\noptionVar -cat "Applications"\n'
                                     ' -iv "commandportOpenByDefault" 0\n ;\n')
    env=environment(os.environ,out)
    (out/'environment.json').write_text(json.dumps(env_report(os.environ,env),indent=2)+'\n')
    before_pids=maya_pids(); before_ports=listeners(before_pids)
    pins={}
    if a.timer_qa or a.timer_smoke:
        discovery=json.loads(a.discovery.read_text())['installed_files']
        for name in ('mesh_scout_maya.py','mesh_scout_receiver.py','mesh_scout_recovery.py'):
            source=a.maya_scripts/name; pins[name]=sha(source)
            if pins[name]!=discovery['maya/'+name]['sha256']: raise RuntimeError('SOURCE_PIN_CHANGED')
            shutil.copyfile(source,out/'bridge-copy'/name)
        request=out/'request.json'
        request.write_text(json.dumps(dict(output=str(out),bridge_copy=str(out/'bridge-copy'))))
        module='maya_toolkit.code_mode.p032a.timer_smoke' if a.timer_smoke else 'maya_toolkit.code_mode.p032.ui_qa'
        call='from '+module+' import start; start('+repr(str(request))+')'
    else:
        call='from maya_toolkit.code_mode.p032a.preflight import start; start('+repr(str(out))+')'
    code='import sys; sys.path.insert(0, '+repr(str(ROOT/'scripts'))+'); '+call
    mel=out/'bootstrap.mel'; mel.write_text('python('+json.dumps(code)+');\n')
    child=tree=None
    samples=[]
    timed_out=False
    try:
        with (out/'process.log').open('xb') as log:
            child=subprocess.Popen([str(a.maya),'-noAutoloadPlugins','-log',str(out/'maya.log'),
                                    '-script',str(mel)],cwd=out/'workspace',env=env,stdout=log,stderr=log,
                                   creationflags=subprocess.CREATE_NO_WINDOW)
            if a.job_processes: tree=Tree(child,memory_limit=8*1024**3,process_limit=a.job_processes)
            (out/'GO.json').write_text(json.dumps(dict(child_pid=child.pid)))
            end=time.monotonic()+180
            while child.poll() is None and time.monotonic()<end:
                ports=listeners([child.pid]); samples.append(dict(monotonic=time.monotonic(),ports=ports))
                if any(any(':'+str(p)+' ' in line for p in (17556,17557,45000,50007)) for line in ports):
                    raise RuntimeError('FORBIDDEN_PORT')
                time.sleep(.5)
            if child.poll() is None: timed_out=True
    finally:
        if tree: tree.close()
        if child is not None and child.poll() is None: child.kill(); child.wait(timeout=10)
        # Toolhelp may briefly enumerate a terminated process while OS teardown
        # finishes. Observe only our owned PID; never stop another process.
        cleanup_deadline=time.monotonic()+5
        while child is not None and child.pid in maya_pids() and time.monotonic()<cleanup_deadline:
            time.sleep(.1)
        after_pids=maya_pids(); after_ports=listeners(before_pids)
        raw=(out/'process.log').read_text(errors='replace')
        result_path=out/('ui-result.json' if a.timer_qa or a.timer_smoke else 'preflight-result.json')
        result=json.loads(result_path.read_text()) if result_path.is_file() else dict(status='HOLD',bootstrap='NOT_REACHED')
        if 'ADLSDK_STATUS_LICENSE_CHECKOUT_ERROR' in raw: result['license_error']='ADLSDK_STATUS_LICENSE_CHECKOUT_ERROR'
        result.update(returncode=None if child is None else child.returncode,timed_out=timed_out,
                      job_processes=a.job_processes,environment='MINIMAL_OVERRIDES',maya_sha256=sha(a.maya),
                      existing_processes_preserved=all(p in after_pids for p in before_pids),
                      existing_listeners_preserved=before_ports==after_ports,
                      child_gone=child is not None and child.pid not in after_pids,
                      installed_sources_unchanged=all(sha(a.maya_scripts/n)==v for n,v in pins.items()),
                      production='HOLD')
        if result['status']=='PASS' and (result['returncode']!=0 or timed_out or not result['child_gone']):
            result.update(status='HOLD',exit_reason='OWNED_EXIT_UNCONFIRMED')
        (out/'launch-result.json').write_text(json.dumps(result,indent=2)+'\n')
        (out/'listener-samples.json').write_text(json.dumps(samples,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('profile','fixture_file_pins')},indent=2))
    if result['status']!='PASS': raise SystemExit(2)


if __name__=='__main__': main()
