"""Materialize reviewed source diffs only in a newly created QA output directory."""
import hashlib
from pathlib import Path
import shutil
import subprocess

from ..p033.service import P04_PINS

PINS = {'server.py': (P04_PINS['server.py'], 'd77126da71332f1a0599c8e9ccaaff67b680d38473f18979f3924f85f657e97a'),
        'mesh_scout_maya.py': ('e151c3a76b83e3fc14a85deded3e0912148639b0e1646d72dc2a9bf0b3ff240c',
                               'f6d7cfe6cd7c0e8345c3d33d864694e555bd5755a1061db72cababa0e7c9d815')}


def file_sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(source, out):
    transport = out / 'p04-copy'
    transport.mkdir(exist_ok=False)
    for name, pin in P04_PINS.items():
        if file_sha(source/name) != pin:
            raise RuntimeError('P04_SOURCE_CHANGED')
        shutil.copyfile(source/name, transport/name)
    receipt = {}
    for directory, name in ((transport, 'server.py'), (out/'bridge-copy', 'mesh_scout_maya.py')):
        target = directory/name
        before, after = PINS[name]
        if file_sha(target) != before:
            raise RuntimeError('HOST_SOURCE_CHANGED')
        patch = Path(__file__).with_name('patches')/(name+'.patch')
        subprocess.run(['git', '-c', 'core.longpaths=true', '-c', 'core.autocrlf=false', 'apply', '--whitespace=nowarn', str(patch.resolve())],
                       cwd=directory, check=True, capture_output=True)
        if file_sha(target) != after:
            raise RuntimeError('REVIEWED_HOST_BYTES_REQUIRED')
        receipt[name] = dict(original=before, candidate=after)
    return receipt
