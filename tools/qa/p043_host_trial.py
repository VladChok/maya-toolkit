"""Native private fixture. The owner action is simulated only in Maya standalone."""
import json
import os
from pathlib import Path
import sys
import time


def exercise(arena,install,stock,bridge,service,fresh_import):
    import maya.standalone
    import maya.cmds as cmds
    from maya.api import OpenMaya as om
    from forge_installation import write,sha
    from forge_live.extension import Extension,enable,disable
    from PIL import Image, _imaging
    assert cmds.about(batch=True) and Path(os.environ["MAYA_APP_DIR"])==arena/"profile"
    assert Path(_imaging.__file__).resolve().parent == Path(json.loads((arena/"host.json").read_bytes())["dependencies"])/"PIL"
    original=bridge._tick,service.server.RequestHandlerClass
    def save_trial():
        cmds.file(rename=str(arena/"workspace/p043-trial.ma"))
        cmds.file(save=True,type="mayaAscii",force=True)
    save_trial()
    checks={"before":stock()}
    ext=enable(install,show=False)
    checks["registered"]=stock()
    count=om.MGlobal.getActiveSelectionList().length()
    seen=set()
    earlier_closures=[]
    fresh_receipts={}
    write(arena/"registered.json",dict(epoch=ext.epoch,pid=os.getpid(),count=count))
    start=time.monotonic()
    try:
        while time.monotonic()-start<420:
            if (arena/"abort").exists():raise RuntimeError("ENVIRONMENT_OR_DRIVER_HOLD")
            bridge._STATE["timer_callback"](.4,0,None)
            if ext.enabled:
                ext.timer_hook(.15,0,None)
            view=ext.host.metadata()
            if view["state"]=="CONFIRM_IN_MAYA" and view["pair"] not in seen:
                if (arena/("approve-"+view["pair"])).is_file():
                    ext.confirm(view["pair"])
                    import mesh_scout_recovery
                    mesh_scout_recovery._verify_loaded_code(bridge._STATE,bridge._STATE["receiver"])
                    seen.add(view["pair"])
                    checks["active"]=stock()
            if (arena/"fresh-import-active").is_file() and "active" not in fresh_receipts:
                assert ext.host.metadata()["state"]=="READ_ONLY"
                wire,ready=fresh_import()
                assert ext.host.metadata()["state"]=="READ_ONLY"
                mesh_scout_recovery._verify_loaded_code(bridge._STATE,ext.rec)
                fresh_receipts["active"]=dict(job=wire["job_uuid"],receipt=ready["receipt_sha256"],status=ready["import_status"])
                write(arena/"fresh-import-done.json",fresh_receipts["active"])
            if (arena/"replace-document").is_file() and not (arena/"document-replaced.json").exists():
                cmds.file(new=True,force=True)
                write(arena/"document-replaced.json",dict(closed=ext.host.metadata()["state"]))
            if (arena/"reregister").is_file() and not (arena/"reregistered.json").exists():
                assert ext.host.metadata()["state"]=="DISCONNECTED" and ext.fence is None
                earlier_closures.extend(ext.host.closed)
                old_epoch=ext.epoch
                disable()
                save_trial()
                ext=enable(install,show=False)
                assert ext.epoch!=old_epoch
                write(arena/"reregistered.json",dict(epoch=ext.epoch))
            if (arena/"remove-active").is_file() and not (arena/"removed-active.json").exists():
                assert ext.host.metadata()["state"]=="READ_ONLY" and ext.held_pair
                pair=ext.held_pair
                disable()
                assert ext.fence is None and not ext.callbacks and not ext.enabled
                assert (bridge._tick,service.server.RequestHandlerClass)==original
                checks["removed_active"]=stock()
                write(arena/"removed-active.json",dict(pair=pair,hooks_restored=True))
            if (arena/"finish").is_file():break
            time.sleep(.04)
        else:raise TimeoutError("OPERATOR_TRIAL_TIMEOUT")
        assert seen and ext.host.metadata()["state"]=="DISCONNECTED"
        checks["detached"]=stock()
        closed=earlier_closures+list(ext.host.closed)
    finally:
        disable()
    checks["removed"]=stock()
    wire,ready=fresh_import()
    mesh_scout_recovery._verify_loaded_code(bridge._STATE,ext.rec)
    fresh_receipts["removed"]=dict(job=wire["job_uuid"],receipt=ready["receipt_sha256"],status=ready["import_status"])
    assert (bridge._tick,service.server.RequestHandlerClass)==original
    assert all(v=={"receiver":"done","companion":"PASS"} for v in checks.values())
    assert ext.rec is bridge._STATE["receiver"] and ext.rec._p04_companion is service
    import adapter
    runtime=Path(adapter.__file__).parent
    sources=Path(bridge.__file__).parent
    roots={"companion":runtime,"receiver":sources,"edition":Path(sys.modules[Extension.__module__].__file__).parents[2]}
    pins={}
    for name,module in tuple(sys.modules.items()):
        filename=getattr(module,"__file__",None)
        if not filename:continue
        path=Path(filename)
        for group,folder in roots.items():
            if path.is_relative_to(folder) and path.is_file():
                pins[group+"/"+path.relative_to(folder).as_posix()]=sha(path)
    return dict(routes=checks,fresh_glb_imports=fresh_receipts,recovery_code_verified=True,removal_restored_original_objects=True,confirmed_fixture_pairs=len(seen),loaded_sources=pins,
                close_journal=closed, maya_python=sys.version.split()[0],maya_api=cmds.about(apiVersion=True),
                pillow=Image.__version__,pillow_core=_imaging.PILLOW_VERSION,pillow_extension=Path(_imaging.__file__).name,
                pillow_loaded_sha256=sha(Path(_imaging.__file__)),host_module_sha256=sha(Path(sys.modules[Extension.__module__].__file__)),
                owner_scope="private Maya standalone surrogate")
