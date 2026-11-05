"""Private preflight executed by the pinned mayapy with Python isolated mode enabled."""
import hashlib
import json
import os
from pathlib import Path
import sys


def main():
    qa,toolkit,config=map(Path,sys.argv[1:4]);raw=config.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sys.argv[4] or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise ValueError('HOLD_NATIVE_BOOTSTRAP')
    host=json.loads(raw);deps=Path(host['dependencies'])
    sys.path[:0]=[str(toolkit/'scripts'),str(deps)]
    from maya_toolkit.clean_handoff import qa_host
    qa_host(qa,host,initialized=False)
    import maya.standalone as standalone
    standalone.initialize(name='python')
    try:
        import maya.cmds as cmds
        import numpy
        import PIL
        from PIL import Image
        import maya_toolkit.forge.project as project
        cmds.workspace(str(qa/'workspace'),openWorkspace=True);qa_host(qa,host)
        if (Path(PIL.__file__).resolve().parent!=(deps/'PIL').resolve()
                or not Path(project.__file__).resolve().is_relative_to((toolkit/'scripts').resolve())
                or not Path(numpy.__file__).resolve().is_relative_to(Path(sys.executable).parents[1])
                or Image.new('RGB',(1,1),(255,1,2)).tobytes()!=bytes((255,1,2))):
            raise ValueError('HOLD_DEPENDENCY_ORIGIN')
        data=dict(api=cmds.about(apiVersion=True),maya=cmds.about(version=True),python=sys.version.split()[0],
                  numpy=numpy.__version__,numpy_source=numpy.__file__,pillow=PIL.__version__,pillow_source=PIL.__file__,
                  maya_executable=sys.executable,toolkit_source=project.__file__,batch=cmds.about(batch=True),
                  profile=cmds.internalVar(userAppDir=True),workspace=cmds.workspace(q=True,rootDirectory=True),
                  copied_profile_loaded=False,autosave=cmds.autoSave(q=True,enable=True),pid=os.getpid())
        with (qa/'Probe.json').open('x') as f:json.dump(data,f,indent=2)
    finally:standalone.uninitialize()


if __name__=='__main__':main()
