"""Trusted disposable Windows launcher; reuses P04 containment. No working Maya."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools/code_mode_vendor'))
from process_tree import Tree


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--mayapy', required=True, type=Path)
    p.add_argument('--mayapy-sha256', required=True)
    p.add_argument('--maya-scripts', required=True, type=Path)
    p.add_argument('--discovery', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    if os.name != 'nt' or a.mayapy.name.lower() != 'mayapy.exe' or sha(a.mayapy) != a.mayapy_sha256:
        raise RuntimeError('PINNED_WINDOWS_MAYAPY_REQUIRED')
    out = a.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    for name in ('profile', 'local', 'temp', 'workspace', 'bridge-copy'): (out/name).mkdir()
    files = json.loads(a.discovery.read_text())['installed_files']
    before = {}
    for name in ('mesh_scout_maya.py', 'mesh_scout_receiver.py'):
        source = a.maya_scripts/name
        before[name] = sha(source)
        if before[name] != files['maya/'+name]['sha256']: raise RuntimeError('BRIDGE_PIN_CHANGED')
        shutil.copyfile(source, out/'bridge-copy'/name)
    request = out/'request.json'
    request.write_text(json.dumps(dict(output=str(out), bridge_copy=str(out/'bridge-copy'))))
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(
        ('MAYA', 'PYTHON', 'QT_', 'MTOA', 'ARNOLD', 'OCIO', 'MESHSCOUT', 'BLENDER'))}
    env.update(MAYA_APP_DIR=str(out/'profile'), LOCALAPPDATA=str(out/'local'),
               TEMP=str(out/'temp'), TMP=str(out/'temp'), MAYA_SKIP_USERSETUP_PY='1',
               MAYA_DISABLE_CIP='1', MAYA_DISABLE_CER='1', PYTHONNOUSERSITE='1',
               PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(ROOT/'scripts'))
    child = tree = watchdog = None
    try:
        with (out/'process.log').open('xb') as log:
            child = subprocess.Popen([str(a.mayapy), '-s', '-m', 'maya_toolkit.code_mode.p031.native_qa', str(request)],
                                     stdin=subprocess.PIPE, stdout=log, stderr=log, cwd=out/'workspace',
                                     env=env, creationflags=subprocess.CREATE_NO_WINDOW)
            tree = Tree(child, memory_limit=4*1024**3, process_limit=1)
            watchdog = threading.Timer(120, child.kill); watchdog.daemon = True; watchdog.start()
            child.stdin.write(b'P031_GO\n'); child.stdin.flush(); child.stdin.close()
            child.wait(timeout=120)
    finally:
        if watchdog: watchdog.cancel()
        if tree: tree.close()
        if child and child.poll() is None: child.kill(); child.wait(timeout=10)
        after = {name:sha(a.maya_scripts/name) for name in before}
        receipt = dict(source_before=before, source_after=after, installed_sources_unchanged=before==after,
                       mayapy_sha256=sha(a.mayapy), returncode=None if child is None else child.returncode,
                       memory_limit_bytes=4*1024**3, process_limit=1, timeout_seconds=120,
                       working_bridge='NOT_CONTACTED', working_scene='NOT_OPENED', production='HOLD')
        (out/'host-receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
    if child.returncode != 0 or before != after or not (out/'native-result.json').is_file():
        raise RuntimeError('NATIVE_QA_FAILED_SEE_PROCESS_LOG')
    print((out/'native-result.json').read_text())


if __name__ == '__main__': main()
