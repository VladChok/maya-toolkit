"""Trusted Windows-only launcher; operator paths never become MCP capabilities.

Reuse FORGE/P04 process containment, spawn only a disposable mayapy and copy.
"""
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
sys.path.insert(0, str(ROOT/'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent/'code_mode_vendor'))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as source:
        for chunk in iter(lambda: source.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    from maya_toolkit.asset_paths import local_file_path
    from maya_toolkit.code_mode.core import encoded
    from process_tree import Tree
    parser = argparse.ArgumentParser()
    parser.add_argument('--mayapy', required=True)
    parser.add_argument('--mayapy-sha256', required=True)
    parser.add_argument('--scene', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--repeats', type=int, default=10)
    parser.add_argument('--fixture-tests', action='store_true')
    parser.add_argument('--wire-benchmark', action='store_true')
    args = parser.parse_args()
    if os.name != 'nt':
        raise RuntimeError('WINDOWS_CONTAINMENT_REQUIRED')
    exe, scene = Path(args.mayapy).resolve(), Path(args.scene).absolute()
    if exe.name.lower() != 'mayapy.exe' or sha(exe) != args.mayapy_sha256:
        raise RuntimeError('PINNED_MAYAPY_REQUIRED')
    if local_file_path(str(scene), literal=True) != scene or scene.suffix.lower() not in ('.ma', '.mb'):
        raise RuntimeError('LOCAL_SCENE_REQUIRED')
    if not 1 <= args.repeats <= 100:
        raise RuntimeError('REPEAT_LIMIT')
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=False)
    for folder in ('profile', 'local', 'temp', 'workspace', 'scene-copy'):
        (out/folder).mkdir()
    original_sha = sha(scene)
    copy = out/'scene-copy'/scene.name
    shutil.copy2(scene, copy)
    if sha(copy) != original_sha:
        raise RuntimeError('COPY_MISMATCH')
    request = out/'request.json'
    request.write_bytes(encoded(dict(scene=str(copy), asset_root=str(scene.parent), out=str(out),
                                   repeats=args.repeats, fixture_tests=args.fixture_tests,
                                   wire_benchmark=args.wire_benchmark)))
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
        ('MAYA', 'PYTHON', 'QT_', 'MTOA', 'ARNOLD', 'OCIO'))}
    env.update(MAYA_APP_DIR=str(out/'profile'), LOCALAPPDATA=str(out/'local'),
               TEMP=str(out/'temp'), TMP=str(out/'temp'), MAYA_SKIP_USERSETUP_PY='1',
               MAYA_DISABLE_CIP='1', MAYA_DISABLE_CER='1', PYTHONNOUSERSITE='1',
               PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(ROOT/'scripts'))
    child = tree = watchdog = None
    try:
        with (out/'process.log').open('xb') as log:
            child = subprocess.Popen([str(exe), '-s', '-m', 'maya_toolkit.code_mode.maya_worker', str(request)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE if args.wire_benchmark else log,
                stderr=log,
                cwd=out/'workspace', env=env, creationflags=subprocess.CREATE_NO_WINDOW)
            tree = Tree(child, memory_limit=4*1024**3, process_limit=1)
            # Global wall deadline also covers all requests in the stdio session.
            watchdog = threading.Timer(180, child.kill)
            watchdog.daemon = True
            watchdog.start()
            child.stdin.write(b'P01_GO\n'); child.stdin.flush()
            if args.wire_benchmark:
                from maya_toolkit.code_mode.wire_benchmark import run as wire_run
                wire_run(child, out, args.repeats)
            else:
                child.stdin.close()
                child.wait(timeout=180)
        if child.returncode != 0 or not (out/'benchmark.json').is_file():
            raise RuntimeError('WORKER_FAILED_SEE_PROCESS_LOG')
    finally:
        if watchdog:
            watchdog.cancel()
        if tree:
            tree.close()
        if child is not None and child.poll() is None:
            child.kill(); child.wait(timeout=10)
        if child is not None and child.stdout:
            child.stdout.close()
        receipt = dict(original_sha256=original_sha, original_after=sha(scene), copy_after=sha(copy),
                       mayapy_sha256=sha(exe), production='HOLD',
                       unchanged=sha(scene) == original_sha and sha(copy) == original_sha,
                       memory_limit_bytes=4*1024**3, process_limit=1, timeout_seconds=180,
                       returncode=None if child is None else child.returncode)
        (out/'host-receipt.json').write_bytes(encoded(receipt))
    print('QA complete; production HOLD')


if __name__ == '__main__':
    main()
