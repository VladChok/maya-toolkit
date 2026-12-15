"""Route A. Fixed Maya Python API writer, no FORGE imports. Only an admitted host calls create."""
from pathlib import Path
import threading

COMMAND='labDirectMeshP01'
PLUGIN=Path(__file__).with_name('direct_plugin.py').resolve()
_pending=None


def take():
    global _pending
    current,_pending=_pending,None
    return current


def create(mesh):
    import maya.cmds as c
    global _pending
    if threading.current_thread() is not threading.main_thread() or _pending is not None:
        raise RuntimeError('HOST_THREAD')
    if not c.pluginInfo(PLUGIN.stem,q=True,loaded=True) or Path(c.pluginInfo(
            PLUGIN.stem,q=True,path=True)).resolve()!=PLUGIN:
        raise RuntimeError('DIRECT_PLUGIN')
    request=dict(mesh=mesh,ok=False)
    _pending=request
    try:
        getattr(c,COMMAND)()
    finally:
        _pending=None
    if not request['ok']:
        raise RuntimeError('DIRECT_UNKNOWN')
    return dict(name=mesh['name'],verified_by='common_readback')
