# -*- coding: utf-8 -*-
"""MAYA_SMOKE_K: opt-in, conservative smoke checks inside Maya Script Editor.

Does NOT load project scenes, run UI tools, install hotkeys, save preferences,
or execute arbitrary recovered scripts. Creates and removes one temp cube.
Writes a JSON report to the system temp folder.
"""
from __future__ import print_function

import ast
import datetime
import importlib.util
import json
import os
import sys
import tempfile
import traceback
import uuid

TOOLS = {
    "center_pivot_original": "intake/own/scripts/center_pivot_fast_local_original.py",
    "center_pivot_repo_variant": "intake/own/scripts/center_pivot_fast.py",
    "live_thickness": "intake/own/scripts/live_thickness_tool.py",
    "gradient_preview": "intake/own/portable/vlad_value_gradient_preview.py",
    "clipping_checker": "intake/own/portable/clipping_checker.py",
    "clipping_launcher": "intake/own/portable/launch_clipping_checker.py",
    "uv_padding_viewer": "intake/own/portable/maya_uv_padding_viewer.py",
    "uv_padding_fullscreen": "intake/own/portable/maya_uv_padding_fullscreen.py",
    "uv_padding_texture_checker": "intake/own/portable/maya_uv_padding_texture_checker.py",
    "modeling_pie": "intake/own/portable/vlad_modeling_pie.py",
}

def _check_import(name):
    try:
        return bool(importlib.util.find_spec(name))
    except Exception:
        return False

def _center_pivot_trial(cmds, source_path):
    """Use only a temporary cube; no project objects, no scene save."""
    import importlib.util
    key = "_maya_smoke_center_pivot_" + uuid.uuid4().hex
    old_selection = cmds.ls(selection=True, long=True) or []
    created = None
    try:
        spec = importlib.util.spec_from_file_location(key, source_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        created = cmds.polyCube(name="maya_smoke_temp_cube_" + uuid.uuid4().hex[:8])[0]
        cmds.xform(created, translation=(3, 1, 2), worldSpace=True)
        cmds.select(created, replace=True)
        result = module.run()
        if not result:
            raise AssertionError("Center Pivot returned empty selection")
        pivot = cmds.xform(created, query=True, worldSpace=True, rotatePivot=True)
        position = cmds.xform(created, query=True, worldSpace=True, translation=True)
        if any(abs(a-b) > 1e-3 for a,b in zip(pivot, position)):
            raise AssertionError("Pivot does not match cube center: {} vs {}".format(pivot, position))
        return {"status": "PASS", "details": "Temporary cube pivot recentered"}
    except Exception as exc:
        return {"status": "FAIL", "details": "{}: {}".format(type(exc).__name__, exc),
                "traceback": traceback.format_exc()}
    finally:
        if created and cmds.objExists(created):
            cmds.delete(created)
        still_valid = [x for x in old_selection if cmds.objExists(x.split(".", 1)[0])]
        cmds.select(still_valid, replace=True) if still_valid else cmds.select(clear=True)

def run():
    import maya.cmds as cmds
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.dirname(here)
    report = {
        "protocol": "MAYA_SMOKE_K_v0.1",
        "time_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo": repo,
        "maya_version": cmds.about(version=True),
        "batch": bool(cmds.about(batch=True)),
        "scene_before": cmds.file(query=True, sceneName=True),
        "results": {},
        "runtime_unchecked": [
            "Live Thickness: creates history and geometry; manual sandbox test required",
            "Gradient Preview: Pillow+NumPy, UI, PNG/Lambert output manual test required",
            "UV Padding UI: docking/overlay manual test required",
            "Clipping Checker: requires external head files; manual test required",
            "Modeling Pie: hotkey installer intentionally NOT executed",
        ],
    }
    for label, relative in TOOLS.items():
        path = os.path.join(repo, *relative.split("/"))
        try:
            with open(path, "rb") as stream:
                ast.parse(stream.read(), filename=path)
            report["results"]["source_" + label] = {"status": "PASS", "path":relative}
        except Exception as exc:
            report["results"]["source_" + label] = {"status": "FAIL", "details": str(exc)}
    for name in ("maya", "PySide6", "shiboken6", "numpy", "PIL"):
        report["results"]["dependency_" + name] = {
            "status": "PASS" if _check_import(name) else "MISSING"
        }
    label = "center_pivot_original"
    source = os.path.join(repo, *TOOLS[label].split("/"))
    if report["results"]["source_" + label]["status"] == "PASS" and not cmds.about(batch=True):
        report["results"]["runtime_" + label] = _center_pivot_trial(cmds, source)
    else:
        report["results"]["runtime_" + label] = {"status": "SKIP",
                   "details": "No interactive Maya session or source unavailable"}
    report["scene_after"] = cmds.file(query=True, sceneName=True)
    report["results"]["scene_path_unchanged"] = {
        "status": "PASS" if report["scene_before"] == report["scene_after"] else "FAIL"
    }
    output = os.path.join(tempfile.gettempdir(), "maya_smoke_k_{}.json".format(
        datetime.datetime.now().strftime("%Y%m%d_%H%M%S")))
    with open(output, "w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
    print("[MAYA_SMOKE_K] Report: " + output)
    for label, value in sorted(report["results"].items()):
        print("[{}] {}".format(value["status"], label))
    return report

if __name__ == "__main__":
    run()
