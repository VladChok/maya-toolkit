"""Exact byte pins, checked before any pinned module is imported. Standard library only."""
import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
B11 = HERE.parent/'forge_b11'
OWN = ('__init__.py','host.py','ownership.py','pins.json','pins.py','server.py')


class PinMismatch(ValueError):
    pass


def require(test, reason):
    if not test:
        raise PinMismatch('PIN_MISMATCH '+reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',',':')).encode()).hexdigest()


def tree(folder):
    """Digest of one `code_mode` package. The installed release copy and the repository give the same value."""
    name = str(Path(folder).resolve())
    if os.name == 'nt' and not name.startswith('\\\\'):
        name = '\\\\?\\'+name  # Maya's Python omits long names otherwise
    folder = Path(name)
    return digest({p.relative_to(folder).as_posix():sha(p) for p in folder.rglob('*')
                   if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'})


def verify(code_mode):
    """Return the bundle ID. Host and client must hold the same reviewed sources, runtime and adapter."""
    pins = json.loads((HERE/'pins.json').read_bytes())
    for name, expected in pins['sources'].items():
        path = B11/name
        require(path.is_file() and sha(path) == expected, 'forge_b11/'+name)
    require(tree(code_mode) == pins['code_mode'], 'code_mode')
    return digest({name:sha(HERE/name) for name in OWN})


def located(module):
    require(Path(module.__file__).resolve().parent == B11, 'forge_b11 location')
