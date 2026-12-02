"""Fixed read-only bootstrap after successful ordinary Autodesk GUI licensing."""
import json
import os
from pathlib import Path
import threading


def start(output):
    from PySide6 import QtCore
    QtCore.QTimer.singleShot(2500,lambda: ready(output))


def ready(output):
    import maya.cmds as c
    out=Path(output)
    result=dict(status='PASS',bootstrap='REACHED_AFTER_LICENSE',batch=c.about(batch=True),
                version=c.about(version=True),api=c.about(apiVersion=True),pid=os.getpid(),
                main_thread=threading.current_thread() is threading.main_thread(),
                isolated_profile=Path(c.internalVar(userAppDir=True)).resolve()==(out/'profile').resolve(),
                bridge_started=False,user_scene_opened=False,production='HOLD')
    if result['batch'] or not result['isolated_profile']: result['status']='HOLD'
    (out/'preflight-result.json').write_text(json.dumps(result,indent=2)+'\n')
    c.quit(force=True,exitCode=0 if result['status']=='PASS' else 2)
