"""
UV Padding Viewer for Autodesk Maya 2026 (PySide6 / PySide2 fallback).

WHY THIS ARCHITECTURE
----------------------------------------------------------------------
Two earlier implementations crashed Maya immediately after "Generate" on a
production mesh, with no Python traceback. The likely causes:

  1) QPainterPath boolean ops (united / intersected / simplified) plus
     QPainterPathStroker on per-face UV geometry. Qt's polygon-clipping
     engine is not guaranteed stable at production face counts and gave
     no Python-level error when it went down.

  2) A resolution-sized QImage (e.g. 2048x2048), painted with thousands of
     face polygons and boundary lines, then pushed into Maya's UV Editor
     panel via `textureWindow(..., loadImage=...)`. Maya's modern "UV
     Editor" (2022+) is not the legacy polyTexturePlacementPanel that this
     command was designed for; forcing a dynamically generated image into
     it through `loadImage` is undocumented and unsupported, and is the
     most likely single cause of the crash.

Maya's public API has no supported draw-override / callback mechanism for
the 2D UV Editor (unlike MPxDrawOverride/MUIDrawManager for the 3D
viewport), and `textureWindow` has no documented query flag for the
editor's current pan/zoom (confirmed against Autodesk's own flag list -
there is no `viewPortion` or equivalent). So "draw directly inside, and
stay perfectly synced with, the native UV Editor" cannot be built purely
on supported public API. This file gives you two things instead:

  A) A safe, fully supported dockable viewer (UVPaddingViewerWindow +
     UVCanvas) that never touches the native UV Editor panel at all.
     This is the reliable baseline and works regardless of Maya version.

  B) An OPT-IN, EXPERIMENTAL "live overlay" (UVEditorOverlay) that tries
     to sit visually on top of the real UV Editor. It only ever *reads*
     Qt widget state - it never calls `textureWindow(..., loadImage=...)`,
     never creates a resolution-sized image, and never writes anything
     into Maya's panel. To track pan/zoom it looks for the UV Editor's
     internal QGraphicsView and reads its `mapToScene()` transform
     directly through Qt - this is undocumented, relies on Maya's internal
     widget tree, and can stop working on a different Maya version/patch.
     If it can't find that view, or the numbers it reads look degenerate,
     it falls back to a fixed 0..1 frame instead of guessing. It ships
     with manual calibration controls (offset / scale / flip-V) because
     the exact orientation of that internal view could not be verified
     without running inside Maya.

Both paths share the same rendering code path: everything is painted onto
a small, widget-sized QPixmap/QWidget - never a resolution-sized image -
with no QPainterPath boolean operations anywhere.
----------------------------------------------------------------------
"""

from __future__ import annotations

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


def _widget_alive(widget):
    """True only if `widget` is a non-None Qt object whose underlying C++
    side still exists. Maya can tear down and rebuild the UV Editor's
    internal widgets (e.g. on panel refresh/redock), which leaves any
    Python reference we cached pointing at a destroyed C++ object -
    calling methods on it then raises RuntimeError. Checking this before
    use lets callers drop the stale reference and search again instead of
    repeatedly hitting (and logging) the same dead object every tick."""
    if widget is None:
        return False
    try:
        return bool(_shiboken_is_valid(widget))
    except Exception:
        return False

from maya.app.general.mayaMixin import MayaQWidgetDockableMixin


WINDOW_OBJECT = "uvPaddingViewerWindow"
WINDOW_TITLE = "UV Padding Viewer (Safe)"

MIN_RESOLUTION = 64
MAX_RESOLUTION = 8192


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
_FRAMELESS = _qt_enum(QtCore.Qt, "WindowType", "FramelessWindowHint")
_TOOL_WINDOW = _qt_enum(QtCore.Qt, "WindowType", "Tool")
_STAYS_ON_TOP = _qt_enum(QtCore.Qt, "WindowType", "WindowStaysOnTopHint")
_WA_TRANSLUCENT = _qt_enum(QtCore.Qt, "WidgetAttribute", "WA_TranslucentBackground")
_WA_SHOW_NO_ACTIVATE = _qt_enum(QtCore.Qt, "WidgetAttribute", "WA_ShowWithoutActivating")
_WA_TRANSPARENT_MOUSE = _qt_enum(QtCore.Qt, "WidgetAttribute", "WA_TransparentForMouseEvents")
_COMPOSITION_CLEAR = _qt_enum(QtGui.QPainter, "CompositionMode", "CompositionMode_Clear")
_TRANSPARENT_COLOR = _qt_enum(QtCore.Qt, "GlobalColor", "transparent")


def _log_module(message):
    """Logging usable before any UI instance exists."""
    try:
        om.MGlobal.displayWarning("UV Padding Viewer: {}".format(message))
    except Exception:
        pass


def _selected_mesh_shapes():
    """Return unique non-intermediate mesh shapes from the current
    selection. Works whether the selection is whole meshes/transforms or
    UV / vertex / face components - `objectsOnly=True` resolves component
    selections back to their owning shape."""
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


def _uv_editor_panel():
    """Find Maya's existing UV Editor panel name. Read-only lookup."""
    try:
        for panel in cmds.getPanel(type="scriptedPanel") or []:
            try:
                panel_type = cmds.scriptedPanel(panel, query=True, type=True)
                if panel_type == "polyTexturePlacementPanel":
                    return panel
            except RuntimeError:
                pass
    except Exception:
        pass

    try:
        if cmds.textureWindow("polyTexturePlacementPanel1", exists=True):
            return "polyTexturePlacementPanel1"
    except RuntimeError:
        pass

    return None


def _uv_editor_qwidget(panel_name):
    """Wrap the UV Editor panel's control as a QWidget. Read-only: this
    only asks Qt for a pointer to an existing widget, it does not create
    or modify anything."""
    if not panel_name:
        return None
    try:
        ptr = omui.MQtUtil.findControl(panel_name)
        if ptr is None:
            return None
        return wrapInstance(int(ptr), QtWidgets.QWidget)
    except Exception:
        return None


def _find_graphics_view(widget):
    """Best-effort, read-only search for the QGraphicsView Maya's UV
    Editor draws into. Not a public API - purely introspecting Maya's own
    Qt widget tree. Returns None if nothing suitable is found, which
    callers must treat as "live zoom sync unavailable", not an error."""
    if widget is None:
        return None
    try:
        views = [v for v in widget.findChildren(QtWidgets.QGraphicsView) if v.isVisible()]
        if not views:
            return None
        views.sort(key=lambda v: v.width() * v.height(), reverse=True)
        return views[0]
    except Exception:
        return None


def _debug_dump_widget_tree(panel_widget, log, top_n=10):
    """Read-only diagnostic: log the class names of the largest visible
    widgets inside the UV Editor panel. Only used when the QGraphicsView
    search comes up empty, to find out what Maya 2026 actually renders
    the UV Editor with instead - guessing further without this data isn't
    productive. Never modifies anything."""
    try:
        candidates = [
            w for w in panel_widget.findChildren(QtWidgets.QWidget)
            if w.isVisible() and w.width() > 20 and w.height() > 20
        ]
        candidates.sort(key=lambda w: w.width() * w.height(), reverse=True)
        log("UV Editor panel widget tree (top {} by area):".format(top_n))
        for w in candidates[:top_n]:
            try:
                cls_chain = " / ".join(
                    c.__name__ for c in type(w).__mro__[:3]
                )
                name = w.objectName() or "(no objectName)"
                log("  {} '{}' {}x{}".format(cls_chain, name, w.width(), w.height()))
            except Exception:
                continue
    except Exception:
        log("Widget tree dump failed:\n" + traceback.format_exc())


def _find_uv_canvas_widget(panel_widget):
    """Best-effort, read-only guess at the actual UV-drawing surface for
    Maya versions where the UV Editor has no QGraphicsView/QOpenGLWidget
    in its widget tree (confirmed on Maya 2026 via _debug_dump_widget_tree
    - the panel renders through a plain, unnamed QWidget instead, with no
    Qt-level view transform to read).

    Heuristic: the largest visible QWidget that isn't a QMenuBar/
    QToolBar/QStatusBar/QFrame and whose objectName doesn't look like one
    of Maya's own layout/toolbar/shelf containers. Not guaranteed to be
    the real canvas - only used as an anchor for geometry and as the
    target for a read-only input event filter, never written to."""
    if panel_widget is None:
        return None
    chrome_markers = ("layout", "toolbar", "shelf", "menu", "status", "toolbox")
    try:
        candidates = []
        for w in panel_widget.findChildren(QtWidgets.QWidget):
            if w is panel_widget or not w.isVisible():
                continue
            if isinstance(w, (QtWidgets.QMenuBar, QtWidgets.QToolBar,
                               QtWidgets.QStatusBar, QtWidgets.QFrame)):
                continue
            name = (w.objectName() or "").lower()
            if any(marker in name for marker in chrome_markers):
                continue
            if w.width() <= 20 or w.height() <= 20:
                continue
            candidates.append(w)
        if not candidates:
            return None
        candidates.sort(key=lambda w: w.width() * w.height(), reverse=True)
        return candidates[0]
    except Exception:
        return None


class UVInputTracker(QtCore.QObject):
    """Read-only Qt event filter installed on Maya's own UV Editor canvas
    widget (never on our overlay). It observes - and always lets through
    unmodified (returns False, never consumes) - wheel and mouse-drag
    events on that widget, and uses them to approximate the UV Editor's
    current pan/zoom as a view rectangle in UV space.

    This exists because no Qt-level view transform could be found to read
    directly (see _find_graphics_view / the widget-tree dump). It is an
    approximation: Maya's exact zoom curve and pan button binding were
    not verified against a live session, so drift is expected over time.
    `reset()` resynchronizes to a known 0..1 baseline - call it right
    after pressing Frame All in the real UV Editor.
    """

    viewChanged = QtCore.Signal(object)  # QRectF in UV space

    ZOOM_STEP = 0.0015
    PAN_SENSITIVITY = 1.0

    def __init__(self, parent=None):
        super(UVInputTracker, self).__init__(parent)
        self.view_rect = QtCore.QRectF(0.0, 0.0, 1.0, 1.0)
        self._drag_last_pos = None
        self._dragging = False

    def reset(self):
        self.view_rect = QtCore.QRectF(0.0, 0.0, 1.0, 1.0)
        self._dragging = False
        self._drag_last_pos = None
        self.viewChanged.emit(QtCore.QRectF(self.view_rect))

    def eventFilter(self, watched, event):
        try:
            etype = event.type()
            if etype == QtCore.QEvent.Wheel:
                self._handle_wheel(watched, event)
            elif etype == QtCore.QEvent.MouseButtonPress:
                self._dragging = True
                self._drag_last_pos = self._event_pos(event)
            elif etype == QtCore.QEvent.MouseButtonRelease:
                self._dragging = False
                self._drag_last_pos = None
            elif etype == QtCore.QEvent.MouseMove and self._dragging:
                self._handle_drag(watched, event)
        except Exception:
            pass
        return False  # never consume - purely observational

    @staticmethod
    def _event_pos(event):
        if hasattr(event, "position"):
            return event.position()
        return event.pos()

    def _handle_wheel(self, watched, event):
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.0 - delta * self.ZOOM_STEP
        factor = max(0.05, min(factor, 20.0))

        pos = self._event_pos(event)
        w = max(watched.width(), 1)
        h = max(watched.height(), 1)
        u = self.view_rect.left() + (pos.x() / w) * self.view_rect.width()
        v = self.view_rect.top() + (pos.y() / h) * self.view_rect.height()

        new_w = self.view_rect.width() * factor
        new_h = self.view_rect.height() * factor
        new_left = u - (pos.x() / w) * new_w
        new_top = v - (pos.y() / h) * new_h
        self.view_rect = QtCore.QRectF(new_left, new_top, new_w, new_h)
        self.viewChanged.emit(QtCore.QRectF(self.view_rect))

    def _handle_drag(self, watched, event):
        pos = self._event_pos(event)
        if self._drag_last_pos is None:
            self._drag_last_pos = pos
            return
        dx = pos.x() - self._drag_last_pos.x()
        dy = pos.y() - self._drag_last_pos.y()
        self._drag_last_pos = pos
        if dx == 0 and dy == 0:
            return
        w = max(watched.width(), 1)
        h = max(watched.height(), 1)
        du = -dx / w * self.view_rect.width() * self.PAN_SENSITIVITY
        dv = -dy / h * self.view_rect.height() * self.PAN_SENSITIVITY
        self.view_rect = QtCore.QRectF(
            self.view_rect.left() + du, self.view_rect.top() + dv,
            self.view_rect.width(), self.view_rect.height(),
        )
        self.viewChanged.emit(QtCore.QRectF(self.view_rect))


def _estimate_chrome_margins(panel_widget):
    """Best-effort, read-only estimate of how much vertical space Maya's
    own menu bar / toolbar / status bar chrome occupies at the top and
    bottom of the UV Editor panel widget.

    Only used as a fallback when the internal QGraphicsView can't be
    found - in that case the overlay has to anchor to the whole panel
    widget, which includes the "Edit Create Select..." menu row, the icon
    toolbar, and the status line at the bottom. Without subtracting that
    chrome, the mapped UV square ends up letterboxed against the wrong
    (too tall) rectangle and visibly drifts down. Returns (top, bottom)
    in pixels; both default to 0 if nothing recognizable is found, which
    just reproduces the previous (imperfect) behavior rather than making
    things worse."""
    top = 0
    bottom = 0
    try:
        panel_top = panel_widget.mapToGlobal(QtCore.QPoint(0, 0)).y()
        panel_height = panel_widget.height()
        panel_bottom = panel_top + panel_height
        chrome_widgets = []
        for cls in (QtWidgets.QMenuBar, QtWidgets.QToolBar, QtWidgets.QStatusBar):
            chrome_widgets.extend(panel_widget.findChildren(cls))

        for widget in chrome_widgets:
            if not widget.isVisible():
                continue
            widget_top = widget.mapToGlobal(QtCore.QPoint(0, 0)).y()
            widget_bottom = widget_top + widget.height()
            midpoint = panel_top + panel_height // 2
            if widget_bottom <= midpoint:
                top = max(top, widget_bottom - panel_top)
            elif widget_top >= midpoint:
                bottom = max(bottom, panel_bottom - widget_top)
    except Exception:
        return 0, 0

    top = max(top, 0)
    bottom = max(bottom, 0)
    if top + bottom >= panel_widget.height():
        return 0, 0
    return top, bottom


class UVExtractionError(RuntimeError):
    pass


class _ShellData(object):
    """Plain container for one UV shell's geometry. Faces and boundary are
    kept as raw (u, v) float tuples, not Qt types, so this data is cheap
    to hold and re-render from at any zoom/resize without touching Maya."""

    __slots__ = ("faces", "edge_counts", "boundary")

    def __init__(self):
        self.faces = []          # list[list[(u, v)]]
        self.edge_counts = {}    # (idA, idB) -> [count, (pointA, pointB)]
        self.boundary = []       # list[((u, v), (u, v))]


class UVExtractionJob(QtCore.QObject):
    """Reads UV shell geometry from Maya meshes in small time-boxed chunks.

    Runs entirely on Maya's main thread via QTimer.singleShot(0, ...) -
    never on a worker thread, since Maya's Python API must only be touched
    from the main thread. Chunking + a cancel flag keep the UI responsive
    and abortable instead of one long blocking call.

    Only read-only MFnMesh calls are used (getUVs, getAssignedUVs,
    getUvShellsIds). Nothing here can modify, pack, or move UVs.
    """

    progress = QtCore.Signal(int, int, str)   # done, total, message
    finished = QtCore.Signal(list, dict)      # shells, stats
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

        # Per-shape iteration state.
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
                        self._faces_done,
                        self._total_faces_estimate,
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
                    self._faces_done,
                    self._total_faces_estimate,
                    "Reading {} ({} faces, UV set '{}')".format(
                        shape, len(self._uv_counts), uv_set
                    ),
                )
                return True
            except Exception:
                self.progress.emit(
                    self._faces_done,
                    self._total_faces_estimate,
                    "Failed to read {}: {}".format(
                        shape, traceback.format_exc(limit=1)
                    ),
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

                polygon = [(u_vals[i], v_vals[i]) for i in face_ids]
                shell.faces.append(polygon)

                for i in range(count):
                    a = face_ids[i]
                    b = face_ids[(i + 1) % count]
                    key = (a, b) if a < b else (b, a)
                    entry = shell.edge_counts.get(key)
                    if entry is None:
                        point_a = (u_vals[a], v_vals[a])
                        point_b = (u_vals[b], v_vals[b])
                        shell.edge_counts[key] = [1, (point_a, point_b)]
                    else:
                        entry[0] += 1

                self._faces_done += 1
                processed_this_tick += 1

                if self._faces_done > self.HARD_FACE_CAP:
                    raise UVExtractionError(
                        "Face count exceeded the safety limit of {}. "
                        "Select fewer meshes / UVs and try again.".format(
                            self.HARD_FACE_CAP
                        )
                    )

            if self._face_index >= n_faces:
                self._finalize_shape_boundaries()
                self._uv_counts = None  # opens the next shape on next tick

            self.progress.emit(
                self._faces_done,
                self._total_faces_estimate,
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
        stats = {
            "shapes": len(self._shapes),
            "shells": len(self._shells),
            "faces": self._faces_done,
            "elapsed": elapsed,
        }
        self.finished.emit(self._shells, stats)


def _paint_shells(painter, shells, to_screen, resolution, shell_gap, tile_margin,
                   pixels_per_uv_unit, log, max_faces_for_fill):
    """Shared, side-effect-free drawing routine used by both the docked
    canvas and the experimental live overlay. Draws padding strokes, shell
    fills, tile-margin violations and outlines onto whatever QPainter /
    coordinate mapping the caller has already set up. No boolean geometry
    operations, no image buffers beyond the caller's own paint device.

    `pixels_per_uv_unit` must be the caller's actual horizontal scale
    (screen pixels per 1.0 of UV space) so the padding stroke width is
    correct even when the visible UV range isn't exactly 1.0 (e.g. the
    live overlay zoomed out to show several UDIM tiles at once)."""

    padding_color = QtGui.QColor(230, 138, 36, 220)
    shell_color = QtGui.QColor(24, 111, 173, 235)
    violation_color = QtGui.QColor(235, 65, 52, 245)
    outline_pen = QtGui.QPen(QtGui.QColor(242, 248, 255, 255))
    outline_pen.setWidth(1)
    outline_pen.setCosmetic(True)

    total_faces = sum(len(s.faces) for s in shells)
    can_fill = total_faces <= max_faces_for_fill
    if not can_fill:
        log(
            "Face count {} exceeds the safe fill limit ({}); "
            "drawing outlines only.".format(total_faces, max_faces_for_fill)
        )

    gap_uv = max(shell_gap, 0) / max(resolution, 1)

    if gap_uv > 0:
        pen = QtGui.QPen(padding_color)
        pen.setWidthF(max(gap_uv * pixels_per_uv_unit, 0.5))
        pen.setCapStyle(_ROUND_CAP)
        pen.setJoinStyle(_ROUND_JOIN)
        painter.setPen(pen)
        painter.setBrush(_NO_BRUSH)
        for shell in shells:
            _draw_boundary(painter, shell, to_screen)

    if can_fill:
        painter.setPen(_NO_PEN)
        painter.setBrush(shell_color)
        for shell in shells:
            for face in shell.faces:
                painter.drawPolygon(QtGui.QPolygonF([to_screen(u, v) for (u, v) in face]))

    painter.setPen(outline_pen)
    painter.setBrush(_NO_BRUSH)
    for shell in shells:
        _draw_boundary(painter, shell, to_screen)

    return total_faces, can_fill


def _draw_boundary(painter, shell, to_screen):
    lines = [QtCore.QLineF(to_screen(*a), to_screen(*b)) for (a, b) in shell.boundary]
    batch = 4096
    for start in range(0, len(lines), batch):
        painter.drawLines(lines[start:start + batch])


class UVCanvas(QtWidgets.QWidget):
    """Renders UV shells and padding zones onto a small, widget-sized
    QPixmap - never onto an image sized to the texture resolution, and
    never through Maya's native UV Editor panel.

    The heavy per-face drawing happens once per data/resize change and is
    cached; paintEvent itself only blits the cached pixmap, so panning /
    resizing the window stays cheap.
    """

    MAX_CANVAS_PIXELS = 4096
    MAX_FACES_FOR_FILL = 120000

    def __init__(self, parent=None, log_callback=None):
        super(UVCanvas, self).__init__(parent)
        self.setMinimumSize(300, 300)
        self._log = log_callback or (lambda msg: None)

        self._shells = []
        self._resolution = 2048
        self._tile_u = 0
        self._tile_v = 0
        self._shell_gap = 16
        self._tile_margin = 8

        self._pixmap = None

    def clear(self):
        self._shells = []
        self._pixmap = None
        self.update()

    def set_data(self, shells, resolution, tile_u, tile_v, shell_gap, tile_margin):
        self._shells = shells
        self._resolution = max(resolution, 1)
        self._tile_u = tile_u
        self._tile_v = tile_v
        self._shell_gap = shell_gap
        self._tile_margin = tile_margin
        self._rebuild_pixmap()
        self.update()

    def resizeEvent(self, event):
        super(UVCanvas, self).resizeEvent(event)
        if self._shells:
            self._rebuild_pixmap()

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
                self.rect(),
                _ALIGN_CENTER,
                "No overlay data.\nSelect a mesh and press Generate / Refresh.",
            )
        painter.end()

    def _rebuild_pixmap(self):
        if not self._shells:
            self._pixmap = None
            return

        try:
            t0 = time.time()
            side = max(64, min(self.width(), self.height(), self.MAX_CANVAS_PIXELS))
            pixmap = QtGui.QPixmap(side, side)
            pixmap.fill(QtGui.QColor(8, 25, 48))

            painter = QtGui.QPainter(pixmap)
            painter.setRenderHint(_ANTIALIASING, False)

            scale = float(side)

            def to_screen(u, v):
                x = (u - self._tile_u) * scale
                y = (1.0 - (v - self._tile_v)) * scale
                return QtCore.QPointF(x, y)

            resolution = max(self._resolution, 1)
            margin_px = max(self._tile_margin, 0) / resolution * scale

            tile_rect = QtCore.QRectF(0, 0, side, side)
            safe_rect = QtCore.QRectF(
                margin_px,
                margin_px,
                max(side - margin_px * 2, 0.0),
                max(side - margin_px * 2, 0.0),
            )

            padding_color = QtGui.QColor(230, 138, 36, 220)
            violation_color = QtGui.QColor(235, 65, 52, 245)

            painter.fillRect(tile_rect, padding_color)
            if safe_rect.width() > 0 and safe_rect.height() > 0:
                painter.fillRect(safe_rect, QtGui.QColor(8, 25, 48))

            total_faces, can_fill = _paint_shells(
                painter, self._shells, to_screen, resolution,
                self._shell_gap, self._tile_margin,
                side, self._log, self.MAX_FACES_FOR_FILL,
            )

            if can_fill and margin_px > 0:
                unsafe_region = QtGui.QRegion(tile_rect.toRect()).subtracted(
                    QtGui.QRegion(safe_rect.toRect())
                )
                painter.setClipRegion(unsafe_region)
                painter.setPen(_NO_PEN)
                painter.setBrush(violation_color)
                for shell in self._shells:
                    for face in shell.faces:
                        painter.drawPolygon(
                            QtGui.QPolygonF([to_screen(u, v) for (u, v) in face])
                        )
                painter.setClipping(False)

            safe_pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 230))
            safe_pen.setWidth(2)
            safe_pen.setStyle(_DASH_LINE)
            painter.setPen(safe_pen)
            painter.setBrush(_NO_BRUSH)
            painter.drawRect(safe_rect)

            painter.end()
            self._pixmap = pixmap

            elapsed_ms = (time.time() - t0) * 1000.0
            self._log(
                "Rendered {} shells / {} faces in {:.1f} ms".format(
                    len(self._shells), total_faces, elapsed_ms
                )
            )
        except Exception:
            self._log("Render failed:\n" + traceback.format_exc())
            self._pixmap = None


class UVEditorOverlay(QtWidgets.QWidget):
    """EXPERIMENTAL. A frameless, translucent, always-on-top window that
    tries to sit visually on top of Maya's real UV Editor panel.

    Safety guarantees that still hold here:
      - Never calls `textureWindow(..., loadImage=...)` or any command
        that writes into the UV Editor panel.
      - Never allocates an image sized to the texture resolution; the
        paint surface is this window, sized to match the panel on screen.
      - No QPainterPath boolean operations.

    What is NOT guaranteed:
      - Finding the internal QGraphicsView relies on Maya's current Qt
        widget tree, which is not public API and can change between Maya
        versions/service packs. If it can't be found, or its reported
        scene rect looks degenerate, this falls back to a fixed 0..1 UV
        frame rather than guessing.
      - Even when found, the exact axis orientation of that view was not
        verified against a live Maya session - use "Flip V" / offset /
        scale controls to calibrate if the overlay looks mirrored or
        offset from the real shells.
    """

    POLL_MS = 66
    MAX_TILE_LINES = 50  # cap tile-grid iteration if the user zooms far out
    RAISE_EVERY_N_TICKS = 5  # re-assert stays-on-top periodically (Windows can drop it)
    RESCAN_EVERY_N_TICKS = 15  # ~1s at POLL_MS=66; retry finding the QGraphicsView

    # sync_mode strings: "live" (QGraphicsView transform), "tracked"
    # (wheel/drag event-filter approximation), "fixed" (static 0..1)
    statusChanged = QtCore.Signal(str)

    def __init__(self, log_callback=None, parent=None):
        super(UVEditorOverlay, self).__init__(
            parent, _FRAMELESS | _TOOL_WINDOW | _STAYS_ON_TOP
        )
        self.setAttribute(_WA_TRANSLUCENT, True)
        self.setAttribute(_WA_SHOW_NO_ACTIVATE, True)
        self._log = log_callback or (lambda msg: None)
        self._tick_count = 0

        self._shells = []
        self._resolution = 2048
        self._shell_gap = 16
        self._tile_margin = 8

        self._panel_name = None
        self._graphics_view = None
        self._scene_rect = None
        self._live_sync_ok = False
        self._missing_logged = False

        self._canvas_widget = None
        self._input_tracker = None
        self._tracked_rect = None
        self._canvas_found_tick = None
        self._rescan_backoff = 1
        self._log_throttle = {}

        self._sync_mode = "fixed"

        self._flip_v = False
        self._manual_offset = QtCore.QPointF(0.0, 0.0)
        self._manual_scale = 1.0

        self._timer = QtCore.QTimer(self)
        self._timer.setInterval(self.POLL_MS)
        self._timer.timeout.connect(self._sync)

        self.set_click_through(True)

    # -- configuration ------------------------------------------------
    def set_click_through(self, enabled):
        self.setAttribute(_WA_TRANSPARENT_MOUSE, enabled)

    def set_flip_v(self, enabled):
        self._flip_v = enabled
        self.update()

    def set_manual_offset(self, dx, dy):
        self._manual_offset = QtCore.QPointF(dx, dy)
        self.update()

    def set_manual_scale(self, scale):
        self._manual_scale = max(scale, 0.05)
        self.update()

    def set_data(self, shells, resolution, shell_gap, tile_margin):
        self._shells = shells
        self._resolution = max(resolution, 1)
        self._shell_gap = shell_gap
        self._tile_margin = tile_margin
        self.update()

    def is_live_sync_active(self):
        return self._live_sync_ok

    def _log_once_per(self, key, message, min_interval=5.0):
        """Rate-limited logging keyed by `key`. Used for conditions that
        can legitimately repeat every tick (e.g. a widget dying over and
        over) so the log/Script Editor doesn't get hammered with identical
        lines - the underlying condition is still handled every tick,
        only the logging is throttled."""
        now = time.time()
        last = self._log_throttle.get(key, 0.0)
        if now - last >= min_interval:
            self._log_throttle[key] = now
            self._log(message)

    def sync_mode(self):
        return self._sync_mode

    def reset_tracking(self):
        """Resynchronize approximate wheel/drag tracking to a known 0..1
        baseline. Call this right after pressing Frame All in the real
        UV Editor - only meaningful in "tracked" sync mode."""
        if self._input_tracker is not None:
            self._input_tracker.reset()
            self._log("View tracking reset to 0..1 - make sure you just pressed Frame All.")

    # -- lifecycle ------------------------------------------------------
    def start(self):
        self._panel_name = _uv_editor_panel()
        if not self._panel_name:
            self._log("UV Editor panel not found. Open Panels > UV Editor first.")
            return False

        panel_widget = _uv_editor_qwidget(self._panel_name)
        self._graphics_view = _find_graphics_view(panel_widget) if panel_widget else None
        self._canvas_widget = None
        self._teardown_tracker()

        if self._graphics_view is not None:
            self._log("Found an internal UV Editor view - attempting live pan/zoom sync.")
        else:
            self._log(
                "Could not locate the UV Editor's internal view widget. "
                "Falling back to approximate wheel/drag tracking."
            )
            if panel_widget is not None:
                _debug_dump_widget_tree(panel_widget, self._log)
                self._canvas_widget = _find_uv_canvas_widget(panel_widget)
                if self._canvas_widget is not None:
                    try:
                        self._input_tracker = UVInputTracker(self)
                        self._input_tracker.viewChanged.connect(self._on_tracked_view_changed)
                        self._canvas_widget.installEventFilter(self._input_tracker)
                        self._log(
                            "Installed a read-only wheel/drag tracker on the UV "
                            "canvas widget - pan/zoom will be approximate; use "
                            "'Reset tracking' after pressing Frame All to "
                            "resynchronize."
                        )
                    except Exception:
                        self._log(
                            "Could not install the input tracker:\n"
                            + traceback.format_exc()
                        )
                        self._input_tracker = None
                else:
                    self._log(
                        "Could not identify a canvas widget either; overlay "
                        "will show a static 0..1 frame."
                    )

        self._tick_count = 0
        self.show()
        self.raise_()
        self._sync()
        self._timer.start()
        return True

    def stop(self):
        self._timer.stop()
        self.hide()
        self._teardown_tracker()
        self._panel_name = None
        self._graphics_view = None
        self._canvas_widget = None
        self._canvas_found_tick = None
        self._rescan_backoff = 1
        self._log_throttle = {}
        self._live_sync_ok = False
        self._missing_logged = False
        self._tick_count = 0
        self._sync_mode = "fixed"

    def _teardown_tracker(self):
        if self._input_tracker is not None and self._canvas_widget is not None:
            try:
                self._canvas_widget.removeEventFilter(self._input_tracker)
            except Exception:
                pass
        self._input_tracker = None
        self._tracked_rect = None

    def _on_tracked_view_changed(self, rect):
        self._tracked_rect = rect
        self.update()

    def closeEvent(self, event):
        self.stop()
        super(UVEditorOverlay, self).closeEvent(event)

    # -- sync ------------------------------------------------------
    def _sync(self):
        try:
            self._tick_count += 1

            panel_widget = _uv_editor_qwidget(self._panel_name) if self._panel_name else None

            # Maya can tear down and rebuild the UV Editor's internal
            # widgets (panel refresh, redock, tab switch). A cached
            # reference to a destroyed one raises RuntimeError on any
            # method call - drop it here and let the code below search
            # again, instead of hitting (and logging) the same dead
            # object on every tick.
            if self._graphics_view is not None and not _widget_alive(self._graphics_view):
                self._log_once_per(
                    "gv_destroyed",
                    "UV Editor's internal view widget was destroyed; searching again.",
                )
                self._graphics_view = None
                self._live_sync_ok = False
                self._scene_rect = None

            if self._canvas_widget is not None and not _widget_alive(self._canvas_widget):
                # If the widget we found didn't even survive one full
                # rescan interval, Maya is very likely recreating it
                # constantly (a transient/per-redraw widget, not the real
                # persistent canvas) - back off instead of hammering the
                # search + reinstall every tick.
                survived = (
                    self._canvas_found_tick is not None
                    and (self._tick_count - self._canvas_found_tick)
                    >= self.RESCAN_EVERY_N_TICKS
                )
                self._rescan_backoff = 1 if survived else min(self._rescan_backoff * 2, 32)
                self._log_once_per(
                    "canvas_destroyed",
                    "UV Editor canvas widget keeps getting destroyed/recreated "
                    "(likely transient, not the real canvas); backing off "
                    "retries to every ~{:.0f}s.".format(
                        self.RESCAN_EVERY_N_TICKS * self._rescan_backoff * self.POLL_MS / 1000.0
                    ),
                )
                self._teardown_tracker()
                self._canvas_widget = None
                self._canvas_found_tick = None

            effective_rescan_ticks = self.RESCAN_EVERY_N_TICKS * self._rescan_backoff
            if (
                self._graphics_view is None
                and panel_widget is not None
                and self._tick_count % effective_rescan_ticks == 0
            ):
                # Maya can create the UV Editor's internal QGraphicsView
                # lazily, so a single lookup in start() can miss it. Keep
                # retrying at a low frequency (read-only) until found.
                found = _find_graphics_view(panel_widget)
                if found is not None:
                    self._graphics_view = found
                    self._log(
                        "Found the UV Editor's internal view widget - "
                        "switching to live pan/zoom sync."
                    )
                elif self._canvas_widget is None:
                    # No QGraphicsView (still) and no tracked canvas widget
                    # either (e.g. it was just torn down above) - retry the
                    # heuristic canvas search and reinstall the tracker.
                    candidate = _find_uv_canvas_widget(panel_widget)
                    if candidate is not None:
                        self._canvas_widget = candidate
                        self._canvas_found_tick = self._tick_count
                        try:
                            self._input_tracker = UVInputTracker(self)
                            self._input_tracker.viewChanged.connect(
                                self._on_tracked_view_changed
                            )
                            self._canvas_widget.installEventFilter(self._input_tracker)
                            self._log_once_per(
                                "tracker_reinstalled",
                                "Re-installed the wheel/drag tracker on a "
                                "newly found canvas widget.",
                            )
                        except Exception:
                            self._input_tracker = None

            anchor = None
            if self._graphics_view is not None:
                # viewport() is the actual drawable area, excluding the
                # view's own frame/scrollbar margins - anchoring to the
                # QGraphicsView itself can bleed a few pixels into
                # whatever sits above it (e.g. the UV Editor toolbar).
                try:
                    anchor = self._graphics_view.viewport()
                except Exception:
                    anchor = None
                if anchor is None:
                    anchor = self._graphics_view
            if anchor is None and self._canvas_widget is not None:
                # The heuristic canvas widget (see _find_uv_canvas_widget)
                # is a tighter, more accurate anchor than the whole panel
                # widget, and is what the input tracker is attached to.
                anchor = self._canvas_widget
            if anchor is None:
                anchor = panel_widget

            if anchor is None:
                if not self._missing_logged:
                    self._log("UV Editor panel is no longer available; pausing overlay.")
                    self._missing_logged = True
                self.hide()
                return

            self._missing_logged = False

            # Last-resort guard: even after the checks above, `anchor`
            # could still die between being selected and used (e.g. Maya
            # tears it down mid-tick). Drop all cached widget references
            # on failure so the next tick searches from scratch instead of
            # repeating the same error forever.
            try:
                top_left = anchor.mapToGlobal(QtCore.QPoint(0, 0))
                size = anchor.size()
            except RuntimeError:
                self._log("Anchor widget was destroyed mid-sync; resetting.")
                self._graphics_view = None
                self._teardown_tracker()
                self._canvas_widget = None
                self._live_sync_ok = False
                self._scene_rect = None
                return

            if size.width() <= 0 or size.height() <= 0:
                return

            anchor_x, anchor_y = top_left.x(), top_left.y()
            anchor_w, anchor_h = size.width(), size.height()

            # If we had to fall back to the whole panel widget (no
            # QGraphicsView found), that widget includes Maya's own menu
            # row / icon toolbar / status line - exclude that chrome so
            # the mapped UV square isn't letterboxed against a rect that's
            # taller than the actual drawable area.
            if self._graphics_view is None and anchor is panel_widget:
                top_margin, bottom_margin = _estimate_chrome_margins(panel_widget)
                if top_margin + bottom_margin < anchor_h:
                    anchor_y += top_margin
                    anchor_h -= (top_margin + bottom_margin)

            if not self.isVisible():
                self.show()
            self.setGeometry(anchor_x, anchor_y, anchor_w, anchor_h)

            # WindowStaysOnTopHint is not always reliably enforced by every
            # window manager (Windows in particular can silently drop a
            # tool window behind others after focus changes elsewhere).
            # Re-asserting raise_() periodically is a common, harmless
            # workaround - it never touches Maya, only our own window.
            if self._tick_count % self.RAISE_EVERY_N_TICKS == 0:
                self.raise_()

            previous_mode = self._sync_mode
            self._live_sync_ok = False
            if self._graphics_view is not None:
                try:
                    viewport_rect = self._graphics_view.viewport().rect()
                    scene_rect = self._graphics_view.mapToScene(viewport_rect).boundingRect()
                    width = abs(scene_rect.width())
                    height = abs(scene_rect.height())
                    if 1e-6 < width < 1e6 and 1e-6 < height < 1e6:
                        self._scene_rect = scene_rect
                        self._live_sync_ok = True
                except Exception:
                    self._live_sync_ok = False

            if self._live_sync_ok:
                self._sync_mode = "live"
            elif self._input_tracker is not None:
                self._sync_mode = "tracked"
            else:
                self._sync_mode = "fixed"

            if self._sync_mode != previous_mode:
                self.statusChanged.emit(self._sync_mode)

            self.update()
        except Exception:
            self._log("Overlay sync error:\n" + traceback.format_exc())

    # -- paint ------------------------------------------------------
    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(_ANTIALIASING, False)

        if not self._shells:
            painter.end()
            return

        width = float(self.width())
        height = float(self.height())
        if width <= 0 or height <= 0:
            painter.end()
            return

        try:
            source_rect = None
            if self._live_sync_ok and self._scene_rect is not None:
                source_rect = self._scene_rect
            elif self._sync_mode == "tracked" and self._tracked_rect is not None:
                source_rect = self._tracked_rect

            if source_rect is not None:
                u_min = source_rect.left()
                u_max = source_rect.right()
                if self._flip_v:
                    v_min = -source_rect.bottom()
                    v_max = -source_rect.top()
                else:
                    v_min = source_rect.top()
                    v_max = source_rect.bottom()
            else:
                u_min, u_max = 0.0, 1.0
                v_min, v_max = 0.0, 1.0

            u_range = max(u_max - u_min, 1e-6)
            v_range = max(v_max - v_min, 1e-6)

            # Maya's UV Editor always keeps UV space at 1:1 aspect and
            # letterboxes/pillarboxes to fit a non-square panel. Scaling
            # u and v independently (matching width/height exactly)
            # would stretch circles into ellipses whenever the panel
            # isn't square - use one uniform scale instead and center
            # the result, mirroring how Maya itself frames the view.
            uniform_scale = min(width / u_range, height / v_range) * self._manual_scale
            scale_x = uniform_scale
            scale_y = uniform_scale
            content_width = u_range * scale_x
            content_height = v_range * scale_y
            center_x = (width - content_width) / 2.0
            center_y = (height - content_height) / 2.0

            def to_screen(u, v):
                x = (u - u_min) * scale_x + center_x + self._manual_offset.x()
                y = (v_max - v) * scale_y + center_y + self._manual_offset.y()
                return QtCore.QPointF(x, y)

            resolution = max(self._resolution, 1)
            margin_uv = max(self._tile_margin, 0) / resolution

            padding_color = QtGui.QColor(230, 138, 36, 170)
            violation_color = QtGui.QColor(235, 65, 52, 190)

            tile_u_start = int(u_min) - 1
            tile_u_end = int(u_max) + 1
            tile_v_start = int(v_min) - 1
            tile_v_end = int(v_max) + 1
            n_tiles_u = min(tile_u_end - tile_u_start, self.MAX_TILE_LINES)
            n_tiles_v = min(tile_v_end - tile_v_start, self.MAX_TILE_LINES)

            safe_rects = []
            for ti in range(n_tiles_u):
                tu = tile_u_start + ti
                for tj in range(n_tiles_v):
                    tv = tile_v_start + tj
                    tile_screen = QtCore.QRectF(
                        to_screen(tu, tv + 1), to_screen(tu + 1, tv)
                    ).normalized()
                    if not tile_screen.intersects(self.rect()):
                        continue
                    painter.fillRect(tile_screen, padding_color)
                    margin_screen_x = margin_uv * scale_x
                    margin_screen_y = margin_uv * scale_y
                    safe_rect = tile_screen.adjusted(
                        margin_screen_x, margin_screen_y,
                        -margin_screen_x, -margin_screen_y,
                    )
                    if safe_rect.width() > 0 and safe_rect.height() > 0:
                        # Punch a transparent hole for the safe area. Plain
                        # SourceOver compositing would ignore an alpha=0
                        # fill (destination is left unchanged), so this
                        # needs CompositionMode_Clear to actually erase the
                        # orange margin fill underneath.
                        prev_mode = painter.compositionMode()
                        painter.setCompositionMode(_COMPOSITION_CLEAR)
                        painter.fillRect(safe_rect, _TRANSPARENT_COLOR)
                        painter.setCompositionMode(prev_mode)
                        safe_rects.append(safe_rect)

            total_faces, can_fill = _paint_shells(
                painter, self._shells, to_screen, resolution,
                self._shell_gap, self._tile_margin,
                scale_x, self._log, UVCanvas.MAX_FACES_FOR_FILL,
            )

            if can_fill and safe_rects:
                full_region = QtGui.QRegion(self.rect())
                safe_region = QtGui.QRegion()
                for rect in safe_rects:
                    safe_region = safe_region.united(QtGui.QRegion(rect.toRect()))
                unsafe_region = full_region.subtracted(safe_region)
                painter.setClipRegion(unsafe_region)
                painter.setPen(_NO_PEN)
                painter.setBrush(violation_color)
                for shell in self._shells:
                    for face in shell.faces:
                        painter.drawPolygon(
                            QtGui.QPolygonF([to_screen(u, v) for (u, v) in face])
                        )
                painter.setClipping(False)

            safe_pen = QtGui.QPen(QtGui.QColor(255, 255, 255, 200))
            safe_pen.setWidth(2)
            safe_pen.setStyle(_DASH_LINE)
            painter.setPen(safe_pen)
            painter.setBrush(_NO_BRUSH)
            for rect in safe_rects:
                painter.drawRect(rect)

        except Exception:
            self._log("Overlay render failed:\n" + traceback.format_exc())
        finally:
            painter.end()


class UVPaddingViewerWindow(MayaQWidgetDockableMixin, QtWidgets.QWidget):
    """Standalone dockable viewer, plus an opt-in experimental toggle for
    the live UV Editor overlay. The dockable panel itself never touches
    Maya's native UV Editor."""

    def __init__(self, parent=None):
        super(UVPaddingViewerWindow, self).__init__(parent)
        self.setObjectName(WINDOW_OBJECT)
        self.setWindowTitle(WINDOW_TITLE)
        self._job = None
        self._editor_overlay = None
        self._last_shells = None
        self._last_params = None
        self._build_ui()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)

        form = QtWidgets.QFormLayout()

        self.resolution_spin = QtWidgets.QSpinBox()
        self.resolution_spin.setRange(MIN_RESOLUTION, MAX_RESOLUTION)
        self.resolution_spin.setValue(2048)
        form.addRow("Texture Resolution", self.resolution_spin)

        self.shell_gap_spin = QtWidgets.QSpinBox()
        self.shell_gap_spin.setRange(0, 4096)
        self.shell_gap_spin.setValue(16)
        form.addRow("Shell Gap (px)", self.shell_gap_spin)

        self.tile_margin_spin = QtWidgets.QSpinBox()
        self.tile_margin_spin.setRange(0, 4096)
        self.tile_margin_spin.setValue(8)
        form.addRow("Tile Margin (px)", self.tile_margin_spin)

        tile_container = QtWidgets.QWidget()
        tile_row = QtWidgets.QHBoxLayout(tile_container)
        tile_row.setContentsMargins(0, 0, 0, 0)
        self.tile_u_spin = QtWidgets.QSpinBox()
        self.tile_u_spin.setRange(-50, 50)
        self.tile_u_spin.setValue(0)
        self.tile_v_spin = QtWidgets.QSpinBox()
        self.tile_v_spin.setRange(-50, 50)
        self.tile_v_spin.setValue(0)
        tile_row.addWidget(self.tile_u_spin)
        tile_row.addWidget(self.tile_v_spin)
        form.addRow("Tile U / V", tile_container)

        layout.addLayout(form)

        btn_row = QtWidgets.QHBoxLayout()
        self.generate_btn = QtWidgets.QPushButton("Generate / Refresh")
        self.generate_btn.clicked.connect(self._on_generate)
        self.cancel_btn = QtWidgets.QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.cancel_btn.setEnabled(False)
        self.clear_btn = QtWidgets.QPushButton("Clear")
        self.clear_btn.clicked.connect(self._on_clear)
        btn_row.addWidget(self.generate_btn)
        btn_row.addWidget(self.cancel_btn)
        btn_row.addWidget(self.clear_btn)
        layout.addLayout(btn_row)

        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        overlay_group = QtWidgets.QGroupBox("Live overlay on real UV Editor (experimental)")
        overlay_layout = QtWidgets.QVBoxLayout(overlay_group)

        self.overlay_enable_chk = QtWidgets.QCheckBox("Show on real UV Editor")
        self.overlay_enable_chk.toggled.connect(self._on_overlay_toggle)
        overlay_layout.addWidget(self.overlay_enable_chk)

        chk_row = QtWidgets.QHBoxLayout()
        self.overlay_clickthrough_chk = QtWidgets.QCheckBox("Click-through")
        self.overlay_clickthrough_chk.setChecked(True)
        self.overlay_clickthrough_chk.toggled.connect(self._apply_overlay_settings)
        self.overlay_flipv_chk = QtWidgets.QCheckBox("Flip V")
        self.overlay_flipv_chk.toggled.connect(self._apply_overlay_settings)
        chk_row.addWidget(self.overlay_clickthrough_chk)
        chk_row.addWidget(self.overlay_flipv_chk)
        overlay_layout.addLayout(chk_row)

        calib_form = QtWidgets.QFormLayout()
        calib_row = QtWidgets.QHBoxLayout()
        self.overlay_offset_x = QtWidgets.QDoubleSpinBox()
        self.overlay_offset_x.setRange(-2000.0, 2000.0)
        self.overlay_offset_x.setValue(0.0)
        self.overlay_offset_x.valueChanged.connect(self._apply_overlay_settings)
        self.overlay_offset_y = QtWidgets.QDoubleSpinBox()
        self.overlay_offset_y.setRange(-2000.0, 2000.0)
        self.overlay_offset_y.setValue(0.0)
        self.overlay_offset_y.valueChanged.connect(self._apply_overlay_settings)
        calib_row.addWidget(self.overlay_offset_x)
        calib_row.addWidget(self.overlay_offset_y)
        calib_form.addRow("Offset X / Y (px)", calib_row)

        self.overlay_scale_spin = QtWidgets.QDoubleSpinBox()
        self.overlay_scale_spin.setRange(0.1, 5.0)
        self.overlay_scale_spin.setSingleStep(0.05)
        self.overlay_scale_spin.setValue(1.0)
        self.overlay_scale_spin.valueChanged.connect(self._apply_overlay_settings)
        calib_form.addRow("Scale", self.overlay_scale_spin)
        overlay_layout.addLayout(calib_form)

        self.overlay_reset_tracking_btn = QtWidgets.QPushButton(
            "Reset tracking (press Frame All in UV Editor first)"
        )
        self.overlay_reset_tracking_btn.clicked.connect(self._on_reset_tracking)
        overlay_layout.addWidget(self.overlay_reset_tracking_btn)

        self.overlay_status_label = QtWidgets.QLabel("Inactive")
        self.overlay_status_label.setStyleSheet("color: #999;")
        overlay_layout.addWidget(self.overlay_status_label)

        layout.addWidget(overlay_group)

        splitter = QtWidgets.QSplitter(_VERTICAL)
        self.canvas = UVCanvas(log_callback=self._log)
        splitter.addWidget(self.canvas)

        self.log_view = QtWidgets.QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(500)
        self.log_view.setFixedHeight(120)
        splitter.addWidget(self.log_view)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 1)

        layout.addWidget(splitter, 1)

        legend = QtWidgets.QLabel(
            "Blue = UV shells   Orange = padding zone   "
            "Red = inside unsafe tile margin   White = outlines / safe boundary\n"
            "Touching orange zones = insufficient shell gap."
        )
        legend.setWordWrap(True)
        layout.addWidget(legend)

    # -- logging ----------------------------------------------------
    def _log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.log_view.appendPlainText("[{}] {}".format(timestamp, message))
        try:
            om.MGlobal.displayInfo("UV Padding Viewer: {}".format(message))
        except Exception:
            pass

    def _set_busy(self, busy):
        self.generate_btn.setEnabled(not busy)
        self.cancel_btn.setEnabled(busy)
        self.progress_bar.setVisible(busy)
        if not busy:
            self.progress_bar.setValue(0)

    # -- generate / cancel / clear ------------------------------------
    def _on_generate(self):
        try:
            resolution = self.resolution_spin.value()
            shell_gap = self.shell_gap_spin.value()
            tile_margin = self.tile_margin_spin.value()
            tile_u = self.tile_u_spin.value()
            tile_v = self.tile_v_spin.value()

            if tile_margin * 2 >= resolution:
                self._log("Error: tile margin must be smaller than half the resolution.")
                return

            shapes = _selected_mesh_shapes()
            if not shapes:
                self._log("Error: select a polygon mesh or UV components first.")
                return

            if self._job is not None:
                self._job.cancel()
                self._job = None

            udim = 1001 + tile_u + tile_v * 10
            self._log(
                "Starting extraction for {} shape(s), tile UDIM {}...".format(
                    len(shapes), udim
                )
            )
            self._set_busy(True)

            job = UVExtractionJob(shapes)
            job.progress.connect(self._on_progress)
            job.finished.connect(
                lambda shells, stats: self._on_finished(
                    shells, stats, resolution, tile_u, tile_v, shell_gap, tile_margin
                )
            )
            job.failed.connect(self._on_failed)
            job.cancelled.connect(self._on_cancelled)
            self._job = job
            job.start()
        except Exception:
            self._log("Generate failed:\n" + traceback.format_exc())
            self._set_busy(False)

    def _on_cancel(self):
        if self._job is not None:
            self._job.cancel()
            self._log("Cancelling...")

    def _on_clear(self):
        if self._job is not None:
            self._job.cancel()
            self._job = None
        self.canvas.clear()
        self._last_shells = None
        self._last_params = None
        if self._editor_overlay is not None:
            self._editor_overlay.set_data([], 2048, 16, 8)
        self._set_busy(False)
        self._log("Cleared.")

    def _on_progress(self, done, total, message):
        if total > 0:
            self.progress_bar.setValue(min(100, int(done * 100 / total)))
        self._log(message)

    def _on_finished(self, shells, stats, resolution, tile_u, tile_v, shell_gap, tile_margin):
        self._job = None
        self._set_busy(False)
        self._log(
            "Done: {} shape(s), {} shell(s), {} face(s) in {:.2f}s".format(
                stats.get("shapes", 0),
                stats.get("shells", 0),
                stats.get("faces", 0),
                stats.get("elapsed", 0.0),
            )
        )
        if not shells:
            self._log("No UV faces found in the selection.")
            self.canvas.clear()
            return
        try:
            self.canvas.set_data(shells, resolution, tile_u, tile_v, shell_gap, tile_margin)
            self._last_shells = shells
            self._last_params = (resolution, shell_gap, tile_margin)
            self._push_overlay_data()
        except Exception:
            self._log("Render failed:\n" + traceback.format_exc())

    def _on_failed(self, message):
        self._job = None
        self._set_busy(False)
        self._log("Failed: {}".format(message))
        cmds.warning("UV Padding Viewer: extraction failed. See log panel for details.")

    def _on_cancelled(self):
        self._job = None
        self._set_busy(False)
        self._log("Cancelled.")

    # -- live overlay --------------------------------------------------
    _SYNC_MODE_LABELS = {
        "live": "live zoom sync",
        "tracked": "approximate tracking (wheel/drag observed)",
        "fixed": "fixed 0..1 frame (static)",
    }

    def _on_overlay_toggle(self, checked):
        try:
            if checked:
                if self._editor_overlay is None:
                    self._editor_overlay = UVEditorOverlay(log_callback=self._log)
                    self._editor_overlay.statusChanged.connect(self._on_overlay_status_changed)
                ok = self._editor_overlay.start()
                if not ok:
                    self.overlay_enable_chk.blockSignals(True)
                    self.overlay_enable_chk.setChecked(False)
                    self.overlay_enable_chk.blockSignals(False)
                    self.overlay_status_label.setText("Inactive - UV Editor panel not found")
                    return
                self._apply_overlay_settings()
                self._push_overlay_data()
                sync_state = self._SYNC_MODE_LABELS.get(
                    self._editor_overlay.sync_mode(), self._editor_overlay.sync_mode()
                )
                self.overlay_status_label.setText("Active - {}".format(sync_state))
            else:
                if self._editor_overlay is not None:
                    self._editor_overlay.stop()
                self.overlay_status_label.setText("Inactive")
        except Exception:
            self._log("Overlay toggle failed:\n" + traceback.format_exc())

    def _on_overlay_status_changed(self, sync_mode):
        if not self.overlay_enable_chk.isChecked():
            return
        sync_state = self._SYNC_MODE_LABELS.get(sync_mode, sync_mode)
        self.overlay_status_label.setText("Active - {}".format(sync_state))
        self._log("Overlay sync state changed: {}".format(sync_state))

    def _on_reset_tracking(self):
        if self._editor_overlay is not None:
            self._editor_overlay.reset_tracking()
        else:
            self._log("Enable the overlay first.")

    def _apply_overlay_settings(self, *_args):
        if self._editor_overlay is None:
            return
        try:
            self._editor_overlay.set_click_through(self.overlay_clickthrough_chk.isChecked())
            self._editor_overlay.set_flip_v(self.overlay_flipv_chk.isChecked())
            self._editor_overlay.set_manual_offset(
                self.overlay_offset_x.value(), self.overlay_offset_y.value()
            )
            self._editor_overlay.set_manual_scale(self.overlay_scale_spin.value())
        except Exception:
            self._log("Applying overlay settings failed:\n" + traceback.format_exc())

    def _push_overlay_data(self):
        if self._editor_overlay is not None and self._last_shells is not None:
            resolution, shell_gap, tile_margin = self._last_params
            self._editor_overlay.set_data(self._last_shells, resolution, shell_gap, tile_margin)

    # -- teardown ------------------------------------------------------
    def dockCloseEventTriggered(self):
        if self._job is not None:
            self._job.cancel()
            self._job = None
        if self._editor_overlay is not None:
            self._editor_overlay.stop()

    def closeEvent(self, event):
        if self._job is not None:
            self._job.cancel()
            self._job = None
        if self._editor_overlay is not None:
            self._editor_overlay.stop()
        super(UVPaddingViewerWindow, self).closeEvent(event)


_viewer_instance = None


def show_ui():
    """Open (or re-open) the UV Padding Viewer."""
    global _viewer_instance
    try:
        workspace_name = WINDOW_OBJECT + "WorkspaceControl"
        if cmds.workspaceControl(workspace_name, exists=True):
            cmds.deleteUI(workspace_name)
    except Exception:
        pass

    try:
        _viewer_instance = UVPaddingViewerWindow()
        try:
            _viewer_instance.show(dockable=True, area="right", floating=False, width=440)
        except Exception:
            _log_module("Dockable mode failed, opening as a floating window instead.")
            _viewer_instance.show()
        return _viewer_instance
    except Exception:
        traceback.print_exc()
        cmds.warning("UV Padding Viewer failed to open. See Script Editor for details.")
        return None


def close_ui():
    """Fully remove the viewer and the live overlay (if active). Since
    neither ever writes into Maya's native UV Editor, this is the entire
    cleanup - there is nothing else to undo."""
    global _viewer_instance
    try:
        if _viewer_instance is not None:
            _viewer_instance.dockCloseEventTriggered()
    except Exception:
        pass
    try:
        workspace_name = WINDOW_OBJECT + "WorkspaceControl"
        if cmds.workspaceControl(workspace_name, exists=True):
            cmds.deleteUI(workspace_name)
        elif cmds.window(WINDOW_OBJECT, exists=True):
            cmds.deleteUI(WINDOW_OBJECT)
    except Exception:
        pass
    _viewer_instance = None
