"""
UV Padding Fullscreen Overlay for Autodesk Maya 2026 (PySide6 / PySide2).

Companion to `maya_uv_padding_viewer.py` - that file is left untouched and
still works. This one replaces the old live-overlay strategy entirely.

SUPPORTED SCENARIO (the only one)
----------------------------------------------------------------------
  1. UV Editor is open as a SEPARATE FLOATING window.
  2. That window is maximized / fullscreen.
  3. Exactly one UV Editor.
  4. User enables "Fullscreen Padding Overlay".
  5. Overlay draws on top of that window.
  6. User keeps selecting and moving UVs underneath it (click-through).
  7. Overlay follows zoom and pan.
  8. User switches the overlay off when done.

Docked UV Editors, several UV Editors, and arbitrary window sizes are
explicitly out of scope.

WHAT THIS DELIBERATELY DOES NOT DO
----------------------------------------------------------------------
The previous approach tried to find Maya's internal UV canvas widget and
read/track it. On Maya 2026 that widget has no QGraphicsView and no
QOpenGLWidget, and whatever plain QWidget the heuristic did find turned
out to be transient - destroyed and recreated roughly every second, which
produced an endless find/attach/die/re-find cycle. So this file does NOT:

  - search for "the largest unnamed QWidget";
  - keep a reference to any internal canvas widget;
  - install an event filter on a transient canvas widget;
  - poll findChildren() over the panel's internals;
  - require a QGraphicsView;
  - use the old live / tracked / fixed tri-state;
  - rescan and re-install event filters every few seconds.

Instead:

  - The one and only widget lookup is the public control
    `MQtUtil.findControl("polyTexturePlacementPanel1")`, immediately
    resolved to its TOP-LEVEL window with `.window()`. Only that window is
    kept (validated with shiboken.isValid, re-resolved if Maya replaces
    it). Top-level windows are stable; internal canvases are not.
  - Input is observed through a SINGLE event filter installed on
    `QApplication.instance()`. It sees every Qt event in Maya but acts
    only when the UV Editor window is active and the cursor is inside it,
    and it NEVER consumes anything (`return False`), so selection,
    dragging and navigation keep working normally.
  - The UV 0..1 rectangle is established by explicit two-point user
    calibration, not by guessing chrome heights.

SAFETY CONSTRAINTS CARRIED OVER (unchanged)
----------------------------------------------------------------------
  - No QPainterPath.united / intersected / simplified anywhere.
  - No QPainterPathStroker over thousands of faces.
  - No image sized to the texture resolution; paint surfaces are sized to
    on-screen widgets only.
  - No textureWindow(..., loadImage=...); nothing is ever written into
    Maya's UV Editor.
  - UVs and materials are never modified - reads are MFnMesh getUVs /
    getAssignedUVs / getUvShellsIds only.
  - No Maya API calls from worker threads; extraction is chunked on the
    main thread via QTimer.singleShot(0, ...) and is cancellable.
  - Every event filter, timer and callback is removed by close_ui(), and
    stale ones from a previous module reload are purged on startup.
----------------------------------------------------------------------
"""

from __future__ import annotations

import math
import sys
import time
import traceback

import maya.api.OpenMaya as om
import maya.cmds as cmds
import maya.OpenMayaUI as omui

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance, isValid as _shiboken_is_valid
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance, isValid as _shiboken_is_valid

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin


MODULE_TAG = "UV Padding Fullscreen"
WINDOW_OBJECT = "uvPaddingFullscreenWindow"
WINDOW_TITLE = "UV Padding Fullscreen Overlay"
OVERLAY_OBJECT = "uvPaddingFullscreenOverlay"
FILTER_OBJECT = "uvPaddingFullscreenGlobalFilter"
UV_PANEL_NAME = "polyTexturePlacementPanel1"

SETTINGS_ORG = "UVPaddingFullscreen"
SETTINGS_APP = "Maya2026"

MIN_RESOLUTION = 64
MAX_RESOLUTION = 8192

# Sync states (replaces the old live / tracked / fixed tri-state).
STATE_INACTIVE = "INACTIVE"
STATE_NEEDS_CALIBRATION = "NEEDS CALIBRATION"
STATE_CALIBRATED = "CALIBRATED"
STATE_TRACKING = "TRACKING"
STATE_NEEDS_RESYNC = "NEEDS RESYNC"

MSG_NOT_FLOATING = (
    "Open UV Editor as a floating maximized window before enabling "
    "Fullscreen Overlay."
)


# ----------------------------------------------------------------------
# Qt enum compatibility (PySide2 flat vs PySide6 scoped)
# ----------------------------------------------------------------------

def _qt_enum(owner, group_name, value_name):
    """Support both the flattened PySide2 enum layout and the scoped
    PySide6 layout without guessing which one is active."""
    value = getattr(owner, value_name, None)
    if value is not None:
        return value
    return getattr(getattr(owner, group_name), value_name)


_ANTIALIASING = _qt_enum(QtGui.QPainter, "RenderHint", "Antialiasing")
_ROUND_CAP = _qt_enum(QtCore.Qt, "PenCapStyle", "RoundCap")
_ROUND_JOIN = _qt_enum(QtCore.Qt, "PenJoinStyle", "RoundJoin")
_NO_PEN = _qt_enum(QtCore.Qt, "PenStyle", "NoPen")
_NO_BRUSH = _qt_enum(QtCore.Qt, "BrushStyle", "NoBrush")
_DASH_LINE = _qt_enum(QtCore.Qt, "PenStyle", "DashLine")
_ALIGN_CENTER = _qt_enum(QtCore.Qt, "AlignmentFlag", "AlignCenter")
_VERTICAL = _qt_enum(QtCore.Qt, "Orientation", "Vertical")
_HORIZONTAL = _qt_enum(QtCore.Qt, "Orientation", "Horizontal")
_FRAMELESS = _qt_enum(QtCore.Qt, "WindowType", "FramelessWindowHint")
_TOOL_WINDOW = _qt_enum(QtCore.Qt, "WindowType", "Tool")
_STAYS_ON_TOP = _qt_enum(QtCore.Qt, "WindowType", "WindowStaysOnTopHint")
_WA_TRANSLUCENT = _qt_enum(QtCore.Qt, "WidgetAttribute", "WA_TranslucentBackground")
_WA_SHOW_NO_ACTIVATE = _qt_enum(QtCore.Qt, "WidgetAttribute", "WA_ShowWithoutActivating")
_WA_TRANSPARENT_MOUSE = _qt_enum(QtCore.Qt, "WidgetAttribute", "WA_TransparentForMouseEvents")
try:
    _NO_FOCUS = _qt_enum(QtCore.Qt, "WindowType", "WindowDoesNotAcceptFocus")
except Exception:  # very old Qt
    _NO_FOCUS = None
_TRANSPARENT_COLOR = _qt_enum(QtCore.Qt, "GlobalColor", "transparent")
_COMPOSITION_SOURCE = _qt_enum(QtGui.QPainter, "CompositionMode", "CompositionMode_Source")
_COMPOSITION_SOURCE_OVER = _qt_enum(
    QtGui.QPainter, "CompositionMode", "CompositionMode_SourceOver")

_EV_WHEEL = _qt_enum(QtCore.QEvent, "Type", "Wheel")
_EV_MOUSE_PRESS = _qt_enum(QtCore.QEvent, "Type", "MouseButtonPress")
_EV_MOUSE_RELEASE = _qt_enum(QtCore.QEvent, "Type", "MouseButtonRelease")
_EV_MOUSE_MOVE = _qt_enum(QtCore.QEvent, "Type", "MouseMove")
_EV_KEY_PRESS = _qt_enum(QtCore.QEvent, "Type", "KeyPress")
_EV_RESIZE = _qt_enum(QtCore.QEvent, "Type", "Resize")
_EV_MOVE = _qt_enum(QtCore.QEvent, "Type", "Move")
_EV_CLOSE = _qt_enum(QtCore.QEvent, "Type", "Close")
_EV_WINDOW_STATE = _qt_enum(QtCore.QEvent, "Type", "WindowStateChange")

_BTN_LEFT = _qt_enum(QtCore.Qt, "MouseButton", "LeftButton")
_BTN_MIDDLE = _qt_enum(QtCore.Qt, "MouseButton", "MiddleButton")
_BTN_RIGHT = _qt_enum(QtCore.Qt, "MouseButton", "RightButton")
_MOD_ALT = _qt_enum(QtCore.Qt, "KeyboardModifier", "AltModifier")
_MOD_CTRL = _qt_enum(QtCore.Qt, "KeyboardModifier", "ControlModifier")
_MOD_SHIFT = _qt_enum(QtCore.Qt, "KeyboardModifier", "ShiftModifier")
_KEY_A = _qt_enum(QtCore.Qt, "Key", "Key_A")
_KEY_F = _qt_enum(QtCore.Qt, "Key", "Key_F")
_KEY_ESCAPE = _qt_enum(QtCore.Qt, "Key", "Key_Escape")

# Event types the global filter reacts to at all. Checked first so the
# filter costs almost nothing for the flood of other Qt events.
_INTERESTING_EVENTS = frozenset((
    _EV_WHEEL, _EV_MOUSE_PRESS, _EV_MOUSE_RELEASE, _EV_MOUSE_MOVE,
    _EV_KEY_PRESS, _EV_RESIZE, _EV_MOVE, _EV_CLOSE, _EV_WINDOW_STATE,
))

# Widget classes whose events must never be interpreted as UV navigation
# (checked statelessly on the event's receiver - nothing is cached).
_UI_CHROME_CLASSES = (
    QtWidgets.QAbstractButton, QtWidgets.QComboBox, QtWidgets.QMenu,
    QtWidgets.QMenuBar, QtWidgets.QToolBar, QtWidgets.QLineEdit,
    QtWidgets.QAbstractSpinBox, QtWidgets.QSlider, QtWidgets.QScrollBar,
    QtWidgets.QTabBar,
)


# ----------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------

def _widget_alive(widget):
    """True only if the underlying C++ object still exists."""
    if widget is None:
        return False
    try:
        return bool(_shiboken_is_valid(widget))
    except Exception:
        return False


def _log_module(message):
    try:
        om.MGlobal.displayWarning("{}: {}".format(MODULE_TAG, message))
    except Exception:
        pass


def _event_global_pos(event):
    """Global cursor position of a mouse/wheel event as QPointF, across
    the PySide2 (globalPos) / PySide6 (globalPosition) API split."""
    getter = getattr(event, "globalPosition", None)
    if getter is not None:
        try:
            return QtCore.QPointF(getter())
        except Exception:
            pass
    getter = getattr(event, "globalPos", None)
    if getter is not None:
        try:
            return QtCore.QPointF(getter())
        except Exception:
            pass
    try:
        return QtCore.QPointF(QtGui.QCursor.pos())
    except Exception:
        return None


def _selected_mesh_shapes():
    """Unique non-intermediate mesh shapes from the selection. Handles
    whole objects and UV/vertex/face component selections alike."""
    raw = cmds.ls(selection=True, long=True, objectsOnly=True) or []
    result = []
    for node in raw:
        if not cmds.objExists(node):
            continue
        if cmds.nodeType(node) == "mesh":
            shapes = [node]
        else:
            shapes = cmds.listRelatives(
                node, shapes=True, noIntermediate=True, fullPath=True, type="mesh"
            ) or []
        for shape in shapes:
            if shape not in result:
                result.append(shape)
    return result


def _maya_main_window():
    try:
        ptr = omui.MQtUtil.mainWindow()
        if ptr is None:
            return None
        return wrapInstance(int(ptr), QtWidgets.QWidget)
    except Exception:
        return None


def _uv_editor_window():
    """The ONLY widget lookup this module performs.

    Resolves the public UV Editor control by name and immediately returns
    its TOP-LEVEL window. No search through the panel's internals, no
    caching of anything below the window level.

    Returns (window, error_message). `window` is None when unusable.
    """
    ptr = None
    try:
        ptr = omui.MQtUtil.findControl(UV_PANEL_NAME)
    except Exception:
        ptr = None
    if ptr is None:
        return None, "UV Editor not found. Open Windows > UV Editor first."

    try:
        control = wrapInstance(int(ptr), QtWidgets.QWidget)
    except Exception:
        return None, "Could not access the UV Editor control."

    if not _widget_alive(control):
        return None, "UV Editor control is no longer valid."

    try:
        window = control.window()
    except Exception:
        return None, "Could not resolve the UV Editor's top-level window."

    if window is None or not _widget_alive(window):
        return None, "UV Editor has no usable top-level window."

    main_window = _maya_main_window()
    if main_window is not None and window is main_window:
        # Docked inside Maya's main window - out of scope by design.
        return None, MSG_NOT_FLOATING

    return window, None


def _window_is_maximized(window):
    """Maximized / fullscreen check that also accepts a window manually
    sized to (nearly) fill its screen, which behaves identically for our
    purposes."""
    try:
        if window.isMaximized() or window.isFullScreen():
            return True
        geo = window.geometry()
        screen = _screen_for_window(window)
        if screen is None:
            return False
        avail = screen.availableGeometry()
        return (
            geo.width() >= avail.width() * 0.92
            and geo.height() >= avail.height() * 0.88
        )
    except Exception:
        return False


def _screen_for_window(window):
    try:
        handle = window.windowHandle()
        if handle is not None and handle.screen() is not None:
            return handle.screen()
    except Exception:
        pass
    try:
        return QtGui.QGuiApplication.screenAt(window.geometry().center())
    except Exception:
        pass
    try:
        return QtGui.QGuiApplication.primaryScreen()
    except Exception:
        return None


def _screen_index(screen):
    try:
        screens = QtGui.QGuiApplication.screens()
        for index, candidate in enumerate(screens):
            if candidate is screen:
                return index
    except Exception:
        pass
    return 0


# ----------------------------------------------------------------------
# UV extraction (ported unchanged in behavior from maya_uv_padding_viewer)
# ----------------------------------------------------------------------

class UVExtractionError(RuntimeError):
    pass


class _ShellData(object):
    """One UV shell as raw (u, v) float tuples - no Qt types, so it is
    cheap to keep and re-render at any zoom without touching Maya."""

    __slots__ = ("faces", "edge_counts", "boundary")

    def __init__(self):
        self.faces = []
        self.edge_counts = {}
        self.boundary = []


class UVExtractionJob(QtCore.QObject):
    """Chunked, cancellable, main-thread-only UV reader.

    Identical strategy to the original viewer: read-only MFnMesh calls,
    2500 faces per tick scheduled with QTimer.singleShot(0, ...), a hard
    face cap that aborts cleanly. Maya's API is never touched from a
    worker thread.
    """

    progress = QtCore.Signal(int, int, str)
    finished = QtCore.Signal(list, dict)
    failed = QtCore.Signal(str)
    cancelled = QtCore.Signal()

    CHUNK_SIZE = 2500
    HARD_FACE_CAP = 250000

    def __init__(self, shapes, parent=None):
        super(UVExtractionJob, self).__init__(parent)
        self._shapes = list(shapes)
        self._shape_index = 0
        self._cancel_requested = False
        self._started = False

        self._shells = []
        self._total_faces_estimate = 0
        self._faces_done = 0

        self._u = None
        self._v = None
        self._uv_counts = None
        self._uv_ids = None
        self._shell_ids = None
        self._cursor = 0
        self._face_index = 0
        self._local_to_global = {}

        self._t_start = None

    def cancel(self):
        self._cancel_requested = True

    def start(self):
        if self._started:
            return
        self._started = True
        self._t_start = time.time()
        try:
            self._total_faces_estimate = self._estimate_total_faces()
        except Exception:
            self._total_faces_estimate = 0
        QtCore.QTimer.singleShot(0, self._advance)

    def _estimate_total_faces(self):
        total = 0
        for shape in self._shapes:
            try:
                total += cmds.polyEvaluate(shape, face=True) or 0
            except Exception:
                pass
        return total

    def _open_next_shape(self):
        while self._shape_index < len(self._shapes):
            shape = self._shapes[self._shape_index]
            self._shape_index += 1
            try:
                sel = om.MSelectionList()
                sel.add(shape)
                dag = sel.getDagPath(0)
                fn_mesh = om.MFnMesh(dag)
                uv_set = fn_mesh.currentUVSetName()
                if not uv_set or fn_mesh.numUVs(uv_set) == 0:
                    self.progress.emit(
                        self._faces_done, self._total_faces_estimate,
                        "Skipping {} - no UVs on current UV set".format(shape),
                    )
                    continue

                self._u, self._v = fn_mesh.getUVs(uv_set)
                self._uv_counts, self._uv_ids = fn_mesh.getAssignedUVs(uv_set)
                _, self._shell_ids = fn_mesh.getUvShellsIds(uv_set)
                self._cursor = 0
                self._face_index = 0
                self._local_to_global = {}
                self.progress.emit(
                    self._faces_done, self._total_faces_estimate,
                    "Reading {} ({} faces, UV set '{}')".format(
                        shape, len(self._uv_counts), uv_set),
                )
                return True
            except Exception:
                self.progress.emit(
                    self._faces_done, self._total_faces_estimate,
                    "Failed to read {}: {}".format(
                        shape, traceback.format_exc(limit=1)),
                )
                continue
        return False

    def _finalize_shape_boundaries(self):
        for shell in self._shells:
            if shell.edge_counts:
                for count, line in shell.edge_counts.values():
                    if count == 1:
                        shell.boundary.append(line)
                shell.edge_counts.clear()

    def _advance(self):
        if self._cancel_requested:
            self.cancelled.emit()
            return

        try:
            if self._uv_counts is None:
                if not self._open_next_shape():
                    self._finish()
                    return

            processed_this_tick = 0
            uv_counts = self._uv_counts
            uv_ids = self._uv_ids
            u_vals = self._u
            v_vals = self._v
            shell_ids = self._shell_ids
            n_faces = len(uv_counts)

            while self._face_index < n_faces and processed_this_tick < self.CHUNK_SIZE:
                count = int(uv_counts[self._face_index])
                self._face_index += 1

                if count < 3:
                    self._cursor += max(count, 0)
                    continue

                face_ids = [int(uv_ids[self._cursor + i]) for i in range(count)]
                self._cursor += count

                local_shell = int(shell_ids[face_ids[0]])
                global_index = self._local_to_global.get(local_shell)
                if global_index is None:
                    global_index = len(self._shells)
                    self._shells.append(_ShellData())
                    self._local_to_global[local_shell] = global_index
                shell = self._shells[global_index]

                shell.faces.append([(u_vals[i], v_vals[i]) for i in face_ids])

                for i in range(count):
                    a = face_ids[i]
                    b = face_ids[(i + 1) % count]
                    key = (a, b) if a < b else (b, a)
                    entry = shell.edge_counts.get(key)
                    if entry is None:
                        shell.edge_counts[key] = [
                            1, ((u_vals[a], v_vals[a]), (u_vals[b], v_vals[b]))]
                    else:
                        entry[0] += 1

                self._faces_done += 1
                processed_this_tick += 1

                if self._faces_done > self.HARD_FACE_CAP:
                    raise UVExtractionError(
                        "Face count exceeded the safety limit of {}. "
                        "Select fewer meshes / UVs and try again.".format(
                            self.HARD_FACE_CAP))

            if self._face_index >= n_faces:
                self._finalize_shape_boundaries()
                self._uv_counts = None

            self.progress.emit(
                self._faces_done, self._total_faces_estimate,
                "Processed {} faces".format(self._faces_done),
            )

            if self._cancel_requested:
                self.cancelled.emit()
                return

            QtCore.QTimer.singleShot(0, self._advance)

        except Exception as error:
            self.failed.emit("{}\n{}".format(error, traceback.format_exc()))

    def _finish(self):
        elapsed = time.time() - self._t_start if self._t_start else 0.0
        self.finished.emit(self._shells, {
            "shapes": len(self._shapes),
            "shells": len(self._shells),
            "faces": self._faces_done,
            "elapsed": elapsed,
        })


# ----------------------------------------------------------------------
# Rendering (padding math unchanged: P px at resolution R == P/R in UV)
# ----------------------------------------------------------------------

def _draw_boundary(painter, shell, to_screen):
    lines = [QtCore.QLineF(to_screen(*a), to_screen(*b)) for (a, b) in shell.boundary]
    batch = 4096
    for start in range(0, len(lines), batch):
        painter.drawLines(lines[start:start + batch])


def _margin_band_rects(tile_rect, margin_px_x, margin_px_y):
    """The unsafe tile-margin band as four plain rectangles.

    Four explicit rects instead of a boolean subtraction: no QPainterPath
    operations, no composition tricks, and only 4 primitives regardless of
    face count."""
    if margin_px_x <= 0 or margin_px_y <= 0:
        return []
    r = tile_rect
    if r.width() <= margin_px_x * 2 or r.height() <= margin_px_y * 2:
        return [QtCore.QRectF(r)]
    return [
        QtCore.QRectF(r.left(), r.top(), r.width(), margin_px_y),
        QtCore.QRectF(r.left(), r.bottom() - margin_px_y, r.width(), margin_px_y),
        QtCore.QRectF(r.left(), r.top() + margin_px_y,
                      margin_px_x, r.height() - margin_px_y * 2),
        QtCore.QRectF(r.right() - margin_px_x, r.top() + margin_px_y,
                      margin_px_x, r.height() - margin_px_y * 2),
    ]


def render_uv_overlay(painter, shells, to_screen, style, log=None):
    """Shared drawing routine for the overlay and the fallback viewer.

    Padding maths (unchanged from the original viewer):
      gap_uv    = shell_gap_px / texture_resolution
      margin_uv = tile_margin_px / texture_resolution
    The padding zone is a stroke of width `gap_uv * pixels_per_uv` centred
    on each shell boundary, so it extends gap/2 outwards - two shells
    closer than the full gap have visibly touching orange zones.

    `style` keys: pixels_per_uv, shell_gap, tile_margin, resolution,
    tile_u, tile_v, show_fill, padding_only, fill_alpha, padding_alpha,
    max_faces_for_fill, fast (skip expensive passes during navigation).
    """
    log = log or (lambda msg: None)

    ppu = float(style.get("pixels_per_uv", 1.0))
    resolution = max(int(style.get("resolution", 2048)), 1)
    shell_gap = max(int(style.get("shell_gap", 0)), 0)
    tile_margin = max(int(style.get("tile_margin", 0)), 0)
    tile_u = int(style.get("tile_u", 0))
    tile_v = int(style.get("tile_v", 0))
    padding_only = bool(style.get("padding_only", False))
    show_fill = bool(style.get("show_fill", True)) and not padding_only
    fast = bool(style.get("fast", False))
    fill_alpha = int(style.get("fill_alpha", 235))
    padding_alpha = int(style.get("padding_alpha", 200))
    max_faces_for_fill = int(style.get("max_faces_for_fill", 120000))

    padding_color = QtGui.QColor(230, 138, 36, padding_alpha)
    shell_color = QtGui.QColor(24, 111, 173, fill_alpha)
    violation_color = QtGui.QColor(235, 65, 52, min(255, padding_alpha + 40))

    gap_uv = shell_gap / float(resolution)
    margin_uv = tile_margin / float(resolution)

    # --- tile margin band -------------------------------------------
    corner_a = to_screen(tile_u, tile_v)
    corner_b = to_screen(tile_u + 1, tile_v + 1)
    tile_rect = QtCore.QRectF(corner_a, corner_b).normalized()
    margin_px = margin_uv * ppu
    bands = _margin_band_rects(tile_rect, margin_px, margin_px)

    painter.setPen(_NO_PEN)
    painter.setBrush(padding_color)
    for band in bands:
        painter.drawRect(band)

    # --- padding zone around every shell boundary --------------------
    if gap_uv > 0.0 and shells:
        pen = QtGui.QPen(padding_color)
        pen.setWidthF(max(gap_uv * ppu, 0.75))
        pen.setCapStyle(_ROUND_CAP)
        pen.setJoinStyle(_ROUND_JOIN)
        painter.setPen(pen)
        painter.setBrush(_NO_BRUSH)
        for shell in shells:
            _draw_boundary(painter, shell, to_screen)

    total_faces = sum(len(s.faces) for s in shells)
    can_fill = show_fill and not fast and total_faces <= max_faces_for_fill
    if show_fill and not fast and total_faces > max_faces_for_fill:
        log("Face count {} exceeds the fill limit ({}); outlines only.".format(
            total_faces, max_faces_for_fill))

    # --- shell fill ---------------------------------------------------
    if can_fill:
        painter.setPen(_NO_PEN)
        painter.setBrush(shell_color)
        for shell in shells:
            for face in shell.faces:
                painter.drawPolygon(
                    QtGui.QPolygonF([to_screen(u, v) for (u, v) in face]))

    # --- red: whatever intrudes into the unsafe tile margin -----------
    if bands and shells and not fast:
        region = QtGui.QRegion()
        for band in bands:
            region = region.united(QtGui.QRegion(band.toRect()))
        painter.setClipRegion(region)
        if can_fill:
            painter.setPen(_NO_PEN)
            painter.setBrush(violation_color)
            for shell in shells:
                for face in shell.faces:
                    painter.drawPolygon(
                        QtGui.QPolygonF([to_screen(u, v) for (u, v) in face]))
        elif gap_uv > 0.0:
            pen = QtGui.QPen(violation_color)
            pen.setWidthF(max(gap_uv * ppu, 0.75))
            pen.setCapStyle(_ROUND_CAP)
            pen.setJoinStyle(_ROUND_JOIN)
            painter.setPen(pen)
            painter.setBrush(_NO_BRUSH)
            for shell in shells:
                _draw_boundary(painter, shell, to_screen)
        painter.setClipping(False)

    # --- white outlines + safe tile boundary --------------------------
    # Skipped entirely in Padding Only mode so Maya's own UVs stay clean.
    if not padding_only:
        outline_pen = QtGui.QPen(QtGui.QColor(242, 248, 255, 235))
        outline_pen.setWidth(1)
        outline_pen.setCosmetic(True)
        painter.setPen(outline_pen)
        painter.setBrush(_NO_BRUSH)
        for shell in shells:
            _draw_boundary(painter, shell, to_screen)

        safe_rect = tile_rect.adjusted(margin_px, margin_px, -margin_px, -margin_px)
        if safe_rect.width() > 0 and safe_rect.height() > 0:
            safe_pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 210))
            safe_pen.setWidth(2)
            safe_pen.setStyle(_DASH_LINE)
            painter.setPen(safe_pen)
            painter.setBrush(_NO_BRUSH)
            painter.drawRect(safe_rect)

    return total_faces, can_fill


# ----------------------------------------------------------------------
# Calibration
# ----------------------------------------------------------------------

# ----------------------------------------------------------------------
# Padding audit - numeric check of an already packed layout
# ----------------------------------------------------------------------

def _point_seg_distance(px, py, ax, ay, bx, by):
    """Shortest distance from point p to segment ab."""
    dx = bx - ax
    dy = by - ay
    denom = dx * dx + dy * dy
    if denom <= 1e-20:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / denom
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _seg_seg_distance(a, b, c, d):
    """Shortest distance between segments ab and cd (0 if they cross).

    Exact, not bounding-box: two round shells can have far-apart boxes
    touching while the shells themselves are fine, and vice versa."""
    ax, ay = a
    bx, by = b
    cx, cy = c
    dx_, dy_ = d

    r_x, r_y = bx - ax, by - ay
    s_x, s_y = dx_ - cx, dy_ - cy
    denom = r_x * s_y - r_y * s_x
    if abs(denom) > 1e-20:
        t = ((cx - ax) * s_y - (cy - ay) * s_x) / denom
        u = ((cx - ax) * r_y - (cy - ay) * r_x) / denom
        if 0.0 <= t <= 1.0 and 0.0 <= u <= 1.0:
            return 0.0  # they intersect

    return min(
        _point_seg_distance(ax, ay, cx, cy, dx_, dy_),
        _point_seg_distance(bx, by, cx, cy, dx_, dy_),
        _point_seg_distance(cx, cy, ax, ay, bx, by),
        _point_seg_distance(dx_, dy_, ax, ay, bx, by),
    )


def _shell_bbox(shell):
    xs_min = ys_min = float("inf")
    xs_max = ys_max = float("-inf")
    for (a, b) in shell.boundary:
        for (x, y) in (a, b):
            if x < xs_min:
                xs_min = x
            if x > xs_max:
                xs_max = x
            if y < ys_min:
                ys_min = y
            if y > ys_max:
                ys_max = y
    if xs_min > xs_max:
        return None
    return (xs_min, ys_min, xs_max, ys_max)


class AuditResult(object):
    __slots__ = ("resolution", "gap_px", "margin_px", "tile_u", "tile_v",
                 "shell_count", "edge_count", "border_hits", "pair_hits",
                 "elapsed", "truncated")

    def __init__(self):
        self.resolution = 512
        self.gap_px = 0
        self.margin_px = 0
        self.tile_u = 0
        self.tile_v = 0
        self.shell_count = 0
        self.edge_count = 0
        self.border_hits = []   # (shell_index, distance_px, (u, v))
        self.pair_hits = []     # (shell_a, shell_b, distance_px, (u, v))
        self.elapsed = 0.0
        self.truncated = False


MAX_AUDIT_EDGES = 400000
MAX_AUDIT_GRID = 512


def audit_padding(shells, resolution, gap_px, margin_px, tile_u=0, tile_v=0,
                  log=None):
    """Measure the real clearances of an already packed layout.

    For every shell: its smallest distance to the tile border, and its
    smallest distance to every other shell - reported in pixels at
    `resolution`. This is the whole point of the tool: a layout packed for
    4K can be perfectly fine there and still collapse at 512, because the
    same UV gap is worth eight times fewer pixels.

    Shell-to-shell uses a uniform grid over the boundary EDGES, so no
    shell is ever compared with every other shell: an edge is only tested
    against edges sharing one of its grid cells. Cell size is the required
    gap (clamped so the grid can never exceed MAX_AUDIT_GRID per axis), so
    any pair closer than the gap is guaranteed to share a cell.
    """
    log = log or (lambda msg: None)
    t0 = time.time()

    result = AuditResult()
    result.resolution = max(int(resolution), 1)
    result.gap_px = max(int(gap_px), 0)
    result.margin_px = max(int(margin_px), 0)
    result.tile_u = int(tile_u)
    result.tile_v = int(tile_v)
    result.shell_count = len(shells)

    gap_uv = result.gap_px / float(result.resolution)
    margin_uv = result.margin_px / float(result.resolution)

    # ---- tile border clearance ------------------------------------
    for index, shell in enumerate(shells):
        worst = None
        worst_point = None
        for (a, b) in shell.boundary:
            for (u, v) in (a, b):
                du = u - result.tile_u
                dv = v - result.tile_v
                # Signed: negative means the point is outside the tile.
                clearance = min(du, 1.0 - du, dv, 1.0 - dv)
                if worst is None or clearance < worst:
                    worst = clearance
                    worst_point = (u, v)
        if worst is not None and worst < margin_uv:
            result.border_hits.append(
                (index, worst * result.resolution, worst_point))

    # ---- shell-to-shell clearance ---------------------------------
    edges = []  # (shell_index, a, b)
    for index, shell in enumerate(shells):
        for (a, b) in shell.boundary:
            edges.append((index, a, b))
    result.edge_count = len(edges)

    if len(edges) > MAX_AUDIT_EDGES:
        result.truncated = True
        log("Boundary edge count {} exceeds the audit limit {}; "
            "shell-to-shell check skipped.".format(len(edges), MAX_AUDIT_EDGES))
    elif gap_uv > 0.0 and len(shells) > 1:
        # Grid over the whole layout, cell = required gap (clamped).
        min_u = min(min(a[0], b[0]) for (_, a, b) in edges)
        max_u = max(max(a[0], b[0]) for (_, a, b) in edges)
        min_v = min(min(a[1], b[1]) for (_, a, b) in edges)
        max_v = max(max(a[1], b[1]) for (_, a, b) in edges)
        span = max(max_u - min_u, max_v - min_v, 1e-6)
        cell = max(gap_uv, span / MAX_AUDIT_GRID)

        buckets = {}
        for edge_index, (shell_index, a, b) in enumerate(edges):
            lo_x = int(math.floor((min(a[0], b[0]) - gap_uv - min_u) / cell))
            hi_x = int(math.floor((max(a[0], b[0]) + gap_uv - min_u) / cell))
            lo_y = int(math.floor((min(a[1], b[1]) - gap_uv - min_v) / cell))
            hi_y = int(math.floor((max(a[1], b[1]) + gap_uv - min_v) / cell))
            for cx in range(lo_x, hi_x + 1):
                for cy in range(lo_y, hi_y + 1):
                    buckets.setdefault((cx, cy), []).append(edge_index)

        best = {}  # (shell_a, shell_b) -> (distance_uv, point)
        tested = set()
        for bucket in buckets.values():
            count = len(bucket)
            if count < 2:
                continue
            for i in range(count):
                ei = bucket[i]
                si, ai, bi = edges[ei]
                for j in range(i + 1, count):
                    ej = bucket[j]
                    sj, aj, bj = edges[ej]
                    if si == sj:
                        continue
                    key = (ei, ej)
                    if key in tested:
                        continue
                    tested.add(key)
                    dist = _seg_seg_distance(ai, bi, aj, bj)
                    if dist >= gap_uv:
                        continue
                    pair = (si, sj) if si < sj else (sj, si)
                    previous = best.get(pair)
                    if previous is None or dist < previous[0]:
                        mid = ((ai[0] + bi[0] + aj[0] + bj[0]) * 0.25,
                               (ai[1] + bi[1] + aj[1] + bj[1]) * 0.25)
                        best[pair] = (dist, mid)

        for (sa, sb), (dist, point) in best.items():
            result.pair_hits.append(
                (sa, sb, dist * result.resolution, point))

    result.border_hits.sort(key=lambda item: item[1])
    result.pair_hits.sort(key=lambda item: item[2])
    result.elapsed = time.time() - t0
    return result


def write_audit_png(shells, result, path, log=None):
    """Write the check map.

    Creating an image at the CHECK resolution is fine and is the point
    here: it is small (512 by default, hard-capped), it is written to disk
    as a normal file, and it is never pushed into Maya's UV Editor - the
    unsupported `textureWindow(..., loadImage=...)` path that used to
    crash Maya is not used anywhere. Load it yourself via
    Image > Load Image if you want it as a UV Editor background.
    """
    log = log or (lambda msg: None)
    size = max(64, min(int(result.resolution), 2048))

    image = QtGui.QImage(size, size, _qt_enum(QtGui.QImage, "Format", "Format_ARGB32"))
    image.fill(QtGui.QColor(12, 12, 16))

    painter = QtGui.QPainter(image)
    try:
        painter.setRenderHint(_ANTIALIASING, False)
        scale = float(size)
        tile_u, tile_v = result.tile_u, result.tile_v

        def to_px(u, v):
            return QtCore.QPointF((u - tile_u) * scale,
                                  (1.0 - (v - tile_v)) * scale)

        gap_uv = result.gap_px / float(result.resolution)
        margin_px = result.margin_px

        # Unsafe tile margin band.
        if margin_px > 0:
            band = QtGui.QColor(230, 138, 36, 90)
            painter.setPen(_NO_PEN)
            painter.setBrush(band)
            painter.drawRect(QtCore.QRectF(0, 0, size, margin_px))
            painter.drawRect(QtCore.QRectF(0, size - margin_px, size, margin_px))
            painter.drawRect(QtCore.QRectF(0, margin_px, margin_px, size - margin_px * 2))
            painter.drawRect(QtCore.QRectF(size - margin_px, margin_px,
                                           margin_px, size - margin_px * 2))

        # Required gap zone around every shell.
        if gap_uv > 0.0:
            pen = QtGui.QPen(QtGui.QColor(230, 138, 36, 120))
            pen.setWidthF(max(gap_uv * scale, 1.0))
            pen.setCapStyle(_ROUND_CAP)
            pen.setJoinStyle(_ROUND_JOIN)
            painter.setPen(pen)
            painter.setBrush(_NO_BRUSH)
            for shell in shells:
                _draw_boundary(painter, shell, to_px)

        # Shell bodies.
        painter.setPen(_NO_PEN)
        painter.setBrush(QtGui.QColor(38, 96, 150, 255))
        for shell in shells:
            for face in shell.faces:
                painter.drawPolygon(
                    QtGui.QPolygonF([to_px(u, v) for (u, v) in face]))

        # Shell outlines.
        outline = QtGui.QPen(QtGui.QColor(235, 242, 250, 255))
        outline.setWidth(1)
        outline.setCosmetic(True)
        painter.setPen(outline)
        painter.setBrush(_NO_BRUSH)
        for shell in shells:
            _draw_boundary(painter, shell, to_px)

        # Violations: ring + crosshair so they are findable at a glance.
        marker = QtGui.QPen(QtGui.QColor(240, 60, 45, 255))
        marker.setWidth(1)
        marker.setCosmetic(True)
        painter.setPen(marker)
        painter.setBrush(_NO_BRUSH)
        radius = max(size / 64.0, 4.0)
        for (_i, _d, point) in result.border_hits:
            centre = to_px(*point)
            painter.drawEllipse(centre, radius, radius)
            painter.drawLine(QtCore.QPointF(centre.x() - radius * 1.6, centre.y()),
                             QtCore.QPointF(centre.x() + radius * 1.6, centre.y()))
            painter.drawLine(QtCore.QPointF(centre.x(), centre.y() - radius * 1.6),
                             QtCore.QPointF(centre.x(), centre.y() + radius * 1.6))
        for (_a, _b, _d, point) in result.pair_hits:
            centre = to_px(*point)
            painter.drawEllipse(centre, radius, radius)
            painter.drawLine(
                QtCore.QPointF(centre.x() - radius, centre.y() - radius),
                QtCore.QPointF(centre.x() + radius, centre.y() + radius))
            painter.drawLine(
                QtCore.QPointF(centre.x() - radius, centre.y() + radius),
                QtCore.QPointF(centre.x() + radius, centre.y() - radius))
    finally:
        painter.end()

    if not image.save(path, "PNG"):
        raise RuntimeError("Could not write {}".format(path))
    return path


class Calibration(object):
    """Screen mapping for UV space, derived from two user clicks.

    origin  - global screen position of UV (0, 0)
    scale   - screen pixels per 1.0 UV unit (uniform; never separate X/Y,
              so circles stay circles)
    v_up    - True when V increases upwards on screen (Maya's default)
    """

    __slots__ = ("origin_x", "origin_y", "scale", "v_up")

    def __init__(self, origin_x=0.0, origin_y=0.0, scale=1.0, v_up=True):
        self.origin_x = float(origin_x)
        self.origin_y = float(origin_y)
        self.scale = float(scale)
        self.v_up = bool(v_up)

    @classmethod
    def from_two_points(cls, p00, p11):
        """p00 = screen point clicked for UV (0,0); p11 for UV (1,1)."""
        dx = float(p11.x() - p00.x())
        dy = float(p11.y() - p00.y())
        # One uniform scale from both axes - averaging absorbs small
        # clicking inaccuracy without ever producing non-uniform scaling.
        scale = (abs(dx) + abs(dy)) * 0.5
        if scale < 1.0:
            raise ValueError(
                "The two calibration clicks are too close together. "
                "Click the exact corners of the 0-1 UV square.")
        return cls(p00.x(), p00.y(), scale, v_up=(dy < 0.0))

    def is_valid(self):
        return self.scale >= 1.0 and math.isfinite(self.scale)

    def to_screen(self, u, v):
        x = self.origin_x + u * self.scale
        y = (self.origin_y - v * self.scale) if self.v_up \
            else (self.origin_y + v * self.scale)
        return QtCore.QPointF(x, y)

    def zoom_at(self, cursor, factor):
        """Zoom about the cursor: the UV point under the cursor must stay
        under the cursor afterwards. In screen space that reduces to
        scaling the origin's offset from the cursor by the same factor."""
        factor = float(factor)
        if not math.isfinite(factor) or factor <= 0.0:
            return
        self.origin_x = cursor.x() - (cursor.x() - self.origin_x) * factor
        self.origin_y = cursor.y() - (cursor.y() - self.origin_y) * factor
        self.scale *= factor

    def pan(self, dx, dy):
        """Screen-space pan - a pixel of mouse movement is a pixel of
        origin movement, independent of the current UV scale."""
        self.origin_x += float(dx)
        self.origin_y += float(dy)

    def to_dict(self):
        return {
            "origin_x": self.origin_x, "origin_y": self.origin_y,
            "scale": self.scale, "v_up": 1 if self.v_up else 0,
        }

    @classmethod
    def from_dict(cls, data):
        try:
            return cls(
                float(data["origin_x"]), float(data["origin_y"]),
                float(data["scale"]), bool(int(data["v_up"])))
        except Exception:
            return None


def _settings():
    return QtCore.QSettings(SETTINGS_ORG, SETTINGS_APP)


def calibration_key(window):
    """Calibration is stored per screen resolution, per monitor index and
    per UV Editor window size, because all three change the mapping."""
    try:
        screen = _screen_for_window(window)
        geo = screen.geometry() if screen is not None else QtCore.QRect(0, 0, 0, 0)
        win = window.geometry()
        return "calib/{}_{}x{}_{}x{}".format(
            _screen_index(screen), geo.width(), geo.height(),
            win.width(), win.height())
    except Exception:
        return "calib/unknown"


def load_calibration(key):
    try:
        raw = _settings().value(key)
        if not raw:
            return None
        if isinstance(raw, dict):
            return Calibration.from_dict(raw)
        parts = str(raw).split(",")
        if len(parts) != 4:
            return None
        return Calibration(
            float(parts[0]), float(parts[1]), float(parts[2]), bool(int(parts[3])))
    except Exception:
        return None


def save_calibration(key, calibration):
    try:
        _settings().setValue(key, "{},{},{},{}".format(
            calibration.origin_x, calibration.origin_y,
            calibration.scale, 1 if calibration.v_up else 0))
    except Exception:
        pass


# ----------------------------------------------------------------------
# Global input filter (one filter, on QApplication, never consumes)
# ----------------------------------------------------------------------

class GlobalInputFilter(QtCore.QObject):
    """A single event filter installed on QApplication.instance().

    It sees every Qt event in Maya, but only acts when all of these hold:
      * the overlay is enabled;
      * the UV Editor window is the active top-level window (or nothing
        Qt-side is active);
      * the global cursor is inside the UV Editor window rect;
      * the event's receiver is not an obvious UI control (button, combo,
        toolbar...), checked statelessly per event.

    It NEVER consumes events - eventFilter always returns False - so the
    UV Editor keeps receiving clicks, marquee selection, UV dragging and
    its own navigation exactly as before.

    Because it lives on QApplication rather than on some internal canvas
    widget, it is completely unaffected by Maya destroying and recreating
    the UV Editor's internals.
    """

    panned = QtCore.Signal(float, float)          # dx, dy in screen px
    zoomed = QtCore.Signal(object, float)         # cursor QPointF, factor
    resyncNeeded = QtCore.Signal(str)             # reason
    uvEditFinished = QtCore.Signal()              # LMB released after a drag
    windowChanged = QtCore.Signal(str)            # move / resize / state / close
    emergencyStop = QtCore.Signal()

    def __init__(self, parent=None):
        super(GlobalInputFilter, self).__init__(parent)
        self.setObjectName(FILTER_OBJECT)

        self.enabled = False
        self.window = None
        self.overlay = None   # set by the panel; needed for wheel forwarding

        self.wheel_sensitivity = 0.12
        self.rmb_sensitivity = 0.005
        self.pan_multiplier = 1.0

        self._panning = False
        self._dollying = False
        self._lmb_dragging = False
        self._last_pos = None
        self._last_nav_notice = 0.0

    # -- configuration ------------------------------------------------
    def set_window(self, window):
        self.window = window

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self._panning = False
        self._dollying = False
        self._lmb_dragging = False
        self._last_pos = None

    # -- gating ------------------------------------------------------
    def _window_rect(self):
        if not _widget_alive(self.window):
            return None
        try:
            geo = self.window.geometry()
            top_left = self.window.mapToGlobal(QtCore.QPoint(0, 0))
            return QtCore.QRect(top_left, geo.size())
        except Exception:
            return None

    def _should_track(self, obj, global_pos):
        if not self.enabled or global_pos is None:
            return False
        rect = self._window_rect()
        if rect is None or not rect.contains(global_pos.toPoint()):
            return False
        try:
            active = QtWidgets.QApplication.activeWindow()
        except Exception:
            active = None
        # Our own overlay counts as "the UV Editor is active" - the wheel
        # is delivered there before we forward it on to Maya.
        if (active is not None and active is not self.window
                and active is not self.overlay):
            return False
        if isinstance(obj, _UI_CHROME_CLASSES):
            return False
        return True

    # -- the filter ---------------------------------------------------
    def eventFilter(self, obj, event):
        try:
            etype = event.type()
            if etype in _INTERESTING_EVENTS:
                self._process(obj, event, etype)
        except Exception:
            # Never let a tracking bug break Maya's event delivery.
            pass
        return False  # never consume anything

    def _process(self, obj, event, etype):
        # Window lifecycle first - relevant even when not tracking input.
        if etype in (_EV_RESIZE, _EV_MOVE, _EV_CLOSE, _EV_WINDOW_STATE):
            if _widget_alive(self.window) and obj is self.window:
                if etype == _EV_RESIZE:
                    self.windowChanged.emit("resize")
                elif etype == _EV_MOVE:
                    self.windowChanged.emit("move")
                elif etype == _EV_WINDOW_STATE:
                    self.windowChanged.emit("state")
                elif etype == _EV_CLOSE:
                    self.windowChanged.emit("close")
            return

        if etype == _EV_KEY_PRESS:
            self._process_key(event)
            return

        if not self.enabled:
            return

        global_pos = _event_global_pos(event)
        if not self._should_track(obj, global_pos):
            # A drag that wanders outside the window still has to end.
            if etype == _EV_MOUSE_RELEASE:
                self._panning = False
                self._dollying = False
                self._lmb_dragging = False
                self._last_pos = None
            return

        if etype == _EV_WHEEL:
            self._process_wheel(obj, event, global_pos)
        elif etype == _EV_MOUSE_PRESS:
            self._process_press(event, global_pos)
        elif etype == _EV_MOUSE_MOVE:
            self._process_move(event, global_pos)
        elif etype == _EV_MOUSE_RELEASE:
            self._process_release(event)

    def _process_key(self, event):
        try:
            key = event.key()
            mods = event.modifiers()
        except Exception:
            return

        # Emergency kill switch, always live while the filter exists.
        if key == _KEY_ESCAPE and (mods & _MOD_CTRL) and (mods & _MOD_SHIFT):
            self.emergencyStop.emit()
            return

        if not self.enabled:
            return
        rect = self._window_rect()
        if rect is None:
            return
        try:
            if not rect.contains(QtGui.QCursor.pos()):
                return
        except Exception:
            return

        # Frame All / Frame Selected re-frame the view in a way this tool
        # cannot reproduce - ask for recalibration rather than drift.
        if key == _KEY_A and not (mods & (_MOD_CTRL | _MOD_ALT)):
            self.resyncNeeded.emit("Frame All (A) pressed")
        elif key == _KEY_F and not (mods & (_MOD_CTRL | _MOD_ALT)):
            self.resyncNeeded.emit("Frame Selected (F) pressed")

    def _is_overlay_receiver(self, obj):
        """True when a mouse event was delivered to our own overlay window
        rather than to something belonging to Maya."""
        overlay = self.overlay
        if overlay is None or not _widget_alive(overlay):
            return False
        if obj is overlay:
            return True
        try:
            if obj is overlay.windowHandle():
                return True
        except Exception:
            pass
        try:
            return str(obj.objectName()).startswith(OVERLAY_OBJECT)
        except Exception:
            return False

    def _forward_wheel(self, event, global_pos):
        """Re-post a wheel message to whatever Maya window sits under the
        cursor.

        Needed because WS_EX_TRANSPARENT only makes *button* hit-testing
        fall through; Windows routes WM_MOUSEWHEEL by focus/window, so an
        always-on-top overlay receives the wheel and Maya never sees it.
        Confirmed live in Maya 2026 with an event probe:
            WHEEL -> QWindow 'uvPaddingFullscreenOverlayWindow'
        WindowFromPoint skips WS_EX_TRANSPARENT windows, so it returns
        Maya's own window - exactly the target we want.

        Returns True when the message was handed off. The forwarded event
        comes back through this same filter with a Maya receiver, and that
        is when the overlay's own zoom is applied - so the two can never
        drift apart, and nothing is double-counted.
        """
        if not sys.platform.startswith("win"):
            return False
        try:
            import ctypes
            from ctypes import wintypes

            WM_MOUSEWHEEL = 0x020A
            delta = int(event.angleDelta().y())
            x, y = int(global_pos.x()), int(global_pos.y())

            user32 = ctypes.windll.user32
            user32.WindowFromPoint.restype = wintypes.HWND
            user32.WindowFromPoint.argtypes = [wintypes.POINT]
            target = user32.WindowFromPoint(wintypes.POINT(x, y))
            if not target and _widget_alive(self.window):
                target = wintypes.HWND(int(self.window.winId()))
            if not target:
                return False

            wparam = (delta & 0xFFFF) << 16
            lparam = ((y & 0xFFFF) << 16) | (x & 0xFFFF)
            user32.PostMessageW(target, WM_MOUSEWHEEL,
                                wintypes.WPARAM(wparam), wintypes.LPARAM(lparam))
            return True
        except Exception:
            return False

    def _note_navigation(self, reason):
        """Navigation happened in Maya's UV Editor.

        We deliberately do NOT try to reproduce it. Reverse-engineering
        Maya's zoom curve and pan bindings through an overlay proved
        unreliable (see the README): the mapping silently drifted, which
        is worse than showing nothing. Instead the overlay declares itself
        stale, hides the padding and asks for a two-click recalibration.
        Throttled so one wheel spin doesn't spam the state."""
        now = time.time()
        if now - self._last_nav_notice < 0.4:
            return
        self._last_nav_notice = now
        self.resyncNeeded.emit(reason)

    def _process_wheel(self, obj, event, global_pos):
        try:
            delta = event.angleDelta().y()
        except Exception:
            return
        if not delta:
            return
        # Observe only - never consume, never move the overlay.
        self._note_navigation("view zoomed")

    def _process_press(self, event, global_pos):
        try:
            button = event.button()
            mods = event.modifiers()
        except Exception:
            return

        self._last_pos = global_pos

        if button == _BTN_MIDDLE:
            # Maya's UV Editor pans on MMB (and Alt+MMB) drag.
            self._panning = True
        elif button == _BTN_RIGHT and (mods & _MOD_ALT):
            # Alt+RMB is dolly/zoom.
            self._dollying = True
        elif button == _BTN_LEFT:
            if mods & _MOD_ALT:
                # Alt+LMB is a navigation gesture this tool does not
                # model - flag it instead of silently drifting.
                self.resyncNeeded.emit("Alt+LMB navigation is not tracked")
            else:
                # Plain LMB is selection / UV dragging - never pan.
                self._lmb_dragging = True

    def _process_move(self, event, global_pos):
        if self._last_pos is None:
            self._last_pos = global_pos
            return
        dx = global_pos.x() - self._last_pos.x()
        dy = global_pos.y() - self._last_pos.y()
        self._last_pos = global_pos
        if dx == 0.0 and dy == 0.0:
            return

        if self._panning:
            self._note_navigation("view panned")
        elif self._dollying:
            self._note_navigation("view dollied")

    def _process_release(self, event):
        try:
            button = event.button()
        except Exception:
            button = None

        was_lmb_drag = self._lmb_dragging and button == _BTN_LEFT
        if button == _BTN_MIDDLE:
            self._panning = False
        elif button == _BTN_RIGHT:
            self._dollying = False
        elif button == _BTN_LEFT:
            self._lmb_dragging = False
        self._last_pos = None

        if was_lmb_drag:
            # Possible UV edit - the panel debounces an actual refresh.
            self.uvEditFinished.emit()


# ----------------------------------------------------------------------
# The overlay window
# ----------------------------------------------------------------------

class FullscreenOverlay(QtWidgets.QWidget):
    """Frameless, translucent, always-on-top window clamped to the UV
    Editor's geometry. Click-through except while calibrating."""

    calibrationFinished = QtCore.Signal(object)   # Calibration
    calibrationCancelled = QtCore.Signal()

    IDLE_QUALITY_MS = 180

    def __init__(self, log_callback=None, parent=None):
        # WindowDoesNotAcceptFocus is essential, not cosmetic: Windows
        # delivers WM_MOUSEWHEEL to the FOCUSED window instead of
        # hit-testing it, so an overlay that can hold focus steals the
        # wheel from the UV Editor even while clicks pass through
        # correctly. Confirmed live in Maya 2026.
        # CHILD widget of the UV Editor's top-level window, not a separate
        # window. This is the fix for the whole input-routing problem:
        # a separate always-on-top HWND receives WM_MOUSEWHEEL itself
        # (Windows routes the wheel by window/focus, not by hit-testing,
        # so WS_EX_TRANSPARENT does not help), and Maya then never sees
        # the wheel at all - verified live with an event probe. As a child
        # widget there is no extra HWND: the wheel goes straight to Maya's
        # window, and Qt's own WA_TransparentForMouseEvents correctly
        # passes clicks through to the widgets underneath in that window.
        #
        # The parent is the *top-level* UV Editor window, which is stable -
        # this is not a reference to any transient internal canvas.
        self._is_child = parent is not None
        if self._is_child:
            super(FullscreenOverlay, self).__init__(parent)
        else:
            flags = _FRAMELESS | _TOOL_WINDOW | _STAYS_ON_TOP
            if _NO_FOCUS is not None:
                flags |= _NO_FOCUS
            super(FullscreenOverlay, self).__init__(None, flags)
            self.setAttribute(_WA_SHOW_NO_ACTIVATE, True)
        self.setObjectName(OVERLAY_OBJECT)
        self.setFocusPolicy(_qt_enum(QtCore.Qt, "FocusPolicy", "NoFocus"))
        self.setAttribute(_WA_TRANSLUCENT, True)
        self.setAttribute(_WA_TRANSPARENT_MOUSE, True)
        self._click_through = True

        self._log = log_callback or (lambda msg: None)

        self._shells = []
        self._calibration = None
        self._state = STATE_INACTIVE

        self._style = {
            "resolution": 2048, "shell_gap": 16, "tile_margin": 8,
            "tile_u": 0, "tile_v": 0,
            "show_fill": True, "padding_only": False,
            "fill_alpha": 235, "padding_alpha": 200,
            "max_faces_for_fill": 120000,
        }

        self._pixmap = None
        self._dirty = True
        self._fast = False

        self._calibrating = False
        self._calib_points = []
        self._focus_target = None   # UV Editor window, for restore_focus_to

        self._idle_timer = QtCore.QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.setInterval(self.IDLE_QUALITY_MS)
        self._idle_timer.timeout.connect(self._leave_fast_mode)

    # -- click-through --------------------------------------------------
    def set_click_through(self, enabled):
        self._click_through = bool(enabled)
        self.setAttribute(_WA_TRANSPARENT_MOUSE, self._click_through)
        self._apply_native_click_through()

    def showEvent(self, event):
        super(FullscreenOverlay, self).showEvent(event)
        # The native window only exists once the widget is shown, so the
        # extended style has to be applied here too, not just on toggle.
        self._apply_native_click_through()

    def _apply_native_click_through(self):
        """Make click-through real at the OS level, not just Qt-side.

        Qt turns WA_TransparentForMouseEvents into the native
        WS_EX_TRANSPARENT style when the window is created. Toggling the
        attribute on an already-shown top-level window - exactly what
        calibration does - can leave Windows still routing mouse and wheel
        input to us.

        WS_EX_NOACTIVATE is set unconditionally, and that matters just as
        much: WM_MOUSEWHEEL is delivered to the FOCUSED window rather than
        being hit-tested like button clicks, so an overlay that ever takes
        focus (e.g. from a calibration click) keeps swallowing the wheel
        even though clicks correctly pass through. Verified live in Maya
        2026: clicks reached the UV Editor while the wheel did not, until
        the overlay was made non-activating.

        No-op on non-Windows; failures are logged, never fatal.
        """
        if getattr(self, "_is_child", False):
            # Child widgets have no HWND of their own; Qt's attribute is
            # authoritative and works correctly inside a single window.
            return
        if not sys.platform.startswith("win"):
            return
        if not self.isVisible():
            return
        try:
            import ctypes
            from ctypes import wintypes

            GWL_EXSTYLE = -20
            WS_EX_TRANSPARENT = 0x00000020
            WS_EX_LAYERED = 0x00080000
            WS_EX_NOACTIVATE = 0x08000000

            user32 = ctypes.windll.user32
            if hasattr(user32, "GetWindowLongPtrW"):
                get_style = user32.GetWindowLongPtrW
                set_style = user32.SetWindowLongPtrW
                long_type = ctypes.c_longlong
            else:  # 32-bit fallback
                get_style = user32.GetWindowLongW
                set_style = user32.SetWindowLongW
                long_type = ctypes.c_long
            get_style.restype = long_type
            get_style.argtypes = [wintypes.HWND, ctypes.c_int]
            set_style.restype = long_type
            set_style.argtypes = [wintypes.HWND, ctypes.c_int, long_type]

            hwnd = wintypes.HWND(int(self.winId()))
            style = int(get_style(hwnd, GWL_EXSTYLE))
            # Never activatable, in either mode - see the docstring.
            style |= (WS_EX_LAYERED | WS_EX_NOACTIVATE)
            if self._click_through:
                style |= WS_EX_TRANSPARENT
            else:
                style &= ~WS_EX_TRANSPARENT
            set_style(hwnd, GWL_EXSTYLE, long_type(style))
        except Exception:
            self._log("Native click-through toggle failed:\n"
                      + traceback.format_exc())

    # -- data / style --------------------------------------------------
    def set_shells(self, shells):
        self._shells = shells or []
        self.mark_dirty()

    def set_style(self, **kwargs):
        self._style.update(kwargs)
        self.mark_dirty()

    def set_state(self, state):
        if state != self._state:
            self._state = state
            self.mark_dirty()

    def state(self):
        return self._state

    def calibration(self):
        return self._calibration

    def set_calibration(self, calibration):
        self._calibration = calibration
        self.mark_dirty()

    def mark_dirty(self):
        self._dirty = True
        self.update()

    def _enter_fast_mode(self):
        self._fast = True
        self._idle_timer.start()

    def _leave_fast_mode(self):
        self._fast = False
        self.mark_dirty()

    # -- navigation ----------------------------------------------------
    def apply_pan(self, dx, dy):
        if self._calibration is None or self._calibrating:
            return
        self._calibration.pan(dx, dy)
        self._enter_fast_mode()
        self.mark_dirty()

    def apply_zoom(self, cursor, factor):
        if self._calibration is None or self._calibrating:
            return
        self._calibration.zoom_at(cursor, factor)
        self._enter_fast_mode()
        self.mark_dirty()

    def shift_origin(self, dx, dy):
        """Used when the whole window moves: the view inside the window is
        unchanged, so the origin simply travels with it."""
        if self._calibration is not None:
            self._calibration.pan(dx, dy)
            self.mark_dirty()

    # -- calibration ---------------------------------------------------
    def begin_calibration(self):
        self._calibrating = True
        self._calib_points = []
        self.set_click_through(False)
        self.mark_dirty()
        self.raise_without_activating()

    def _end_calibration(self):
        self._calibrating = False
        self._calib_points = []
        self.set_click_through(True)
        self.mark_dirty()
        self.restore_focus_to(self._focus_target)

    def raise_without_activating(self):
        """Keep the overlay on top WITHOUT ever activating it.

        Plain QWidget.raise_() can hand the window activation on Windows,
        which is exactly what must not happen here - a focused overlay
        swallows the mouse wheel (see _apply_native_click_through)."""
        if getattr(self, "_is_child", False):
            # Sibling restacking inside one window - no activation risk.
            self.raise_()
            return
        if not sys.platform.startswith("win"):
            self.raise_()
            return
        try:
            import ctypes
            from ctypes import wintypes
            HWND_TOPMOST = wintypes.HWND(-1)
            SWP_NOSIZE = 0x0001
            SWP_NOMOVE = 0x0002
            SWP_NOACTIVATE = 0x0010
            user32 = ctypes.windll.user32
            user32.SetWindowPos.argtypes = [
                wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            user32.SetWindowPos(
                wintypes.HWND(int(self.winId())), HWND_TOPMOST, 0, 0, 0, 0,
                SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE)
        except Exception:
            self.raise_()

    def restore_focus_to(self, window):
        """Hand the foreground back to the UV Editor after calibration.

        Wheel messages go to the focused window, so if focus is left
        anywhere else the UV Editor stops zooming even though the overlay
        is click-through."""
        if window is None or not _widget_alive(window):
            return
        try:
            window.activateWindow()
            window.raise_()
        except Exception:
            pass
        if not sys.platform.startswith("win"):
            return
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.SetForegroundWindow.argtypes = [wintypes.HWND]
            user32.SetForegroundWindow(wintypes.HWND(int(window.winId())))
        except Exception:
            pass

    def cancel_calibration(self):
        if self._calibrating:
            self._end_calibration()
            self.calibrationCancelled.emit()

    def is_calibrating(self):
        return self._calibrating

    def mousePressEvent(self, event):
        if not self._calibrating:
            super(FullscreenOverlay, self).mousePressEvent(event)
            return
        try:
            if event.button() == _BTN_RIGHT:
                self.cancel_calibration()
                return
            point = _event_global_pos(event)
            if point is None:
                return
            self._calib_points.append(point)
            if len(self._calib_points) < 2:
                self.mark_dirty()
                return
            try:
                calibration = Calibration.from_two_points(
                    self._calib_points[0], self._calib_points[1])
            except ValueError as error:
                self._log(str(error))
                self._calib_points = []
                self.mark_dirty()
                return
            self._end_calibration()
            self._calibration = calibration
            self.calibrationFinished.emit(calibration)
        except Exception:
            self._log("Calibration click failed:\n" + traceback.format_exc())
            self._end_calibration()

    def keyPressEvent(self, event):
        if self._calibrating and event.key() == _KEY_ESCAPE:
            self.cancel_calibration()
            return
        super(FullscreenOverlay, self).keyPressEvent(event)

    # -- painting ------------------------------------------------------
    def resizeEvent(self, event):
        super(FullscreenOverlay, self).resizeEvent(event)
        self._pixmap = None
        self.mark_dirty()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        try:
            painter.setRenderHint(_ANTIALIASING, False)

            # Wipe the backing store to fully transparent first.
            # A top-level WA_TranslucentBackground window gets cleared by
            # Qt automatically, but a CHILD widget does not - so without
            # this every frame painted on top of the previous one. Live
            # symptom in Maya 2026: the "NEEDS RESYNC" text and the
            # calibration prompt showing simultaneously, and shells from
            # older calibrations accumulating into a rotated-looking mess.
            painter.setCompositionMode(_COMPOSITION_SOURCE)
            painter.fillRect(self.rect(), _TRANSPARENT_COLOR)
            painter.setCompositionMode(_COMPOSITION_SOURCE_OVER)

            if self._calibrating:
                self._paint_calibration(painter)
                return

            if self._state == STATE_NEEDS_RESYNC:
                self._paint_needs_resync(painter)
                return

            if self._dirty or self._pixmap is None:
                self._rebuild_pixmap()
            if self._pixmap is not None:
                painter.drawPixmap(0, 0, self._pixmap)
        except Exception:
            self._log("Overlay paint failed:\n" + traceback.format_exc())
        finally:
            painter.end()

    def _rebuild_pixmap(self):
        self._dirty = False
        width = max(self.width(), 1)
        height = max(self.height(), 1)

        # Window-sized surface only - never texture-resolution-sized.
        pixmap = QtGui.QPixmap(width, height)
        pixmap.fill(_TRANSPARENT_COLOR)

        if not self._shells or self._calibration is None \
                or not self._calibration.is_valid():
            self._pixmap = pixmap
            return

        try:
            origin_global = self.mapToGlobal(QtCore.QPoint(0, 0))
            offset_x = float(origin_global.x())
            offset_y = float(origin_global.y())
            calibration = self._calibration

            def to_screen(u, v):
                point = calibration.to_screen(u, v)
                return QtCore.QPointF(point.x() - offset_x, point.y() - offset_y)

            painter = QtGui.QPainter(pixmap)
            painter.setRenderHint(_ANTIALIASING, False)
            style = dict(self._style)
            style["pixels_per_uv"] = calibration.scale
            style["fast"] = self._fast
            try:
                render_uv_overlay(painter, self._shells, to_screen, style, self._log)
            finally:
                painter.end()
        except Exception:
            self._log("Overlay render failed:\n" + traceback.format_exc())

        self._pixmap = pixmap

    def _paint_calibration(self, painter):
        painter.fillRect(self.rect(), QtGui.QColor(0, 0, 0, 110))

        step = len(self._calib_points)
        message = "Click UV 0,0" if step == 0 else "Click UV 1,1"

        font = painter.font()
        font.setPointSize(28)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QtGui.QColor(255, 214, 120))
        painter.drawText(self.rect(), _ALIGN_CENTER, message)

        font.setPointSize(13)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QtGui.QColor(230, 230, 230))
        hint_rect = self.rect().adjusted(0, 90, 0, 0)
        painter.drawText(
            hint_rect, _ALIGN_CENTER,
            "Click the exact corners of the 0-1 UV square in the UV Editor.\n"
            "Right-click or Esc to cancel.")

        # Mark the first click so the second one can be aimed diagonally.
        if step == 1:
            local = self.mapFromGlobal(self._calib_points[0].toPoint())
            pen = QtGui.QPen(QtGui.QColor(255, 214, 120))
            pen.setWidth(2)
            painter.setPen(pen)
            painter.setBrush(_NO_BRUSH)
            painter.drawLine(local.x() - 14, local.y(), local.x() + 14, local.y())
            painter.drawLine(local.x(), local.y() - 14, local.x(), local.y() + 14)
            painter.drawEllipse(local, 9, 9)

    def _paint_needs_resync(self, painter):
        painter.fillRect(self.rect(), QtGui.QColor(0, 0, 0, 130))
        font = painter.font()
        font.setPointSize(22)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QtGui.QColor(255, 150, 120))
        painter.drawText(
            self.rect(), _ALIGN_CENTER,
            "NEEDS RESYNC\n\nPadding is hidden so it cannot be shown\n"
            "in the wrong place.")


class ResyncPrompt(QtWidgets.QWidget):
    """A small, separate always-on-top window holding the big Recalibrate
    button shown in NEEDS RESYNC.

    It is deliberately NOT a child of the overlay: WA_TransparentForMouse-
    Events applies to a whole top-level window including its children, so
    a button living on the click-through overlay could never be clicked.
    Keeping the prompt separate lets the overlay stay fully click-through
    while this one button remains usable, and it covers only a small area
    so the user can still work underneath.
    """

    recalibrateRequested = QtCore.Signal()

    def __init__(self, parent=None):
        super(ResyncPrompt, self).__init__(
            None, _FRAMELESS | _TOOL_WINDOW | _STAYS_ON_TOP)
        self.setObjectName(OVERLAY_OBJECT)  # purged with the overlay
        self.setAttribute(_WA_SHOW_NO_ACTIVATE, True)

        layout = QtWidgets.QVBoxLayout(self)
        self.button = QtWidgets.QPushButton("Recalibrate")
        self.button.setMinimumHeight(56)
        self.button.setStyleSheet(
            "QPushButton { font-size: 18px; font-weight: bold; "
            "background-color: #b4442f; color: #ffffff; border-radius: 4px; }"
            "QPushButton:hover { background-color: #d1543c; }")
        self.button.clicked.connect(self.recalibrateRequested.emit)
        layout.addWidget(self.button)

    def show_over(self, rect):
        width, height = 320, 84
        self.setGeometry(
            int(rect.center().x() - width / 2),
            int(rect.center().y() + 90),
            width, height)
        self.show()
        self.raise_()


# ----------------------------------------------------------------------
# Fallback standalone viewer canvas (ported from the original tool)
# ----------------------------------------------------------------------

class FallbackCanvas(QtWidgets.QWidget):
    """Always-correct 0..1 preview that does not depend on calibration or
    on the UV Editor at all. Kept as the guaranteed fallback."""

    MAX_CANVAS_PIXELS = 4096
    MAX_FACES_FOR_FILL = 120000

    def __init__(self, parent=None, log_callback=None):
        super(FallbackCanvas, self).__init__(parent)
        self.setMinimumHeight(220)
        self._log = log_callback or (lambda msg: None)
        self._shells = []
        self._style = {
            "resolution": 2048, "shell_gap": 16, "tile_margin": 8,
            "tile_u": 0, "tile_v": 0,
        }
        self._pixmap = None

    def clear(self):
        self._shells = []
        self._pixmap = None
        self.update()

    def set_data(self, shells, **style):
        self._shells = shells or []
        self._style.update(style)
        self._rebuild()
        self.update()

    def resizeEvent(self, event):
        super(FallbackCanvas, self).resizeEvent(event)
        if self._shells:
            self._rebuild()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.fillRect(self.rect(), QtGui.QColor(38, 38, 38))
        if self._pixmap is not None:
            x = (self.width() - self._pixmap.width()) // 2
            y = (self.height() - self._pixmap.height()) // 2
            painter.drawPixmap(x, y, self._pixmap)
        else:
            painter.setPen(QtGui.QColor(200, 200, 200))
            painter.drawText(
                self.rect(), _ALIGN_CENTER,
                "No data. Select a mesh and press Generate / Refresh.")
        painter.end()

    def _rebuild(self):
        if not self._shells:
            self._pixmap = None
            return
        try:
            side = max(64, min(self.width(), self.height(), self.MAX_CANVAS_PIXELS))
            pixmap = QtGui.QPixmap(side, side)
            pixmap.fill(QtGui.QColor(8, 25, 48))

            tile_u = self._style.get("tile_u", 0)
            tile_v = self._style.get("tile_v", 0)
            scale = float(side)

            def to_screen(u, v):
                return QtCore.QPointF(
                    (u - tile_u) * scale, (1.0 - (v - tile_v)) * scale)

            painter = QtGui.QPainter(pixmap)
            painter.setRenderHint(_ANTIALIASING, False)
            style = dict(self._style)
            style["pixels_per_uv"] = scale
            style["show_fill"] = True
            style["padding_only"] = False
            style["fill_alpha"] = 235
            style["padding_alpha"] = 220
            style["max_faces_for_fill"] = self.MAX_FACES_FOR_FILL
            try:
                render_uv_overlay(painter, self._shells, to_screen, style, self._log)
            finally:
                painter.end()
            self._pixmap = pixmap
        except Exception:
            self._log("Fallback render failed:\n" + traceback.format_exc())
            self._pixmap = None


# ----------------------------------------------------------------------
# Control panel
# ----------------------------------------------------------------------

class UVPaddingFullscreenWindow(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    WATCHDOG_MS = 250
    UV_EDIT_DEBOUNCE_MS = 220

    def __init__(self, parent=None):
        super(UVPaddingFullscreenWindow, self).__init__(parent)
        self.setObjectName(WINDOW_OBJECT)
        self.setWindowTitle(WINDOW_TITLE)

        self._job = None
        self._shells = []
        self._state = STATE_INACTIVE

        self._overlay = None
        self._resync_prompt = None
        self._filter = None
        self._uv_window = None
        self._last_window_geo = None
        self._last_screen_index = None
        self._calibration_key = None

        self._log_throttle = {}

        self._watchdog = QtCore.QTimer(self)
        self._watchdog.setInterval(self.WATCHDOG_MS)
        self._watchdog.timeout.connect(self._watchdog_tick)

        self._uv_edit_timer = QtCore.QTimer(self)
        self._uv_edit_timer.setSingleShot(True)
        self._uv_edit_timer.setInterval(self.UV_EDIT_DEBOUNCE_MS)
        self._uv_edit_timer.timeout.connect(self._on_uv_edit_debounced)

        self._build_ui()
        self._load_settings()
        self._set_state(STATE_INACTIVE)

    # -- UI ------------------------------------------------------------
    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)

        # Padding parameters -------------------------------------------
        params = QtWidgets.QGroupBox("Padding")
        form = QtWidgets.QFormLayout(params)

        self.resolution_spin = QtWidgets.QSpinBox()
        self.resolution_spin.setRange(MIN_RESOLUTION, MAX_RESOLUTION)
        self.resolution_spin.setValue(2048)
        self.resolution_spin.valueChanged.connect(self._push_style)
        form.addRow("Texture Resolution", self.resolution_spin)

        self.shell_gap_spin = QtWidgets.QSpinBox()
        self.shell_gap_spin.setRange(0, 4096)
        self.shell_gap_spin.setValue(16)
        self.shell_gap_spin.valueChanged.connect(self._push_style)
        form.addRow("Shell Gap (px)", self.shell_gap_spin)

        self.tile_margin_spin = QtWidgets.QSpinBox()
        self.tile_margin_spin.setRange(0, 4096)
        self.tile_margin_spin.setValue(8)
        self.tile_margin_spin.valueChanged.connect(self._push_style)
        form.addRow("Tile Margin (px)", self.tile_margin_spin)

        tile_widget = QtWidgets.QWidget()
        tile_row = QtWidgets.QHBoxLayout(tile_widget)
        tile_row.setContentsMargins(0, 0, 0, 0)
        self.tile_u_spin = QtWidgets.QSpinBox()
        self.tile_u_spin.setRange(-50, 50)
        self.tile_u_spin.valueChanged.connect(self._push_style)
        self.tile_v_spin = QtWidgets.QSpinBox()
        self.tile_v_spin.setRange(-50, 50)
        self.tile_v_spin.valueChanged.connect(self._push_style)
        tile_row.addWidget(self.tile_u_spin)
        tile_row.addWidget(self.tile_v_spin)
        form.addRow("Tile U / V", tile_widget)
        root.addWidget(params)

        btn_row = QtWidgets.QHBoxLayout()
        self.generate_btn = QtWidgets.QPushButton("Generate / Refresh")
        self.generate_btn.clicked.connect(self._on_generate)
        self.cancel_btn = QtWidgets.QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.clear_btn = QtWidgets.QPushButton("Clear")
        self.clear_btn.clicked.connect(self._on_clear)
        btn_row.addWidget(self.generate_btn)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.clear_btn)
        root.addLayout(btn_row)

        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setVisible(False)
        root.addWidget(self.progress_bar)

        # Overlay ------------------------------------------------------
        overlay_box = QtWidgets.QGroupBox("Fullscreen Padding Overlay")
        overlay_layout = QtWidgets.QVBoxLayout(overlay_box)

        self.enable_chk = QtWidgets.QCheckBox("Enable Fullscreen Overlay")
        self.enable_chk.toggled.connect(self._on_enable_toggled)
        overlay_layout.addWidget(self.enable_chk)

        self.state_label = QtWidgets.QLabel(STATE_INACTIVE)
        self.state_label.setStyleSheet("font-weight: bold;")
        overlay_layout.addWidget(self.state_label)

        calib_row = QtWidgets.QHBoxLayout()
        self.calibrate_btn = QtWidgets.QPushButton("Calibrate 0-1")
        self.calibrate_btn.clicked.connect(self._on_calibrate)
        self.recalibrate_btn = QtWidgets.QPushButton("Quick Recalibrate")
        self.recalibrate_btn.clicked.connect(self._on_calibrate)
        calib_row.addWidget(self.calibrate_btn)
        calib_row.addWidget(self.recalibrate_btn)
        overlay_layout.addLayout(calib_row)

        nav_note = QtWidgets.QLabel(
            "The overlay does not follow Maya's zoom/pan. When you navigate,\n"
            "it goes to NEEDS RESYNC and hides the padding rather than\n"
            "showing it in the wrong place - then recalibrate (2 clicks).")
        nav_note.setWordWrap(True)
        nav_note.setStyleSheet("color: #999;")
        overlay_layout.addWidget(nav_note)

        self.reset_nav_btn = QtWidgets.QPushButton(
            "Restore last calibration (if you did not navigate)")
        self.reset_nav_btn.clicked.connect(self._on_reset_navigation)
        overlay_layout.addWidget(self.reset_nav_btn)

        # Display ------------------------------------------------------
        display_box = QtWidgets.QGroupBox("Display")
        display_layout = QtWidgets.QVBoxLayout(display_box)

        chk_row = QtWidgets.QHBoxLayout()
        self.show_fill_chk = QtWidgets.QCheckBox("Show Shell Fill")
        self.show_fill_chk.setChecked(True)
        self.show_fill_chk.toggled.connect(self._push_style)
        self.padding_only_chk = QtWidgets.QCheckBox("Padding Only")
        self.padding_only_chk.toggled.connect(self._on_padding_only_toggled)
        chk_row.addWidget(self.show_fill_chk)
        chk_row.addWidget(self.padding_only_chk)
        display_layout.addLayout(chk_row)

        opacity_form = QtWidgets.QFormLayout()
        self.fill_opacity_slider = QtWidgets.QSlider(_HORIZONTAL)
        self.fill_opacity_slider.setRange(0, 255)
        self.fill_opacity_slider.setValue(235)
        self.fill_opacity_slider.valueChanged.connect(self._push_style)
        opacity_form.addRow("Shell Fill Opacity", self.fill_opacity_slider)

        self.padding_opacity_slider = QtWidgets.QSlider(_HORIZONTAL)
        self.padding_opacity_slider.setRange(0, 255)
        self.padding_opacity_slider.setValue(200)
        self.padding_opacity_slider.valueChanged.connect(self._push_style)
        opacity_form.addRow("Padding Opacity", self.padding_opacity_slider)
        display_layout.addLayout(opacity_form)

        self.auto_refresh_chk = QtWidgets.QCheckBox("Auto Refresh After UV Edit")
        self.auto_refresh_chk.setChecked(True)
        display_layout.addWidget(self.auto_refresh_chk)

        self.refresh_padding_btn = QtWidgets.QPushButton("Refresh Padding")
        self.refresh_padding_btn.clicked.connect(self._on_generate)
        display_layout.addWidget(self.refresh_padding_btn)

        overlay_layout.addWidget(display_box)
        root.addWidget(overlay_box)

        # Padding audit -------------------------------------------------
        audit_box = QtWidgets.QGroupBox("Padding Audit (check a packed layout)")
        audit_layout = QtWidgets.QVBoxLayout(audit_box)

        audit_note = QtWidgets.QLabel(
            "Checks the CURRENT layout against a target resolution - e.g. a "
            "4K-packed UV set audited at 512, where the same gap is worth 8x "
            "fewer pixels. Writes a PNG map and lists the worst offenders.")
        audit_note.setWordWrap(True)
        audit_note.setStyleSheet("color: #999;")
        audit_layout.addWidget(audit_note)

        audit_form = QtWidgets.QFormLayout()
        self.audit_res_spin = QtWidgets.QSpinBox()
        self.audit_res_spin.setRange(MIN_RESOLUTION, MAX_RESOLUTION)
        self.audit_res_spin.setValue(512)
        audit_form.addRow("Check Resolution", self.audit_res_spin)

        self.audit_gap_spin = QtWidgets.QSpinBox()
        self.audit_gap_spin.setRange(0, 512)
        self.audit_gap_spin.setValue(4)
        audit_form.addRow("Required Shell Gap (px)", self.audit_gap_spin)

        self.audit_margin_spin = QtWidgets.QSpinBox()
        self.audit_margin_spin.setRange(0, 512)
        self.audit_margin_spin.setValue(4)
        audit_form.addRow("Required Tile Margin (px)", self.audit_margin_spin)
        audit_layout.addLayout(audit_form)

        path_row = QtWidgets.QHBoxLayout()
        self.audit_path_edit = QtWidgets.QLineEdit()
        self.audit_path_edit.setPlaceholderText("output .png path")
        browse_btn = QtWidgets.QPushButton("...")
        browse_btn.setFixedWidth(30)
        browse_btn.clicked.connect(self._on_browse_audit_path)
        path_row.addWidget(self.audit_path_edit)
        path_row.addWidget(browse_btn)
        audit_layout.addLayout(path_row)

        self.audit_btn = QtWidgets.QPushButton("Run Audit + Write PNG")
        self.audit_btn.clicked.connect(self._on_run_audit)
        audit_layout.addWidget(self.audit_btn)
        root.addWidget(audit_box)

        # Fallback viewer + log ----------------------------------------
        splitter = QtWidgets.QSplitter(_VERTICAL)
        fallback_box = QtWidgets.QGroupBox("Fallback viewer (independent of calibration)")
        fallback_layout = QtWidgets.QVBoxLayout(fallback_box)
        self.fallback_canvas = FallbackCanvas(log_callback=self._log)
        fallback_layout.addWidget(self.fallback_canvas)
        splitter.addWidget(fallback_box)

        self.log_view = QtWidgets.QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(400)
        self.log_view.setFixedHeight(110)
        splitter.addWidget(self.log_view)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)
        root.addWidget(splitter, 1)

        legend = QtWidgets.QLabel(
            "Orange = padding zone   Red = inside unsafe tile margin   "
            "Blue = shells   White = outlines / safe boundary.\n"
            "Emergency stop: Ctrl+Shift+Esc over the UV Editor, or run "
            "maya_uv_padding_fullscreen.emergency_close().")
        legend.setWordWrap(True)
        root.addWidget(legend)

    # -- logging -------------------------------------------------------
    def _log(self, message, important=False):
        try:
            stamp = time.strftime("%H:%M:%S")
            self.log_view.appendPlainText("[{}] {}".format(stamp, message))
        except Exception:
            pass
        # Script Editor only for things worth interrupting the user for -
        # routine chatter stays in the panel to avoid spamming Maya.
        if important:
            try:
                om.MGlobal.displayInfo("{}: {}".format(MODULE_TAG, message))
            except Exception:
                pass

    def _log_throttled(self, key, message, min_interval=5.0):
        now = time.time()
        if now - self._log_throttle.get(key, 0.0) >= min_interval:
            self._log_throttle[key] = now
            self._log(message)

    # -- settings ------------------------------------------------------
    def _load_settings(self):
        # Sensitivity settings belonged to navigation tracking, which was
        # removed; only the calibration itself is persisted now.
        return

    def _save_nav_settings(self):
        return

    # -- state ---------------------------------------------------------
    def _set_state(self, state, reason=""):
        if state == self._state:
            return
        self._state = state
        colors = {
            STATE_INACTIVE: "#999999",
            STATE_NEEDS_CALIBRATION: "#e0a63c",
            STATE_CALIBRATED: "#6fbf73",
            STATE_TRACKING: "#6fbf73",
            STATE_NEEDS_RESYNC: "#e06c5c",
        }
        text = state if not reason else "{}  ({})".format(state, reason)
        self.state_label.setText(text)
        self.state_label.setStyleSheet(
            "font-weight: bold; color: {};".format(colors.get(state, "#cccccc")))
        if self._overlay is not None:
            self._overlay.set_state(state)
        self._update_resync_prompt(state)
        self._log("State: {}".format(text), important=True)

    def _update_resync_prompt(self, state):
        """Show the big Recalibrate button only while resync is needed."""
        if state != STATE_NEEDS_RESYNC:
            if self._resync_prompt is not None:
                self._resync_prompt.hide()
            return
        if self._overlay is None:
            return
        try:
            if self._resync_prompt is None:
                self._resync_prompt = ResyncPrompt()
                self._resync_prompt.recalibrateRequested.connect(self._on_calibrate)
            self._resync_prompt.show_over(self._overlay.geometry())
        except Exception:
            self._log("Could not show the Recalibrate prompt:\n"
                      + traceback.format_exc())

    def _request_resync(self, reason):
        if self._state in (STATE_INACTIVE, STATE_NEEDS_CALIBRATION):
            return
        self._set_state(STATE_NEEDS_RESYNC, reason)
        # Hide the overlay window completely while the view is stale.
        # Two birds: the padding cannot be shown in the wrong place, and
        # with no always-on-top window over the editor the wheel and
        # middle-drag reach Maya normally again, so navigation is fully
        # unblocked until the next recalibration.
        if self._overlay is not None:
            try:
                self._overlay.hide()
            except Exception:
                pass

    # -- style push ----------------------------------------------------
    def _current_style(self):
        return {
            "resolution": self.resolution_spin.value(),
            "shell_gap": self.shell_gap_spin.value(),
            "tile_margin": self.tile_margin_spin.value(),
            "tile_u": self.tile_u_spin.value(),
            "tile_v": self.tile_v_spin.value(),
            "show_fill": self.show_fill_chk.isChecked(),
            "padding_only": self.padding_only_chk.isChecked(),
            "fill_alpha": self.fill_opacity_slider.value(),
            "padding_alpha": self.padding_opacity_slider.value(),
        }

    def _push_style(self, *_args):
        style = self._current_style()
        if self._overlay is not None:
            self._overlay.set_style(**style)
        if self._shells:
            self.fallback_canvas.set_data(
                self._shells,
                resolution=style["resolution"], shell_gap=style["shell_gap"],
                tile_margin=style["tile_margin"],
                tile_u=style["tile_u"], tile_v=style["tile_v"])

    def _on_padding_only_toggled(self, checked):
        self.show_fill_chk.setEnabled(not checked)
        self._push_style()

    def _push_nav_settings(self, *_args):
        # Navigation tracking was removed on purpose - nothing to push.
        return

    # -- extraction ----------------------------------------------------
    def _on_generate(self):
        try:
            resolution = self.resolution_spin.value()
            if self.tile_margin_spin.value() * 2 >= resolution:
                self._log("Error: tile margin must be smaller than half the "
                          "resolution.", important=True)
                return

            shapes = _selected_mesh_shapes()
            if not shapes:
                self._log("Error: select a polygon mesh or UV components first.",
                          important=True)
                return

            if self._job is not None:
                self._job.cancel()
                self._job = None

            self._log("Extracting UVs from {} shape(s)...".format(len(shapes)))
            self._set_busy(True)

            job = UVExtractionJob(shapes)
            job.progress.connect(self._on_progress)
            job.finished.connect(self._on_finished)
            job.failed.connect(self._on_failed)
            job.cancelled.connect(self._on_cancelled)
            self._job = job
            job.start()
        except Exception:
            self._log("Generate failed:\n" + traceback.format_exc(), important=True)
            self._set_busy(False)

    def _set_busy(self, busy):
        self.generate_btn.setEnabled(not busy)
        self.refresh_padding_btn.setEnabled(not busy)
        self.cancel_btn.setEnabled(busy)
        self.progress_bar.setVisible(busy)
        if not busy:
            self.progress_bar.setValue(0)

    def _on_cancel(self):
        if self._job is not None:
            self._job.cancel()
            self._log("Cancelling extraction...")

    def _on_clear(self):
        if self._job is not None:
            self._job.cancel()
            self._job = None
        self._shells = []
        self.fallback_canvas.clear()
        if self._overlay is not None:
            self._overlay.set_shells([])
        self._set_busy(False)
        self._log("Cleared.")

    def _on_progress(self, done, total, message):
        if total > 0:
            self.progress_bar.setValue(min(100, int(done * 100 / total)))
        self._log_throttled("progress", message, min_interval=0.5)

    def _on_finished(self, shells, stats):
        self._job = None
        self._set_busy(False)
        self._shells = shells
        self._log("Done: {} shell(s), {} face(s) in {:.2f}s".format(
            stats.get("shells", 0), stats.get("faces", 0),
            stats.get("elapsed", 0.0)))
        if self._overlay is not None:
            self._overlay.set_shells(shells)
        self._push_style()

    def _on_failed(self, message):
        self._job = None
        self._set_busy(False)
        self._log("Extraction failed: {}".format(message), important=True)

    def _on_cancelled(self):
        self._job = None
        self._set_busy(False)
        self._log("Extraction cancelled.")

    # -- overlay lifecycle ---------------------------------------------
    def _on_enable_toggled(self, checked):
        try:
            if checked:
                if not self._enable_overlay():
                    self.enable_chk.blockSignals(True)
                    self.enable_chk.setChecked(False)
                    self.enable_chk.blockSignals(False)
            else:
                self._disable_overlay()
        except Exception:
            self._log("Overlay toggle failed:\n" + traceback.format_exc(),
                      important=True)
            self._disable_overlay()

    def _enable_overlay(self):
        window, error = _uv_editor_window()
        if window is None:
            self._log(error or MSG_NOT_FLOATING, important=True)
            cmds.warning("{}: {}".format(MODULE_TAG, error or MSG_NOT_FLOATING))
            return False

        if not _window_is_maximized(window):
            self._log(MSG_NOT_FLOATING, important=True)
            cmds.warning("{}: {}".format(MODULE_TAG, MSG_NOT_FLOATING))
            return False

        self._uv_window = window
        self._last_window_geo = QtCore.QRect(window.geometry())
        self._last_screen_index = _screen_index(_screen_for_window(window))
        self._calibration_key = calibration_key(window)

        # Top-level translucent window, NOT a child of the UV Editor.
        # A Qt child widget shares one surface with its parent, so it can
        # never be see-through over Maya's native viewport: clearing it to
        # transparent just writes black (verified live - the whole editor
        # went black), and not clearing it leaves the previous frame
        # ghosting. A separate translucent window composites correctly.
        self._overlay = FullscreenOverlay(log_callback=self._log)
        self._overlay._focus_target = window
        self._overlay.calibrationFinished.connect(self._on_calibration_finished)
        self._overlay.calibrationCancelled.connect(self._on_calibration_cancelled)
        self._overlay.set_style(**self._current_style())
        self._overlay.set_shells(self._shells)
        self._sync_overlay_geometry()
        self._overlay.show()
        self._overlay.raise_without_activating()
        # Make sure focus stays with the UV Editor - the wheel follows
        # focus on Windows, so the overlay must never end up holding it.
        self._overlay.restore_focus_to(window)

        self._filter = GlobalInputFilter()
        self._filter.set_window(window)
        self._filter.overlay = self._overlay
        # panned/zoomed are intentionally NOT connected: the overlay does
        # not reproduce Maya's navigation, it only detects it and asks for
        # a recalibration (see GlobalInputFilter._note_navigation).
        self._filter.resyncNeeded.connect(self._request_resync)
        self._filter.uvEditFinished.connect(self._on_uv_edit_finished)
        self._filter.windowChanged.connect(self._on_window_changed)
        self._filter.emergencyStop.connect(self._on_emergency_stop)
        self._push_nav_settings()

        app = QtWidgets.QApplication.instance()
        if app is None:
            self._log("No QApplication instance - cannot install input filter.",
                      important=True)
            self._disable_overlay()
            return False
        self._filter.setParent(app)
        app.installEventFilter(self._filter)
        self._filter.set_enabled(True)

        stored = load_calibration(self._calibration_key)
        if stored is not None and stored.is_valid():
            self._overlay.set_calibration(stored)
            self._set_state(STATE_CALIBRATED, "restored")
            self._log("Restored calibration for this screen/window size.")
        else:
            self._set_state(STATE_NEEDS_CALIBRATION)
            self._log("Press 'Calibrate 0-1' and click the corners of the UV "
                      "0-1 square.", important=True)

        self._watchdog.start()
        return True

    def _disable_overlay(self):
        self._watchdog.stop()
        self._uv_edit_timer.stop()

        if self._filter is not None:
            try:
                self._filter.set_enabled(False)
                app = QtWidgets.QApplication.instance()
                if app is not None:
                    app.removeEventFilter(self._filter)
                self._filter.setParent(None)
                self._filter.deleteLater()
            except Exception:
                pass
            self._filter = None

        if self._resync_prompt is not None:
            try:
                self._resync_prompt.hide()
                self._resync_prompt.setParent(None)
                self._resync_prompt.deleteLater()
            except Exception:
                pass
            self._resync_prompt = None

        if self._overlay is not None:
            try:
                self._overlay.cancel_calibration()
                self._overlay.hide()
                self._overlay.setParent(None)
                self._overlay.deleteLater()
            except Exception:
                pass
            self._overlay = None

        self._uv_window = None
        self._last_window_geo = None
        self._last_screen_index = None
        self._set_state(STATE_INACTIVE)

    def _sync_overlay_geometry(self):
        """Clamp the overlay to the UV Editor window's client area."""
        if self._overlay is None or not _widget_alive(self._uv_window):
            return False
        try:
            size = self._uv_window.geometry().size()
            if size.width() <= 0 or size.height() <= 0:
                return False
            if getattr(self._overlay, "_is_child", False):
                # Child widget: geometry is in the parent's coordinates,
                # so it simply covers the whole client area.
                self._overlay.setGeometry(0, 0, size.width(), size.height())
            else:
                top_left = self._uv_window.mapToGlobal(QtCore.QPoint(0, 0))
                self._overlay.setGeometry(
                    top_left.x(), top_left.y(), size.width(), size.height())
            self._overlay.raise_()
            return True
        except RuntimeError:
            return False

    # -- calibration ---------------------------------------------------
    def _on_calibrate(self):
        if self._overlay is None:
            self._log("Enable the Fullscreen Overlay first.", important=True)
            return
        self._log("Calibration: click UV 0,0 then UV 1,1 in the UV Editor.",
                  important=True)
        # It is hidden while in NEEDS RESYNC so Maya stays navigable.
        self._sync_overlay_geometry()
        self._overlay.show()
        self._overlay.begin_calibration()

    def _on_calibration_finished(self, calibration):
        if self._calibration_key:
            save_calibration(self._calibration_key, calibration)
        self._log("Calibrated: scale {:.2f} px per UV unit, V {}.".format(
            calibration.scale, "up" if calibration.v_up else "down"),
            important=True)
        self._set_state(STATE_TRACKING)

    def _on_calibration_cancelled(self):
        self._log("Calibration cancelled.")
        if self._overlay is not None and self._overlay.calibration() is not None:
            self._set_state(STATE_CALIBRATED)
        else:
            self._set_state(STATE_NEEDS_CALIBRATION)

    # -- padding audit --------------------------------------------------
    def _default_audit_path(self):
        try:
            base = cmds.internalVar(userTmpDir=True)
        except Exception:
            base = ""
        return "{}uv_padding_audit_{}.png".format(
            base, self.audit_res_spin.value())

    def _on_browse_audit_path(self):
        try:
            start = self.audit_path_edit.text() or self._default_audit_path()
            path, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "Save padding audit map", start, "PNG (*.png)")
            if path:
                self.audit_path_edit.setText(path)
        except Exception:
            self._log("Browse failed:\n" + traceback.format_exc())

    def _on_run_audit(self):
        if not self._shells:
            self._log("Nothing to audit - press Generate / Refresh first.",
                      important=True)
            return
        try:
            self.audit_btn.setEnabled(False)
            path = self.audit_path_edit.text().strip() or self._default_audit_path()
            self.audit_path_edit.setText(path)

            result = audit_padding(
                self._shells,
                resolution=self.audit_res_spin.value(),
                gap_px=self.audit_gap_spin.value(),
                margin_px=self.audit_margin_spin.value(),
                tile_u=self.tile_u_spin.value(),
                tile_v=self.tile_v_spin.value(),
                log=self._log,
            )
            write_audit_png(self._shells, result, path, log=self._log)
            self._report_audit(result, path)
        except Exception:
            self._log("Audit failed:\n" + traceback.format_exc(), important=True)
        finally:
            self.audit_btn.setEnabled(True)

    def _report_audit(self, result, path):
        self._log("--- Padding audit @ {} px "
                  "(gap {} px, margin {} px) ---".format(
                      result.resolution, result.gap_px, result.margin_px),
                  important=True)
        self._log("{} shells, {} boundary edges, {:.2f}s".format(
            result.shell_count, result.edge_count, result.elapsed))

        if result.truncated:
            self._log("Shell-to-shell check was skipped (too many edges).",
                      important=True)

        if not result.border_hits and not result.pair_hits:
            self._log("PASS - no shell is closer than required.", important=True)
        else:
            if result.border_hits:
                self._log("Too close to the tile border ({}):".format(
                    len(result.border_hits)), important=True)
                for (index, dist, point) in result.border_hits[:12]:
                    self._log("   shell {:<4} {:>7.2f} px   at u={:.4f} v={:.4f}"
                              .format(index, dist, point[0], point[1]))
                if len(result.border_hits) > 12:
                    self._log("   ... {} more".format(len(result.border_hits) - 12))
            if result.pair_hits:
                self._log("Shells too close to each other ({}):".format(
                    len(result.pair_hits)), important=True)
                for (a, b, dist, point) in result.pair_hits[:12]:
                    self._log("   shell {:<4} <-> shell {:<4} {:>7.2f} px   "
                              "at u={:.4f} v={:.4f}".format(
                                  a, b, dist, point[0], point[1]))
                if len(result.pair_hits) > 12:
                    self._log("   ... {} more".format(len(result.pair_hits) - 12))

        self._log("Map written: {}".format(path), important=True)

    def _on_reset_navigation(self):
        """Drop accumulated pan/zoom back to the stored calibration."""
        if self._overlay is None:
            return
        stored = load_calibration(self._calibration_key or "")
        if stored is not None and stored.is_valid():
            self._overlay.set_calibration(stored)
            self._set_state(STATE_TRACKING)
            self._log("Navigation tracking reset to the saved calibration.",
                      important=True)
        else:
            self._set_state(STATE_NEEDS_CALIBRATION)
            self._log("No saved calibration - run Calibrate 0-1.", important=True)

    def _on_window_changed(self, kind):
        if self._overlay is None:
            return
        if kind == "close":
            self._log("UV Editor closed - disabling overlay.", important=True)
            # Deferred: this arrives from inside the global event filter's
            # own call stack, and disabling tears that filter down.
            QtCore.QTimer.singleShot(0, self._disable_from_signal)
            return
        if kind == "move":
            # Pure move: the view inside the window is unchanged, so the
            # calibration origin simply travels with the window.
            self._handle_window_move()
        elif kind in ("resize", "state"):
            self._sync_overlay_geometry()
            self._request_resync("window {}".format(kind))

    def _handle_window_move(self):
        if not _widget_alive(self._uv_window):
            return
        try:
            new_geo = QtCore.QRect(self._uv_window.geometry())
        except RuntimeError:
            return
        old_geo = self._last_window_geo
        self._last_window_geo = new_geo
        self._sync_overlay_geometry()
        if old_geo is None or self._overlay is None:
            return
        if old_geo.size() != new_geo.size():
            self._request_resync("window resized")
            return
        dx = new_geo.x() - old_geo.x()
        dy = new_geo.y() - old_geo.y()
        if dx or dy:
            self._overlay.shift_origin(dx, dy)

    # -- UV edit auto refresh ------------------------------------------
    def _on_uv_edit_finished(self):
        if not self.auto_refresh_chk.isChecked():
            return
        if self._state == STATE_NEEDS_RESYNC:
            return
        # Debounced: one refresh after the drag ends, never per mouse move.
        self._uv_edit_timer.start()

    def _on_uv_edit_debounced(self):
        if self._job is not None:
            return
        if not _selected_mesh_shapes():
            return
        self._log_throttled("auto_refresh", "Auto refresh after UV edit.", 2.0)
        self._on_generate()

    # -- watchdog ------------------------------------------------------
    def _watchdog_tick(self):
        """Safety net for things Qt events may not deliver: the window
        dying, changing monitor, or being restored from maximized."""
        if self._overlay is None:
            return

        if not _widget_alive(self._uv_window):
            self._log("UV Editor window is gone - disabling overlay.",
                      important=True)
            self.enable_chk.setChecked(False)
            return

        try:
            visible = self._uv_window.isVisible()
            geo = QtCore.QRect(self._uv_window.geometry())
        except RuntimeError:
            self.enable_chk.setChecked(False)
            return

        if not visible:
            self._overlay.hide()
            return
        if self._state == STATE_NEEDS_RESYNC:
            # Deliberately kept hidden so Maya stays fully navigable.
            if self._overlay.isVisible() and not self._overlay.is_calibrating():
                self._overlay.hide()
        elif not self._overlay.isVisible():
            self._overlay.show()
            self._overlay.raise_without_activating()

        screen_index = _screen_index(_screen_for_window(self._uv_window))
        if self._last_screen_index is not None and screen_index != self._last_screen_index:
            self._last_screen_index = screen_index
            self._last_window_geo = geo
            self._calibration_key = calibration_key(self._uv_window)
            self._sync_overlay_geometry()
            self._request_resync("moved to another monitor")
            return

        if self._last_window_geo is not None:
            if geo.size() != self._last_window_geo.size():
                self._last_window_geo = geo
                self._calibration_key = calibration_key(self._uv_window)
                self._sync_overlay_geometry()
                self._request_resync("window resized")
                return
            if geo.topLeft() != self._last_window_geo.topLeft():
                self._handle_window_move()
                return

        if not _window_is_maximized(self._uv_window):
            self._request_resync("window is no longer maximized")

        self._sync_overlay_geometry()
        # Some window managers quietly drop always-on-top after focus
        # changes; re-assert it cheaply and only for our own window.
        try:
            self._overlay.raise_without_activating()
        except Exception:
            pass

    def _disable_from_signal(self):
        """Uncheck (and therefore disable) from a fresh event loop turn,
        never from inside the global filter's own dispatch."""
        try:
            self.enable_chk.setChecked(False)
        except Exception:
            self._disable_overlay()

    def _on_emergency_stop(self):
        self._log("Emergency stop (Ctrl+Shift+Esc).", important=True)
        QtCore.QTimer.singleShot(0, self._disable_from_signal)

    # -- teardown ------------------------------------------------------
    def shutdown(self):
        if self._job is not None:
            self._job.cancel()
            self._job = None
        self._disable_overlay()

    def dockCloseEventTriggered(self):
        self.shutdown()

    def closeEvent(self, event):
        self.shutdown()
        super(UVPaddingFullscreenWindow, self).closeEvent(event)


# ----------------------------------------------------------------------
# Module entry points
# ----------------------------------------------------------------------

_INSTANCE = None


def _purge_stale_objects():
    """Remove overlays and app-level event filters left behind by an
    earlier version of this module (importlib.reload creates new classes,
    so old objects are only reachable by objectName)."""
    app = QtWidgets.QApplication.instance()
    if app is None:
        return

    try:
        for obj in app.findChildren(QtCore.QObject, FILTER_OBJECT):
            try:
                if hasattr(obj, "set_enabled"):
                    obj.set_enabled(False)
                app.removeEventFilter(obj)
                obj.setParent(None)
                obj.deleteLater()
            except Exception:
                pass
    except Exception:
        pass

    # allWidgets(), not topLevelWidgets(): since the overlay became a
    # CHILD of the UV Editor window it is not a top-level widget, so a
    # top-level-only scan silently left every previous overlay alive
    # inside Maya's window. Reloading then stacked overlays on top of one
    # another, each drawing with its own stale calibration.
    try:
        for widget in QtWidgets.QApplication.allWidgets():
            try:
                if widget.objectName() == OVERLAY_OBJECT:
                    widget.hide()
                    widget.setParent(None)
                    widget.deleteLater()
            except Exception:
                pass
    except Exception:
        pass


def show_ui():
    """Open (or re-open) the UV Padding Fullscreen control panel."""
    global _INSTANCE

    try:
        if _INSTANCE is not None:
            _INSTANCE.shutdown()
    except Exception:
        pass
    _INSTANCE = None

    _purge_stale_objects()

    try:
        workspace = WINDOW_OBJECT + "WorkspaceControl"
        if cmds.workspaceControl(workspace, exists=True):
            cmds.deleteUI(workspace)
    except Exception:
        pass

    try:
        _INSTANCE = UVPaddingFullscreenWindow()
        try:
            _INSTANCE.show(dockable=True, area="right", floating=False, width=460)
        except Exception:
            _log_module("Dockable mode unavailable; opening as a floating window.")
            _INSTANCE.show()
        return _INSTANCE
    except Exception:
        traceback.print_exc()
        cmds.warning("{}: failed to open. See Script Editor.".format(MODULE_TAG))
        return None


def close_ui():
    """Fully remove the panel, the overlay, the global event filter and
    every timer. Nothing in Maya's UV Editor was ever modified, so this is
    the complete cleanup."""
    global _INSTANCE
    try:
        if _INSTANCE is not None:
            _INSTANCE.shutdown()
    except Exception:
        pass

    _purge_stale_objects()

    try:
        workspace = WINDOW_OBJECT + "WorkspaceControl"
        if cmds.workspaceControl(workspace, exists=True):
            cmds.deleteUI(workspace)
        elif cmds.window(WINDOW_OBJECT, exists=True):
            cmds.deleteUI(WINDOW_OBJECT)
    except Exception:
        pass

    _INSTANCE = None


def emergency_close():
    """Panic button: kill the overlay and filter even if the panel object
    is in a broken state. Safe to run at any time."""
    try:
        close_ui()
    except Exception:
        traceback.print_exc()
    try:
        _purge_stale_objects()
    except Exception:
        pass
    _log_module("Emergency close complete - overlay and filters removed.")


def recalibrate():
    """Start the two-click calibration straight away.

    This is the intended way to re-align after navigating: Frame All (or
    whatever framing you want) in the UV Editor, then hit the hotkey and
    click the two corners of the 0-1 square."""
    if _INSTANCE is None:
        _log_module("Panel is not open - run show_ui() first.")
        return False
    try:
        _INSTANCE._on_calibrate()
        return True
    except Exception:
        traceback.print_exc()
        return False


def install_recalibrate_hotkey(key="r", alt=True, ctrl=True, shift=True):
    """Bind Ctrl+Alt+Shift+R (by default) to recalibrate()."""
    try:
        command = "import maya_uv_padding_fullscreen as uvpf; uvpf.recalibrate()"
        cmds.nameCommand(
            "uvPaddingFullscreenRecalibrate",
            annotation="UV Padding Fullscreen: recalibrate 0-1",
            command='python("{}")'.format(command.replace('"', '\\"')),
            sourceType="mel")
        cmds.hotkey(keyShortcut=key, altModifier=alt, ctrlModifier=ctrl,
                    shiftModifier=shift, name="uvPaddingFullscreenRecalibrate")
        _log_module("Recalibrate hotkey installed.")
        return True
    except Exception:
        traceback.print_exc()
        return False


def install_emergency_hotkey(key="u", alt=True, ctrl=True, shift=True):
    """Optional: bind a Maya hotkey to emergency_close(). Ctrl+Alt+Shift+U
    by default. The built-in Ctrl+Shift+Esc handler works without this."""
    try:
        command = (
            "import maya_uv_padding_fullscreen as uvpf; uvpf.emergency_close()")
        cmds.nameCommand(
            "uvPaddingFullscreenEmergencyStop",
            annotation="UV Padding Fullscreen: emergency close",
            command='python("{}")'.format(command.replace('"', '\\"')),
            sourceType="mel")
        cmds.hotkey(keyShortcut=key, altModifier=alt, ctrlModifier=ctrl,
                    shiftModifier=shift, name="uvPaddingFullscreenEmergencyStop")
        _log_module("Emergency hotkey installed.")
        return True
    except Exception:
        traceback.print_exc()
        return False
