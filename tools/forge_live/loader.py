"""Private Maya startup. The launcher pins this file and the manifest separately."""
import hashlib
import json
import sys
import types
from pathlib import Path


def activate(room, manifest_pin):
    room=Path(room)
    raw=(room/'manifest.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=manifest_pin:raise RuntimeError('MANIFEST_PIN')
    manifest=json.loads(raw)
    modules=('forge_live.authority','forge_live.windows','forge_live.transport','adapter','server',
             'mesh_scout_recovery','mesh_scout_receiver','mesh_scout_maya','forge_qa_snapshot','forge_live.witness','forge_live.native')
    if set(manifest['modules'])!=set(modules) or any(n in sys.modules for n in (*modules,'forge_live')):
        raise RuntimeError('LOADED_ABI_CONFLICT')
    package=types.ModuleType('forge_live')
    package.__path__=[]
    sys.modules['forge_live']=package
    for name in modules:
        path=room/'vendor'/(name.split('.')[-1]+'.py')
        source=path.read_bytes()
        if hashlib.sha256(source).hexdigest()!=manifest['modules'][name]:raise RuntimeError('LOADED_ABI_PIN')
        mod=types.ModuleType(name)
        mod.__file__=str(path)
        mod.__package__=name.rpartition('.')[0]
        sys.modules[name]=mod
        exec(compile(source,str(path),'exec'),mod.__dict__)
    sys.modules['forge_live.native'].start(room)
