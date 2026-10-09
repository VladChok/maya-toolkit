import math

import maya.cmds as cmds
import maya.api.OpenMaya as om


# Чем выше значение, тем строже фильтр "почти линия".
# 135 — нормальный старт.
# Если пропускает нужные слегка ломаные пары — поставь 120.
# Если захватывает углы — поставь 150.
MIN_CHAIN_ANGLE_DEGREES = 135.0

# Если True — игнорировать border edges / открытые края меша.
EXCLUDE_BORDER_EDGES = False


def _call_or_value(attr):
    return attr() if callable(attr) else attr


def _get_selected_mesh_shapes():
    sel = cmds.ls(sl=True, long=True, flatten=True) or []
    shapes = []
    seen = set()

    for item in sel:
        node = item.split(".")[0]

        if not cmds.objExists(node):
            continue

        found = []

        if cmds.nodeType(node) == "mesh":
            found = [node]
        else:
            found = cmds.listRelatives(
                node,
                shapes=True,
                noIntermediate=True,
                type="mesh",
                fullPath=True
            ) or []

            if not found:
                found = cmds.listRelatives(
                    node,
                    allDescendents=True,
                    noIntermediate=True,
                    type="mesh",
                    fullPath=True
                ) or []

        for shape in found:
            if shape not in seen:
                seen.add(shape)
                shapes.append(shape)

    return shapes


def _shape_to_transform(shape):
    parent = cmds.listRelatives(shape, parent=True, fullPath=True)
    return parent[0] if parent else shape


def _angle_between_two_connected_edges(edge_a, edge_b, edge_vertices, points):
    verts_a = set(edge_vertices[edge_a])
    verts_b = set(edge_vertices[edge_b])

    shared = list(verts_a.intersection(verts_b))

    # Должна быть ровно 1 общая точка.
    # Тогда всего у двух edges будет 3 vertex points.
    if len(shared) != 1:
        return None

    shared_v = shared[0]

    end_a = list(verts_a - {shared_v})
    end_b = list(verts_b - {shared_v})

    if len(end_a) != 1 or len(end_b) != 1:
        return None

    p_shared = points[shared_v]
    p_a = points[end_a[0]]
    p_b = points[end_b[0]]

    vec_a = om.MVector(p_a - p_shared)
    vec_b = om.MVector(p_b - p_shared)

    if vec_a.length() < 0.000001 or vec_b.length() < 0.000001:
        return None

    vec_a.normalize()
    vec_b.normalize()

    dot = max(-1.0, min(1.0, vec_a * vec_b))
    angle = math.degrees(math.acos(dot))

    return angle


def _get_double_line_hard_edges_on_shape(
    shape,
    min_chain_angle_degrees=MIN_CHAIN_ANGLE_DEGREES,
    exclude_border_edges=EXCLUDE_BORDER_EDGES
):
    sel_list = om.MSelectionList()
    sel_list.add(shape)
    dag_path = sel_list.getDagPath(0)

    mesh_fn = om.MFnMesh(dag_path)
    points = mesh_fn.getPoints(om.MSpace.kObject)

    edge_iter = om.MItMeshEdge(dag_path)

    hard_edges = set()
    edge_vertices = {}
    hard_neighbors = {}

    # 1. Собираем hard edges и их вершины
    while not edge_iter.isDone():
        edge_id = edge_iter.index()

        v0 = edge_iter.vertexId(0)
        v1 = edge_iter.vertexId(1)

        edge_vertices[edge_id] = (v0, v1)

        is_smooth = _call_or_value(edge_iter.isSmooth)
        is_hard = not is_smooth

        if is_hard:
            is_border = _call_or_value(edge_iter.onBoundary)

            if not (exclude_border_edges and is_border):
                hard_edges.add(edge_id)

        edge_iter.next()

    # 2. Собираем соседей только среди hard edges
    edge_iter.reset()

    while not edge_iter.isDone():
        edge_id = edge_iter.index()

        if edge_id in hard_edges:
            connected = set(int(e) for e in edge_iter.getConnectedEdges())
            hard_neighbors[edge_id] = connected.intersection(hard_edges)

        edge_iter.next()

    result_edges = set()
    checked_pairs = set()

    # 3. Ищем hard-edge islands размером ровно 2
    for edge_id in hard_edges:
        neighbors = hard_neighbors.get(edge_id, set())

        # У edge должен быть ровно один hard-сосед
        if len(neighbors) != 1:
            continue

        neighbor = list(neighbors)[0]

        # У соседа тоже должен быть только этот edge
        if hard_neighbors.get(neighbor, set()) != {edge_id}:
            continue

        pair = tuple(sorted([edge_id, neighbor]))

        if pair in checked_pairs:
            continue

        checked_pairs.add(pair)

        angle = _angle_between_two_connected_edges(
            edge_id,
            neighbor,
            edge_vertices,
            points
        )

        if angle is None:
            continue

        # 180° = почти прямая линия
        # 90° = угол, как на рис. 2
        if angle >= min_chain_angle_degrees:
            result_edges.add(edge_id)
            result_edges.add(neighbor)

    return sorted(result_edges)


def select_double_line_hard_edges(
    min_chain_angle_degrees=MIN_CHAIN_ANGLE_DEGREES,
    exclude_border_edges=EXCLUDE_BORDER_EDGES
):
    shapes = _get_selected_mesh_shapes()

    if not shapes:
        cmds.warning("Select one or more polygon meshes.")
        return []

    result_components = []
    result_transforms = []

    for shape in shapes:
        transform = _shape_to_transform(shape)

        if transform not in result_transforms:
            result_transforms.append(transform)

        double_edges = _get_double_line_hard_edges_on_shape(
            shape,
            min_chain_angle_degrees=min_chain_angle_degrees,
            exclude_border_edges=exclude_border_edges
        )

        for edge_id in double_edges:
            result_components.append("{}.e[{}]".format(transform, edge_id))

    if result_components:
        cmds.hilite(result_transforms, replace=True)
        cmds.selectMode(component=True)

        cmds.selectType(
            smp=False,
            sme=True,
            smf=False,
            smu=False,
            pv=False,
            pe=True,
            pf=False,
            puv=False
        )

        cmds.select(result_components, replace=True)

        msg = "Selected {} hard edge(s) from 2-edge line islands.".format(
            len(result_components)
        )
        print(msg)

        try:
            cmds.inViewMessage(
                amg="<hl>{}</hl>".format(msg),
                pos="midCenter",
                fade=True
            )
        except Exception:
            pass

    else:
        cmds.select(clear=True)
        cmds.warning("No 2-edge line hard-edge islands found.")

    return result_components


# RUN
select_double_line_hard_edges()