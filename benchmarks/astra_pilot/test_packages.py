"""Reproduce the launcher's package selection in a fresh interpreter per arm, without Maya."""
from pathlib import Path
import sys
import os
import tempfile
import json
import subprocess

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import pilot as P
from fixture import SOURCE


def build(arm):
    root=P.setup(arm)
    from maya_toolkit.code_mode.v1 import install
    bridge=Path.home()/"Documents/maya/2026/scripts"
    service=Path(os.environ["LOCALAPPDATA"])/"MeshScout/forge-p04/p04"
    with tempfile.TemporaryDirectory(dir=P.WORK/"temp") as tmp:
        profile=Path(tmp)/"profile"
        local=install.initialize(profile)
        install.install(profile,bridge,service,install.READ_VERSION)
        candidate=install.install(profile,bridge,service)
        install.rollback(profile,candidate["history"])
        active=install.install(profile,bridge,service)["active"]
        release=install.verify(local,active)
        contains_b1=(release/P.PC.B1).exists()
        P.require(active["manifest"]==SOURCE["arms"][arm]["manifest"] and
                  contains_b1==(arm=="B1"),"PACKAGE_DRIFT")
        return dict(arm=arm,manifest=active["manifest"],contains_b1=contains_b1,
                    installer=Path(install.__file__).relative_to(root).as_posix(),model_turns=0,maya=False)


if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1] in P.E.ARMS:
        print(json.dumps(build(sys.argv[1])))
    else:
        rows=[json.loads(subprocess.check_output([sys.executable,"-I","-B",str(Path(__file__)),arm],
                         timeout=90)) for arm in P.E.ARMS]
        P.require("maya_toolkit" not in sys.modules,"CATALOG_IMPORT_LEAK")
        import maya_toolkit.code_mode.v1.install
        try:
            P.setup("A")
        except ValueError as e:
            P.require(str(e)=="INSTALLER_SOURCE_DRIFT","UNEXPECTED_ERROR")
        else:
            raise AssertionError("CROSS_ARM_IMPORT")
        print(json.dumps(dict(verified=rows,preloaded_wrong_installer="REJECTED"),indent=2))
