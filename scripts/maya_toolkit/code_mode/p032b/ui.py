"""Observe the existing original dispatcher and record full fixture-oracle changes."""
import json
import faulthandler
import os
from pathlib import Path
import sys
import time

from ..p031.reconciliation import digest
from ..p032.ui_qa import HostQA
from .changes import first_changes

_owner = None


def attestation(cfg):
    import maya.cmds as cmds
    import maya.app.general.CommandPort as port
    import sitecustomize
    out, stage = Path(cfg["output"]).resolve(), Path(cfg["stage"]).resolve()
    facts = dict(
        pid=os.getpid(), api=cmds.about(apiVersion=True), profile_owned=
        Path(cmds.internalVar(userAppDir=True)).resolve() == out / "profile",
        command_port_module=Path(port.__file__).resolve() == stage /
        "Python/Lib/site-packages/maya/app/general/CommandPort.py",
        site_guard=sitecustomize.FORGE_BIND_GUARD and Path(sitecustomize.__file__).resolve()
        == stage / "Python/Lib/sitecustomize.py",
        ports=port.listCommandPorts(),
        loaded_plugins=sorted(cmds.pluginInfo(query=True, listPlugins=True) or []),
        modules=sorted(cmds.moduleInfo(listModules=True) or []),
        default_port_option=cmds.optionVar(query="commandportOpenByDefault"),
        startup_scripts_enabled=cmds.optionVar(query="SafeModeExecUserSetupScript"),
        startup_hash_check=cmds.optionVar(query="SafeModeUserSetupHashOption"),
        production_bridge_imported="mesh_scout_maya" in sys.modules)
    (out / "runtime.json").write_text(json.dumps(facts, indent=2))
    if (facts["api"] != 20260300 or not facts["site_guard"] or not facts["profile_owned"]
        or not facts["command_port_module"] or facts["ports"] or facts["production_bridge_imported"]
        or facts["default_port_option"] != 0 or facts["startup_scripts_enabled"] != 0
        or facts["startup_hash_check"] != 1 or cmds.about(batch=True)):
        raise RuntimeError("DISPOSABLE_ENVIRONMENT_UNCONFIRMED")


class StableHost(HostQA):
    def __init__(self, request):
        self.previous_oracle = None
        self.reported_changes = 0
        self.settle_samples = 0
        super().__init__(request)

    def setup(self):
        attestation(self.cfg)
        from .viewport import install
        install(self)
        from PySide6 import QtCore, QtWidgets
        owner = self
        observed_events={getattr(QtCore.QEvent.Type,name):name for name in
                         ('Wheel','MouseButtonPress','MouseButtonRelease','WindowActivate','WindowDeactivate','Resize')}
        event_counts={}
        class WindowObserver(QtCore.QObject):
            def eventFilter(self, watched, event):
                kind=observed_events.get(event.type())
                if kind and event.spontaneous() and isinstance(watched,QtWidgets.QWidget):
                    count=event_counts.get(kind,0)+1
                    event_counts[kind]=count
                    if count<=32:
                        owner.log('fixture_ui_event',kind=kind,widget=watched.metaObject().className(),utc_ns=time.time_ns())
                    elif count==33:
                        owner.log('fixture_ui_event_limit',kind=kind,utc_ns=time.time_ns())
                if (event.type() == QtCore.QEvent.Show and isinstance(watched, QtWidgets.QDialog)
                        and watched.isWindow()):
                    # Read-only visibility telemetry. Do not interact with prompts.
                    owner.log("owned_dialog_shown", dialog_type=watched.metaObject().className(),
                              title=watched.windowTitle()[:120])
                return False
        self.window_observer = WindowObserver()
        QtWidgets.QApplication.instance().installEventFilter(self.window_observer)
        self.log("fixture_setup_started")
        super().setup()
        # Parent setup can be longer than actual QA, especially with a cold UI.
        # The launcher enforces a separate wall-clock deadline from process birth.
        self.started = time.monotonic()
        self.deadline = self.started + 45

    def setup_plugin(self, cmds):
        # Exercise an already loaded vendor node with fixture string-array data.
        # No plug-in load or security prompt is required during this UI run.
        self.log("fixture_plugin_start")
        name = "ik2Bsolver"
        if name in (cmds.pluginInfo(query=True, listPlugins=True) or []) and name in (
                cmds.pluginInfo(name, query=True, dependNode=True) or []):
            self.plugin_node = cmds.createNode(name, name="P032_plugin")
            cmds.addAttr(self.plugin_node, longName="payload", dataType="stringArray")
            cmds.setAttr(self.plugin_node+".payload", 2, "alpha", "beta", type="stringArray")
            self.result["plugin_data"] = "LOADED_IK2BSOLVER_DYNAMIC_STRING_ARRAY"
        else:
            self.result["plugin_data"] = "UNAVAILABLE"
        self.log("fixture_plugin_end", coverage=self.result["plugin_data"])

    def oracle(self):
        value = super().oracle()
        if self.previous_oracle is not None and value != self.previous_oracle:
            self.reported_changes += 1
            if self.reported_changes <= 12:
                self.log("oracle_difference", phase=self.phase,
                         before=digest(self.previous_oracle), after=digest(value),
                         paths=first_changes(self.previous_oracle, value))
        self.previous_oracle = value
        return value

    def settled(self):
        # The rich fixture's observed Maya IK scheduler has a distinct late idle
        # transition. Require its ready state AND a stable full-oracle interval.
        ticks = self.bridge._STATE["ticks"]
        if ticks == getattr(self, "sampled_tick", None):
            return False
        self.sampled_tick = ticks
        value = self.oracle()
        key = digest(value)
        now = time.monotonic()
        if key != getattr(self, "sample_hash", None):
            self.stable_since = now
            self.settle_samples = 0
        self.settle_samples += 1
        self.sample_hash = key
        ik = value["attributes"].get("ikSystem", {})
        ready = (ik.get("handleGroupsListDirtyFlag", [None])[0] is False
                 and ik.get("handleGroupsListSortedFlag", [None])[0] is True)
        self.log("settle_sample", ticks=ticks, equal_samples=self.settle_samples, fingerprint=key,
                 ik_ready=ready, stable_seconds=now-self.stable_since)
        return ready and self.settle_samples >= 3 and now-self.stable_since >= 3

    def start_requests(self):
        if self.settled():
            super().start_requests()

    def quit_host(self, exit_code):
        import maya.cmds as cmds
        import maya.utils
        # Return from the monitor's Qt callback before the original Maya quit
        # sequence runs on idle. This does not drive the native read dispatcher.
        self.log("owned_quit_requested", exit_code=exit_code)
        from PySide6 import QtWidgets
        self.log("visible_dialogs_at_quit", dialogs=[
            [w.metaObject().className(), w.windowTitle()[:120]] for w in QtWidgets.QApplication.topLevelWidgets()
            if w.isVisible() and isinstance(w, QtWidgets.QDialog)])
        self.shutdown_trace = (self.out / "shutdown-stack.log").open("w", encoding="utf8")
        faulthandler.dump_traceback_later(15, file=self.shutdown_trace)
        maya.utils.executeDeferred(lambda: cmds.quit(force=True, exitCode=exit_code))


def start(request):
    from PySide6 import QtCore
    def begin():
        global _owner
        _owner = StableHost(request)
    QtCore.QTimer.singleShot(1500, begin)
