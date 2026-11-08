"""Reviewed test fixture: query version and emit a marker; no scene/prefs edits."""
import maya.cmds as cmds

print("TOOLVAULT_PYTHON_PROBE_OK Maya=" + str(cmds.about(version=True)))
