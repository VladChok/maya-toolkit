# -*- coding: utf-8 -*-
"""
UV Quick Tools
==============

A compact, floating PySide6 utility window for Autodesk Maya 2026.3 that
exposes the small set of UV Editor / UV Toolkit operations the artist uses
constantly, without the scrolling required by Maya's full UV Toolkit panel.

This tool does NOT reimplement any UV algorithm. Every button is a thin
wrapper that calls Maya's own public ``cmds`` functions, its ``runTimeCommand``
entries, or its shipped MEL global procedures -- the same routines the
stock UV Editor / UV Toolkit UI calls internally.

Confidence levels
------------------
Because Maya's UV Toolkit UI wires its buttons to a mix of public commands
and internal MEL procedures that are not part of the official command
reference, each wrapper below is labelled with how it was verified:

    CONFIRMED        - the exact command/syntax was found in Autodesk's own
                        shipped scripts, Autodesk documentation, or in a
                        real "Echo All Commands" transcript quoted by other
                        riggers/TDs online, and matches the described
                        behaviour.
    CANDIDATE        - a plausible native command (found via Maya's naming
                        conventions, e.g. sibling procedures of a CONFIRMED
                        one) that is tried first, with a safe, fully public
                        fallback if it is not present/raises.
    FALLBACK (public) - implemented purely with public, documented `cmds`
                        calls (`polyEditUV`, `polySelectConstraint`, ...)
                        following Maya's own documented description of the
                        feature -- not a custom UV algorithm.

Use the built-in Diagnostics menu (gear icon, top-right of the window) to
turn on ``cmds.commandEcho`` and capture the exact command your Maya 2026.3
build uses for any button, if you want to double-check or tighten a
CANDIDATE mapping. See the accompanying README for the full command list.

Install
-------
Drop this file in any folder, e.g.::

    C:\\maya-tools\\uv_quick_tools\\uv_quick_tools.py

Run (safe to use from a shelf button, supports reload)::

    import sys
    import importlib

    tool_folder = r"C:\\maya-tools\\uv_quick_tools"
    if tool_folder not in sys.path:
        sys.path.insert(0, tool_folder)

    import uv_quick_tools
    importlib.reload(uv_quick_tools)
    uv_quick_tools.show()
"""

from __future__ import absolute_import, print_function

import datetime
import math
import os
import re
import tempfile
import traceback

from maya import cmds
from maya import mel

try:
    import maya.OpenMayaUI as omui
except ImportError:  # pragma: no cover - always available inside Maya
    omui = None

from PySide6 import QtCore, QtGui, QtWidgets

try:
    import shiboken6
except ImportError:  # pragma: no cover - always available inside Maya 2026
    shiboken6 = None


WINDOW_OBJECT_NAME = "uvQuickToolsWindow"
SETTINGS_ORG = "UVQuickTools"
SETTINGS_APP = "UVQuickTools"

MAP_SIZE_PRESETS = ["256", "512", "1024", "2048", "4096", "8192"]
DEFAULT_MAP_SIZE = 1024
DEFAULT_DENSITY = 44.7626

# Set to True to print full Python tracebacks for the custom UV Snapshot
# export to the Script Editor, and to also save a second file,
# "<name>_shellborder_debug.png", containing just the directly-rendered
# (pre-composite) shell-border/seam layer, next to the final export -- for
# inspecting exactly what the border detection found. Only affects the
# new Snapshot block -- every other button keeps its existing error
# handling untouched.
# Shell Border Width has been confirmed working (live-tested on Maya
# 2026.3), so this now defaults to False -- every export produces exactly
# ONE PNG file. Flip back to True only if you need to debug border
# detection again.
DEBUG = False

SNAPSHOT_RESOLUTION_PRESETS = ["1024", "2048", "4096", "8192"]
DEFAULT_SNAPSHOT_RESOLUTION = 4096
DEFAULT_SNAPSHOT_LINE_WIDTH = 2
DEFAULT_SNAPSHOT_LINE_COLOR = (235, 235, 235)  # requested default: near-white
DEFAULT_SNAPSHOT_BACKGROUND = "Dark Gray"
# Shell border emphasis and tile frame are both opt-in via width > 0;
# 0 disables the corresponding extra pass/overlay entirely.
DEFAULT_SNAPSHOT_SHELL_BORDER_WIDTH = 4
DEFAULT_SNAPSHOT_FRAME_WIDTH = 1


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class UVToolError(Exception):
    """Raised for expected, user-facing problems (bad selection, bad
    values, missing native command, ...). Caught by the UI layer and shown
    as a warning instead of an unhandled traceback."""
    pass


def maya_main_window():
    """Return Maya's main window as a QWidget, or None if unavailable."""
    if omui is None or shiboken6 is None:
        return None
    ptr = omui.MQtUtil.mainWindow()
    if ptr is None:
        return None
    return shiboken6.wrapInstance(int(ptr), QtWidgets.QWidget)


# ---------------------------------------------------------------------------
# Command layer -- wraps native Maya UV commands only.
# ---------------------------------------------------------------------------

class MayaUVCommands(object):
    """Static wrappers around Maya's native UV MEL/cmds operations.

    The UI layer (UVQuickToolsWindow) never calls maya.cmds / maya.mel
    directly for UV-affecting operations -- it only calls methods here.
    """

    # ------------------------------------------------------------------
    # 1) Selection: Back-Facing constraint
    #    CONFIRMED (captured live from Maya 2026.3 via Echo All Commands
    #    while clicking the real UV Toolkit's "Selection Constraint"
    #    dropdown): the UV Toolkit does NOT use the general viewport
    #    `polySelectConstraint -orient` (camera-facing normals). It uses
    #    its own UV-Editor-specific MEL proc:
    #
    #        texSelConstSet "backFacing";   // turn on
    #        texSelConstSet "off";          // turn off
    #
    #    "Back-Facing" here means UV shells whose 2D winding is flipped
    #    relative to their 3D face winding (the red shells in the UV
    #    Editor), not camera-relative facing -- texSelConstSet is exactly
    #    what the stock toolkit calls, so this reproduces it precisely.
    #    (The toolkit also calls a handful of its own UI-refresh procs
    #    such as dR_updateSelConstField -- those only repaint the stock
    #    panel's own widgets and are not needed here.)
    # ------------------------------------------------------------------

    @staticmethod
    def get_backface_constraint_state():
        """Read the UV Editor constraint flags used by texSelConstSet."""
        return cmds.polySelectConstraint(query=True, uvFaceOrientation=True) == [2]

    @staticmethod
    def set_backface_constraint(enabled):
        """Enable/disable the native UV Editor Back-Facing selection
        constraint. Not a UV edit -- no undo chunk required."""
        try:
            mel.eval('texSelConstSet "%s";' % ("backFacing" if enabled else "off"))
        except Exception as exc:
            raise UVToolError(
                "Could not change the Back-Facing selection constraint (%s)" % exc
            )

    # ------------------------------------------------------------------
    # 2) Texel Density
    #    CONFIRMED: texGetTexelDensity(mapSize) / texSetTexelDensity
    #    density mapSize are real MEL global procedures shipped with Maya
    #    and used by the UV Toolkit's own Get/Set buttons (confirmed via
    #    community-documented usage: `texSetTexelDensity 7.5 512` and
    #    `mel.eval('texGetTexelDensity(%i)' % map_size)`), and they act on
    #    the current selection (UV shell / faces / mesh) exactly like the
    #    toolkit.
    # ------------------------------------------------------------------

    @staticmethod
    def get_texel_density(map_size):
        sel = cmds.ls(selection=True) or []
        if not sel:
            raise UVToolError("Nothing selected. Select a UV shell, faces, or a mesh.")
        try:
            value = mel.eval("texGetTexelDensity(%d)" % int(map_size))
        except RuntimeError as exc:
            raise UVToolError(
                "Maya could not compute texel density for this selection (%s)" % exc
            )
        if value is None:
            raise UVToolError("Maya returned no texel density for this selection.")
        return float(value)

    @staticmethod
    def set_texel_density(density, map_size):
        if density is None or density <= 0.0:
            raise UVToolError("Density must be a positive number.")
        sel = cmds.ls(selection=True) or []
        if not sel:
            raise UVToolError("Nothing selected. Select a UV shell, faces, or a mesh.")

        cmds.undoInfo(openChunk=True, chunkName="UVQuickTools_SetTexelDensity")
        try:
            mel.eval("texSetTexelDensity %f %d" % (float(density), int(map_size)))
        except RuntimeError as exc:
            raise UVToolError(
                "Maya could not set texel density for this selection (%s)" % exc
            )
        finally:
            cmds.undoInfo(closeChunk=True)

    # ------------------------------------------------------------------
    # 3) Align
    #    Maya's own documentation describes "Align" as setting the U or V
    #    of the selected UVs to the minimum/maximum/average U or V found
    #    in the selection. That is implemented below with the public,
    #    documented `cmds.polyEditUV` command (FALLBACK/public tier).
    #    Before that, a CANDIDATE call to the native `alignUV` MEL global
    #    proc is attempted -- its existence is evidenced by Maya's own
    #    Undo entry being literally named "alignUV" with four min/max U/V
    #    parameters when using Edit UVs > Align, but the exact calling
    #    convention could not be independently confirmed without a live
    #    Maya session, so it is only used opportunistically and never
    #    relied upon.
    # ------------------------------------------------------------------

    @staticmethod
    def _selected_uvs():
        sel = cmds.ls(selection=True) or []
        if not sel:
            raise UVToolError(
                "Nothing selected. Select UVs, a UV shell, faces, or a mesh."
            )
        try:
            uvs = cmds.ls(
                cmds.polyListComponentConversion(sel, toUV=True), flatten=True
            )
        except Exception as exc:
            raise UVToolError("Selection is not a polygon mesh / has no UVs (%s)" % exc)
        if not uvs:
            raise UVToolError("The current selection has no UVs.")
        return uvs

    @staticmethod
    def _uv_positions(uvs):
        us, vs = [], []
        for uv in uvs:
            try:
                u, v = cmds.polyEditUV(uv, query=True, uValue=True)
            except Exception as exc:
                raise UVToolError("Could not query UV coordinates (%s)" % exc)
            us.append(u)
            vs.append(v)
        return us, vs

    @staticmethod
    def _try_native_align(min_u, max_u, min_v, max_v):
        """CANDIDATE: opportunistic call to Maya's native alignUV MEL
        global proc. Returns True if it ran without raising."""
        try:
            mel.eval("alignUV(%d,%d,%d,%d)" % (min_u, max_u, min_v, max_v))
            return True
        except Exception:
            return False

    @staticmethod
    def _align_axis(axis, target):
        """FALLBACK (public): move every selected UV point so its U (or V)
        equals `target`, using cmds.polyEditUV translate-by-delta -- this
        matches Maya's documented Align behaviour ("aligned to the
        left/minimum U", etc.) exactly, using only the public polyEditUV
        command."""
        uvs = MayaUVCommands._selected_uvs()
        us, vs = MayaUVCommands._uv_positions(uvs)

        cmds.undoInfo(openChunk=True, chunkName="UVQuickTools_Align")
        try:
            for i, uv in enumerate(uvs):
                if axis == "u":
                    delta_u = target - us[i]
                    if abs(delta_u) > 1e-9:
                        cmds.polyEditUV(uv, u=delta_u, v=0.0)
                else:
                    delta_v = target - vs[i]
                    if abs(delta_v) > 1e-9:
                        cmds.polyEditUV(uv, u=0.0, v=delta_v)
        except Exception as exc:
            raise UVToolError("Align failed (%s)" % exc)
        finally:
            cmds.undoInfo(closeChunk=True)

    @staticmethod
    def align_left():
        uvs = MayaUVCommands._selected_uvs()
        us, _ = MayaUVCommands._uv_positions(uvs)
        if MayaUVCommands._try_native_align(1, 0, 0, 0):
            return
        MayaUVCommands._align_axis("u", min(us))

    @staticmethod
    def align_right():
        uvs = MayaUVCommands._selected_uvs()
        us, _ = MayaUVCommands._uv_positions(uvs)
        if MayaUVCommands._try_native_align(0, 1, 0, 0):
            return
        MayaUVCommands._align_axis("u", max(us))

    @staticmethod
    def align_horizontal_center():
        uvs = MayaUVCommands._selected_uvs()
        us, _ = MayaUVCommands._uv_positions(uvs)
        MayaUVCommands._align_axis("u", sum(us) / len(us))

    @staticmethod
    def align_top():
        uvs = MayaUVCommands._selected_uvs()
        _, vs = MayaUVCommands._uv_positions(uvs)
        if MayaUVCommands._try_native_align(0, 0, 0, 1):
            return
        MayaUVCommands._align_axis("v", max(vs))

    @staticmethod
    def align_bottom():
        uvs = MayaUVCommands._selected_uvs()
        _, vs = MayaUVCommands._uv_positions(uvs)
        if MayaUVCommands._try_native_align(0, 0, 1, 0):
            return
        MayaUVCommands._align_axis("v", min(vs))

    @staticmethod
    def align_vertical_center():
        uvs = MayaUVCommands._selected_uvs()
        _, vs = MayaUVCommands._uv_positions(uvs)
        MayaUVCommands._align_axis("v", sum(vs) / len(vs))

    @staticmethod
    def linear_align():
        """Use the same component/shell dispatch as Maya's UV Toolkit."""
        if not cmds.selectMode(query=True, component=True):
            raise UVToolError("Select UV components or UV shells for Linear Align.")
        MayaUVCommands._run_native("Linear Align", 'source "uvTkBuildAlignSnapOptions.mel";',
                                   "performLinearAlignUV;")

    @staticmethod
    def _run_native(label, *commands):
        cmds.undoInfo(openChunk=True, chunkName="UV Quick Tools: " + label)
        try:
            for command in commands:
                mel.eval(command)
        except RuntimeError as exc:
            raise UVToolError("%s failed (%s)" % (label, exc)) from exc
        finally:
            cmds.undoInfo(closeChunk=True)

    @staticmethod
    def orient_shells():
        """Orient each shell using Maya's UV Toolkit runtime command."""
        MayaUVCommands._run_native("Orient Shells", "UVOrientShells;")

    @staticmethod
    def orient_to_edges():
        """Orient to Edges: orient the shell(s) to the selected UV
        border edge(s).

        CONFIRMED: `texOrientEdge` is a real MEL command shipped with
        Maya's UV tools; it is invoked with no arguments and acts on the
        current UV edge selection -- exactly matching the UV Toolkit's
        "Orient to Edge(s)" button (confirmed via a real Echo-All-Commands
        transcript and multiple independent user reports referring to it
        by that exact name).
        """
        if not MayaUVCommands._has_edge_selection():
            raise UVToolError(
                "Select one or more UV border edges first, then run Orient to Edges."
            )
        cmds.undoInfo(openChunk=True, chunkName="UVQuickTools_OrientToEdges")
        try:
            mel.eval("texOrientEdge;")
        except RuntimeError as exc:
            raise UVToolError("Orient to Edges failed (%s)" % exc)
        finally:
            cmds.undoInfo(closeChunk=True)

    @staticmethod
    def _has_edge_selection():
        sel = cmds.ls(selection=True) or []
        if not sel:
            return False
        try:
            edges = cmds.filterExpand(sel, selectionMask=32, expand=True)
        except Exception:
            edges = None
        return bool(edges)

    @staticmethod
    def stack_and_orient():
        """Run UV Toolkit Stack and Orient as one undoable action."""
        MayaUVCommands._run_native("Stack and Orient",
                                   'source "uvTkBuildArrangeLayoutOptions.mel";',
                                   "uvTkDoStackAndOrient;")

    # ------------------------------------------------------------------
    # 5) UV Snapshot
    #    CONFIRMED: performUVSnapshot.mel ships with Maya, and Maya's
    #    universal "perform<X> 1" convention (used by every options-box
    #    menu command, e.g. performPolyCube, performBevel, ...) opens the
    #    command's option box UI rather than executing immediately. This
    #    reproduces "UV Editor > Image > UV Snapshot..." opening its
    #    options window without taking a snapshot or touching selection.
    # ------------------------------------------------------------------

    @staticmethod
    def open_uv_snapshot_options():
        """Open Maya's native UV Snapshot Options window.

        `performUVSnapshot.mel` ships with Maya, but its exact argument
        signature has changed across Maya versions (confirmed: Maya
        2026.3 rejects the classic `performUVSnapshot 1` call with
        "Wrong number of arguments"). Several known signatures are tried
        first; if none match, the real "UV Snapshot..." option-box menu
        item is located in the running session and its own wired command
        is invoked directly -- this reproduces whatever Maya 2026.3
        actually uses without guessing at proc signatures.
        """
        candidates = [
            "performUVSnapshot 1",
            "performUVSnapshot(1)",
            "performUVSnapshot 1 \"\"",
            "performUVSnapshot \"\" 1",
            "performUVSnapshot",
        ]
        last_err = None
        for command in candidates:
            try:
                mel.eval(command)
                return
            except Exception as exc:
                last_err = exc
                continue

        # Fallback: find the real "UV Snapshot..." option-box menu item
        # (UV Editor > Image menu) and trigger the exact command Maya
        # wired to it, whatever that turns out to be on this build.
        try:
            for item in cmds.lsUI(type="menuItem") or []:
                try:
                    label = cmds.menuItem(item, query=True, label=True)
                except Exception:
                    continue
                if not label or "UV Snapshot" not in label:
                    continue
                try:
                    is_option_box = cmds.menuItem(item, query=True, optionBox=True)
                except Exception:
                    is_option_box = False
                if not is_option_box:
                    continue
                command = cmds.menuItem(item, query=True, command=True)
                if command:
                    mel.eval(command)
                    return
        except Exception as exc:
            last_err = exc

        raise UVToolError(
            "Could not open the native UV Snapshot Options window "
            "automatically (%s). Open the UV Editor once, use Image > UV "
            "Snapshot... manually there, or use Diagnostics (Enable "
            "Command Echo) to capture the exact command for this Maya "
            "build." % last_err
        )

    # ------------------------------------------------------------------
    # 5b) Custom UV Snapshot export (adjustable line width)
    #
    #    CONFIRMED public command: cmds.uvSnapshot(...) -- documented,
    #    public, not undoable, does not touch the scene/UVs/selection. Its
    #    flags used here (name, fileFormat, xResolution, yResolution,
    #    antiAliased, overwrite, redColor/greenColor/blueColor) are all
    #    part of Maya's public command reference.
    #
    #    uvSnapshot has no line-width flag, so it is always rendered once
    #    at native (1px) thickness in pure white; UVSnapshotProcessor then
    #    thickens/recolors/composites that raw PNG entirely with
    #    PySide6 QImage/QPainter -- no UV algorithm is reimplemented, only
    #    2D image post-processing of Maya's own output image.
    # ------------------------------------------------------------------

    @staticmethod
    def validate_snapshot_selection():
        """Raise UVToolError with the exact messages requested for the
        custom export flow if the selection is unusable."""
        sel = cmds.ls(selection=True) or []
        if not sel:
            raise UVToolError("Select a polygon mesh or UV components")
        try:
            verts = cmds.ls(
                cmds.polyListComponentConversion(sel, toVertex=True), flatten=True
            )
        except Exception:
            verts = None
        if not verts:
            raise UVToolError("Select a polygon mesh or UV components")
        try:
            uvs = cmds.ls(
                cmds.polyListComponentConversion(sel, toUV=True), flatten=True
            )
        except Exception:
            uvs = None
        if not uvs:
            raise UVToolError("Selected mesh has no UVs")

    @staticmethod
    def default_export_folder():
        """Best-effort default export folder: current scene's folder,
        else the current Maya project's images rule, else the project
        root, else the user's home folder."""
        try:
            scene_path = cmds.file(query=True, sceneName=True) or ""
        except Exception:
            scene_path = ""
        if scene_path:
            folder = os.path.dirname(scene_path)
            if folder and os.path.isdir(folder):
                return folder

        try:
            images_dir = cmds.workspace(fileRuleEntry="images")
            root = cmds.workspace(query=True, rootDirectory=True) or ""
            if images_dir:
                full = images_dir if os.path.isabs(images_dir) else os.path.join(
                    root, images_dir
                )
                if os.path.isdir(full):
                    return full
            if root and os.path.isdir(root):
                return root
        except Exception:
            pass

        return os.path.expanduser("~")

    @staticmethod
    def suggest_snapshot_filename():
        """Suggest '<SceneName>_UV_<timestamp>.png', falling back to
        'untitled' if the scene has not been saved."""
        try:
            scene_path = cmds.file(query=True, sceneName=True) or ""
        except Exception:
            scene_path = ""
        base = os.path.splitext(os.path.basename(scene_path))[0] if scene_path else ""
        base = re.sub(r"[^A-Za-z0-9_\-]+", "_", base).strip("_") or "untitled"
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        return "%s_UV_%s.png" % (base, timestamp)

    @staticmethod
    def _snapshot_pass(temp_png, resolution):
        """Run one cmds.uvSnapshot pass on whatever is currently
        selected, in pure white, and return the PNG path (or raise)."""
        try:
            cmds.uvSnapshot(
                name=temp_png,
                fileFormat="png",
                xResolution=resolution,
                yResolution=resolution,
                antiAliased=True,
                overwrite=True,
                redColor=1.0,
                greenColor=1.0,
                blueColor=1.0,
            )
        except Exception as exc:
            raise UVToolError("Could not create Maya UV Snapshot (%s)" % exc)
        if not os.path.isfile(temp_png):
            raise UVToolError("Could not read temporary PNG")
        return temp_png

    @staticmethod
    def _shapes_in_selection(original_selection):
        """Return the distinct polygon shape nodes touched by
        `original_selection`, whether it holds whole transforms/shapes or
        components (faces/edges/UVs/vertices) on one or more meshes.
        Intermediate shapes (history/original-shape duplicates that Maya
        keeps around for deformers but never displays) are excluded via
        noIntermediate=True, since they should never contribute UV shell
        border segments."""
        if not original_selection:
            return []
        try:
            verts = cmds.polyListComponentConversion(
                original_selection, toVertex=True
            )
            shapes = cmds.ls(
                verts, objectsOnly=True, flatten=True, noIntermediate=True
            ) or []
        except Exception:
            shapes = cmds.ls(
                original_selection, dag=True, type="mesh", noIntermediate=True
            ) or []
        # de-duplicate while keeping a stable order
        seen = set()
        ordered = []
        for s in shapes:
            if s not in seen:
                seen.add(s)
                ordered.append(s)
        return ordered

    @staticmethod
    def _uv_shell_border_segments(shape):
        """Compute UV shell border/seam line segments for `shape` using
        only Maya's public Python API 2.0 -- no component-name strings,
        no shell-id grouping, and no second cmds.uvSnapshot pass.

        Why this exists instead of calling a native command: Maya's own
        "Select > UV Shell Border" was captured live via Echo All
        Commands, and its result was a plain
        `select -r <shape>.e[i] <shape>.e[j] ...;` listing specific,
        already-resolved edge indices -- that UI action is not itself a
        reusable named MEL/runtime command, so there is nothing to call.

        Two earlier approaches were tried and found unreliable by live
        testing on Maya 2026.3:
          1. Grouping UVs by `getUvShellsIds()` shell id, then indexing
             a face's shell via `getPolygonUVid(face, 0, uvSet)` -- this
             massively over-detected borders (~13,000 "border" edges on
             one character, i.e. almost the whole model).
          2. Selecting the (still-buggy) border edges and rendering them
             with a second `cmds.uvSnapshot` pass -- `cmds.uvSnapshot`
             does not reliably restrict its output to a selected edge
             subset; it exported the object's full UV layout regardless.

        This version instead follows the definition directly: for every
        mesh edge (vertex_a, vertex_b), look at its connected face(s).
          - Fewer than 2 connected faces -> a 3D mesh boundary edge: one
            UV segment is emitted from its only resolvable face side.
          - 2 (or more) connected faces -> compare the UV id assigned to
            vertex_a *on each face* and to vertex_b *on each face*. If
            those UV ids are not the same on every face, the edge is a
            UV seam: one UV segment is emitted per face side (a real
            seam has two visually overlapping copies of the same mesh
            edge, one on each side of the cut).
        The per-face UV id lookup uses `MFnMesh.getPolygonVertices(face)`
        to find the LOCAL vertex index within that face (never a global
        vertex id), then `MFnMesh.getPolygonUVid(face, localIndex,
        uvSet)` -- exactly the documented calling convention.

        Returns (segments, mesh_edge_count):
          segments        -- de-duplicated list of ((u1, v1), (u2, v2))
                              tuples, direction-independent (A->B and
                              B->A collapse to one entry), rounded to 7
                              decimal places for the de-dup comparison.
          mesh_edge_count  -- number of distinct mesh edges that
                              contributed at least one segment (for
                              status/diagnostics only).
        Returns ([], 0) if this can't be computed for `shape` (no UVs,
        API unavailable, ...) -- never a hard error.
        """
        try:
            import maya.api.OpenMaya as om2
        except ImportError:
            return [], 0

        try:
            sel = om2.MSelectionList()
            sel.add(shape)
            dag_path = sel.getDagPath(0)
            mesh_fn = om2.MFnMesh(dag_path)
            uv_set = mesh_fn.currentUVSetName()
            u_array, v_array = mesh_fn.getUVs(uv_set)
        except Exception:
            return [], 0

        if not u_array:
            return [], 0

        poly_verts_cache = {}

        def face_vertex_uv(face_id, vertex_id):
            """Return (uv_id, (u, v)) for `vertex_id` as seen from
            `face_id`, or None if it can't be resolved (e.g. no UV
            assigned there)."""
            poly_verts = poly_verts_cache.get(face_id)
            if poly_verts is None:
                try:
                    poly_verts = list(mesh_fn.getPolygonVertices(face_id))
                except Exception:
                    poly_verts = []
                poly_verts_cache[face_id] = poly_verts
            try:
                local_index = poly_verts.index(vertex_id)
            except ValueError:
                return None
            try:
                uv_id = mesh_fn.getPolygonUVid(face_id, local_index, uv_set)
            except Exception:
                return None
            if uv_id is None or uv_id < 0 or uv_id >= len(u_array):
                return None
            return uv_id, (u_array[uv_id], v_array[uv_id])

        raw_segments = []
        mesh_edge_ids = set()

        try:
            edge_it = om2.MItMeshEdge(dag_path)
            while not edge_it.isDone():
                try:
                    vtx_a = edge_it.vertexId(0)
                    vtx_b = edge_it.vertexId(1)
                    face_ids = list(edge_it.getConnectedFaces())
                except Exception:
                    edge_it.next()
                    continue

                per_face = []
                for face_id in face_ids:
                    a = face_vertex_uv(face_id, vtx_a)
                    b = face_vertex_uv(face_id, vtx_b)
                    if a is None or b is None:
                        continue
                    per_face.append((a, b))

                if per_face:
                    if len(face_ids) < 2 or len(per_face) < 2:
                        # Geometric/mesh boundary edge (or only one face
                        # side had resolvable UVs): emit the one side.
                        (uv_a_id, pt_a), (uv_b_id, pt_b) = per_face[0]
                        raw_segments.append((pt_a, pt_b))
                        mesh_edge_ids.add(edge_it.index())
                    else:
                        uv_a_ids = set(f[0][0] for f in per_face)
                        uv_b_ids = set(f[1][0] for f in per_face)
                        if len(uv_a_ids) > 1 or len(uv_b_ids) > 1:
                            # UV seam: every face disagrees (or some do)
                            # on the UV id of at least one endpoint --
                            # emit one segment per face side.
                            for (uv_a_id, pt_a), (uv_b_id, pt_b) in per_face:
                                raw_segments.append((pt_a, pt_b))
                            mesh_edge_ids.add(edge_it.index())

                edge_it.next()
        except Exception:
            return [], 0

        # De-duplicate, direction-independent, with rounding tolerance
        # (A->B and B->A, and near-identical float coordinates, collapse
        # to a single segment).
        seen = set()
        segments = []
        for (u1, v1), (u2, v2) in raw_segments:
            p1 = (round(u1, 7), round(v1, 7))
            p2 = (round(u2, 7), round(v2, 7))
            key = (p1, p2) if p1 <= p2 else (p2, p1)
            if key in seen:
                continue
            seen.add(key)
            segments.append(((u1, v1), (u2, v2)))

        return segments, len(mesh_edge_ids)

    @staticmethod
    def export_custom_uv_snapshot(
        output_path,
        resolution,
        line_width,
        line_color,
        background_mode,
        shell_border_width=0,
        frame_width=0,
    ):
        """Create a UV Snapshot PNG with adjustable line width/color/
        background, an optional thicker emphasis on UV shell BORDER
        edges, and an optional thin frame around the whole exported UV
        tile (cmds.uvSnapshot does not render the 0-1 tile boundary
        itself, so without this the square's outer edge is missing from
        the raw export). Does not touch UVs, the UV set, materials,
        topology, or create any nodes, and never changes Maya's
        selection -- the base pass uses the original selection as-is via
        cmds.uvSnapshot, and shell border detection is entirely read-only
        (maya.api.OpenMaya queries only, no cmds.select at all).

        Only ONE cmds.uvSnapshot call is made in total (the base pass).
        Shell borders are computed via `_uv_shell_border_segments` and
        drawn directly onto a transparent layer with QPainter --
        `UVSnapshotProcessor.render_uv_segments` -- never via a second
        uvSnapshot render.

        Selection scope for Shell Border Width: if a whole mesh is
        selected, all of its UV shell borders are used. If only specific
        components of a mesh are selected, this first version still uses
        ALL of that mesh's UV borders (same scope as the base
        cmds.uvSnapshot pass) rather than only the borders touching the
        selected components -- see README for this known limitation.

        Returns a dict: {"source_kind": "alpha"|"luminance",
        "border_mesh_edge_count": int, "border_uv_segment_count": int,
        "debug_border_png": str or None}. The border_* fields are 0/None
        when shell_border_width is 0.
        """
        MayaUVCommands.validate_snapshot_selection()
        original_selection = cmds.ls(selection=True) or []

        try:
            resolution = int(resolution)
        except (TypeError, ValueError):
            raise UVToolError("Resolution must be a whole number.")
        if resolution <= 0:
            raise UVToolError("Resolution must be greater than zero.")

        try:
            line_width = int(line_width)
        except (TypeError, ValueError):
            line_width = DEFAULT_SNAPSHOT_LINE_WIDTH
        line_width = max(1, min(10, line_width))

        try:
            shell_border_width = int(shell_border_width)
        except (TypeError, ValueError):
            shell_border_width = 0
        shell_border_width = max(0, min(20, shell_border_width))

        try:
            frame_width = int(frame_width)
        except (TypeError, ValueError):
            frame_width = 0
        frame_width = max(0, min(10, frame_width))

        if not output_path:
            raise UVToolError("No output path given.")

        border_mesh_edge_count = 0
        border_uv_segment_count = 0
        debug_border_png = None
        border_layer = None

        if shell_border_width > 0:
            shapes = MayaUVCommands._shapes_in_selection(original_selection)
            all_segments = []
            for shape in shapes:
                try:
                    segments, edge_count = MayaUVCommands._uv_shell_border_segments(
                        shape
                    )
                except Exception:
                    continue
                all_segments.extend(segments)
                border_mesh_edge_count += edge_count
            border_uv_segment_count = len(all_segments)

            if all_segments:
                border_layer = UVSnapshotProcessor.render_uv_segments(
                    all_segments, resolution, shell_border_width, line_color
                )
                if DEBUG:
                    try:
                        debug_border_png = (
                            os.path.splitext(output_path)[0] + "_shellborder_debug.png"
                        )
                        border_layer.save(debug_border_png, "PNG")
                    except Exception:
                        debug_border_png = None

        with tempfile.TemporaryDirectory(prefix="uvQuickTools_") as tmp_dir:
            # The only cmds.uvSnapshot call: the base pass, on whatever
            # was originally selected, entirely untouched.
            base_png = MayaUVCommands._snapshot_pass(
                os.path.join(tmp_dir, "uv_snapshot_raw.png"), resolution
            )

            try:
                source_kind = UVSnapshotProcessor.thicken_and_composite(
                    source_path=base_png,
                    output_path=output_path,
                    line_width=line_width,
                    line_color=line_color,
                    background_mode=background_mode,
                    border_layer=border_layer,
                    frame_width=frame_width,
                    frame_color=line_color,
                )
            except UVToolError:
                raise
            except Exception as exc:
                raise UVToolError("Could not save final PNG (%s)" % exc)

        return {
            "source_kind": source_kind,
            "border_mesh_edge_count": border_mesh_edge_count,
            "border_uv_segment_count": border_uv_segment_count,
            "debug_border_png": debug_border_png,
        }

    # ------------------------------------------------------------------
    # Diagnostics
    # ------------------------------------------------------------------

    @staticmethod
    def set_command_echo(enabled):
        try:
            cmds.commandEcho(state=bool(enabled))
        except Exception as exc:
            raise UVToolError("Could not toggle command echo (%s)" % exc)


# ---------------------------------------------------------------------------
# Image post-processing for the custom UV Snapshot export.
# ---------------------------------------------------------------------------

class UVSnapshotProcessor(object):
    """Thickens, recolors and composites Maya's own uvSnapshot PNG output.

    Pure PySide6 QImage/QPainter raster operations only -- no per-pixel
    Python loops over the full image, no external imaging dependency
    (Pillow/NumPy). The only Python-level loop involved touches a small,
    fixed-size 64x64 probe image and the (at most ~21x21) offset grid used
    to dilate the line mask -- both O(1) with respect to the export
    resolution, so this stays fast even at 8192x8192.

    Algorithm
    ---------
    1. Read Maya's raw PNG (white lines, requested via uvSnapshot's own
       redColor/greenColor/blueColor flags, on whatever background this
       Maya build produces).
    2. Detect UV line coverage as a single-channel mask:
       - if the PNG's own alpha channel is meaningful (varies enough
         between background and lines), use it directly;
       - otherwise derive the mask from pixel luminance (handles Maya
         builds that write an opaque black background), which also keeps
         anti-aliased edges as soft partial coverage.
    3. Recolor that mask to the requested Line Color using
       QPainter.CompositionMode_DestinationIn (native Qt raster op).
    4. For Line Width > 1, dilate the colored mask by drawing it at every
       integer offset (dx, dy) inside a circle of radius (line_width - 1)
       with the default SourceOver blend, then draw the un-offset mask
       once more on top for a crisp core -- this keeps the growth
       symmetric on horizontal, vertical, and diagonal lines alike.
    5. Composite the (thickened) colored mask over the chosen background
       (opaque Dark Gray / opaque Black / fully transparent) and save as
       PNG.
    """

    BACKGROUND_COLORS = {
        "Dark Gray": (55, 55, 55, 255),
        "Transparent": (0, 0, 0, 0),
        "Black": (0, 0, 0, 255),
    }

    # Below this alpha spread (0-255) between the probe image's darkest
    # and brightest pixel, the source PNG's alpha channel is treated as
    # "not meaningful" (e.g. a fully-opaque image) and luminance is used
    # instead.
    _ALPHA_SPREAD_THRESHOLD = 40

    @staticmethod
    def thicken_and_composite(
        source_path,
        output_path,
        line_width,
        line_color,
        background_mode,
        border_layer=None,
        frame_width=0,
        frame_color=None,
    ):
        """Returns "alpha" or "luminance" -- which line-detection strategy
        was used for the base `source_path`.

        `border_layer`, if given, is a pre-rendered, already colored and
        already final-width QImage (as produced by `render_uv_segments`)
        containing only the UV shell BORDER/seam lines, drawn directly
        via QPainter rather than derived from a second uvSnapshot pass.
        It is composited on top of the base layer as-is -- no further
        dilation or recoloring is applied here. If `frame_width` > 0, a
        thin rectangle is drawn around the full canvas edge last, on top
        of everything -- representing the 0-1 UV tile boundary that
        cmds.uvSnapshot itself never renders.
        """
        base_layer, source_kind, size = UVSnapshotProcessor._build_layer(
            source_path, line_width, line_color
        )

        if border_layer is not None and border_layer.size() != size:
            # Defensive only -- the border layer is rendered at the same
            # resolution as the base pass, so this should not normally
            # happen.
            border_layer = None

        background_mode = background_mode if background_mode in (
            UVSnapshotProcessor.BACKGROUND_COLORS
        ) else DEFAULT_SNAPSHOT_BACKGROUND
        bg_rgba = UVSnapshotProcessor.BACKGROUND_COLORS[background_mode]

        result = QtGui.QImage(size, QtGui.QImage.Format_ARGB32_Premultiplied)
        result.fill(QtGui.QColor(*bg_rgba))
        painter = QtGui.QPainter(result)
        painter.setCompositionMode(QtGui.QPainter.CompositionMode_SourceOver)
        painter.drawImage(0, 0, base_layer)
        if border_layer is not None:
            painter.drawImage(0, 0, border_layer)
        painter.end()

        if frame_width and frame_width > 0:
            frame_qcolor = QtGui.QColor(*(frame_color or line_color))
            UVSnapshotProcessor._draw_frame(result, frame_width, frame_qcolor)

        out_dir = os.path.dirname(output_path)
        if out_dir and not os.path.isdir(out_dir):
            raise UVToolError("Output folder does not exist (%s)" % out_dir)

        if not result.save(output_path, "PNG"):
            raise UVToolError("Could not save final PNG (%s)" % output_path)

        return source_kind

    @staticmethod
    def _build_layer(source_path, width, color):
        """Read a raw (white-lines) uvSnapshot PNG and return
        (colored_and_thickened_QImage, "alpha"|"luminance", QSize)."""
        source = QtGui.QImage(source_path)
        if source.isNull():
            raise UVToolError("Could not read temporary PNG (%s)" % source_path)

        source = source.convertToFormat(QtGui.QImage.Format_ARGB32_Premultiplied)
        size = source.size()

        alpha_mask, source_kind = UVSnapshotProcessor._extract_alpha_mask(source)

        line_qcolor = QtGui.QColor(*color)
        colored_mask = UVSnapshotProcessor._recolor_mask(alpha_mask, size, line_qcolor)

        radius = max(0, int(width) - 1)
        if radius > 0:
            colored_mask = UVSnapshotProcessor._dilate(colored_mask, size, radius)

        return colored_mask, source_kind, size

    @staticmethod
    def render_uv_segments(
        segments, resolution, line_width, line_color, uv_range=(0.0, 1.0, 0.0, 1.0)
    ):
        """Draw UV-space line segments directly onto a transparent QImage
        via QPainter, instead of deriving them from any raster/uvSnapshot
        source. Used for the Shell Border Width layer: `segments` is a
        list of ((u1, v1), (u2, v2)) tuples (as returned by
        `MayaUVCommands._uv_shell_border_segments`), already in final UV
        space -- no shell-id lookups or component strings involved here,
        purely 2D line drawing.

        UV -> pixel mapping (V is flipped, since image row 0 is the top
        but UV v=0 is the bottom of the tile):
            x = (u - u_min) / (u_max - u_min) * (resolution - 1)
            y = (1.0 - (v - v_min) / (v_max - v_min)) * (resolution - 1)

        Returns a `resolution` x `resolution` Format_ARGB32_Premultiplied
        QImage, transparent except for the drawn segments -- ready to be
        composited as-is via `thicken_and_composite(border_layer=...)`,
        or saved directly for DEBUG inspection.
        """
        resolution = max(1, int(resolution))
        image = QtGui.QImage(
            resolution, resolution, QtGui.QImage.Format_ARGB32_Premultiplied
        )
        image.fill(QtCore.Qt.transparent)

        if not segments:
            return image

        u_min, u_max, v_min, v_max = uv_range
        u_span = (u_max - u_min) or 1.0
        v_span = (v_max - v_min) or 1.0
        scale = resolution - 1

        def to_pixel(u, v):
            px = (u - u_min) / u_span * scale
            py = (1.0 - (v - v_min) / v_span) * scale
            return QtCore.QPointF(px, py)

        painter = QtGui.QPainter(image)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        pen = QtGui.QPen(QtGui.QColor(*line_color))
        pen.setWidthF(float(max(1, int(line_width))))
        pen.setCapStyle(QtCore.Qt.RoundCap)
        pen.setJoinStyle(QtCore.Qt.RoundJoin)
        painter.setPen(pen)
        for (u1, v1), (u2, v2) in segments:
            painter.drawLine(to_pixel(u1, v1), to_pixel(u2, v2))
        painter.end()

        return image

    @staticmethod
    def _draw_frame(image, frame_width, frame_qcolor):
        """Draw a thin rectangle border around the full canvas edge, in
        place, representing the 0-1 UV tile boundary. cmds.uvSnapshot
        does not render this itself, so without an explicit frame the
        square's outer edge is otherwise missing from the exported PNG.
        """
        painter = QtGui.QPainter(image)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, False)
        pen = QtGui.QPen(frame_qcolor)
        pen.setWidth(max(1, int(frame_width)))
        pen.setJoinStyle(QtCore.Qt.MiterJoin)
        painter.setPen(pen)
        painter.setBrush(QtCore.Qt.NoBrush)
        half = pen.width() / 2.0
        rect = QtCore.QRectF(
            half, half, image.width() - pen.width(), image.height() - pen.width()
        )
        painter.drawRect(rect)
        painter.end()

    @staticmethod
    def _extract_alpha_mask(source):
        """Return (Format_Alpha8 QImage, "alpha"|"luminance")."""
        probe = source.scaled(
            64,
            64,
            QtCore.Qt.IgnoreAspectRatio,
            QtCore.Qt.FastTransformation,
        )
        min_a, max_a = 255, 0
        for y in range(probe.height()):
            for x in range(probe.width()):
                a = probe.pixelColor(x, y).alpha()
                if a < min_a:
                    min_a = a
                if a > max_a:
                    max_a = a

        if (max_a - min_a) > UVSnapshotProcessor._ALPHA_SPREAD_THRESHOLD:
            return source.convertToFormat(QtGui.QImage.Format_Alpha8), "alpha"

        gray = source.convertToFormat(QtGui.QImage.Format_Grayscale8)
        return UVSnapshotProcessor._grayscale_to_alpha8(gray), "luminance"

    @staticmethod
    def _grayscale_to_alpha8(gray_image):
        """Reinterpret a Format_Grayscale8 image's raw single-channel
        bytes directly as a Format_Alpha8 buffer, so pixel luminance
        becomes pixel alpha via one bulk byte-buffer copy -- no per-pixel
        Python loop.

        NOTE: `QImage.convertToFormat(Format_Alpha8)` does **not** do
        this -- verified directly (see project test harness): converting
        a Format_Grayscale8 image to Format_Alpha8 via convertToFormat
        always yields fully-opaque alpha (255) regardless of the
        original gray value, discarding the luminance data entirely.
        Format_Grayscale8 and Format_Alpha8 are both physically 1 byte
        per pixel with an identical row layout, so re-wrapping the same
        raw buffer under the Format_Alpha8 format is what actually turns
        brightness into alpha.
        """
        raw = bytes(gray_image.constBits())
        alpha_img = QtGui.QImage(
            raw,
            gray_image.width(),
            gray_image.height(),
            gray_image.bytesPerLine(),
            QtGui.QImage.Format_Alpha8,
        )
        return alpha_img.copy()  # detach from the temporary `raw` buffer

    @staticmethod
    def _recolor_mask(alpha_mask, size, line_qcolor):
        """Fill `size` with `line_qcolor`, then use DestinationIn with
        `alpha_mask` so the result's alpha channel equals the mask while
        its RGB stays the requested line color -- a single native Qt
        raster operation, no per-pixel Python code."""
        colored = QtGui.QImage(size, QtGui.QImage.Format_ARGB32_Premultiplied)
        colored.fill(line_qcolor)
        painter = QtGui.QPainter(colored)
        painter.setCompositionMode(QtGui.QPainter.CompositionMode_DestinationIn)
        painter.drawImage(0, 0, alpha_mask)
        painter.end()
        return colored

    @staticmethod
    def _dilate(colored_mask, size, radius):
        """Symmetric dilation: stamp `colored_mask` at every (dx, dy)
        inside a circle of the given radius, then stamp it once more at
        (0, 0) on top for a crisp core. All draws are native QPainter
        blits -- no per-pixel Python loop over the image itself."""
        thickened = QtGui.QImage(size, QtGui.QImage.Format_ARGB32_Premultiplied)
        thickened.fill(QtCore.Qt.transparent)
        painter = QtGui.QPainter(thickened)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, False)
        radius_sq = radius * radius
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                if dx == 0 and dy == 0:
                    continue
                if dx * dx + dy * dy <= radius_sq:
                    painter.drawImage(dx, dy, colored_mask)
        painter.drawImage(0, 0, colored_mask)
        painter.end()
        return thickened


# ---------------------------------------------------------------------------
# UI layer
# ---------------------------------------------------------------------------

class _Section(QtWidgets.QWidget):
    """A titled, compact group of controls used to build up the window
    without repeating boilerplate."""

    def __init__(self, title, parent=None):
        super(_Section, self).__init__(parent)
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(2)

        label = QtWidgets.QLabel(title)
        font = label.font()
        font.setBold(True)
        font.setPointSize(max(8, font.pointSize() - 1))
        label.setFont(font)
        label.setStyleSheet("color: #b0b0b0; letter-spacing: 1px;")
        outer.addWidget(label)

        self.body = QtWidgets.QVBoxLayout()
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(4)
        outer.addLayout(self.body)


class UVQuickToolsWindow(QtWidgets.QDialog):

    def __init__(self, parent=None):
        super(UVQuickToolsWindow, self).__init__(parent or maya_main_window())
        self.setObjectName(WINDOW_OBJECT_NAME)
        self.setWindowTitle("UV Quick Tools")
        self.setWindowFlags(QtCore.Qt.Tool | QtCore.Qt.WindowCloseButtonHint)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
        self.setSizeGripEnabled(False)

        self._settings = QtCore.QSettings(SETTINGS_ORG, SETTINGS_APP)

        self.setStyleSheet("""
            QPushButton { background: #25282d; color: #d6dbe3;
                border: 1px solid #373c44; border-radius: 4px; padding: 3px 6px; }
            QPushButton:hover, QPushButton:focus { border-color: #64c8d2; }
            QPushButton:pressed { background: #315c68; }
            QPushButton:checked { background: #ffc34d; border-color: #ffce69;
                color: #191b1f; }
            QPushButton:disabled { color: #808891; }
        """)
        self._build_ui(standalone=parent is None)
        self._connect_signals()
        self._restore_settings()
        self._refresh_backface_button()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self, standalone):
        content = self
        if standalone:
            outer = QtWidgets.QVBoxLayout(self)
            outer.setContentsMargins(0, 0, 0, 0)
            scroll = QtWidgets.QScrollArea(self)
            scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            content = QtWidgets.QWidget()
            scroll.setWidget(content)
            outer.addWidget(scroll)
        root = QtWidgets.QVBoxLayout(content)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(6)

        # Header row: title + diagnostics button
        header = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("UV QUICK TOOLS")
        title_font = title.font()
        title_font.setBold(True)
        title.setFont(title_font)
        header.addWidget(title)
        header.addStretch(1)

        self.diagnostics_btn = QtWidgets.QToolButton()
        self.diagnostics_btn.setText("\u2699")  # gear glyph
        self.diagnostics_btn.setToolTip("Diagnostics: capture native Maya commands")
        self.diagnostics_btn.setPopupMode(QtWidgets.QToolButton.InstantPopup)
        self.diagnostics_btn.setAutoRaise(True)
        self._build_diagnostics_menu()
        header.addWidget(self.diagnostics_btn)
        root.addLayout(header)

        # --- Selection ---------------------------------------------------
        sel_section = _Section("SELECTION")
        self.backface_btn = QtWidgets.QPushButton("Back-Facing: OFF")
        self.backface_btn.setCheckable(True)
        self.backface_btn.setToolTip(
            "Toggle Maya's native UV Editor Back-Facing selection constraint"
        )
        sel_section.body.addWidget(self.backface_btn)
        root.addWidget(sel_section)
        root.addWidget(self._hline())

        # --- Texel Density -------------------------------------------------
        td_section = _Section("TEXEL DENSITY")

        map_row = QtWidgets.QHBoxLayout()
        map_row.addWidget(QtWidgets.QLabel("Map Size"))
        self.map_size_combo = QtWidgets.QComboBox()
        self.map_size_combo.setEditable(True)
        self.map_size_combo.addItems(MAP_SIZE_PRESETS)
        self.map_size_combo.setCurrentText(str(DEFAULT_MAP_SIZE))
        self.map_size_combo.setValidator(QtGui.QIntValidator(1, 32768, self))
        self.map_size_combo.setToolTip("Texture resolution used for texel density (px)")
        map_row.addWidget(self.map_size_combo, 1)
        td_section.body.addLayout(map_row)

        density_row = QtWidgets.QHBoxLayout()
        density_row.addWidget(QtWidgets.QLabel("Density"))
        self.density_spin = QtWidgets.QDoubleSpinBox()
        self.density_spin.setDecimals(4)
        self.density_spin.setRange(0.0001, 1000000.0)
        self.density_spin.setValue(DEFAULT_DENSITY)
        self.density_spin.setToolTip("Texel density in px/unit")
        density_row.addWidget(self.density_spin, 1)

        self.get_density_btn = QtWidgets.QPushButton("Get")
        self.get_density_btn.setToolTip(
            "Get texel density of the current selection (UV shell / faces / mesh)"
        )
        density_row.addWidget(self.get_density_btn)

        self.set_density_btn = QtWidgets.QPushButton("Set")
        self.set_density_btn.setToolTip(
            "Apply the Density value to the current selection at this Map Size"
        )
        density_row.addWidget(self.set_density_btn)
        td_section.body.addLayout(density_row)

        root.addWidget(td_section)
        root.addWidget(self._hline())

        # --- Align -----------------------------------------------------
        align_section = _Section("ALIGN")

        row1 = QtWidgets.QHBoxLayout()
        self.align_left_btn = self._make_button("UVAlignLeft.png", "Align Left")
        self.align_hcenter_btn = self._make_button("UVAlignMiddleU.png", "Align Horizontal Center")
        self.align_right_btn = self._make_button("UVAlignRight.png", "Align Right")
        row1.addWidget(self.align_left_btn)
        row1.addWidget(self.align_hcenter_btn)
        row1.addWidget(self.align_right_btn)
        align_section.body.addLayout(row1)

        row2 = QtWidgets.QHBoxLayout()
        self.align_top_btn = self._make_button("UVAlignTop.png", "Align Top")
        self.align_vcenter_btn = self._make_button("UVAlignMiddleV.png", "Align Vertical Center")
        self.align_bottom_btn = self._make_button("UVAlignBottom.png", "Align Bottom")
        row2.addWidget(self.align_top_btn)
        row2.addWidget(self.align_vcenter_btn)
        row2.addWidget(self.align_bottom_btn)
        align_section.body.addLayout(row2)

        self.linear_align_btn = QtWidgets.QPushButton("Linear Align")
        self.linear_align_btn.setToolTip("Align selected UVs in a straight line, or align selected shells in shell mode.")
        align_section.body.addWidget(self.linear_align_btn)

        root.addWidget(align_section)
        root.addWidget(self._hline())

        # --- Shells ------------------------------------------------------
        shells_section = _Section("SHELLS")

        shells_row = QtWidgets.QHBoxLayout()
        self.orient_shells_btn = QtWidgets.QPushButton("Orient Shells")
        self.orient_shells_btn.setToolTip("Rotate selected shells to their best-fit bounding box.")
        shells_row.addWidget(self.orient_shells_btn)

        self.orient_edges_btn = QtWidgets.QPushButton("Orient to Edges")
        self.orient_edges_btn.setToolTip("Orient to Edges (requires UV edge selection)")
        shells_row.addWidget(self.orient_edges_btn)
        shells_section.body.addLayout(shells_row)

        self.stack_orient_btn = QtWidgets.QPushButton("Stack and Orient")
        self.stack_orient_btn.setToolTip("Stack the selected shells and orient them using Maya UV Toolkit.")
        shells_section.body.addWidget(self.stack_orient_btn)

        root.addWidget(shells_section)
        root.addWidget(self._hline())

        # --- Snapshot ------------------------------------------------------
        snap_section = _Section("SNAPSHOT")

        res_row = QtWidgets.QHBoxLayout()
        res_row.addWidget(QtWidgets.QLabel("Resolution"))
        self.snapshot_resolution_combo = QtWidgets.QComboBox()
        self.snapshot_resolution_combo.setEditable(True)
        self.snapshot_resolution_combo.addItems(SNAPSHOT_RESOLUTION_PRESETS)
        self.snapshot_resolution_combo.setCurrentText(str(DEFAULT_SNAPSHOT_RESOLUTION))
        self.snapshot_resolution_combo.setValidator(QtGui.QIntValidator(16, 16384, self))
        self.snapshot_resolution_combo.setToolTip("Square output resolution (px)")
        res_row.addWidget(self.snapshot_resolution_combo, 1)
        snap_section.body.addLayout(res_row)

        lw_row = QtWidgets.QHBoxLayout()
        lw_row.addWidget(QtWidgets.QLabel("Line Width"))
        self.snapshot_linewidth_spin = QtWidgets.QSpinBox()
        self.snapshot_linewidth_spin.setRange(1, 10)
        self.snapshot_linewidth_spin.setValue(DEFAULT_SNAPSHOT_LINE_WIDTH)
        self.snapshot_linewidth_spin.setSuffix(" px")
        self.snapshot_linewidth_spin.setToolTip(
            "1 px = Maya's native line thickness; higher values dilate the lines"
        )
        lw_row.addWidget(self.snapshot_linewidth_spin, 1)
        snap_section.body.addLayout(lw_row)

        border_row = QtWidgets.QHBoxLayout()
        border_row.addWidget(QtWidgets.QLabel("Shell Border Width"))
        self.snapshot_shell_border_spin = QtWidgets.QSpinBox()
        self.snapshot_shell_border_spin.setRange(0, 20)
        self.snapshot_shell_border_spin.setValue(DEFAULT_SNAPSHOT_SHELL_BORDER_WIDTH)
        self.snapshot_shell_border_spin.setSuffix(" px")
        self.snapshot_shell_border_spin.setToolTip(
            "Extra emphasis width for UV shell BOUNDARY edges only "
            "(0 = disabled, uses Line Width everywhere instead)"
        )
        border_row.addWidget(self.snapshot_shell_border_spin, 1)
        snap_section.body.addLayout(border_row)

        frame_row = QtWidgets.QHBoxLayout()
        frame_row.addWidget(QtWidgets.QLabel("Tile Frame Width"))
        self.snapshot_frame_spin = QtWidgets.QSpinBox()
        self.snapshot_frame_spin.setRange(0, 10)
        self.snapshot_frame_spin.setValue(DEFAULT_SNAPSHOT_FRAME_WIDTH)
        self.snapshot_frame_spin.setSuffix(" px")
        self.snapshot_frame_spin.setToolTip(
            "Thin border drawn around the 0-1 UV tile edge, since Maya's "
            "own UV Snapshot does not render it (0 = disabled)"
        )
        frame_row.addWidget(self.snapshot_frame_spin, 1)
        snap_section.body.addLayout(frame_row)

        bg_row = QtWidgets.QHBoxLayout()
        bg_row.addWidget(QtWidgets.QLabel("Background"))
        self.snapshot_background_combo = QtWidgets.QComboBox()
        self.snapshot_background_combo.addItems(
            list(UVSnapshotProcessor.BACKGROUND_COLORS.keys())
        )
        self.snapshot_background_combo.setCurrentText(DEFAULT_SNAPSHOT_BACKGROUND)
        self.snapshot_background_combo.setToolTip("Background of the exported PNG")
        bg_row.addWidget(self.snapshot_background_combo, 1)
        snap_section.body.addLayout(bg_row)

        color_row = QtWidgets.QHBoxLayout()
        color_row.addWidget(QtWidgets.QLabel("Line Color"))
        color_row.addStretch(1)
        self.snapshot_linecolor_btn = QtWidgets.QPushButton()
        self.snapshot_linecolor_btn.setFixedSize(32, 20)
        self.snapshot_linecolor_btn.setToolTip("Click to change the UV line color")
        self._snapshot_line_color = QtGui.QColor(*DEFAULT_SNAPSHOT_LINE_COLOR)
        color_row.addWidget(self.snapshot_linecolor_btn)
        snap_section.body.addLayout(color_row)

        self.export_snapshot_btn = QtWidgets.QPushButton("EXPORT UV SNAPSHOT")
        self.export_snapshot_btn.setToolTip(
            "Export a UV Snapshot PNG with adjustable line width, color and background"
        )
        snap_section.body.addWidget(self.export_snapshot_btn)

        self.snapshot_btn = QtWidgets.QPushButton("Native UV Snapshot Options...")
        self.snapshot_btn.setToolTip("Open Maya's native UV Snapshot Options window")
        snap_section.body.addWidget(self.snapshot_btn)

        root.addWidget(snap_section)
        self._update_line_color_swatch()

        # --- Status line ------------------------------------------------
        self.status_label = QtWidgets.QLabel("")
        self.status_label.setStyleSheet("color: #d9a441;")
        self.status_label.setWordWrap(True)
        root.addWidget(self.status_label)
        root.addStretch(1)

        if standalone:
            scrollbar = self.style().pixelMetric(QtWidgets.QStyle.PixelMetric.PM_ScrollBarExtent)
            width = max(276, content.minimumSizeHint().width() + scrollbar)
            self.setFixedWidth(width)
            self.resize(width, content.sizeHint().height())
        else:
            self.setMinimumWidth(max(260, self.minimumSizeHint().width()))

    def showEvent(self, event):
        super().showEvent(event)
        if self.isWindow() and self.screen():
            available_height = self.screen().availableGeometry().height()
            self.resize(self.width(), min(self.height(), available_height - 40))

    def _build_diagnostics_menu(self):
        self._diagnostics_menu = menu = QtWidgets.QMenu(self)
        echo_enabled = cmds.commandEcho(query=True, state=True)
        self._echo_action = QtGui.QAction(
            "Disable Command Echo" if echo_enabled else "Enable Command Echo", self
        )
        self._echo_action.setCheckable(True)
        self._echo_action.setChecked(echo_enabled)
        self._echo_action.toggled.connect(self._on_toggle_echo)
        menu.addAction(self._echo_action)
        menu.addSeparator()
        self._about_action = QtGui.QAction("About command mapping...", self)
        self._about_action.triggered.connect(self._show_diagnostics_help)
        menu.addAction(self._about_action)
        self.diagnostics_btn.setMenu(menu)

    def _make_button(self, icon_name, tooltip):
        icon = QtGui.QIcon(":/%s" % icon_name)
        btn = QtWidgets.QPushButton(icon, "" if not icon.isNull() else tooltip)
        btn.setAccessibleName(tooltip)
        btn.setToolTip(tooltip)
        icon_size = max(20, btn.fontMetrics().height())
        btn.setIconSize(QtCore.QSize(icon_size, icon_size))
        btn.setMinimumHeight(icon_size + 6)
        return btn

    def _hline(self):
        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        return line

    # ------------------------------------------------------------------
    # Signal wiring
    # ------------------------------------------------------------------

    def _connect_signals(self):
        self.backface_btn.toggled.connect(self._on_backface_toggled)

        self.get_density_btn.clicked.connect(self._on_get_density)
        self.set_density_btn.clicked.connect(self._on_set_density)

        self.align_left_btn.clicked.connect(self._make_safe_handler(MayaUVCommands.align_left))
        self.align_hcenter_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.align_horizontal_center)
        )
        self.align_right_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.align_right)
        )
        self.align_top_btn.clicked.connect(self._make_safe_handler(MayaUVCommands.align_top))
        self.align_vcenter_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.align_vertical_center)
        )
        self.align_bottom_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.align_bottom)
        )
        self.linear_align_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.linear_align)
        )

        self.orient_shells_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.orient_shells)
        )
        self.orient_edges_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.orient_to_edges)
        )
        self.stack_orient_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.stack_and_orient)
        )

        self.snapshot_btn.clicked.connect(
            self._make_safe_handler(MayaUVCommands.open_uv_snapshot_options)
        )

        self.snapshot_linecolor_btn.clicked.connect(self._on_pick_line_color)
        self.export_snapshot_btn.clicked.connect(self._on_export_snapshot)

    def _make_safe_handler(self, func):
        """Wrap a MayaUVCommands call so exceptions never escape into Qt's
        event loop -- they are reported via cmds.warning + the status
        label instead."""

        def _handler():
            try:
                func()
            except UVToolError as exc:
                self._report(str(exc), is_error=True)
            except Exception as exc:  # pragma: no cover - defensive
                self._report("Unexpected error: %s" % exc, is_error=True)
                traceback.print_exc()
            else:
                self._report("%s: done." % func.__name__.replace("_", " ").title())

        return _handler

    # ------------------------------------------------------------------
    # Handlers
    # ------------------------------------------------------------------

    def _on_backface_toggled(self, checked):
        try:
            MayaUVCommands.set_backface_constraint(checked)
        except UVToolError as exc:
            self.backface_btn.blockSignals(True)
            self.backface_btn.setChecked(not checked)
            self.backface_btn.blockSignals(False)
            self._report(str(exc), is_error=True)
            return
        self._update_backface_label(checked)
        self._report("Back-Facing constraint: %s" % ("ON" if checked else "OFF"))

    def _refresh_backface_button(self):
        state = MayaUVCommands.get_backface_constraint_state()
        self.backface_btn.blockSignals(True)
        self.backface_btn.setChecked(state)
        self.backface_btn.blockSignals(False)
        self._update_backface_label(state)

    def _update_backface_label(self, on):
        self.backface_btn.setText("Back-Facing: %s" % ("ON" if on else "OFF"))

    def _current_map_size(self):
        text = self.map_size_combo.currentText().strip()
        try:
            value = int(text)
        except ValueError:
            raise UVToolError("Map Size must be a whole number.")
        if value <= 0:
            raise UVToolError("Map Size must be greater than zero.")
        return value

    def _on_get_density(self):
        try:
            map_size = self._current_map_size()
            value = MayaUVCommands.get_texel_density(map_size)
        except UVToolError as exc:
            self._report(str(exc), is_error=True)
            return
        self.density_spin.setValue(value)
        self._report("Texel density: %.4f px/unit @ %d" % (value, map_size))

    def _on_set_density(self):
        try:
            map_size = self._current_map_size()
            density = self.density_spin.value()
            MayaUVCommands.set_texel_density(density, map_size)
        except UVToolError as exc:
            self._report(str(exc), is_error=True)
            return
        self._report("Texel density set to %.4f px/unit @ %d" % (density, map_size))

    # -- Snapshot export ------------------------------------------------

    def _update_line_color_swatch(self):
        c = self._snapshot_line_color
        self.snapshot_linecolor_btn.setStyleSheet(
            "background-color: rgb(%d,%d,%d); border: 1px solid #666;"
            % (c.red(), c.green(), c.blue())
        )

    def _on_pick_line_color(self):
        color = QtWidgets.QColorDialog.getColor(
            self._snapshot_line_color, self, "UV Snapshot Line Color"
        )
        if color.isValid():
            self._snapshot_line_color = color
            self._update_line_color_swatch()

    def _current_snapshot_resolution(self):
        text = self.snapshot_resolution_combo.currentText().strip()
        try:
            value = int(text)
        except ValueError:
            raise UVToolError("Resolution must be a whole number.")
        if value <= 0:
            raise UVToolError("Resolution must be greater than zero.")
        return value

    def _on_export_snapshot(self):
        # 1-2) validate selection / UVs up front, before ever touching a
        # file dialog, so Cancel-worthy problems are reported immediately.
        try:
            MayaUVCommands.validate_snapshot_selection()
            resolution = self._current_snapshot_resolution()
        except UVToolError as exc:
            self._report(str(exc), is_error=True)
            return

        line_width = self.snapshot_linewidth_spin.value()
        shell_border_width = self.snapshot_shell_border_spin.value()
        frame_width = self.snapshot_frame_spin.value()
        background_mode = self.snapshot_background_combo.currentText()
        line_color = (
            self._snapshot_line_color.red(),
            self._snapshot_line_color.green(),
            self._snapshot_line_color.blue(),
        )

        # 3-4) figure out where to open the save dialog and what to
        # suggest as a filename.
        last_folder = self._settings.value("snapshot/last_folder", "") or ""
        start_folder = last_folder if os.path.isdir(last_folder) else (
            MayaUVCommands.default_export_folder()
        )
        default_name = MayaUVCommands.suggest_snapshot_filename()
        default_path = os.path.join(start_folder, default_name)

        output_path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Export UV Snapshot",
            default_path,
            "PNG Images (*.png)",
        )
        if not output_path:
            self._report("Export cancelled.")
            return
        if not output_path.lower().endswith(".png"):
            output_path += ".png"

        # 6-10) create the temp native snapshot, thicken/recolor/composite,
        # save the final PNG, and always clean up temp files (handled
        # inside MayaUVCommands.export_custom_uv_snapshot's `with`
        # tempfile.TemporaryDirectory() block, even on error).
        try:
            result = MayaUVCommands.export_custom_uv_snapshot(
                output_path=output_path,
                resolution=resolution,
                line_width=line_width,
                line_color=line_color,
                background_mode=background_mode,
                shell_border_width=shell_border_width,
                frame_width=frame_width,
            )
        except UVToolError as exc:
            self._report(str(exc), is_error=True)
            return
        except Exception as exc:  # pragma: no cover - defensive
            self._report("Unexpected error during export: %s" % exc, is_error=True)
            if DEBUG:
                traceback.print_exc()
            return

        self._settings.setValue("snapshot/last_folder", os.path.dirname(output_path))

        # 11) report the result, including Shell Border Width diagnostics
        # (mesh edges found + UV segments actually rendered) so this is
        # visible without digging into the Script Editor. On UV seams a
        # single mesh edge contributes ~2 segments (one per side of the
        # cut), so the segment count is expected to run roughly double
        # the mesh-edge count -- that is normal, not a bug.
        source_kind = result["source_kind"]
        mesh_edge_count = result["border_mesh_edge_count"]
        segment_count = result["border_uv_segment_count"]
        debug_png = result["debug_border_png"]
        status_bits = ["UV Snapshot saved (%s-based line detection)" % source_kind]
        if shell_border_width > 0:
            status_bits.append("shell border mesh edges: %d" % mesh_edge_count)
            status_bits.append("UV segments rendered: %d" % segment_count)
        status_text = "%s: %s" % (", ".join(status_bits), output_path)
        self._report(status_text)

        info_lines = ["UV Snapshot saved:", output_path]
        if shell_border_width > 0:
            info_lines.append("")
            info_lines.append("Shell border mesh edges: %d" % mesh_edge_count)
            info_lines.append("UV segments rendered: %d" % segment_count)
            info_lines.append(
                "(Seams draw ~2 segments per mesh edge, one per side of "
                "the cut -- a higher segment count than mesh-edge count "
                "is expected.)"
            )
            if debug_png:
                info_lines.append("")
                info_lines.append("Debug (border layer only): %s" % debug_png)
        QtWidgets.QMessageBox.information(
            self, "UV Quick Tools", "\n".join(info_lines)
        )

    def _on_toggle_echo(self, checked):
        try:
            MayaUVCommands.set_command_echo(checked)
        except UVToolError as exc:
            self._report(str(exc), is_error=True)
            return
        self._echo_action.setText(
            "Disable Command Echo" if checked else "Enable Command Echo"
        )
        if checked:
            self._report(
                "Command Echo ON: run the real command in the UV Toolkit / "
                "UV Editor and read its exact syntax from the Script Editor."
            )
        else:
            self._report("Command Echo OFF.")

    def _show_diagnostics_help(self):
        QtWidgets.QMessageBox.information(
            self,
            "UV Quick Tools - Diagnostics",
            "Some UV Toolkit buttons call internal Maya MEL procedures that "
            "are not part of the public command reference.\n\n"
            "To confirm or correct the command used by any button:\n"
            "1. Open Script Editor > History > Echo All Commands (or use "
            "'Enable Command Echo' in this menu).\n"
            "2. Click the equivalent button in Maya's own UV Toolkit panel.\n"
            "3. Read the exact command printed in the Script Editor's "
            "history pane.\n"
            "4. Update the matching method in MayaUVCommands inside "
            "uv_quick_tools.py.\n\n"
            "See the README for the current confidence level (CONFIRMED / "
            "CANDIDATE / FALLBACK) of every button.",
        )

    def _report(self, message, is_error=False):
        self.status_label.setStyleSheet(
            "color: #e05c5c;" if is_error else "color: #7fbf7f;"
        )
        self.status_label.setText(message)
        if is_error:
            cmds.warning("UV Quick Tools: %s" % message)

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------

    def _restore_settings(self):
        geometry = self._settings.value("geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)

        map_size = self._settings.value("mapSize", str(DEFAULT_MAP_SIZE))
        self.map_size_combo.setCurrentText(str(map_size))

        density = self._settings.value("density", DEFAULT_DENSITY)
        try:
            self.density_spin.setValue(float(density))
        except (TypeError, ValueError):
            self.density_spin.setValue(DEFAULT_DENSITY)

        resolution = self._settings.value(
            "snapshot/resolution", str(DEFAULT_SNAPSHOT_RESOLUTION)
        )
        self.snapshot_resolution_combo.setCurrentText(str(resolution))

        line_width = self._settings.value(
            "snapshot/line_width", DEFAULT_SNAPSHOT_LINE_WIDTH
        )
        try:
            self.snapshot_linewidth_spin.setValue(int(line_width))
        except (TypeError, ValueError):
            self.snapshot_linewidth_spin.setValue(DEFAULT_SNAPSHOT_LINE_WIDTH)

        shell_border_width = self._settings.value(
            "snapshot/shell_border_width", DEFAULT_SNAPSHOT_SHELL_BORDER_WIDTH
        )
        try:
            self.snapshot_shell_border_spin.setValue(int(shell_border_width))
        except (TypeError, ValueError):
            self.snapshot_shell_border_spin.setValue(DEFAULT_SNAPSHOT_SHELL_BORDER_WIDTH)

        frame_width = self._settings.value(
            "snapshot/frame_width", DEFAULT_SNAPSHOT_FRAME_WIDTH
        )
        try:
            self.snapshot_frame_spin.setValue(int(frame_width))
        except (TypeError, ValueError):
            self.snapshot_frame_spin.setValue(DEFAULT_SNAPSHOT_FRAME_WIDTH)

        background = self._settings.value(
            "snapshot/background", DEFAULT_SNAPSHOT_BACKGROUND
        )
        if background in UVSnapshotProcessor.BACKGROUND_COLORS:
            self.snapshot_background_combo.setCurrentText(background)

        stored_color = self._settings.value("snapshot/line_color", "")
        if stored_color:
            try:
                parts = [int(p) for p in str(stored_color).split(",")]
                if len(parts) == 3:
                    self._snapshot_line_color = QtGui.QColor(*parts)
            except (TypeError, ValueError):
                pass
        self._update_line_color_swatch()

    def _save_settings(self):
        self._settings.setValue("geometry", self.saveGeometry())
        self._settings.setValue("mapSize", self.map_size_combo.currentText().strip())
        self._settings.setValue("density", self.density_spin.value())

        self._settings.setValue(
            "snapshot/resolution", self.snapshot_resolution_combo.currentText().strip()
        )
        self._settings.setValue(
            "snapshot/line_width", self.snapshot_linewidth_spin.value()
        )
        self._settings.setValue(
            "snapshot/shell_border_width", self.snapshot_shell_border_spin.value()
        )
        self._settings.setValue(
            "snapshot/frame_width", self.snapshot_frame_spin.value()
        )
        self._settings.setValue(
            "snapshot/background", self.snapshot_background_combo.currentText()
        )
        c = self._snapshot_line_color
        self._settings.setValue(
            "snapshot/line_color", "%d,%d,%d" % (c.red(), c.green(), c.blue())
        )
        # snapshot/last_folder is written directly after a successful
        # export (see _on_export_snapshot) rather than here.

    # ------------------------------------------------------------------
    # Qt overrides
    # ------------------------------------------------------------------

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Escape:
            self.close()
            return
        super(UVQuickToolsWindow, self).keyPressEvent(event)

    def closeEvent(self, event):
        # Never touch the selection constraint on close -- only whatever
        # the user explicitly set via the Back-Facing button persists.
        self._save_settings()
        super(UVQuickToolsWindow, self).closeEvent(event)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

_WINDOW = None


def show():
    """Open UV Quick Tools, closing/replacing any previous instance so
    repeated calls (and importlib.reload) never create duplicates."""
    global _WINDOW

    if _WINDOW is not None:
        try:
            if shiboken6 is not None and shiboken6.isValid(_WINDOW):
                _WINDOW.close()
                _WINDOW.deleteLater()
        except Exception:
            pass
        _WINDOW = None

    # Belt-and-suspenders cleanup for stray widgets left behind by a
    # previous session (e.g. before a reload lost the module-level ref).
    main_window = maya_main_window()
    if main_window is not None:
        stray = main_window.findChild(QtWidgets.QWidget, WINDOW_OBJECT_NAME)
        if stray is not None:
            stray.close()
            stray.deleteLater()

    _WINDOW = UVQuickToolsWindow()
    _WINDOW.show()
    _WINDOW.raise_()
    _WINDOW.activateWindow()
    return _WINDOW


if __name__ == "__main__":  # pragma: no cover
    show()
