"""Opt-in private test witness. Only hashes leave this module."""
import hashlib
import json


def capture():
    import maya.cmds as cmds
    from forge_qa_snapshot import snapshot
    snap=snapshot()
    snap['undo']={key:cmds.undoInfo(query=True,**{key:True}) for key in
                  ('state','undoName','redoName','undoQueueEmpty','redoQueueEmpty','infinity','length')}
    snap['view']={panel:cmds.modelPanel(panel,query=True,camera=True)
                  for panel in (cmds.getPanel(type='modelPanel') or [])}
    snap['camera']={name:cmds.xform(name,query=True,worldSpace=True,matrix=True)
                    for name in (cmds.listRelatives(cmds.ls(type='camera'),parent=True,fullPath=True) or [])}
    def pin(v):
        raw=json.dumps(v,sort_keys=True,default=str,separators=(',',':')).encode()
        return hashlib.sha256(raw).hexdigest()
    return {name:pin(value) for name,value in snap.items()}
