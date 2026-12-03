"""Explicit, reversible registration on an already running Receiver and Companion."""
import hashlib
from concurrent.futures import Future, TimeoutError
from hmac import compare_digest
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
from uuid import uuid4

import forge_installation as base
from forge_pilot_setup import site_lock
from .authority import ABI, LiveRead, Refused, digest, require
from .operator import CLOSED_REASON, COHORT, TOOLS, allowed_ports, folder_for
from .transport import PREFIX, dispatch
from .windows import process_identity, owns_socket


def primary_runner(root, bridge, service, profile, policy):
    from operator_host import bootstrap
    from runner import PinnedForge
    from inspect import getclosurevars
    context=bootstrap._context
    require(type(context) is bootstrap.Context and not context.closed and context.service is service
            and context.guard.bridge is bridge and context.guard.receiver is bridge._STATE["receiver"],"EXISTING_COMPANION_REQUIRED")
    cfg=context.cfg
    host_root=root.parent/"MeshScout/forge-p044"
    require(profile==base.plain(Path.home()/"Documents/maya")==Path(cfg["profile_root"])
            and Path(cfg["scripts_root"])==profile/"2026/scripts"
            and Path(cfg["runtime_root"])==host_root/"p04" and Path(cfg["dependencies"])==host_root/"deps"
            and Path(cfg["forge_config"])==host_root/"host.json"
            and cfg["runtime_code"]==policy["companion"] and cfg["receiver_code"]==policy["receiver"]
            and cfg["receiver_cohort"]==policy["name"] and cfg["blender_sha256"]==policy["blender"],
            "PRIMARY_CONTRACT")
    context.guard.full_check()
    wrapper=service.companion.runner
    require(getattr(wrapper,"__module__",None)==bootstrap.__name__
            and getattr(wrapper,"__qualname__",None)=="Context.__init__.<locals>.guarded_runner","GUARDED_RUNNER")
    closure=getclosurevars(wrapper).nonlocals
    runner=closure.get("runner")
    require(closure.get("guard") is context.guard and type(runner) is PinnedForge
            and runner.config==Path(cfg["forge_config"]) and runner.config_pin==cfg["forge_config_sha256"],
            "GUARDED_RUNNER")
    return runner


def trial_document(directory, name=None):
    """Return the exact eligible spelling, or no document on ambiguous input."""
    from maya.OpenMaya import MFileIO
    try:
        if name is None:
            name=MFileIO.currentFile()
        if name and Path(name).is_absolute():
            path=base.plain(name)
            if path.is_relative_to(directory) and path.suffix.lower() in (".ma",".mb") and path.is_file():
                return str(path)
    except (OSError,RuntimeError,ValueError):
        pass
    return None


def verified_sources(root, bridge, service):
    import maya.cmds as cmds
    from runner import PinnedForge
    primary=base.permanent_kind(root)=="PERMANENT_USER"
    require(base.pilot_root(root) and (primary or not base.permanent_kind(root)), "INSTALLATION_SCOPE")
    policy = base.read(COHORT)
    record = base.site_record(root)
    require(record and set(record["bootstrap"])==set(base.PILOT_BOOT)
            and all(base.sha(root/name)==pin for name,pin in record["bootstrap"].items()),"BOOTSTRAP_PINS")
    profile=base.plain(Path(cmds.internalVar(userAppDir=True)))
    if primary:
        require(profile==base.plain(Path.home()/"Documents/maya"),"PRIMARY_PROFILE")
        scripts, runtime=profile/"2026/scripts", root.parent/"MeshScout/forge-p044/p04"
    else:
        require(profile==base.plain(os.environ["MAYA_APP_DIR"]) and profile.name=="profile"
                and profile.parent.parent==base.local_pilot().parent
                and profile.parent.name.startswith(("FORGE-P042-compat-","FORGE-P043-native-")), "PRIVATE_PROFILE")
        scripts, runtime=profile/"scripts",profile.parent/"runtime"
    import adapter
    for module,folder,group in ((bridge,scripts,"receiver"),(adapter,runtime,"companion")):
        require(base.plain(Path(module.__file__).parent)==folder,"BRIDGE_PATH")
        for name,pin in policy[group].items():
            require(base.sha(folder/name)==pin,"BRIDGE_COHORT")
            key=name.removesuffix(".py").replace("/",".").removesuffix(".__init__")
            loaded=sys.modules.get(key)
            if loaded is not None:
                require(base.plain(loaded.__file__)==folder/name,"LOADED_MODULE")
    from operator_host import config as host_policy
    host_policy.verify_loaded_runtime({"runtime_root":str(runtime)})
    import mesh_scout_recovery
    require(base.plain(mesh_scout_recovery.__file__)==scripts/"mesh_scout_recovery.py","LOADED_MODULE")
    mesh_scout_recovery._verify_loaded_code(bridge._STATE,bridge._STATE["receiver"])
    if primary:
        require(not cmds.about(batch=True) and trial_document(Path.home()/"Documents/FORGE-Live-Trials"),"SAVED_TRIAL_DOCUMENT_REQUIRED")
        runner=primary_runner(root,bridge,service,profile,policy)
    else:
        runner=service.companion.runner
    require(type(runner) is PinnedForge,"DIAGNOSTIC_RUNNER")
    require(base.sha(base.plain(runner.python))==policy["python"],"BOOTSTRAP_INTERPRETER")
    # Maya 3.11 truncates st_dev on Windows. Run the original directory-ID,
    # ACL and manifest verification in the exact interpreter which bound it.
    result=subprocess.run([str(runner.python),"-I","-B",str(root/"forge_installation.py"),"--root",str(root),"status"],
                          capture_output=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW)
    require(result.returncode==0,"ORIGINAL_SITE_VALIDATION")
    status=json.loads(result.stdout)
    marker=base.read(root/"identity.json")
    edition = base.read(root/"state.json")["active"]
    release = base.plain(root/"releases"/edition["version"])
    require(status["active"]==edition and status["scope"]==base.PILOT and marker["id"]==record["id"]
            and release == TOOLS.parent and base.sha(release/"manifest.json") == edition["manifest"]
            and base.site_record(root)["editions"][edition["version"]]["manifest"] == edition["manifest"], "EDITION")
    manifest = base.read(release/"manifest.json")
    for name,pin in manifest["files"].items():
        if name.startswith("tools/forge_live/") or name in ("tools/forge_installation.py","tools/forge_pilot_setup.py"):
            require(base.sha(release/name) == pin, "EDITION_MODULE")
    require(cmds.about(apiVersion=True) == policy["maya_api"]
            and base.sha(Path(sys.executable)) in (policy["maya"],policy["mayapy"]), "MAYA_BUILD")
    cfg = base.read(runner.config)
    require(base.sha(runner.config) == runner.config_pin and base.sha(runner.python) == policy["python"]
            and base.sha(Path(cfg["blender"])) == cfg["blender_sha256"] == policy["blender"], "RUNNER_BUILD")
    deps=base.plain(cfg["dependencies"])
    files={p.relative_to(deps).as_posix():base.sha(p) for p in deps.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    require(hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()==policy["pillow_tree"], "PILLOW_BUILD")
    sys.path.insert(0,str(deps))
    try:
        from PIL import Image, _imaging
    finally:
        sys.path.remove(str(deps))
    require(Path(_imaging.__file__).parent==deps/"PIL" and Path(Image.__file__).parent==deps/"PIL"
            and Image.__version__==_imaging.PILLOW_VERSION=="12.3.0"
            and Path(_imaging.__file__).name=="_imaging.cp311-win_amd64.pyd", "LOADED_PILLOW_ABI")
    return marker,edition


class RegisteredAuthority(LiveRead):
    # Only the Maya timer can commit a take. The HTTP worker waits for at most
    # one READY request and never calls a Maya API or holds the lock while waiting.
    publication=None

    def _clear(self,reason=None):
        super()._clear(reason)
        if self.publication is not None:
            self.publication[2].set_exception(Refused("STALE_GRANT"))
            self.publication=None

    def client(self,key,request):
        if not isinstance(request,dict) or request.get("action")!="take":
            return super().client(key,request)
        with self.lock:
            status=super().client(key,dict(request,action="status"))
            if status["state"]!="READY":
                return status
            require(self.publication is None,"PUBLICATION_PENDING")
            result=Future()
            self.publication=(key,dict(request),result)
        try:
            return result.result(timeout=1.4)
        except TimeoutError:
            with self.lock:
                if result.done():
                    return result.result()
                self.publication=None
                raise Refused("PUBLICATION_TIMEOUT")

    def publish_on_main_thread(self,validate):
        require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD")
        with self.lock:
            if self.publication is None:
                return
            if not validate() and self.publication is not None:
                self.replace_document(False)
            if self.publication is None:
                return  # Document invalidation already woke the caller.
            key,request,result=self.publication
            self.publication=None
            try:
                result.set_result(super().client(key,request))
            except Refused as exc:
                result.set_exception(exc)

    def panel(self,key,request):
        with self.lock:
            if isinstance(request,dict) and request.get("action")=="select":
                require(compare_digest(digest(key),self.panel_hash) and request.get("target")==self.target,"PANEL_AUTH")
                try:self.extension.permit(request.get("pair"))
                except (OSError,KeyError):require(False,"FENCED")
            return super().panel(key,request)


class Extension:
    @staticmethod
    def callback_api():
        from maya.api import OpenMaya
        return OpenMaya

    def __init__(self, root, *, show=True):
        import adapter
        om=self.callback_api()
        import mesh_scout_maya as bridge
        require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD")
        self.root, self.bridge = base.plain(root), bridge
        self.rec = rec = bridge._STATE["receiver"]
        self.service = service = getattr(rec,"_p04_companion",None)
        require(rec is not None and service is not None,"EXISTING_COMPANION_REQUIRED")
        marker,edition = verified_sources(self.root,bridge,service)
        self.epoch = str(uuid4())
        self.target = dict(**process_identity(os.getpid()),epoch=self.epoch,installation=marker["id"],
                           abi=ABI,build=base.sha(COHORT),edition=edition["manifest"],generation=bridge._STATE["generation"],
                           deployment=base.read(self.root/"state.json")["generation"])
        port = service.server.server_port
        self.peer = dict(target=self.target,port=port,receiver_port=rec.server.server_port)
        require(allowed_ports(self.root,self.peer["receiver_port"],port)
                and all(owns_socket(self.target,p) for p in (port,self.peer["receiver_port"])), "BRIDGE_PORTS")
        folder = base.plain(self.root/"settings/live-instances"/self.epoch)
        folder.mkdir(parents=True)
        self.folder, self.fence, self.held_pair = folder,None,None
        self.callbacks, self.window, self.shown = [],None,None
        self.dismissing=False
        self.last_display=None
        self.original_handler, self.original_tick = service.server.RequestHandlerClass,bridge._tick
        require(not getattr(self.original_handler,"forge_live_extension",False), "ALREADY_REGISTERED")
        key=secrets.token_hex(32)
        self.host=RegisteredAuthority(self.target,key,self.current)
        self.host.extension=self
        self.trials=(Path.home()/"Documents/FORGE-Live-Trials" if base.permanent_kind(self.root)
                     else Path(os.environ["MAYA_APP_DIR"]).parent/"workspace")
        self.path=trial_document(self.trials)
        self.host.replace_document(self.path is not None)
        self.open_depth=0
        self.saving=False
        self.path_dirty=False
        owner=self
        class WithLive(self.original_handler):
            forge_live_extension=True
            def do_POST(handler):
                if handler.path.startswith(PREFIX):
                    return dispatch(handler,owner.host,port,adapter.strict_json)
                return super().do_POST()
        self.handler=WithLive
        def tick(*args):
            try:
                if self.enabled:self.tick()
            except Exception:
                self.host.revoke_in_maya()
                # Keep the lifecycle fence until the private receipt can be written.
                # An extension error must never bubble into the stock timer's hold handler.
        self.timer_hook=tick
        self.enabled=True
        try:
            service.server.RequestHandlerClass=WithLive
            self.timer_id=om.MTimerMessage.addTimerCallback(.15,tick)
            self.callbacks.append(self.timer_id)
            for event,ready in ((om.MSceneMessage.kBeforeNew,False),(om.MSceneMessage.kBeforeOpen,False),
                                (om.MSceneMessage.kAfterNew,True),(om.MSceneMessage.kAfterOpen,True)):
                self.callbacks.append(om.MSceneMessage.addCallback(event,lambda *_, ready=ready:self.open_document(ready)))
            for event,callback in ((om.MSceneMessage.kSceneUpdate,self.scene_updated),
                                   (om.MSceneMessage.kBeforeSave,self.before_save),
                                   (om.MSceneMessage.kAfterSave,self.after_save)):
                self.callbacks.append(om.MSceneMessage.addCallback(event,callback))
            self.callbacks.append(om.MEventMessage.addEventCallback("SelectionChanged",lambda *_:self.host.selection_changed()))
            if show:self.show()
            (folder/"panel.private").write_text(key,encoding="ascii")
            base.write(folder/"peer.json",self.peer)
        except BaseException:
            self.remove()
            raise

    def current(self):
        return self.enabled and not self.dismissing and self.bridge._STATE["receiver"] is self.rec and self.bridge._STATE["enabled"] and (
            self.bridge._STATE["generation"]==self.target["generation"] and getattr(self.rec,"_p04_companion",None) is self.service
            and self.service.server.RequestHandlerClass is self.handler and self.bridge._tick is self.original_tick)

    def permit(self,pair):
        folder=folder_for(self.root,pair)
        meta=base.read(folder/"live.json")
        state=base.read(self.root/"state.json")
        require(meta["pair"]==pair and meta["peer"]==self.peer and meta["edition"]==state["active"]
                and state["generation"]==self.target["deployment"]
                and not any((folder/f).exists() for f in ("closing.json","result.json","unknown.json","host-closed.json")), "FENCED")

    def confirm(self, displayed):
        with self.host.lock:
            require(threading.current_thread() is threading.main_thread() and self.fence is None and self.current(),"HOST_BUSY")
            require(not self.saving and self.validate_document(),"SAVED_TRIAL_DOCUMENT_REQUIRED")
            guard=site_lock(self.root)
            with_guard=False
            try:
                guard.__enter__()
                with_guard=True
                self.permit(displayed)
                self.host.confirm_in_maya(displayed)
                self.fence,self.held_pair=guard,displayed
                try:
                    base.write(folder_for(self.root,displayed)/"host-grant.json",
                               dict(pair=displayed,expires_monotonic=self.host.hard))
                except OSError:
                    self.host.revoke_in_maya()
                    self.release_closed()
                    with_guard=False
                    raise
            finally:
                if with_guard and self.fence is not guard:guard.__exit__(None,None,None)

    def release_closed(self, reason=None):
        if self.fence and self.host.metadata()["pair"] != self.held_pair:
            folder=folder_for(self.root,self.held_pair)
            reason=reason or (self.host.closed[-1][1] if self.host.closed else "HOST_CLOSED")
            # Only the Maya main thread publishes closure. The controller can
            # own the folder mutex while waiting for this very host to respond.
            base.write(folder/"host-closed.json",dict(pair=self.held_pair,target=self.target,reason=reason))
            base.plain(folder/"reader.private.json").unlink(missing_ok=True)
            self.fence.__exit__(None,None,None)
            self.fence,self.held_pair=None,None

    def change_path(self,path):
        self.path=path
        self.host.replace_document(path is not None)

    def validate_document(self,*_):
        require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD")
        path=trial_document(self.trials) if self.enabled and not self.open_depth else None
        if path!=self.path:self.change_path(path)
        return path

    def scene_updated(self,*_):
        # Maya may notify during rename, before its final filename settles.
        self.path_dirty=True
        self.validate_document()

    def open_document(self,ready):
        if not ready:
            self.open_depth+=1
            self.change_path(None)  # Also rotates the epoch on a same-path reopen.
        else:
            self.open_depth=max(0,self.open_depth-1)
            self.saving=False
            self.validate_document()

    def before_save(self,*_):
        from maya.OpenMaya import MFileIO
        self.saving=True
        try:
            name=MFileIO.beforeSaveFilename()
            target=trial_document(self.trials,name) if name else None
        except (OSError,ValueError,RuntimeError):
            target=None
        if target is None or target!=self.path:self.change_path(None)

    def after_save(self,*_):
        self.saving=False
        self.validate_document()

    def read_count(self):
        import maya.api.OpenMaya as om
        require(self.validate_document() and self.host.grant,"DOCUMENT_REPLACED")
        count=om.MGlobal.getActiveSelectionList().length()
        self.validate_document()
        return count

    def tick(self):
        require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD")
        if not self.enabled:return
        if self.window:
            import maya.cmds as cmds
            if not cmds.window(self.window,exists=True):self.dismissing=True
        if self.dismissing:
            if _installed is self:disable()
            return
        if not self.saving:
            if self.path_dirty and not self.open_depth:
                self.path_dirty=False
                self.validate_document()
            self.host.tick(self.read_count)
            self.host.publish_on_main_thread(self.validate_document)
        self.release_closed()
        if self.window and not self.saving and not self.open_depth:self.render()

    def show(self):
        import maya.cmds as cmds
        from maya.api.OpenMayaUI import MUiMessage
        self.window=cmds.window(title="FORGE Live · Maya "+str(os.getpid()),widthHeight=(370,115))
        cmds.columnLayout(adjustableColumn=True)
        self.label=cmds.text(label="Доступ закрыт")
        self.approve=cmds.button(label="Подтвердить чтение для Codex",enable=False,command=lambda *_:self.confirm(self.shown))
        cmds.button(label="Отозвать доступ",command=lambda *_:self.host.revoke_in_maya())
        def dismissed(*_):
            if self.enabled:
                # Deny immediately. Unhook on the next timer turn, outside the UI
                # destructor and its callback dispatch.
                self.dismissing=True
                self.host.revoke_in_maya()
        self.callbacks.append(MUiMessage.addUiDeletedCallback(self.window,dismissed))
        cmds.showWindow(self.window)

    def render(self):
        import maya.cmds as cmds
        if not cmds.window(self.window,exists=True):return
        state=self.host.metadata()
        self.shown=state["pair"]
        labels={"DISCONNECTED":"Доступ закрыт","CONFIRM_IN_MAYA":"Codex · сверьте код","READ_ONLY":"Codex · только чтение"}
        seconds=max(0,int(self.host.hard-time.monotonic())) if self.shown else 0
        if not self.shown and self.host.closed:
            reason=CLOSED_REASON.get(self.host.closed[-1][1])
            if reason:labels["DISCONNECTED"]="Доступ закрыт · "+reason
        display=(labels[state["state"]]+("   "+self.shown[:8]+"   ·   "+str(seconds)+" с" if self.shown else ""),
                 state["state"]=="CONFIRM_IN_MAYA")
        if display!=self.last_display:
            cmds.text(self.label,edit=True,label=display[0])
            cmds.button(self.approve,edit=True,enable=display[1])
            self.last_display=display

    def remove(self):
        om=self.callback_api()
        import maya.cmds as cmds
        require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD")
        with self.host.lock:
            self.enabled=False
            self.host.revoke_in_maya()
            try:
                self.release_closed("EXTENSION_REMOVED")
                for marker in (self.root/"sessions").glob("live-*/live.json"):
                    meta=base.read(marker)
                    if meta["peer"]==self.peer and not any((marker.parent/name).exists() for name in ("result.json","host-closed.json")):
                        base.write(marker.parent/"host-closed.json",dict(pair=meta["pair"],target=self.target,reason="EXTENSION_REMOVED"))
            finally:
                if self.service.server.RequestHandlerClass is self.handler:self.service.server.RequestHandlerClass=self.original_handler
                errors=[]
                for callback in reversed(self.callbacks.copy()):
                    try:
                        om.MMessage.removeCallback(callback)
                        self.callbacks.remove(callback)
                    except RuntimeError as exc:
                        errors.append(exc)
                if self.window and cmds.window(self.window,exists=True):cmds.deleteUI(self.window,window=True)
                for f in ("peer.json","panel.private"):(self.folder/f).unlink(missing_ok=True)
                if errors:raise errors[0]


_installed = None


def enable(root, *, show=True):
    """Called on the main thread by the approved private Bridge startup after attach."""
    global _installed
    root=base.plain(root)
    require(base.pilot_root(root) and base.permanent_kind(root) in (None,"PERMANENT_USER"),"INSTALLATION_SCOPE")
    with site_lock(root):
        if _installed is not None:
            require(_installed.enabled and _installed.root==root and _installed.current(),"REGISTRATION_CHANGED")
            return _installed
        _installed=Extension(root,show=show)
    return _installed


def disable():
    global _installed
    if _installed is not None:
        _installed.remove()
    _installed=None
