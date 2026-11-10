"""P02-specific disposable launcher, reusing P01/P04 process containment."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parent/'code_mode_vendor'))
from code_mode_qa import sha


def main():
    from process_tree import Tree
    from maya_toolkit.asset_paths import local_file_path
    from maya_toolkit.code_mode.core import encoded
    p=argparse.ArgumentParser();p.add_argument('--mayapy',required=True);p.add_argument('--scene',required=True)
    p.add_argument('--output',required=True);p.add_argument('--mayapy-sha256',required=True)
    a=p.parse_args()
    if os.name!='nt':raise RuntimeError('WINDOWS_CONTAINMENT_REQUIRED')
    exe,scene=Path(a.mayapy).resolve(),Path(a.scene).absolute()
    if exe.name.lower()!='mayapy.exe' or sha(exe)!=a.mayapy_sha256:raise RuntimeError('MAYAPY_PIN')
    if local_file_path(str(scene),literal=True)!=scene or scene.suffix.lower() not in ('.ma','.mb'):
        raise RuntimeError('SCENE_PATH')
    out=Path(a.output).resolve();out.mkdir(parents=True,exist_ok=False)
    for name in ('profile','local','temp','workspace','scene-copy'):(out/name).mkdir()
    pin=sha(scene);copy=out/'scene-copy'/scene.name;shutil.copy2(scene,copy)
    assert sha(copy)==pin
    request=out/'request.json'
    request.write_bytes(encoded(dict(out=str(out),scene=str(copy),asset_root=str(scene.parent))))
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('MAYA','PYTHON','QT_','MTOA','ARNOLD','OCIO'))}
    env.update(MAYA_APP_DIR=str(out/'profile'),LOCALAPPDATA=str(out/'local'),TEMP=str(out/'temp'),TMP=str(out/'temp'),
        MAYA_SKIP_USERSETUP_PY='1',MAYA_DISABLE_CIP='1',MAYA_DISABLE_CER='1',PYTHONNOUSERSITE='1',
        PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=str(ROOT/'scripts'))
    child=tree=watchdog=None
    try:
        with (out/'process.log').open('xb') as log:
            child=subprocess.Popen([str(exe),'-s','-m','maya_toolkit.code_mode.p02.maya_qa',str(request)],
                cwd=out/'workspace',env=env,stdin=subprocess.PIPE,stdout=log,stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW)
            tree=Tree(child,memory_limit=4*1024**3,process_limit=1)
            watchdog=threading.Timer(180,child.kill);watchdog.daemon=True;watchdog.start()
            child.stdin.write(b'P02_GO\n');child.stdin.flush();child.stdin.close()
            child.wait(timeout=180)
        if child.returncode or not (out/'native-receipt.json').is_file():raise RuntimeError('NATIVE_QA_FAILED')
    finally:
        if watchdog:watchdog.cancel()
        if tree:tree.close()
        if child is not None and child.poll() is None:child.kill();child.wait(timeout=10)
        receipt=dict(source_sha256=pin,source_after=sha(scene),copy_after=sha(copy),
            unchanged=sha(scene)==sha(copy)==pin,memory_limit_bytes=4*1024**3,process_limit=1,timeout_seconds=180,
            mayapy_sha256=sha(exe),returncode=None if child is None else child.returncode,production='HOLD')
        (out/'host-receipt.json').write_bytes(encoded(receipt))
    print('Native P02 QA complete; production HOLD')


if __name__=='__main__':main()
