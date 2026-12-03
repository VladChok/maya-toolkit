"""Private prototype. Load only inside the selected, independently opened test Maya."""
import json
import os
from pathlib import Path
import secrets
import threading
import time
from uuid import uuid4

from .authority import ABI, LiveRead, require
from .windows import process_identity, image_id


def start(room):
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    import mesh_scout_maya as bridge
    import mesh_scout_receiver as receiver_module
    import adapter
    import sitecustomize
    room=Path(room).resolve()
    spec=json.loads((room/'manifest.json').read_bytes())
    proc=process_identity(os.getpid())
    require(threading.current_thread() is threading.main_thread() and not cmds.about(batch=True)
            and cmds.about(apiVersion=True)==20260300,'MAYA_UI')
    require(Path(os.environ['MAYA_APP_DIR']).resolve()==room/'profile' and
            Path(cmds.internalVar(userAppDir=True)).resolve()==room/'profile' and
            proc['image']==image_id(spec['stage_exe']) and sitecustomize.FORGE_BIND_GUARD,'PRIVATE_MAYA')
    require(not (room/'target.json').exists() and bridge._STATE['receiver'] is None and
            all(Path(mod.__file__).resolve().parent==room/'vendor' for mod in (bridge,receiver_module,adapter)), 'FRESH_ROOM')
    # No real pairing data. Standard Receiver and Companion keep their original job authorization.
    bridge.PORT=0
    bridge.PAIR=room/'legacy.private.json'
    bridge.ORIGINALS=room/'imports'
    bridge.start(show_ui=False)
    rec=bridge._STATE['receiver']
    require(type(rec) is receiver_module.Receiver and rec.thread.is_alive() and bridge._STATE['timer'] is not None,'EXISTING_DISPATCH')
    generation=bridge._STATE['generation']
    target=dict(**proc,abi=ABI,build=spec['build'],installation=spec['installation'],epoch=str(uuid4()),generation=generation)
    def current():
        return bridge._STATE['enabled'] and bridge._STATE['receiver'] is rec and bridge._STATE['generation']==generation
    panel_key=secrets.token_hex(32)
    host=LiveRead(target,panel_key,current)
    # Diagnostics run only under their separately configured runner. A test job can be
    # created, queried and cancelled through the unchanged Receiver on this same socket.
    def unavailable_runner(*_):
        raise ValueError('HOLD_NO_DIAGNOSTIC_FIXTURE')
    adapter.attach(rec,unavailable_runner,port=0,live=host)
    port=rec.server.server_port
    require(port not in (17556,17557,45000,50007),'RESERVED_PORT')
    callbacks=[]
    for event,ready in ((om.MSceneMessage.kBeforeNew,False),(om.MSceneMessage.kBeforeOpen,False),
                        (om.MSceneMessage.kAfterNew,True),(om.MSceneMessage.kAfterOpen,True)):
        callbacks.append(om.MSceneMessage.addCallback(event,lambda *_,ready=ready:host.replace_document(ready)))
    callbacks.append(om.MEventMessage.addEventCallback('SelectionChanged',lambda *_:host.selection_changed()))
    rec.live_callbacks=callbacks
    window=cmds.window(title='FORGE P04 · '+spec['label'],widthHeight=(420,145),retain=False)
    cmds.columnLayout(adjustableColumn=True)
    cmds.text(label='Тестовая Maya '+spec['label']+'   ·   PID '+str(proc['pid']))
    state_text=cmds.text(label='Доступ закрыт')
    shown={'pair':None,'view':None}
    def approve(*_):
        if shown['pair']:
            try:host.confirm_in_maya(shown['pair'])
            except ValueError:pass
    button=cmds.button(label='Подтвердить чтение для Codex',enable=False,command=approve)
    cmds.button(label='Отозвать доступ',command=lambda *_:host.revoke_in_maya())
    audit=cmds.checkBox(label='Сверить сохранность на следующем чтении тестовой сцены',value=False)
    cmds.showWindow(window)
    # Owner closing the consent UI also revokes. The shared bridge and main window live on.
    cmds.scriptJob(uiDeleted=[window,host.revoke_in_maya],runOnce=True)
    def count():
        require(threading.current_thread() is threading.main_thread(),'MAIN_THREAD')
        opted=cmds.checkBox(audit,query=True,value=True)
        if opted:
            from .witness import capture
            before=capture()
        started=time.monotonic()
        result=om.MGlobal.getActiveSelectionList().length()
        elapsed=round((time.monotonic()-started)*1000,3)
        if opted:
            after=capture()
            cmds.checkBox(audit,edit=True,value=False)
            evidence=dict(before=before,after=after,equal=before==after,main_thread=True,read_ms=elapsed)
            (room/('snapshot-'+uuid4().hex+'.json')).write_text(json.dumps(evidence))
            require(before==after,'PRESERVATION')
        return result
    def tick():
        if not cmds.window(window,exists=True):
            host.revoke_in_maya()
            return
        host.tick(count)
        view=host.metadata()
        if view!=shown['view']:
            shown.update(pair=view['pair'],view=view)
            words={'CONFIRM_IN_MAYA':'Сверьте код','READ_ONLY':'Чтение разрешено','DISCONNECTED':'Доступ закрыт'}
            cmds.text(state_text,edit=True,label=words[view['state']]+'   '+(view['pair'] or '')[:8])
            cmds.button(button,edit=True,enable=view['state']=='CONFIRM_IN_MAYA')
    rec.live_after_tick=tick
    (room/'panel.private').write_text(panel_key,encoding='ascii')
    tmp=room/'target.pending'
    tmp.write_text(json.dumps(dict(target=target,port=port)),encoding='ascii')
    tmp.replace(room/'target.json')
