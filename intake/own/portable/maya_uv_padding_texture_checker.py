"""Static UV padding checker for Autodesk Maya 2026.

The tool rasterizes the selected meshes' current UV set at a target texture
resolution (512 by default), checks shell-to-shell clearance and tile margin,
writes a diagnostic PNG, and loads that PNG as the UV Editor's Editor Image.

It deliberately has no overlay widget, event filter, timer, callback, worker
thread, or material assignment.  Move UVs, then press Generate / Refresh again.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import sys
import tempfile
import traceback

import maya.api.OpenMaya as om
import maya.cmds as cmds
import maya.OpenMayaUI as omui

try:
    import numpy as np
except ImportError as error:
    raise RuntimeError(
        "UV Padding Texture Checker requires NumPy. Maya 2026 normally "
        "includes it. Original error: {}".format(error)
    )

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance


WINDOW_NAME = "uvPaddingTextureCheckerWindow"
WINDOW_TITLE = "UV Padding Checker"
DEFAULT_RESOLUTION = 512
DEFAULT_RENDER_RESOLUTION = 1024
DEFAULT_SHELL_GAP = 4
DEFAULT_TILE_MARGIN = 2

# Palette. Opaque on purpose so Maya's colour management cannot wash it
# out. The check is unaffected by these - they are display only.
COLOR_BACKGROUND = (8, 10, 14, 255)        # near-black
COLOR_TILE_MARGIN = (128, 202, 236, 255)   # light blue - tile-edge keep-out
COLOR_PADDING_ZONE = (240, 208, 60, 255)   # yellow - required shell gap
COLOR_SHELL_OK = (38, 96, 150, 255)        # blue - shell that passes
COLOR_VIOLATION = (240, 130, 40, 255)      # orange - kept for reference/legend
COLOR_CONTACT = (235, 30, 30, 255)         # red - where shells actually collide
COLOR_BORDER_HIT = (255, 35, 45, 255)      # bright red - shell contour inside tile margin

# Failure markers are widened for DISPLAY ONLY. A one-texel intrusion is
# a real failure but a one-texel dot is invisible next to the yellow gap
# band, so the marker is grown until it reliably overpowers that band.
# This never changes the pass/fail result - only how loudly it is shown.
DISPLAY_MARKER_MIN_RADIUS = 3

# How alike two islands must be, as intersection-over-union of their
# rasterised masks, to count as a deliberate stack rather than a real
# overlap. 0.85 tolerates mirrored halves, sub-texel offsets and a few
# differing vertices, while two genuinely different islands that merely
# cross each other stay well below it.
STACK_MATCH_THRESHOLD = 0.85
# Display-only radius for tile-edge warnings at the TARGET resolution.
# At the default 512 -> 1024 display scale this makes the warning about
# 14 px deep (2 px real margin + 5 px emphasis), instead of an invisible 4 px.
DISPLAY_TILE_WARNING_RADIUS = 5
MAX_FACES = 500000
MAX_SHELLS = 10000

CHECKER_SHADER = "UVPaddingCheck_MAT"
CHECKER_SG = "UVPaddingCheck_SG"
CHECKER_FILE = "UVPaddingCheck_FILE"
CHECKER_PLACE = "UVPaddingCheck_PLACE2D"
BACKUP_ATTR = "uvPaddingOriginalAssignments"

_WIDGETS = {}
_LAST_OUTPUT = None
_LAST_STATS = None


def _qt_image_format(name):
    scoped = getattr(QtGui.QImage, "Format", None)
    if scoped is not None and hasattr(scoped, name):
        return getattr(scoped, name)
    return getattr(QtGui.QImage, name)


def _qt_fill_rule(name):
    scoped = getattr(QtCore.Qt, "FillRule", None)
    if scoped is not None and hasattr(scoped, name):
        return getattr(scoped, name)
    return getattr(QtCore.Qt, name)


FORMAT_GRAYSCALE8 = _qt_image_format("Format_Grayscale8")
FORMAT_RGBA8888 = _qt_image_format("Format_RGBA8888")
ODD_EVEN_FILL = _qt_fill_rule("OddEvenFill")


class PaddingCheckError(RuntimeError):
    pass


def _selected_mesh_shapes():
    """Return selected non-intermediate mesh shapes, preserving order."""
    raw = cmds.ls(selection=True, long=True, flatten=True) or []
    objects = []
    for item in raw:
        obj = item.split(".", 1)[0]
        if obj not in objects:
            objects.append(obj)

    shapes = []
    seen = set()
    for obj in objects:
        if not cmds.objExists(obj):
            continue
        node_type = cmds.nodeType(obj)
        candidates = []
        if node_type == "mesh":
            candidates = [obj]
        elif node_type == "transform":
            candidates = cmds.listRelatives(
                obj, shapes=True, fullPath=True, type="mesh"
            ) or []

        for shape in candidates:
            try:
                if cmds.getAttr(shape + ".intermediateObject"):
                    continue
            except Exception:
                pass
            if shape not in seen:
                seen.add(shape)
                shapes.append(shape)
    return shapes


def _extract_shells(shapes):
    """Read current UV sets with OpenMaya; no scene data is modified."""
    shells = []
    total_faces = 0

    for shape in shapes:
        selection = om.MSelectionList()
        selection.add(shape)
        dag = selection.getDagPath(0)
        fn_mesh = om.MFnMesh(dag)
        uv_set = fn_mesh.currentUVSetName()
        if not uv_set or fn_mesh.numUVs(uv_set) == 0:
            continue

        u_values, v_values = fn_mesh.getUVs(uv_set)
        uv_counts, uv_ids = fn_mesh.getAssignedUVs(uv_set)
        _, shell_ids = fn_mesh.getUvShellsIds(uv_set)
        total_faces += len(uv_counts)
        if total_faces > MAX_FACES:
            raise PaddingCheckError(
                "Selection has more than {:,} faces. Check fewer meshes at "
                "a time.".format(MAX_FACES)
            )

        grouped = {}
        cursor = 0
        for face_index, count_value in enumerate(uv_counts):
            count = int(count_value)
            face_uv_ids = [int(uv_ids[cursor + i]) for i in range(count)]
            cursor += count
            if count < 3 or not face_uv_ids:
                continue

            shell_id = int(shell_ids[face_uv_ids[0]])
            key = (shape, shell_id)
            shell = grouped.get(key)
            if shell is None:
                shell = {
                    "shape": shape,
                    "uv_set": uv_set,
                    "shell_id": shell_id,
                    "faces": [],
                    "bbox": [float("inf"), -float("inf"),
                             float("inf"), -float("inf")],
                }
                grouped[key] = shell

            polygon = []
            for uv_id in face_uv_ids:
                u = float(u_values[uv_id])
                v = float(v_values[uv_id])
                polygon.append((u, v))
                shell["bbox"][0] = min(shell["bbox"][0], u)
                shell["bbox"][1] = max(shell["bbox"][1], u)
                shell["bbox"][2] = min(shell["bbox"][2], v)
                shell["bbox"][3] = max(shell["bbox"][3], v)
            shell["faces"].append(polygon)

        shells.extend(grouped.values())
        if len(shells) > MAX_SHELLS:
            raise PaddingCheckError(
                "Selection has more than {:,} UV shells. Check fewer meshes "
                "at a time.".format(MAX_SHELLS)
            )

    return shells, total_faces


def _image_bytes(image):
    size = image.sizeInBytes() if hasattr(image, "sizeInBytes") else image.byteCount()
    bits = image.bits()
    if hasattr(bits, "setsize"):
        bits.setsize(size)
    return bits, size


def _grayscale_array(image):
    bits, size = _image_bytes(image)
    raw = np.frombuffer(bits, dtype=np.uint8, count=size)
    rows = raw.reshape((image.height(), image.bytesPerLine()))
    return rows[:, :image.width()]


def _rasterize_shell(shell, resolution, tile_u, tile_v):
    """Conservative 1-texel shell occupancy mask for the target tile."""
    image = QtGui.QImage(resolution, resolution, FORMAT_GRAYSCALE8)
    image.fill(0)

    painter = QtGui.QPainter(image)
    try:
        painter.setRenderHint(QtGui.QPainter.Antialiasing, False)
        painter.setBrush(QtGui.QColor(255, 255, 255))
        pen = QtGui.QPen(QtGui.QColor(255, 255, 255))
        pen.setWidth(1)
        painter.setPen(pen)

        for face in shell["faces"]:
            points = []
            for u, v in face:
                x = (u - tile_u) * resolution
                y = (tile_v + 1.0 - v) * resolution
                points.append(QtCore.QPointF(x, y))
            if len(points) >= 3:
                painter.drawPolygon(QtGui.QPolygonF(points), ODD_EVEN_FILL)
    finally:
        painter.end()

    return (_grayscale_array(image) != 0).copy()


def _shell_boundary_segments(shell):
    """Return only external UV-shell edges, excluding internal face edges."""
    counts = {}
    points = {}

    def key(point):
        # UVs shared by adjacent faces come from the same mesh values. The
        # rounding only protects edge cancellation from float conversion noise.
        return (round(float(point[0]), 12), round(float(point[1]), 12))

    for face in shell["faces"]:
        if len(face) < 2:
            continue
        for index, start in enumerate(face):
            end = face[(index + 1) % len(face)]
            start_key = key(start)
            end_key = key(end)
            if start_key == end_key:
                continue
            edge_key = tuple(sorted((start_key, end_key)))
            counts[edge_key] = counts.get(edge_key, 0) + 1
            points.setdefault(edge_key, (start, end))

    return [points[edge] for edge, count in counts.items() if count == 1]


def _shell_violates_tile_margin(shell, resolution, tile_margin, tile_u, tile_v):
    """Continuous UV-space margin test, including subpixel corner crossings."""
    if tile_margin <= 0:
        return False
    margin_uv = tile_margin / float(resolution)
    safe_min_u = tile_u + margin_uv
    safe_max_u = tile_u + 1.0 - margin_uv
    safe_min_v = tile_v + margin_uv
    safe_max_v = tile_v + 1.0 - margin_uv
    min_u, max_u, min_v, max_v = shell["bbox"]
    epsilon = 1.0e-12
    return (
        min_u < safe_min_u - epsilon
        or max_u > safe_max_u + epsilon
        or min_v < safe_min_v - epsilon
        or max_v > safe_max_v + epsilon
    )


def _segment_violates_tile_margin(
    start, end, resolution, tile_margin, tile_u, tile_v
):
    """True when a UV boundary segment enters the real tile keep-out area."""
    return bool(_segment_tile_margin_sides(
        start, end, resolution, tile_margin, tile_u, tile_v
    ))


def _segment_tile_margin_sides(
    start, end, resolution, tile_margin, tile_u, tile_v
):
    """Return the exact tile sides violated by a UV boundary segment."""
    if tile_margin <= 0:
        return ()
    margin_uv = tile_margin / float(resolution)
    safe_min_u = tile_u + margin_uv
    safe_max_u = tile_u + 1.0 - margin_uv
    safe_min_v = tile_v + margin_uv
    safe_max_v = tile_v + 1.0 - margin_uv
    epsilon = 1.0e-12

    min_u = min(start[0], end[0])
    max_u = max(start[0], end[0])
    min_v = min(start[1], end[1])
    max_v = max(start[1], end[1])
    sides = []
    if min_u < safe_min_u - epsilon:
        sides.append("left")
    if max_u > safe_max_u + epsilon:
        sides.append("right")
    if min_v < safe_min_v - epsilon:
        sides.append("bottom")
    if max_v > safe_max_v + epsilon:
        sides.append("top")
    return tuple(sides)


def _dilate(mask, radius):
    """Euclidean binary dilation implemented with bounded NumPy shifts."""
    radius = max(int(radius), 0)
    if radius == 0:
        return mask.copy()

    height, width = mask.shape
    result = np.zeros_like(mask, dtype=np.bool_)
    radius_sq = radius * radius

    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy > radius_sq:
                continue

            if dy >= 0:
                src_y = slice(0, height - dy)
                dst_y = slice(dy, height)
            else:
                src_y = slice(-dy, height)
                dst_y = slice(0, height + dy)

            if dx >= 0:
                src_x = slice(0, width - dx)
                dst_x = slice(dx, width)
            else:
                src_x = slice(-dx, width)
                dst_x = slice(0, width + dx)

            result[dst_y, dst_x] |= mask[src_y, src_x]

    return result


def _mask_digest(mask):
    return hashlib.blake2b(mask.tobytes(), digest_size=16).digest()


_POPCOUNT_TABLE = np.array(
    [bin(value).count("1") for value in range(256)], dtype=np.uint32
)


def _pack_mask(mask):
    """Bit-pack a boolean mask: 8x less memory, and overlap tests become
    a bitwise AND plus a table popcount."""
    return np.packbits(mask)


def _packed_count(packed):
    return int(_POPCOUNT_TABLE[packed].sum())


def _stacked_match(packed, area, kept_packed, kept_areas, threshold):
    """Index of an already-kept island this one is stacked on, else None.

    Deliberately tolerant. The previous test compared exact raster
    hashes, so two stacked islands counted as one only if they
    rasterised to *identical* pixels. Real stacks almost never do -
    mirrored halves, a sub-texel offset or one differing vertex is
    enough - and the pair was then reported as a genuine overlap. That
    is why some intentional stacks came out red and others did not.

    Intersection-over-union is used instead, so anything essentially
    lying on top of another island is recognised regardless of tiny
    differences.
    """
    if area == 0:
        return None
    for index, other in enumerate(kept_packed):
        other_area = kept_areas[index]
        if other_area == 0:
            continue
        # Cheap reject: wildly different sizes cannot reach the threshold.
        smaller, larger = (area, other_area) if area <= other_area else (other_area, area)
        if smaller < larger * threshold:
            continue
        intersection = _packed_count(np.bitwise_and(packed, other))
        if not intersection:
            continue
        union = area + other_area - intersection
        if union and (intersection / float(union)) >= threshold:
            return index
    return None


def _default_output_path(resolution, tile_u, tile_v):
    scene = cmds.file(query=True, sceneName=True) or "untitled"
    scene_name = os.path.splitext(os.path.basename(scene))[0] or "untitled"
    safe_name = "".join(
        character if character.isalnum() or character in "-_" else "_"
        for character in scene_name
    )
    try:
        temp_root = cmds.internalVar(userTmpDir=True) or tempfile.gettempdir()
    except Exception:
        temp_root = tempfile.gettempdir()
    folder = os.path.join(temp_root, "maya_uv_padding_checker")
    if not os.path.isdir(folder):
        os.makedirs(folder)
    return os.path.join(
        folder,
        "{}_padding_{}px_tile_{}_{}.png".format(
            safe_name, resolution, tile_u, tile_v
        ),
    )


def _save_rgba_png(rgba, path):
    height, width, channels = rgba.shape
    if channels != 4:
        raise PaddingCheckError("Internal image is not RGBA.")

    image = QtGui.QImage(width, height, FORMAT_RGBA8888)
    bits, size = _image_bytes(image)
    raw = np.frombuffer(bits, dtype=np.uint8, count=size)
    rows = raw.reshape((height, image.bytesPerLine()))
    rows[:, :width * 4] = rgba.reshape((height, width * 4))
    if not image.save(path, "PNG"):
        raise PaddingCheckError("Could not save diagnostic image: {}".format(path))


def _mask_to_qimage(mask, colour):
    """Turn a boolean mask into an RGBA image: `colour` where True,
    fully transparent elsewhere."""
    height, width = mask.shape
    rgba = np.zeros((height, width, 4), dtype=np.uint8)
    rgba[mask] = colour

    image = QtGui.QImage(width, height, FORMAT_RGBA8888)
    bits, size = _image_bytes(image)
    raw = np.frombuffer(bits, dtype=np.uint8, count=size)
    rows = raw.reshape((height, image.bytesPerLine()))
    rows[:, :width * 4] = rgba.reshape((height, width * 4))
    return image


def _render_display_map(unique_shells, gap_bad_indices, margin_bad_indices,
                        close_contact, margin_intrusion, resolution,
                        render_resolution, shell_gap, tile_margin,
                        tile_u, tile_v, path):
    """Draw the diagnostic picture.

    Two things are deliberately separated here:

    * the CHECK runs at `resolution` (512 by default) on dilated masks -
      that is where pass/fail is decided and it is not touched;
    * the PICTURE is drawn at `render_resolution` (1024 by default) with
      vector shapes, purely so it reads well when zoomed in the viewport.

    Drawing the padding zone as a stroked outline instead of a dilated
    mask is what removes the ragged, stair-stepped edge: a pen of width
    `shell_gap` centred on the shell silhouette extends exactly half the
    gap outwards, the same thing the dilation measured, but with clean
    geometry at any output size.
    """
    render_resolution = max(int(render_resolution or resolution), 64)
    scale = render_resolution / float(resolution)
    size = render_resolution

    image = QtGui.QImage(size, size, FORMAT_RGBA8888)
    image.fill(QtGui.QColor(*COLOR_BACKGROUND))

    painter = QtGui.QPainter(image)
    try:
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)

        def to_px(u, v):
            return QtCore.QPointF((u - tile_u) * size,
                                  (tile_v + 1.0 - v) * size)

        def shell_polygons(shell):
            for face in shell["faces"]:
                points = [to_px(u, v) for (u, v) in face]
                if len(points) >= 3:
                    yield QtGui.QPolygonF(points)

        # --- tile margin band -------------------------------------
        # One band, one edge. The band's inner boundary IS the safe-tile
        # line, so no separate line is drawn on top of it - that stacking
        # was what made the border look dirty.
        margin = tile_margin * scale
        if margin > 0:
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QColor(*COLOR_TILE_MARGIN))
            painter.drawRect(QtCore.QRectF(0, 0, size, margin))
            painter.drawRect(QtCore.QRectF(0, size - margin, size, margin))
            painter.drawRect(QtCore.QRectF(0, margin, margin, size - margin * 2))
            painter.drawRect(QtCore.QRectF(size - margin, margin,
                                           margin, size - margin * 2))
        else:
            pen = QtGui.QPen(QtGui.QColor(*COLOR_TILE_MARGIN))
            pen.setWidthF(max(scale, 1.0))
            painter.setPen(pen)
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.drawRect(QtCore.QRectF(0, 0, size - 1, size - 1))

        # --- required gap zone around every shell -------------------
        if shell_gap > 0:
            pen = QtGui.QPen(QtGui.QColor(*COLOR_PADDING_ZONE))
            pen.setWidthF(max(shell_gap * scale, 1.0))
            pen.setCapStyle(QtCore.Qt.RoundCap)
            pen.setJoinStyle(QtCore.Qt.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(QtCore.Qt.NoBrush)
            for shell in unique_shells:
                for polygon in shell_polygons(shell):
                    painter.drawPolygon(polygon, ODD_EVEN_FILL)

        # --- shell bodies ------------------------------------------
        # Every shell keeps its normal colour. Failures are marked only
        # where they actually happen: filling a whole offending shell
        # solid hid exactly the detail you need to see.
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QColor(*COLOR_SHELL_OK))
        for shell in unique_shells:
            for polygon in shell_polygons(shell):
                painter.drawPolygon(polygon, ODD_EVEN_FILL)

        # --- failures, on top of everything -------------------------
        # Brick first, bright red second: if a spot is both crossing the
        # border and colliding with a neighbour, the collision wins.
        painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
        target = QtCore.QRectF(0, 0, size, size)

        # First cover the complete violating footprint inside the tile band.
        # This is deliberately drawn after cyan, yellow, and blue, otherwise
        # the shell body hides the most important part of the warning.
        if margin_intrusion is not None and margin_intrusion.any():
            painter.drawImage(
                target, _mask_to_qimage(margin_intrusion, COLOR_BORDER_HIT)
            )

        # Then reinforce it from the real external UV contour, clipped to the
        # keep-out band. The vector pass catches sharp/subpixel crossings that
        # can disappear from the target-resolution occupancy mask.
        if margin > 0 and margin_bad_indices:
            display_radius = max(shell_gap, DISPLAY_TILE_WARNING_RADIUS)
            warning_margin = min(
                (tile_margin + display_radius) * scale,
                size * 0.5,
            )
            side_clips = {
                "top": QtCore.QRectF(0, 0, size, warning_margin),
                "bottom": QtCore.QRectF(
                0, size - warning_margin, size, warning_margin
                ),
                "left": QtCore.QRectF(
                0, warning_margin, warning_margin,
                size - warning_margin * 2,
                ),
                "right": QtCore.QRectF(
                size - warning_margin, warning_margin, warning_margin,
                size - warning_margin * 2,
                ),
            }

            painter.save()
            border_pen = QtGui.QPen(QtGui.QColor(*COLOR_BORDER_HIT))
            # Match the yellow padding-outline weight so the marker cannot
            # disappear under it after the texture is filtered/scaled in the
            # UV Editor. The tile-band clip still prevents any shell-wide fill.
            border_pen.setWidthF(max(display_radius * 2.0 * scale, 8.0))
            border_pen.setCapStyle(QtCore.Qt.RoundCap)
            border_pen.setJoinStyle(QtCore.Qt.RoundJoin)
            painter.setPen(border_pen)
            painter.setBrush(QtCore.Qt.NoBrush)
            for shell_index in sorted(margin_bad_indices):
                shell = unique_shells[shell_index]
                for start, end in _shell_boundary_segments(shell):
                    sides = _segment_tile_margin_sides(
                        start, end, resolution, tile_margin, tile_u, tile_v
                    )
                    if not sides:
                        continue
                    segment_clip = QtGui.QPainterPath()
                    for side in sides:
                        segment_clip.addRect(side_clips[side])
                    painter.save()
                    painter.setClipPath(segment_clip)
                    painter.drawLine(to_px(*start), to_px(*end))
                    painter.restore()
            painter.restore()

        if close_contact is not None and close_contact.any():
            painter.drawImage(
                target, _mask_to_qimage(close_contact, COLOR_CONTACT))
    finally:
        painter.end()

    if not image.save(path, "PNG"):
        raise PaddingCheckError("Could not save diagnostic image: {}".format(path))
    return path


def generate_padding_map(
    shapes=None,
    resolution=DEFAULT_RESOLUTION,
    shell_gap=DEFAULT_SHELL_GAP,
    tile_margin=DEFAULT_TILE_MARGIN,
    tile_u=0,
    tile_v=0,
    ignore_exact_stacks=True,
    output_path=None,
    render_resolution=DEFAULT_RENDER_RESOLUTION,
):
    """Generate the PNG and return a statistics dictionary.

    `shell_gap` is the required total edge-to-edge clearance in target pixels.
    `tile_margin` is the required shell-to-tile-border distance in target pixels.
    """
    resolution = int(resolution)
    render_resolution = int(render_resolution or resolution)
    if render_resolution < resolution:
        render_resolution = resolution
    if render_resolution > 8192:
        raise PaddingCheckError("Image resolution above 8192 is not allowed.")
    shell_gap = max(int(shell_gap), 0)
    tile_margin = max(int(tile_margin), 0)
    tile_u = int(tile_u)
    tile_v = int(tile_v)

    if resolution < 64 or resolution > 8192:
        raise PaddingCheckError("Resolution must be between 64 and 8192.")
    if shell_gap > resolution // 4:
        raise PaddingCheckError("Shell gap is unreasonably large for this resolution.")
    if tile_margin * 2 >= resolution:
        raise PaddingCheckError("Tile margin leaves no usable tile area.")

    shapes = list(shapes or _selected_mesh_shapes())
    if not shapes:
        raise PaddingCheckError("Select one or more polygon meshes first.")

    shells, total_faces = _extract_shells(shapes)
    if not shells:
        raise PaddingCheckError("No UV shells found on the selected meshes.")

    cover_count = np.zeros((resolution, resolution), dtype=np.int32)
    unique_shells = []
    kept_packed = []
    kept_areas = []
    exact_stack_duplicates = 0

    # Pass 1: build target-tile occupancy. Deliberately stacked islands
    # collapse into one so an intentional stack is never reported as an
    # overlap - see _stacked_match for why this is a tolerance test and
    # not an exact-hash test.
    for shell in shells:
        mask = _rasterize_shell(shell, resolution, tile_u, tile_v)
        if not mask.any():
            continue

        packed = _pack_mask(mask)
        area = _packed_count(packed)

        if ignore_exact_stacks and _stacked_match(
            packed, area, kept_packed, kept_areas, STACK_MATCH_THRESHOLD
        ) is not None:
            exact_stack_duplicates += 1
            continue

        kept_packed.append(packed)
        kept_areas.append(area)
        unique_shells.append(shell)
        cover_count += mask.astype(np.int32)

    if not unique_shells:
        raise PaddingCheckError(
            "No selected UV shells intersect tile ({}, {}).".format(tile_u, tile_v)
        )

    occupied = cover_count > 0
    exact_overlap = cover_count > 1
    envelope = np.zeros_like(occupied)
    close_contact = exact_overlap.copy()
    bad_gap_fill = np.zeros_like(occupied)
    bad_margin_fill = np.zeros_like(occupied)
    gap_bad_shells = 0
    margin_bad_shells = 0
    half_gap = int(math.ceil(shell_gap / 2.0))

    if tile_margin:
        margin_band = np.zeros_like(occupied)
        margin_band[:tile_margin, :] = True
        margin_band[-tile_margin:, :] = True
        margin_band[:, :tile_margin] = True
        margin_band[:, -tile_margin:] = True
    else:
        margin_band = np.zeros_like(occupied)

    # Pass 2: scan each island against all other island pixels.
    # Per-shell verdicts are also recorded so the display image can be
    # drawn later as clean vector shapes instead of dilated masks.
    gap_bad_indices = set()
    margin_bad_indices = set()

    for shell_index, shell in enumerate(unique_shells):
        mask = _rasterize_shell(shell, resolution, tile_u, tile_v)
        if not mask.any():
            continue

        if half_gap:
            envelope |= _dilate(mask, half_gap)
        else:
            envelope |= mask

        other_occupied = (cover_count - mask.astype(np.int32)) > 0
        if shell_gap:
            forbidden = _dilate(mask, shell_gap)
            hits = forbidden & other_occupied
        else:
            hits = mask & other_occupied

        if hits.any():
            gap_bad_shells += 1
            bad_gap_fill |= mask
            close_contact |= hits
            gap_bad_indices.add(shell_index)

        if _shell_violates_tile_margin(
            shell, resolution, tile_margin, tile_u, tile_v
        ):
            margin_bad_shells += 1
            bad_margin_fill |= mask
            margin_bad_indices.add(shell_index)

    output_path = output_path or _default_output_path(
        resolution, tile_u, tile_v
    )

    # Widen shell-to-shell contact markers for display. The yellow gap band
    # is shell_gap/2 wide on each side, so growing a contact marker by the
    # full gap makes a tiny collision readable. Statistics are untouched.
    marker_radius = max(shell_gap, DISPLAY_MARKER_MIN_RADIUS)
    margin_intrusion = occupied & margin_band

    display_contact = (
        _dilate(close_contact, marker_radius) if close_contact.any()
        else close_contact
    )
    # Grow far enough to remain obvious in the 1024 display texture. This is
    # display-only: the PASS/FAIL test still uses the exact target-resolution
    # margin. Clip to a narrow warning band at the tile edge so red may cover
    # cyan/yellow/blue locally but can never spread across the whole shell.
    tile_warning_radius = max(marker_radius, DISPLAY_TILE_WARNING_RADIUS)
    warning_band_width = min(
        tile_margin + tile_warning_radius,
        max((resolution - 1) // 2, 1),
    )
    warning_band = np.zeros_like(occupied)
    warning_band[:warning_band_width, :] = True
    warning_band[-warning_band_width:, :] = True
    warning_band[:, :warning_band_width] = True
    warning_band[:, -warning_band_width:] = True
    display_margin = (
        _dilate(margin_intrusion, tile_warning_radius) & warning_band
        if margin_intrusion.any()
        else margin_intrusion
    )

    # The verdicts above were computed at the TARGET resolution, which is
    # where the check is meaningful. The picture is drawn separately, and
    # can be larger purely so it reads well in the viewport.
    _render_display_map(
        unique_shells,
        gap_bad_indices,
        margin_bad_indices,
        display_contact,
        display_margin,
        resolution=resolution,
        render_resolution=render_resolution,
        shell_gap=shell_gap,
        tile_margin=tile_margin,
        tile_u=tile_u,
        tile_v=tile_v,
        path=output_path,
    )

    stats = {
        "output_path": output_path,
        "resolution": resolution,
        "render_resolution": render_resolution,
        "shell_gap": shell_gap,
        "tile_margin": tile_margin,
        "tile_u": tile_u,
        "tile_v": tile_v,
        "shapes": len(shapes),
        "faces": total_faces,
        "shells_total": len(shells),
        "shells_in_tile": len(unique_shells),
        "stack_duplicates_ignored": exact_stack_duplicates,
        "gap_bad_shells": gap_bad_shells,
        "margin_bad_shells": margin_bad_shells,
        "passed": gap_bad_shells == 0 and margin_bad_shells == 0,
    }
    return stats


def open_external_image(path):
    """Open the result outside Maya; never touch Maya's UV Editor canvas."""
    normalized = os.path.normpath(path)
    if not os.path.isfile(normalized):
        raise PaddingCheckError("Diagnostic PNG does not exist: {}".format(path))
    if os.name == "nt":
        os.startfile(normalized)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", normalized])
    else:
        subprocess.Popen(["xdg-open", normalized])
    return normalized


def _ensure_string_attr(node, attr):
    plug = "{}.{}".format(node, attr)
    if not cmds.attributeQuery(attr, node=node, exists=True):
        cmds.addAttr(node, longName=attr, dataType="string")
    return plug


def _read_material_backup():
    if not cmds.objExists(CHECKER_SG):
        return {"shapes": [], "assignments": []}
    plug = _ensure_string_attr(CHECKER_SG, BACKUP_ATTR)
    raw = cmds.getAttr(plug) or ""
    if not raw:
        return {"shapes": [], "assignments": []}
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            data.setdefault("shapes", [])
            data.setdefault("assignments", [])
            return data
    except Exception:
        pass
    return {"shapes": [], "assignments": []}


def _write_material_backup(data):
    plug = _ensure_string_attr(CHECKER_SG, BACKUP_ATTR)
    cmds.setAttr(plug, json.dumps(data, ensure_ascii=False), type="string")


def _member_belongs_to_shape(member, shape):
    base = member.split(".", 1)[0]
    resolved = cmds.ls(base, long=True) or []
    parent = cmds.listRelatives(shape, parent=True, fullPath=True) or []
    valid = {shape}
    valid.update(parent)
    return any(item in valid for item in resolved)


def _capture_material_assignments(shapes):
    """Persist exact object/face shading memberships before checker assign."""
    data = _read_material_backup()
    backed = set(data.get("shapes", []))
    assignment_map = {
        item["sg"]: item for item in data.get("assignments", [])
        if isinstance(item, dict) and item.get("sg")
    }

    for shape in shapes:
        if shape in backed:
            continue
        found = False
        shading_groups = set(cmds.listConnections(
            shape, source=False, destination=True, type="shadingEngine"
        ) or [])
        parent = cmds.listRelatives(shape, parent=True, fullPath=True) or []
        for node in [shape] + parent:
            shading_groups.update(cmds.listSets(object=node, type=1) or [])
        for shading_group in sorted(shading_groups):
            if shading_group == CHECKER_SG:
                continue
            members = cmds.sets(shading_group, query=True) or []
            matching = [
                member for member in members
                if _member_belongs_to_shape(member, shape)
            ]
            if not matching:
                continue
            found = True
            entry = assignment_map.setdefault(
                shading_group, {"sg": shading_group, "members": []}
            )
            for member in matching:
                if member not in entry["members"]:
                    entry["members"].append(member)

        if not found:
            parent = cmds.listRelatives(shape, parent=True, fullPath=True)
            member = parent[0] if parent else shape
            entry = assignment_map.setdefault(
                "initialShadingGroup",
                {"sg": "initialShadingGroup", "members": []},
            )
            if member not in entry["members"]:
                entry["members"].append(member)
        backed.add(shape)

    data["shapes"] = sorted(backed)
    data["assignments"] = list(assignment_map.values())
    _write_material_backup(data)
    return data


def _remove_material_memberships(shapes):
    """Remove transform, shape, and face SG memberships for target shapes."""
    for shading_group in cmds.ls(type="shadingEngine") or []:
        members = cmds.sets(shading_group, query=True) or []
        matching = []
        for member in members:
            if any(_member_belongs_to_shape(member, shape) for shape in shapes):
                matching.append(member)
        for member in matching:
            try:
                cmds.sets(member, edit=True, remove=shading_group)
            except Exception:
                pass


def _connect_place2d(place, file_node):
    pairs = (
        ("coverage", "coverage"),
        ("translateFrame", "translateFrame"),
        ("rotateFrame", "rotateFrame"),
        ("mirrorU", "mirrorU"),
        ("mirrorV", "mirrorV"),
        ("stagger", "stagger"),
        ("wrapU", "wrapU"),
        ("wrapV", "wrapV"),
        ("repeatUV", "repeatUV"),
        ("offset", "offset"),
        ("rotateUV", "rotateUV"),
        ("noiseUV", "noiseUV"),
        ("vertexUvOne", "vertexUvOne"),
        ("vertexUvTwo", "vertexUvTwo"),
        ("vertexUvThree", "vertexUvThree"),
        ("vertexCameraOne", "vertexCameraOne"),
        ("outUV", "uvCoord"),
        ("outUvFilterSize", "uvFilterSize"),
    )
    for source_attr, target_attr in pairs:
        source = "{}.{}".format(place, source_attr)
        target = "{}.{}".format(file_node, target_attr)
        if (cmds.objExists(source) and cmds.objExists(target)
                and not cmds.isConnected(source, target)):
            cmds.connectAttr(source, target, force=True)


def _ensure_checker_network(path):
    shader = CHECKER_SHADER
    shading_group = CHECKER_SG
    file_node = CHECKER_FILE
    place = CHECKER_PLACE

    if not cmds.objExists(shader):
        shader = cmds.shadingNode("surfaceShader", asShader=True, name=shader)
    if not cmds.objExists(shading_group):
        shading_group = cmds.sets(
            renderable=True,
            noSurfaceShader=True,
            empty=True,
            name=shading_group,
        )
    shader_connection = shader + ".outColor"
    sg_connection = shading_group + ".surfaceShader"
    if not cmds.isConnected(shader_connection, sg_connection):
        cmds.connectAttr(shader_connection, sg_connection, force=True)

    if not cmds.objExists(file_node):
        file_node = cmds.shadingNode(
            "file", asTexture=True, isColorManaged=True, name=file_node
        )
    if not cmds.objExists(place):
        place = cmds.shadingNode("place2dTexture", asUtility=True, name=place)
    _connect_place2d(place, file_node)

    color_connection = file_node + ".outColor"
    shader_color = shader + ".outColor"
    if not cmds.isConnected(color_connection, shader_color):
        cmds.connectAttr(color_connection, shader_color, force=True)

    try:
        cmds.setAttr(file_node + ".filterType", 0)
    except Exception:
        pass
    try:
        cmds.setAttr(file_node + ".colorSpace", "Raw", type="string")
    except Exception:
        pass

    normalized = os.path.normpath(path).replace("\\", "/")
    # Toggling the ordinary file-node path forces a safe DG texture refresh
    # when the PNG was overwritten at the same location.
    cmds.setAttr(file_node + ".fileTextureName", "", type="string")
    cmds.setAttr(file_node + ".fileTextureName", normalized, type="string")
    cmds.setAttr(file_node + ".useFrameExtension", False)
    _ensure_string_attr(shading_group, BACKUP_ATTR)
    return shader, shading_group, file_node, place


def _show_checker_in_open_uv_editors(file_node, path):
    """Select the material texture in open UV Editors without loadImage."""
    shown = 0
    normalized = os.path.normcase(os.path.normpath(path))
    panels = cmds.getPanel(scriptType="polyTexturePlacementPanel") or []
    for panel in panels:
        try:
            # This only refreshes/selects an image already supplied by Maya's
            # material system. It never injects an arbitrary Editor Image.
            cmds.textureWindow(panel, edit=True, updateMainConnection=True)
            cmds.textureWindow(panel, edit=True, refresh=True)
            image_names = cmds.textureWindow(
                panel, query=True, imageNames=True
            ) or []

            image_index = None
            for index, description in enumerate(image_names):
                text = str(description)
                path_match = normalized in os.path.normcase(
                    os.path.normpath(text)
                )
                if file_node in text or path_match:
                    image_index = index
                    break

            if image_index is None:
                continue
            cmds.textureWindow(panel, edit=True, imageNumber=image_index)
            cmds.textureWindow(panel, edit=True, displayImage=1)
            cmds.textureWindow(panel, edit=True, refresh=True)
            shown += 1
        except Exception:
            # An absent/closing UV Editor must not make generation fail.
            continue
    return shown


def assign_checker_texture(shapes, path):
    """Assign a normal file-texture material; never call textureWindow."""
    if not shapes:
        raise PaddingCheckError("Select one or more polygon meshes first.")
    _, shading_group, file_node, _ = _ensure_checker_network(path)
    _capture_material_assignments(shapes)
    _remove_material_memberships(shapes)
    cmds.sets(shapes, edit=True, forceElement=shading_group)
    cmds.dgdirty(file_node)
    cmds.refresh(force=True)
    _show_checker_in_open_uv_editors(file_node, path)
    return shading_group


def restore_original_materials(*_args):
    """Restore captured whole-object and per-face shading assignments."""
    if not cmds.objExists(CHECKER_SG):
        cmds.warning("UV Padding Checker: no checker material is assigned.")
        return False

    data = _read_material_backup()
    shapes = [shape for shape in data.get("shapes", []) if cmds.objExists(shape)]
    if not shapes:
        cmds.warning("UV Padding Checker: no saved material assignments found.")
        return False

    errors = []
    cmds.undoInfo(openChunk=True, chunkName="RestoreUVPaddingMaterials")
    try:
        for shape in shapes:
            try:
                cmds.sets(shape, edit=True, forceElement="initialShadingGroup")
            except Exception as error:
                errors.append("{}: {}".format(shape, error))

        for assignment in data.get("assignments", []):
            shading_group = assignment.get("sg")
            if not shading_group or not cmds.objExists(shading_group):
                errors.append("Missing shading group: {}".format(shading_group))
                continue
            members = assignment.get("members", [])
            if not members:
                continue
            try:
                cmds.sets(members, edit=True, forceElement=shading_group)
            except Exception as error:
                errors.append("{}: {}".format(shading_group, error))

        # Keep the harmless nodes reusable, but clear the backup only after
        # every recoverable assignment has been attempted.
        if cmds.objExists(CHECKER_SG + "." + BACKUP_ATTR):
            cmds.setAttr(CHECKER_SG + "." + BACKUP_ATTR, "", type="string")
    finally:
        cmds.undoInfo(closeChunk=True)

    if errors:
        cmds.warning("UV Padding Checker restore warnings:\n" + "\n".join(errors))
    else:
        cmds.inViewMessage(
            assistMessage="UV Padding Checker: <hl>materials restored</hl>",
            position="topCenter", fade=True,
        )
    return not errors


def load_in_uv_editor(*_args, **_kwargs):
    """Permanently disabled after textureWindow caused a native Maya crash."""
    raise PaddingCheckError(
        "Loading the diagnostic PNG into Maya UV Editor is disabled because "
        "textureWindow(loadImage=...) caused a native Maya 2026 crash on this "
        "workstation. Use open_external_image() instead."
    )


def clear_uv_editor_image():
    """Compatibility no-op: this version never loads an Editor Image."""
    return False


def _status_text(stats):
    result = "PASS — padding is valid" if stats["passed"] else "FAIL — see red/orange shells"
    return (
        "{}\n"
        "Checked: {shells_in_tile} shells on {shapes} mesh(es), {faces:,} faces\n"
        "Shell-gap failures: {gap_bad_shells} | Tile-margin failures: {margin_bad_shells}\n"
        "Ignored exact stack duplicates: {stack_duplicates_ignored}\n"
        "PNG: {output_path}"
    ).format(result, **stats)


def _set_target_resolution(value, *_args):
    """Select one of the fixed project texture resolutions."""
    _WIDGETS["resolution"] = int(value)
    for resolution, control in _WIDGETS.get("resolution_buttons", {}).items():
        if cmds.control(control, exists=True):
            selected = resolution == int(value)
            cmds.button(
                control,
                edit=True,
                backgroundColor=(0.02, 0.67, 0.65) if selected else (0.30, 0.30, 0.30),
            )
    generate_button = _WIDGETS.get("generate_button")
    if generate_button and cmds.control(generate_button, exists=True):
        label = "GENERATE {}".format(int(value))
        text_widget = _WIDGETS.get("generate_text_widget")
        if text_widget is not None:
            text_widget.setText(label)
        else:
            cmds.button(generate_button, edit=True, label=label)


def _style_action_button(control, color, font_size, font_weight=600):
    """Apply crisp white button text; Maya cmds has no foreground flag."""
    pointer = omui.MQtUtil.findControl(control)
    if not pointer:
        return
    widget = wrapInstance(int(pointer), QtWidgets.QWidget)
    widget.setStyleSheet(
        "QPushButton {"
        "background-color: %s; color: white; font-size: %dpx; "
        "font-weight: %d; border: 1px solid rgba(255,255,255,35);"
        "} QPushButton:hover { border: 1px solid rgba(255,255,255,120); }"
        "QPushButton:pressed { padding-top: 2px; }"
        % (color, font_size, font_weight)
    )


def _add_outlined_button_text(control, text):
    """Overlay centered white text with a clearly painted dark outline."""
    pointer = omui.MQtUtil.findControl(control)
    if not pointer:
        return None
    button = wrapInstance(int(pointer), QtWidgets.QPushButton)
    button.setText("")

    class OutlinedLabel(QtWidgets.QLabel):
        def paintEvent(self, event):
            del event
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)

            font = QtGui.QFont(self.font())
            font.setPixelSize(14)
            font.setBold(True)
            metrics = QtGui.QFontMetricsF(font)
            text_value = self.text()
            x_pos = (self.width() - metrics.horizontalAdvance(text_value)) / 2.0
            y_pos = (
                self.height() + metrics.ascent() - metrics.descent()
            ) / 2.0

            path = QtGui.QPainterPath()
            path.addText(QtCore.QPointF(x_pos, y_pos), font, text_value)
            outline_pen = QtGui.QPen(QtGui.QColor(0, 45, 45, 245))
            outline_pen.setWidthF(2.0)
            painter.setPen(outline_pen)
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.drawPath(path)

            # Paint the white fill last so the centered pen cannot eat into
            # the letterforms; only the outside half of the outline remains.
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QColor(255, 255, 255))
            painter.drawPath(path)

    label = OutlinedLabel(text, button)
    label.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)
    label.setGeometry(button.rect())
    label.setStyleSheet("background: transparent;")
    label.show()
    return label


def _read_ui_values():
    return {
        "resolution": int(_WIDGETS.get("resolution", DEFAULT_RESOLUTION)),
        "render_resolution": cmds.intFieldGrp(
            _WIDGETS["render_resolution"], query=True, value1=True
        ),
        "shell_gap": cmds.intFieldGrp(
            _WIDGETS["shell_gap"], query=True, value1=True
        ),
        "tile_margin": cmds.intFieldGrp(
            _WIDGETS["tile_margin"], query=True, value1=True
        ),
        "tile_u": cmds.intFieldGrp(
            _WIDGETS["tile_u"], query=True, value1=True
        ),
        "tile_v": cmds.intFieldGrp(
            _WIDGETS["tile_v"], query=True, value1=True
        ),
        "ignore_exact_stacks": cmds.checkBox(
            _WIDGETS["ignore_stacks"], query=True, value=True
        ),
    }


def generate_and_assign(*_args):
    global _LAST_OUTPUT, _LAST_STATS
    try:
        values = _read_ui_values() if _WIDGETS else {}
        shapes = _selected_mesh_shapes()
        stats = generate_padding_map(shapes=shapes, **values)
        _LAST_OUTPUT = stats["output_path"]
        _LAST_STATS = stats
        assign_checker_texture(shapes, stats["output_path"])
        message = _status_text(stats)
        status_control = _WIDGETS.get("status") if _WIDGETS else None
        if status_control and cmds.control(status_control, exists=True):
            cmds.scrollField(status_control, edit=True, text=message)
        print("\nUV Padding Checker\n{}\n".format(message))
        target_resolution = values.get("resolution", DEFAULT_RESOLUTION)
        if stats["passed"]:
            cmds.inViewMessage(
                assistMessage="UV Padding {}: <hl>PASS</hl>".format(
                    target_resolution
                ),
                position="topCenter", fade=True,
            )
        else:
            cmds.inViewMessage(
                assistMessage=(
                    "UV Padding {}: <hl>FAIL</hl> — red/orange shells"
                ).format(target_resolution),
                position="topCenter", fade=True,
            )
        return stats
    except Exception as error:
        message = "{}\n\n{}".format(error, traceback.format_exc())
        if _WIDGETS and cmds.control(_WIDGETS.get("status", ""), exists=True):
            cmds.scrollField(_WIDGETS["status"], edit=True, text=message)
        cmds.warning("UV Padding Checker: {}".format(error))
        return None


def generate_and_load(*args):
    """Backward-compatible safe alias using a normal file texture node."""
    return generate_and_assign(*args)


def generate_and_open(*args):
    """Compatibility alias: generate and assign the checker texture."""
    return generate_and_assign(*args)


def _open_last_from_ui(*_args):
    if not _LAST_OUTPUT:
        cmds.warning("UV Padding Checker: generate a diagnostic PNG first.")
        return
    try:
        open_external_image(_LAST_OUTPUT)
    except Exception as error:
        cmds.warning("UV Padding Checker: {}".format(error))


def show_ui():
    """Open the small, callback-free checker window."""
    global _WIDGETS
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME)
    if cmds.windowPref(WINDOW_NAME, exists=True):
        cmds.windowPref(WINDOW_NAME, remove=True)
    _WIDGETS = {}

    window = cmds.window(
        WINDOW_NAME, title=WINDOW_TITLE, sizeable=False, widthHeight=(420, 1)
    )
    cmds.columnLayout(
        adjustableColumn=True,
        rowSpacing=8,
        columnAttach=("both", 14),
    )
    cmds.separator(style="none", height=6)
    resolution_row = cmds.rowLayout(
        numberOfColumns=4,
        columnWidth4=(145, 70, 70, 70),
        columnAttach4=("right", "both", "both", "both"),
        columnOffset4=(0, 3, 3, 3),
        height=26,
    )
    cmds.text(label="Target resolution", align="right")
    _WIDGETS["resolution"] = DEFAULT_RESOLUTION
    _WIDGETS["resolution_buttons"] = {}
    for resolution in (512, 1024, 2048):
        _WIDGETS["resolution_buttons"][resolution] = cmds.button(
            label=str(resolution),
            height=24,
            annotation="Use {} px as the check resolution.".format(resolution),
            command=lambda *_args, value=resolution: _set_target_resolution(value),
        )
    cmds.setParent("..")
    _set_target_resolution(DEFAULT_RESOLUTION)
    _WIDGETS["render_resolution"] = cmds.intFieldGrp(
        label="Image resolution", numberOfFields=1,
        columnWidth2=(145, 90),
        value1=DEFAULT_RENDER_RESOLUTION,
        annotation=(
            "Size of the generated PNG only. The padding check itself is "
            "always done at the target resolution above."
        ),
    )
    _WIDGETS["shell_gap"] = cmds.intFieldGrp(
        label="Required shell gap (px)", numberOfFields=1,
        columnWidth2=(145, 90),
        value1=DEFAULT_SHELL_GAP,
    )
    _WIDGETS["tile_margin"] = cmds.intFieldGrp(
        label="Required tile margin (px)", numberOfFields=1,
        columnWidth2=(145, 90),
        value1=DEFAULT_TILE_MARGIN,
    )
    _WIDGETS["tile_u"] = cmds.intFieldGrp(
        label="Tile U", numberOfFields=1, columnWidth2=(145, 90), value1=0,
    )
    _WIDGETS["tile_v"] = cmds.intFieldGrp(
        label="Tile V", numberOfFields=1, columnWidth2=(145, 90), value1=0,
    )
    _WIDGETS["ignore_stacks"] = cmds.checkBox(
        label="Ignore stacked shells", value=True,
        annotation=(
            "Raster-identical shells at the target resolution count as one "
            "island, avoiding false failures for intentional stacks."
        ),
    )

    cmds.separator(style="in", height=8)
    _WIDGETS["generate_button"] = cmds.button(
        label="GENERATE 512",
        height=42,
        backgroundColor=(0.02, 0.67, 0.65),
        command=generate_and_assign,
    )
    _WIDGETS["restore_button"] = cmds.button(
        label="RESTORE",
        height=34,
        backgroundColor=(0.54, 0.27, 0.11),
        command=restore_original_materials,
    )
    cmds.separator(style="none", height=12)

    cmds.showWindow(window)
    _style_action_button(_WIDGETS["generate_button"], "#08AAA6", 14, 800)
    _style_action_button(_WIDGETS["restore_button"], "#8A451C", 12, 600)
    _WIDGETS["generate_text_widget"] = _add_outlined_button_text(
        _WIDGETS["generate_button"],
        "GENERATE {}".format(_WIDGETS["resolution"]),
    )
    cmds.window(window, edit=True, resizeToFitChildren=True)
    return window


def close_ui():
    if cmds.window(WINDOW_NAME, exists=True):
        cmds.deleteUI(WINDOW_NAME)


__all__ = [
    "show_ui",
    "close_ui",
    "generate_padding_map",
    "generate_and_assign",
    "generate_and_open",
    "generate_and_load",
    "assign_checker_texture",
    "restore_original_materials",
    "_show_checker_in_open_uv_editors",
    "open_external_image",
    "load_in_uv_editor",
    "clear_uv_editor_image",
]
