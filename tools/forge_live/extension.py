"""Reversible private extension of an already running Receiver and Companion."""
import hashlib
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
from .authority import ABI, LiveRead, digest, require
from .operator import CLOSED_REASON, COHORT, TOOLS, folder_for
from .transport import PREFIX, dispatch
from .windows import process_identity, owns_socket


def verified_sources(root, bridge, service):
    import maya.cmds as cmds
    from runner import PinnedForge
    require(base.pilot_root(root) and not base.permanent_kind(root), "PRIVATE_INSTALLATION_ONLY")
    policy = base.read(COHORT)
    record = base.site_record(root)
    require(record and set(record["bootstrap"])==set(base.PILOT_BOOT)
            and all(base.sha(root/name)==pin for name,pin in record["bootstrap"].items()),"BOOTSTRAP_PINS")
    runner=service.companion.runner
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
    profile = base.plain(Path(cmds.internalVar(userAppDir=True)))
    require(profile == base.plain(os.environ["MAYA_APP_DIR"]) and profile.name == "profile"
            and profile.parent.parent == base.local_pilot().parent
            and profile.parent.name.startswith(("FORGE-P042-compat-","FORGE-P043-native-")), "PRIVATE_PROFILE")
    require(cmds.about(apiVersion=True) == policy["maya_api"]
            and base.sha(Path(sys.executable)) in (policy["maya"],policy["mayapy"]), "MAYA_BUILD")
    import adapter
    require(type(service.companion.runner) is PinnedForge, "DIAGNOSTIC_RUNNER")
    for folder,group in ((Path(bridge.__file__).parent,"receiver"),(Path(adapter.__file__).parent,"companion")):
        require(base.plain(folder).is_relative_to(profile.parent), "PRIVATE_BRIDGE")
        for name,pin in policy[group].items():
            require(base.sha(folder/name) == pin, "BRIDGE_COHORT")
            key = name.removesuffix(".py").replace("/",".").removesuffix(".__init__")
            mod = sys.modules.get(key)
            if mod is not None:
                require(Path(mod.__file__).resolve() == folder/name, "LOADED_MODULE")
    runner = service.companion.runner
    cfg = base.read(runner.config)
    require(base.sha(runner.config) == runner.config_pin and base.sha(runner.python) == policy["python"]
            and base.sha(Path(cfg["blender"])) == cfg["blender_sha256"] == policy["blender"], "RUNNER_BUILD")
    deps=base.plain(cfg["dependencies"])
    files={p.relative_to(deps).as_posix():base.sha(p) for p in deps.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    require(hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()==policy["pillow_tree"], "PILLOW_BUILD")
    from PIL import Image, _imaging
    require(Path(_imaging.__file__).parent==deps/"PIL" and Path(Image.__file__).parent==deps/"PIL"
            and Image.__version__==_imaging.PILLOW_VERSION=="12.3.0"
            and Path(_imaging.__file__).name=="_imaging.cp311-win_amd64.pyd", "LOADED_PILLOW_ABI")
    return marker,edition


class RegisteredAuthority(LiveRead):
    def panel(self,key,request):
        with self.lock:
            if isinstance(request,dict) and request.get("action")=="select":
                require(compare_digest(digest(key),self.panel_hash) and request.get("target")==self.target,"PANEL_AUTH")
                try:self.extension.permit(request.get("pair"))
                except (OSError,KeyError):require(False,"FENCED")
            return super().panel(key,request)


class Extension:
    def __init__(self, root, *, show=True):
        import adapter
        import maya.api.OpenMaya as om
        import mesh_scout_maya as bridge
        require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD")
        self.root, self.bridge = base.plain(root), bridge
        self.rec = rec = bridge._STATE["receiver"]
        self.service = service = rec._p04_companion
        marker,edition = verified_sources(self.root,bridge,service)
        self.epoch = str(uuid4())
        self.target = dict(**process_identity(os.getpid()),epoch=self.epoch,installation=marker["id"],
                           abi=ABI,build=base.sha(COHORT),edition=edition["manifest"],generation=bridge._STATE["generation"],
                           deployment=base.read(self.root/"state.json")["generation"])
        port = service.server.server_port
        self.peer = dict(target=self.target,port=port,receiver_port=rec.server.server_port)
        require(port != self.peer["receiver_port"] and all(p not in (17556,17557,45000,50007) and owns_socket(self.target,p)
                for p in (port,self.peer["receiver_port"])), "PRIVATE_PORTS")
        folder = base.plain(self.root/"settings/live-instances"/self.epoch)
        folder.mkdir(parents=True)
        self.folder, self.fence, self.held_pair = folder,None,None
        self.callbacks, self.window, self.shown = [],None,None
        self.original_handler, self.original_tick = service.server.RequestHandlerClass,bridge._tick
        require(not getattr(self.original_handler,"forge_live_extension",False), "ALREADY_REGISTERED")
        key=secrets.token_hex(32)
        self.host=RegisteredAuthority(self.target,key,self.current)
        self.host.extension=self
        owner=self
        class WithLive(self.original_handler):
            forge_live_extension=True
            def do_POST(handler):
                if handler.path.startswith(PREFIX):
                    return dispatch(handler,owner.host,port,adapter.strict_json)
                return super().do_POST()
        self.handler=WithLive
        def tick(*args):
            self.original_tick(*args)
            try:
                self.tick()
            except Exception:
                self.host.revoke_in_maya()
                # Keep the lifecycle fence until the private receipt can be written.
                # An extension error must never bubble into the stock timer's hold handler.
        self.timer_hook=tick
        self.enabled=True
        try:
            service.server.RequestHandlerClass=WithLive
            bridge._tick=tick
            for event,ready in ((om.MSceneMessage.kBeforeNew,False),(om.MSceneMessage.kBeforeOpen,False),
                                (om.MSceneMessage.kAfterNew,True),(om.MSceneMessage.kAfterOpen,True)):
                self.callbacks.append(om.MSceneMessage.addCallback(event,lambda *_, ready=ready:self.host.replace_document(ready)))
            self.callbacks.append(om.MEventMessage.addEventCallback("SelectionChanged",lambda *_:self.host.selection_changed()))
            if show:self.show()
            (folder/"panel.private").write_text(key,encoding="ascii")
            base.write(folder/"peer.json",self.peer)
        except BaseException:
            self.remove()
            raise

    def current(self):
        return self.enabled and self.bridge._STATE["receiver"] is self.rec and self.bridge._STATE["enabled"] and (
            self.bridge._STATE["generation"]==self.target["generation"] and getattr(self.rec,"_p04_companion",None) is self.service
            and self.service.server.RequestHandlerClass is self.handler and self.bridge._tick is self.timer_hook)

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

    def tick(self):
        import maya.api.OpenMaya as om
        require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD")
        self.host.tick(lambda:om.MGlobal.getActiveSelectionList().length())
        self.release_closed()
        if self.window:self.render()

    def show(self):
        import maya.cmds as cmds
        self.window=cmds.window(title="FORGE Live · Maya "+str(os.getpid()),widthHeight=(370,115))
        cmds.columnLayout(adjustableColumn=True)
        self.label=cmds.text(label="Доступ закрыт")
        self.approve=cmds.button(label="Подтвердить чтение для Codex",enable=False,command=lambda *_:self.confirm(self.shown))
        cmds.button(label="Отозвать доступ",command=lambda *_:self.host.revoke_in_maya())
        def dismissed(*_):
            if self.enabled:
                self.window=None
                disable()
        self.job=cmds.scriptJob(uiDeleted=[self.window,dismissed],runOnce=True)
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
        cmds.text(self.label,edit=True,label=labels[state["state"]]+("   "+self.shown[:8]+"   ·   "+str(seconds)+" с" if self.shown else ""))
        cmds.button(self.approve,edit=True,enable=state["state"]=="CONFIRM_IN_MAYA")

    def remove(self):
        import maya.api.OpenMaya as om
        import maya.cmds as cmds
        require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD")
        with self.host.lock:
            self.enabled=False
            self.host.revoke_in_maya()
            self.release_closed("EXTENSION_REMOVED")
            for marker in (self.root/"sessions").glob("live-*/live.json"):
                meta=base.read(marker)
                if meta["peer"]==self.peer and not any((marker.parent/name).exists() for name in ("result.json","host-closed.json")):
                    base.write(marker.parent/"host-closed.json",dict(pair=meta["pair"],target=self.target,reason="EXTENSION_REMOVED"))
            if self.service.server.RequestHandlerClass is self.handler:self.service.server.RequestHandlerClass=self.original_handler
            if self.bridge._tick is self.timer_hook:self.bridge._tick=self.original_tick
            while self.callbacks:
                om.MMessage.removeCallback(self.callbacks[-1])
                self.callbacks.pop()
            if self.window and cmds.window(self.window,exists=True):cmds.deleteUI(self.window,window=True)
            for f in ("peer.json","panel.private"):(self.folder/f).unlink(missing_ok=True)


_installed = None


def enable(root, *, show=True):
    """Called on the main thread by the approved private Bridge startup after attach."""
    global _installed
    root=base.plain(root)
    require(base.pilot_root(root) and not base.permanent_kind(root),"PRIVATE_INSTALLATION_ONLY")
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
