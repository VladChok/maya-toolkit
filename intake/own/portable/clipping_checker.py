# -*- coding: utf-8 -*-
"""Mo.Co hairstyle clipping checker for Maya 2026.3.

The tool checks the currently selected hairstyle against a directory of FBX
head variants.  Every FBX is expected to contain one or more collision
meshes for the head (every non-intermediate mesh shape found in the file is
treated as a collision mesh).  A hair vertex is flagged as clipping if it
lies inside any collision mesh.

Launch in Maya:

    import sys
    # Configure Maya script path in MAYA_SCRIPT_PATH or run from scripts folder.
    import clipping_checker
    clipping_checker.show()
"""

from __future__ import annotations

import collections
import math
import os
import re
import traceback
import uuid

import maya.cmds as cmds
import maya.mel as mel
import maya.api.OpenMaya as om
import maya.OpenMayaUI as omui

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance
except ImportError:  # Maya 2024 and older fallback.
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance


WINDOW_NAME = "mocoClippingCheckerWindow"
PREVIEW_NAMESPACE = "CC_PREVIEW"
DEFAULT_HEADS_FOLDER = os.environ.get("MAYA_CLIPPING_HEADS_FOLDER", "")

# Temporary diagnostic switch for the FBX import / mesh-classification step.
# Set to False once head-mesh detection is confirmed working; leave True
# while tracking down "В FBX не найден меш головы" errors. All diagnostic
# output goes through _debug() below and is prefixed with
# "[ClippingChecker][DEBUG]" so it is easy to filter in the Script Editor.
DEBUG_IMPORT = False


def _debug(message):
    if DEBUG_IMPORT:
        print("[ClippingChecker][DEBUG] {}".format(message))


# One-vertex diagnostic switch (separate from DEBUG_IMPORT above). Off by
# default; arm it with set_debug_vertex("hairShape.vtx[123]") before running
# CHECK ALL HEADS or re-triggering a head preview, then clear_debug_vertex()
# when done. Hooked directly into _evaluate_clipping's real per-vertex loop
# (not a separate re-implementation) so the printed numbers always match
# what the tool actually used to decide clipping.
DEBUG_VERTEX = False
_DEBUG_VERTEX_TARGET = None  # (hair_shape_full_path, vertex_index) or None

_VERTEX_COMPONENT_RE = re.compile(r"^(.*)\.vtx\[(\d+)\]$")

# Fixed, deliberately non-axis-aligned, non-diagonal ray directions used by
# MeshQuery.contains_point() for the inside/outside parity test. Any single
# direction can be degenerate for a given mesh (tangent to a face, grazing
# an edge); using several and taking the majority vote means one bad
# direction can never decide the outcome on its own.
_RAY_DIRECTION_SEEDS = (
    (1.0, 0.371, 0.529),
    (-0.217, 1.0, 0.413),
    (0.463, -0.291, 1.0),
)


def _normalized_vector(x, y, z):
    vector = om.MVector(x, y, z)
    length = vector.length()
    if length > 0.0:
        vector = vector * (1.0 / length)
    return vector


_RAY_DIRECTIONS = tuple(_normalized_vector(*seed) for seed in _RAY_DIRECTION_SEEDS)


def _short_name(node):
    return node.rsplit("|", 1)[-1].rsplit(":", 1)[-1]


def _mm_to_internal(value_mm):
    """Convert millimetres to Maya's internal linear unit (centimetres)."""
    distance = om.MDistance(float(value_mm), om.MDistance.kMillimeters)
    return distance.asUnits(om.MDistance.internalUnit())


def _internal_to_mm(value):
    distance = om.MDistance(float(value), om.MDistance.internalUnit())
    return distance.asMillimeters()


def _mesh_shapes_from_selection():
    """Return unique, non-intermediate mesh shapes below the selection."""
    selection = cmds.ls(selection=True, long=True) or []
    shapes = []

    for node in selection:
        # Component selections are converted back to their owning object.
        owner = node.split(".", 1)[0]
        if not cmds.objExists(owner):
            continue

        if cmds.nodeType(owner) == "mesh":
            candidates = [owner]
        else:
            candidates = cmds.listRelatives(
                owner,
                allDescendents=True,
                fullPath=True,
                type="mesh",
                noIntermediate=True,
            ) or []

            direct = cmds.listRelatives(
                owner,
                shapes=True,
                fullPath=True,
                type="mesh",
                noIntermediate=True,
            ) or []
            candidates.extend(direct)

        for shape in candidates:
            if shape not in shapes and not cmds.getAttr(shape + ".intermediateObject"):
                shapes.append(shape)

    return shapes


def _dag_path(node):
    selection = om.MSelectionList()
    selection.add(node)
    return selection.getDagPath(0)


def _merge_hit_count(hit_ray_params, tolerance):
    """Collapse ray-parameter hits that are within ``tolerance`` of each
    other into a single crossing.

    A ray that grazes an edge or passes exactly through a vertex can be
    reported as two (or more) separate hits at essentially the same
    parametric distance along the ray; geometrically that is one surface
    crossing, so counting it twice would flip the parity result.
    """
    values = sorted(float(value) for value in hit_ray_params)
    if not values:
        return 0

    count = 1
    previous = values[0]
    for value in values[1:]:
        if value - previous > tolerance:
            count += 1
        previous = value
    return count


class MeshQuery(object):
    """Wrapper around MFnMesh queries: bbox test and the ray-parity
    inside/outside test for an already-imported collision mesh.
    """

    def __init__(self, shape):
        self.shape = shape
        self.dag = _dag_path(shape)
        self.fn = om.MFnMesh(self.dag)

        bbox = cmds.exactWorldBoundingBox(shape)
        self.bbox = tuple(float(value) for value in bbox)

        xmin, ymin, zmin, xmax, ymax, zmax = self.bbox
        diagonal = math.sqrt(
            (xmax - xmin) ** 2 + (ymax - ymin) ** 2 + (zmax - zmin) ** 2
        )
        # Generous multiple of the mesh's own bounding-box diagonal: any ray
        # cast from a point inside/near this bbox is guaranteed to clear the
        # whole mesh well before reaching maxParam.
        self._ray_max_param = diagonal * 2.0 + 1.0

        # Built once per mesh and reused for every ray cast against it --
        # this is what keeps per-vertex allIntersections() calls fast.
        self._accel_params = self.fn.autoUniformGridParams()

    def bbox_contains(self, point, padding=0.0):
        xmin, ymin, zmin, xmax, ymax, zmax = self.bbox
        return (
            xmin - padding <= point.x <= xmax + padding
            and ymin - padding <= point.y <= ymax + padding
            and zmin - padding <= point.z <= zmax + padding
        )

    def contains_point(self, point, surface_epsilon, debug=False):
        """Robust inside/outside test via ray-casting parity.

        Casts each of the fixed, non-axis-aligned ``_RAY_DIRECTIONS`` from
        ``point`` and counts how many times it crosses this mesh's surface,
        merging near-duplicate hits (an edge/vertex graze can report the
        same geometric crossing more than once) within a tolerance tied to
        ``surface_epsilon``. An odd hit count along a ray means ``point``
        is inside along that direction; even means outside. The final
        answer is the majority vote across all directions, so a single
        degenerate direction (tangent to a face, grazing an edge) can
        never decide the outcome by itself; a direction that raises during
        the Maya call (rare, but possible in edge cases) is simply
        excluded from the vote instead of failing the whole test.

        This replaces the old ``getClosestPoint`` + ``getClosestNormal``
        sign test, which assumed the *smoothed* nearest-normal reliably
        indicates which side of the surface a point is on -- it does not,
        especially near convex/concave transitions or on low-poly meshes
        (exactly the false positives seen in front of the face).
        """
        merge_tolerance = max(surface_epsilon, _mm_to_internal(0.001))
        origin_offset = merge_tolerance

        votes_inside = 0
        votes_total = 0

        for direction in _RAY_DIRECTIONS:
            hit_count = self._ray_hit_count(
                point, direction, origin_offset, merge_tolerance, debug
            )
            if hit_count is None:
                continue

            votes_total += 1
            if hit_count % 2 == 1:
                votes_inside += 1

        if votes_total == 0:
            if debug:
                print(
                    "[ClippingChecker][DEBUG-VERTEX]   {}: все направления "
                    "вырождены -- считаем OUTSIDE".format(self.shape)
                )
            return False

        inside = votes_inside * 2 > votes_total
        if debug:
            print(
                "[ClippingChecker][DEBUG-VERTEX]   {}: голосов 'внутри' "
                "{}/{} -> {}".format(
                    self.shape,
                    votes_inside,
                    votes_total,
                    "INSIDE" if inside else "OUTSIDE",
                )
            )
        return inside

    def _ray_hit_count(self, point, direction, origin_offset, merge_tolerance, debug):
        ray_source = point + direction * origin_offset
        ray_source_f = om.MFloatPoint(ray_source.x, ray_source.y, ray_source.z)
        ray_direction_f = om.MFloatVector(direction.x, direction.y, direction.z)

        try:
            hit = self.fn.allIntersections(
                ray_source_f,
                ray_direction_f,
                om.MSpace.kWorld,
                self._ray_max_param,
                False,  # testBothDirections -- single direction only
                accelParams=self._accel_params,
                sortHits=True,
            )
        except Exception as exc:
            if debug:
                print(
                    "[ClippingChecker][DEBUG-VERTEX]   {}: направление "
                    "({:.3f}, {:.3f}, {:.3f}) -- allIntersections упал ({}), "
                    "голос пропущен".format(
                        self.shape, direction.x, direction.y, direction.z, exc
                    )
                )
            return None

        if hit is None:
            raw_count = 0
            merged_count = 0
        else:
            hit_ray_params = hit[1]
            raw_count = len(hit_ray_params)
            merged_count = _merge_hit_count(hit_ray_params, merge_tolerance)

        if debug:
            print(
                "[ClippingChecker][DEBUG-VERTEX]   {}: направление "
                "({:.3f}, {:.3f}, {:.3f}) -- raw hits={} merged hits={} "
                "parity={}".format(
                    self.shape,
                    direction.x,
                    direction.y,
                    direction.z,
                    raw_count,
                    merged_count,
                    "odd/INSIDE" if merged_count % 2 == 1 else "even/OUTSIDE",
                )
            )

        return merged_count


def _hair_points(mesh_shapes):
    """Cache hairstyle points so imported heads cannot affect the selection."""
    data = []
    for shape in mesh_shapes:
        fn = om.MFnMesh(_dag_path(shape))
        points = fn.getPoints(om.MSpace.kWorld)
        data.append((shape, points))
    return data


def _ensure_fbx_plugin():
    if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
        cmds.loadPlugin("fbxmaya")


def _remove_namespace(namespace):
    if not cmds.namespace(exists=namespace):
        return

    cmds.namespace(setNamespace=":")
    try:
        cmds.namespace(removeNamespace=namespace, deleteNamespaceContent=True)
    except Exception:
        nodes = cmds.ls(namespace + ":*", long=True) or []
        if nodes:
            try:
                cmds.delete(nodes)
            except Exception:
                pass
        if cmds.namespace(exists=namespace):
            cmds.namespace(removeNamespace=namespace, mergeNamespaceWithRoot=True)


def _cleanup_import(namespace, imported_nodes):
    """Remove a temporary FBX import even if FBX ignored its namespace."""
    _remove_namespace(namespace)

    leftovers = [node for node in imported_nodes if cmds.objExists(node)]
    if leftovers:
        try:
            cmds.delete(leftovers)
        except Exception:
            pass

    # FBX import can leave shading/material nodes behind that are not
    # parented under any of the deleted transforms (shading networks are
    # DG connections, not DAG children). MLdeleteUnused only removes nodes
    # with no meaningful outgoing connections, so it never touches
    # anything the scene actually still uses.
    try:
        mel.eval("MLdeleteUnused")
    except Exception:
        pass

def _node_type_safe(node):
    try:
        return cmds.nodeType(node)
    except Exception:
        return "<nodeType failed>"


def _transform_of(shape):
    parent = cmds.listRelatives(shape, parent=True, fullPath=True) or []
    return parent[0] if parent else shape


def _mesh_shapes_under(node):
    """Return every non-intermediate mesh shape at or below ``node``.

    Handles three cases in one pass so we never assume a fixed hierarchy
    depth: ``node`` itself being a mesh shape, ``node`` being a transform
    with a shape directly under it, and ``node`` being a group/root that
    wraps the real content one or more levels deeper.
    """
    found = []

    if cmds.objExists(node) and cmds.nodeType(node) == "mesh":
        found.append(cmds.ls(node, long=True)[0])

    found.extend(
        cmds.listRelatives(
            node,
            shapes=True,
            fullPath=True,
            type="mesh",
        )
        or []
    )

    found.extend(
        cmds.listRelatives(
            node,
            allDescendents=True,
            fullPath=True,
            type="mesh",
        )
        or []
    )

    return found


def _collect_imported_meshes(imported_nodes, meshes_before):
    """Resolve every new mesh shape created by an FBX import.

    Two independent strategies are combined (union) so the result is
    correct regardless of which one this Maya/FBX plug-in build actually
    honours:

      1. Walk every node in ``returnNewNodes`` -- this may contain
         transforms, shapes, or only a top-level wrapping group,
         depending on the plug-in.
      2. Diff the scene's full ``type="mesh"`` list from before/after the
         import. This is completely independent of what
         ``returnNewNodes`` reported and catches meshes even if the
         plug-in returned an incomplete or oddly-shaped node list.
    """
    from_new_nodes = []
    for node in imported_nodes:
        if not cmds.objExists(node):
            continue
        from_new_nodes.extend(_mesh_shapes_under(node))

    meshes_after = set(cmds.ls(type="mesh", long=True) or [])
    from_diff = meshes_after - meshes_before

    combined = set(from_new_nodes) | from_diff

    shapes = [
        shape
        for shape in combined
        if cmds.objExists(shape) and not cmds.getAttr(shape + ".intermediateObject")
    ]
    return sorted(shapes)


def _describe_transforms(shapes):
    names = sorted({_short_name(_transform_of(shape)) for shape in shapes})
    return ", ".join(names)


def _import_head(path, namespace):
    _remove_namespace(namespace)
    _ensure_fbx_plugin()

    meshes_before = set(cmds.ls(type="mesh", long=True) or [])

    imported_nodes = cmds.file(
        path,
        i=True,
        type="FBX",
        ignoreVersion=True,
        mergeNamespacesOnClash=False,
        namespace=namespace,
        returnNewNodes=True,
    ) or []

    _debug("---- _import_head: {} ----".format(path))
    _debug("namespace = {!r}".format(namespace))
    _debug(
        "cmds.file(..., returnNewNodes=True) returned {} node(s)".format(
            len(imported_nodes)
        )
    )
    if not imported_nodes:
        _debug(
            "returnNewNodes list is EMPTY. This usually means the FBX import "
            "itself did not create anything new in this Maya session (check "
            "the path, the fbxmaya plug-in load state, and the Script Editor "
            "for a swallowed warning/error above this line)."
        )

    for node in imported_nodes:
        exists = cmds.objExists(node)
        _debug(
            "  imported_nodes[] node={!r} exists={} nodeType={}".format(
                node, exists, _node_type_safe(node) if exists else "<missing>"
            )
        )

    shapes = _collect_imported_meshes(imported_nodes, meshes_before)

    transforms_found = sorted({_transform_of(shape) for shape in shapes})
    _debug("Resolved transform node(s) ({}):".format(len(transforms_found)))
    for transform in transforms_found:
        _debug(
            "  transform full_path={!r} short_name={!r}".format(
                transform, _short_name(transform)
            )
        )

    _debug("Resolved mesh shape node(s) ({}):".format(len(shapes)))
    for shape in shapes:
        transform = _transform_of(shape)
        _debug(
            "  shape full_path={!r} parent_transform={!r} parent_short={!r}".format(
                shape, transform, _short_name(transform)
            )
        )

    # Every non-intermediate mesh shape found in the FBX is treated as a
    # collision mesh for the head -- there is no separate scalp mesh to
    # split out anymore.
    collision_shapes = shapes

    _debug(
        "Classified as HEAD/collision ({}): {}".format(
            len(collision_shapes), _describe_transforms(collision_shapes) or "-"
        )
    )

    return collision_shapes, imported_nodes


def _evaluate_clipping(collision_shapes, hair_data, surface_epsilon):
    """Run the per-vertex clipping test against an already-imported head.

    Returns ``problems``, a dict mapping each hair shape to a list of
    flagged vertex indices -- every hair vertex that lies inside any of
    the head's collision meshes, per ``MeshQuery.contains_point()``
    (ray-parity against the real surface; ``surface_epsilon`` only tunes
    the numerical tolerance of that test, see its tooltip/README for
    details -- it does not exempt shallow penetration). See
    ``set_debug_vertex()`` for a way to print every step of this for one
    specific hair vertex.
    """
    collision_queries = [MeshQuery(shape) for shape in collision_shapes]
    problems = collections.defaultdict(list)

    for hair_shape, points in hair_data:
        for index, point in enumerate(points):
            debug_this = DEBUG_VERTEX and _DEBUG_VERTEX_TARGET == (hair_shape, index)

            if debug_this:
                print(
                    "[ClippingChecker][DEBUG-VERTEX] ==== {}.vtx[{}] ====".format(
                        _short_name(hair_shape), index
                    )
                )
                print(
                    "[ClippingChecker][DEBUG-VERTEX] world position = "
                    "({:.4f}, {:.4f}, {:.4f})".format(point.x, point.y, point.z)
                )

            inside = False

            for query in collision_queries:
                if not query.bbox_contains(point, padding=surface_epsilon):
                    if debug_this:
                        print(
                            "[ClippingChecker][DEBUG-VERTEX] {}: вне bbox -- "
                            "пропущен".format(query.shape)
                        )
                    continue

                hit = query.contains_point(point, surface_epsilon, debug=debug_this)
                if debug_this:
                    print(
                        "[ClippingChecker][DEBUG-VERTEX] {}: {}".format(
                            query.shape, "INSIDE" if hit else "OUTSIDE"
                        )
                    )

                if hit:
                    inside = True
                    if not debug_this:
                        # Depth no longer matters -- one confirmed hit is
                        # enough, so skip testing the remaining collision
                        # meshes. In debug mode we keep going so the
                        # printout covers every collision mesh.
                        break

            if debug_this:
                print(
                    "[ClippingChecker][DEBUG-VERTEX] РЕЗУЛЬТАТ: {}".format(
                        "КЛИППИНГ" if inside else "OUTSIDE всех collision-мешей"
                    )
                )

            if inside:
                problems[hair_shape].append(index)

    return dict(problems)


def _check_one_head(path, hair_data, surface_epsilon):
    namespace = "CC_SCAN_" + uuid.uuid4().hex[:8]
    imported_nodes = []

    try:
        collision_shapes, imported_nodes = _import_head(path, namespace)

        if not collision_shapes:
            raise RuntimeError(
                "В FBX не найден меш головы. После импорта не найдено "
                "ни одного полигонального меша (0 mesh-нод). Включи "
                "DEBUG_IMPORT и посмотри вывод в Script Editor."
            )

        problems = _evaluate_clipping(collision_shapes, hair_data, surface_epsilon)

        return {
            "path": path,
            "name": os.path.splitext(os.path.basename(path))[0],
            "problems": problems,
            "count": sum(len(entries) for entries in problems.values()),
            "error": "",
        }

    finally:
        _cleanup_import(namespace, imported_nodes)


def _maya_main_window():
    pointer = omui.MQtUtil.mainWindow()
    return wrapInstance(int(pointer), QtWidgets.QWidget) if pointer else None


def _qt_enum(owner, group_name, value_name):
    """Resolve an enum in both PySide6 and PySide2."""
    direct = getattr(owner, value_name, None)
    if direct is not None:
        return direct
    return getattr(getattr(owner, group_name), value_name)


# Custom item-data roles used by the results table so a table row can be
# resolved back to its result safely after sorting:
#   _RESULT_PATH_ROLE -- the result's FBX path, stored on every item;
#     looking this up (instead of using the row index as a direct index
#     into self.results) is what keeps double-click / selection / "worst
#     head" correct no matter how the table is currently sorted.
#   _SORT_KEY_ROLE -- an explicit sort key (int for VERTICES, lowercased
#     str for HEAD) so QTableWidget's built-in click-to-sort always
#     compares the real value instead of falling back to display text
#     (which would sort "10" before "2").
_RESULT_PATH_ROLE = _qt_enum(QtCore.Qt, "ItemDataRole", "UserRole")
_SORT_KEY_ROLE = _RESULT_PATH_ROLE + 1


class _ResultTableItem(QtWidgets.QTableWidgetItem):
    """Table cell whose sort order comes from ``_SORT_KEY_ROLE`` data
    instead of its displayed text -- this is what makes the VERTICES
    column sort numerically rather than as strings."""

    def __lt__(self, other):
        self_key = self.data(_SORT_KEY_ROLE)
        other_key = (
            other.data(_SORT_KEY_ROLE)
            if isinstance(other, QtWidgets.QTableWidgetItem)
            else None
        )
        if self_key is not None and other_key is not None:
            try:
                return self_key < other_key
            except TypeError:
                pass
        return super(_ResultTableItem, self).__lt__(other)


class ClippingCheckerUI(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super(ClippingCheckerUI, self).__init__(parent or _maya_main_window())

        self.hair_shapes = []
        self.results = []
        self.preview_collision = []
        self.preview_nodes = []
        self.preview_material = ""
        self.preview_shading_group = ""
        self.preview_path = None

        self.setObjectName(WINDOW_NAME)
        self.setWindowTitle("vlad_chok Clipping Checker 1.0")
        self.setMinimumSize(560, 560)
        self.resize(620, 640)

        self._build_ui()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(7)

        folder_layout = QtWidgets.QHBoxLayout()
        folder_layout.addWidget(QtWidgets.QLabel("Папка голов"))
        self.folder_field = QtWidgets.QLineEdit(self._saved_folder())
        folder_layout.addWidget(self.folder_field, 1)
        browse_button = QtWidgets.QPushButton("Обзор")
        browse_button.clicked.connect(self._browse_folder)
        folder_layout.addWidget(browse_button)
        layout.addLayout(folder_layout)

        settings_layout = QtWidgets.QFormLayout()
        settings_layout.setFieldGrowthPolicy(
            QtWidgets.QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint
        )

        self.epsilon_field = QtWidgets.QDoubleSpinBox()
        self.epsilon_field.setRange(0.0, 1000.0)
        self.epsilon_field.setDecimals(2)
        self.epsilon_field.setSingleStep(0.05)
        self.epsilon_field.setValue(0.10)
        self.epsilon_field.setSuffix(" mm")
        self.epsilon_field.setToolTip(
            "Технический допуск устойчивости проверки (расширение bbox "
            "и слияние близких пересечений луча с поверхностью). Не "
            "отсеивает неглубокий клиппинг -- засчитывается любое "
            "проникновение внутрь головы."
        )
        settings_layout.addRow("Погрешность", self.epsilon_field)
        layout.addLayout(settings_layout)

        check_button = QtWidgets.QPushButton("CHECK ALL HEADS")
        check_button.setMinimumHeight(42)
        check_button.setStyleSheet(
            "QPushButton { background-color: rgb(41, 118, 92); }"
            "QPushButton:hover { background-color: rgb(50, 137, 107); }"
        )
        check_button.clicked.connect(self._run_check)
        layout.addWidget(check_button)

        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 8)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        layout.addWidget(self.progress)

        results_header = QtWidgets.QHBoxLayout()
        results_header.addWidget(QtWidgets.QLabel("Результаты"))
        results_header.addStretch(1)
        worst_button = QtWidgets.QPushButton("Показать худшую голову")
        worst_button.clicked.connect(self._select_worst_head)
        results_header.addWidget(worst_button)
        layout.addLayout(results_header)

        self.result_table = QtWidgets.QTableWidget(0, 2)
        self.result_table.setHorizontalHeaderLabels(("HEAD", "VERTICES"))
        align_center = _qt_enum(QtCore.Qt, "AlignmentFlag", "AlignCenter")
        for column in range(2):
            self.result_table.horizontalHeaderItem(column).setTextAlignment(
                align_center
            )
        self.result_table.verticalHeader().setVisible(False)
        self.result_table.setEditTriggers(
            _qt_enum(
                QtWidgets.QAbstractItemView,
                "EditTrigger",
                "NoEditTriggers",
            )
        )
        self.result_table.setSelectionBehavior(
            _qt_enum(
                QtWidgets.QAbstractItemView,
                "SelectionBehavior",
                "SelectRows",
            )
        )
        self.result_table.setSelectionMode(
            _qt_enum(
                QtWidgets.QAbstractItemView,
                "SelectionMode",
                "SingleSelection",
            )
        )
        self.result_table.setAlternatingRowColors(True)
        self.result_table.setShowGrid(False)
        self.result_table.cellDoubleClicked.connect(self._show_selected_result)

        header = self.result_table.horizontalHeader()
        header.setStretchLastSection(False)
        for column in range(2):
            header.setSectionResizeMode(
                column,
                _qt_enum(QtWidgets.QHeaderView, "ResizeMode", "Stretch"),
            )
        layout.addWidget(self.result_table, 1)

        preview_layout = QtWidgets.QHBoxLayout()
        self.transparent_button = QtWidgets.QPushButton("Прозрачная голова")
        self.transparent_button.setCheckable(True)
        self.transparent_button.setChecked(True)
        self.transparent_button.toggled.connect(self._set_preview_transparency)
        preview_layout.addWidget(self.transparent_button)

        self.preview_visibility_button = QtWidgets.QPushButton("Убрать голову")
        self.preview_visibility_button.setCheckable(True)
        self.preview_visibility_button.setChecked(True)
        self.preview_visibility_button.setEnabled(False)
        self.preview_visibility_button.toggled.connect(
            self._set_preview_visibility
        )
        preview_layout.addWidget(self.preview_visibility_button)
        layout.addLayout(preview_layout)

    def _saved_folder(self):
        if cmds.optionVar(exists="mocoClippingCheckerHeadsFolder"):
            return cmds.optionVar(query="mocoClippingCheckerHeadsFolder")
        return DEFAULT_HEADS_FOLDER

    def _browse_folder(self, *_args):
        result = QtWidgets.QFileDialog.getExistingDirectory(
            self,
            "Папка с FBX головами",
            self.folder_field.text(),
        )
        if result:
            self.folder_field.setText(result)

    def _capture_selection(self, *_args):
        shapes = _mesh_shapes_from_selection()
        if not shapes:
            cmds.warning("Выдели меш или группу причёски")
            return False

        self.hair_shapes = shapes
        return True

    def _fbx_files(self):
        folder = self.folder_field.text()
        folder = os.path.normpath(folder.strip())

        if not os.path.isdir(folder):
            raise RuntimeError("Папка голов не существует: {}".format(folder))

        cmds.optionVar(stringValue=("mocoClippingCheckerHeadsFolder", folder))

        files = [
            os.path.join(folder, name)
            for name in os.listdir(folder)
            if name.lower().endswith(".fbx")
        ]
        return sorted(files, key=lambda value: value.lower())

    def _run_check(self, *_args):
        # CHECK always uses the current Maya selection.
        if not self._capture_selection():
            return

        try:
            files = self._fbx_files()
            if not files:
                raise RuntimeError("В папке нет FBX-файлов")

            epsilon_mm = self.epsilon_field.value()
            if epsilon_mm < 0.0:
                raise RuntimeError("Погрешность не может быть отрицательной")

            surface_epsilon = _mm_to_internal(epsilon_mm)
            hair_data = _hair_points(self.hair_shapes)

            self._remove_preview()
            self.results = []
            self.result_table.setRowCount(0)
            self.progress.setRange(0, len(files))
            self.progress.setValue(0)

            cmds.waitCursor(state=True)
            all_results = []

            for index, path in enumerate(files, 1):
                cmds.refresh()
                QtWidgets.QApplication.processEvents()
                try:
                    result = _check_one_head(path, hair_data, surface_epsilon)
                except Exception as exc:
                    result = {
                        "path": path,
                        "name": os.path.splitext(os.path.basename(path))[0],
                        "problems": {},
                        "count": 0,
                        "error": str(exc),
                    }

                all_results.append(result)
                self.progress.setValue(index)

            # Keep all heads in the table. A zero immediately shows that a
            # head passed, while red rows expose only actionable failures.
            self.results = all_results
            self._populate_results()

        except Exception as exc:
            cmds.warning(str(exc))
            traceback.print_exc()
        finally:
            cmds.waitCursor(state=False)

    def _populate_results(self):
        self.result_table.setSortingEnabled(False)
        self.result_table.setRowCount(len(self.results))

        red_text = QtGui.QBrush(QtGui.QColor(255, 105, 105))
        red_background = QtGui.QBrush(QtGui.QColor(76, 34, 34))
        error_text = QtGui.QBrush(QtGui.QColor(255, 180, 80))

        align_center = _qt_enum(QtCore.Qt, "AlignmentFlag", "AlignCenter")

        for row, result in enumerate(self.results):
            name_item = _ResultTableItem(result["name"])
            name_item.setData(_SORT_KEY_ROLE, result["name"].lower())
            name_item.setData(_RESULT_PATH_ROLE, result["path"])

            count_text = "ERROR" if result["error"] else str(result["count"])
            count_item = _ResultTableItem(count_text)
            count_item.setData(_SORT_KEY_ROLE, -1 if result["error"] else result["count"])
            count_item.setData(_RESULT_PATH_ROLE, result["path"])

            name_item.setTextAlignment(align_center)
            count_item.setTextAlignment(align_center)

            if result["error"]:
                name_item.setForeground(error_text)
                count_item.setForeground(error_text)
                name_item.setToolTip(result["error"])
                count_item.setToolTip(result["error"])
            elif result["count"] > 0:
                for item in (name_item, count_item):
                    item.setForeground(red_text)
                    item.setBackground(red_background)

            self.result_table.setItem(row, 0, name_item)
            self.result_table.setItem(row, 1, count_item)

        self.result_table.setSortingEnabled(True)
        # Worst offenders first right after a check -- clicking either
        # header re-sorts (by name or numerically by VERTICES) from here.
        self.result_table.sortItems(
            1, _qt_enum(QtCore.Qt, "SortOrder", "DescendingOrder")
        )

        if self.result_table.rowCount() > 0:
            self.result_table.selectRow(0)

    def _result_for_path(self, path):
        for result in self.results:
            if result["path"] == path:
                return result
        return None

    def _row_for_path(self, path):
        """Find the *visual* row currently showing ``path``, independent
        of sort order -- never assume row index == position in
        self.results."""
        for row in range(self.result_table.rowCount()):
            item = self.result_table.item(row, 0)
            if item is not None and item.data(_RESULT_PATH_ROLE) == path:
                return row
        return None

    def _selected_result(self):
        row = self.result_table.currentRow()
        if row < 0:
            return None
        item = self.result_table.item(row, 0)
        if item is None:
            return None
        return self._result_for_path(item.data(_RESULT_PATH_ROLE))

    def _select_worst_head(self, *_args):
        """Jump straight to the head with the most clipping vertices."""
        candidates = [r for r in self.results if not r["error"]]
        if not candidates:
            cmds.warning("Нет результатов без ошибок чтения")
            return

        worst = max(candidates, key=lambda r: r["count"])
        if worst["count"] == 0:
            cmds.warning("Все головы чистые — проблемных вершин нет")

        row = self._row_for_path(worst["path"])
        if row is None:
            return
        self.result_table.selectRow(row)
        self._show_selected_result()

    def _select_problem_vertices(self, result):
        """Highlight whatever is currently in result['problems'] in Maya."""
        components = []
        for hair_shape, indices in result["problems"].items():
            if not cmds.objExists(hair_shape):
                continue
            components.extend(
                "{}.vtx[{}]".format(hair_shape, index)
                for index in indices
            )

        if components:
            cmds.selectMode(component=True)
            cmds.selectType(allComponents=False)
            cmds.selectType(polymeshVertex=True)
            cmds.select(components, replace=True)
        else:
            cmds.select(clear=True)

    def _show_selected_result(self, *_args):
        result = self._selected_result()
        if not result:
            cmds.warning("Выбери строку результата")
            return
        if result["error"]:
            cmds.warning(result["error"])
            return

        self._remove_preview()
        collision_shapes, imported_nodes = _import_head(
            result["path"],
            PREVIEW_NAMESPACE,
        )
        self.preview_collision = collision_shapes
        self.preview_nodes = imported_nodes
        self.preview_path = result["path"]

        self._prepare_preview_head()
        self._select_problem_vertices(result)

    def _prepare_preview_head(self):
        """Give the head a neutral preview material and make it unselectable."""
        if not self.preview_collision:
            return

        material_name = PREVIEW_NAMESPACE + ":CC_TransparentHead_MAT"
        shading_group_name = PREVIEW_NAMESPACE + ":CC_TransparentHead_SG"

        if not cmds.objExists(material_name):
            self.preview_material = cmds.shadingNode(
                "lambert",
                asShader=True,
                name=material_name,
            )
        else:
            self.preview_material = material_name

        if not cmds.objExists(shading_group_name):
            self.preview_shading_group = cmds.sets(
                renderable=True,
                noSurfaceShader=True,
                empty=True,
                name=shading_group_name,
            )
        else:
            self.preview_shading_group = shading_group_name

        if not cmds.isConnected(
            self.preview_material + ".outColor",
            self.preview_shading_group + ".surfaceShader",
        ):
            cmds.connectAttr(
                self.preview_material + ".outColor",
                self.preview_shading_group + ".surfaceShader",
                force=True,
            )

        cmds.setAttr(
            self.preview_material + ".color",
            0.48,
            0.62,
            0.68,
            type="double3",
        )

        for shape in self.preview_collision:
            if not cmds.objExists(shape):
                continue

            cmds.sets(shape, edit=True, forceElement=self.preview_shading_group)

            # Reference display type keeps the preview visible but prevents
            # it from stealing clicks from the hairstyle.
            parent = cmds.listRelatives(shape, parent=True, fullPath=True) or []
            for node in parent + [shape]:
                if cmds.objExists(node + ".overrideEnabled"):
                    cmds.setAttr(node + ".overrideEnabled", 1)
                if cmds.objExists(node + ".overrideDisplayType"):
                    cmds.setAttr(node + ".overrideDisplayType", 2)

        self._set_preview_transparency(self.transparent_button.isChecked())
        self.preview_visibility_button.setEnabled(True)
        self._set_preview_visibility(True)

    def _set_preview_transparency(self, enabled):
        if not self.preview_material or not cmds.objExists(self.preview_material):
            return

        value = 0.72 if enabled else 0.0
        cmds.setAttr(
            self.preview_material + ".transparency",
            value,
            value,
            value,
            type="double3",
        )
        cmds.refresh()

    def _set_preview_visibility(self, visible):
        """Hide/show the current preview without importing it again."""
        visible = bool(visible)

        for shape in self.preview_collision:
            if not cmds.objExists(shape):
                continue
            parents = cmds.listRelatives(shape, parent=True, fullPath=True) or []
            for parent in parents:
                if cmds.objExists(parent + ".visibility"):
                    cmds.setAttr(parent + ".visibility", visible)

        self.preview_visibility_button.blockSignals(True)
        self.preview_visibility_button.setChecked(visible)
        self.preview_visibility_button.setText(
            "Убрать голову" if visible else "Показать голову"
        )
        self.preview_visibility_button.blockSignals(False)
        cmds.refresh()

    def _remove_preview(self, *_args):
        _cleanup_import(PREVIEW_NAMESPACE, self.preview_nodes)
        self.preview_collision = []
        self.preview_nodes = []
        self.preview_path = None
        self.preview_material = ""
        self.preview_shading_group = ""
        self.preview_visibility_button.blockSignals(True)
        self.preview_visibility_button.setChecked(False)
        self.preview_visibility_button.setText("Показать голову")
        self.preview_visibility_button.setEnabled(False)
        self.preview_visibility_button.blockSignals(False)

    def closeEvent(self, event):
        self._remove_preview()
        super(ClippingCheckerUI, self).closeEvent(event)


_UI = None


def show():
    global _UI
    if _UI is not None:
        try:
            _UI.close()
            _UI.deleteLater()
        except Exception:
            pass

    for widget in QtWidgets.QApplication.topLevelWidgets():
        if widget.objectName() == WINDOW_NAME:
            try:
                widget.close()
                widget.deleteLater()
            except Exception:
                pass

    _UI = ClippingCheckerUI()
    _UI.show()
    _UI.raise_()
    _UI.activateWindow()
    return _UI


def debug_inspect_one_fbx(path):
    """Import a single FBX, print full diagnostics, then clean up.

    Use this to test the fix on one file before running CHECK ALL HEADS on
    the whole folder (per the requested workflow: verify on one FBX first).
    Forces DEBUG_IMPORT on for the duration of the call regardless of the
    current module setting.

    Run from the Maya Script Editor:

        import clipping_checker as cc
        cc.debug_inspect_one_fbx(
            r"<SET_TEST_FBX_PATH>"
        )
    """
    global DEBUG_IMPORT
    previous = DEBUG_IMPORT
    DEBUG_IMPORT = True
    namespace = "CC_DEBUG_" + uuid.uuid4().hex[:8]
    imported_nodes = []

    try:
        collision_shapes, imported_nodes = _import_head(path, namespace)
        print("[ClippingChecker] HEAD/collision shapes: {}".format(collision_shapes))
        if not collision_shapes:
            print("[ClippingChecker] >>> No head mesh classified. See debug log above.")
        return collision_shapes
    finally:
        _cleanup_import(namespace, imported_nodes)
        DEBUG_IMPORT = previous


def set_debug_vertex(vertex_component):
    """Arm the one-vertex diagnostic printout used by ``_evaluate_clipping``.

    ``vertex_component`` is a vertex name such as ``"hairShape.vtx[128]"``
    -- e.g. copy it straight from a Maya selection:

        import clipping_checker as cc
        cc.set_debug_vertex(cmds.ls(selection=True, flatten=True)[0])

    Then run CHECK ALL HEADS (or double-click a head again) -- every head
    checked afterwards prints a full breakdown for that one vertex: world
    position and, per collision mesh, the ray-parity votes (raw/merged hit
    counts, inside/outside per direction) and the final inside/outside
    result. Nothing is printed for any other vertex. Call
    ``clear_debug_vertex()`` when done -- normal runs must stay silent.
    """
    global DEBUG_VERTEX, _DEBUG_VERTEX_TARGET

    match = _VERTEX_COMPONENT_RE.match(vertex_component)
    if not match:
        raise ValueError(
            "Ожидался компонент вида 'shapeName.vtx[123]', получено: {!r}".format(
                vertex_component
            )
        )

    shape = cmds.ls(match.group(1), long=True)
    if not shape:
        raise ValueError("Меш не найден: {!r}".format(match.group(1)))

    _DEBUG_VERTEX_TARGET = (shape[0], int(match.group(2)))
    DEBUG_VERTEX = True
    print(
        "[ClippingChecker][DEBUG-VERTEX] Диагностика включена для {}.vtx[{}]. "
        "Запусти CHECK ALL HEADS или дважды кликни по голове ещё раз.".format(
            _short_name(_DEBUG_VERTEX_TARGET[0]), _DEBUG_VERTEX_TARGET[1]
        )
    )


def clear_debug_vertex():
    """Disable the one-vertex diagnostic printout armed by
    ``set_debug_vertex()``."""
    global DEBUG_VERTEX, _DEBUG_VERTEX_TARGET
    DEBUG_VERTEX = False
    _DEBUG_VERTEX_TARGET = None
    print("[ClippingChecker][DEBUG-VERTEX] Диагностика выключена.")
