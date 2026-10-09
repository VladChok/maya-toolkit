import maya.cmds as cmds
import maya.api.OpenMaya as om


# Если True — border hard edges не будут учитываться в подсчёте.
EXCLUDE_BORDER_HARD_EDGES_FROM_COUNT = False

# Если True — border soft edges не будут выделяться как кандидаты.
EXCLUDE_BORDER_CANDIDATE_EDGES = False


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


def _get_missing_single_hard_edges_on_shape(shape):
    sel_list = om.MSelectionList()
    sel_list.add(shape)
    dag_path = sel_list.getDagPath(0)

    edge_iter = om.MItMeshEdge(dag_path)

    soft_edges = set()
    edge_vertices = {}
    vertex_to_hard_edges = {}

    # 1. Собираем hard / soft edges
    # и считаем, сколько hard edges приходит в каждую вершину.
    while not edge_iter.isDone():
        edge_id = edge_iter.index()

        v0 = edge_iter.vertexId(0)
        v1 = edge_iter.vertexId(1)
        edge_vertices[edge_id] = (v0, v1)

        is_smooth = _call_or_value(edge_iter.isSmooth)
        is_hard = not is_smooth
        is_border = _call_or_value(edge_iter.onBoundary)

        if is_hard:
            if not (EXCLUDE_BORDER_HARD_EDGES_FROM_COUNT and is_border):
                vertex_to_hard_edges.setdefault(v0, set()).add(edge_id)
                vertex_to_hard_edges.setdefault(v1, set()).add(edge_id)
        else:
            if not (EXCLUDE_BORDER_CANDIDATE_EDGES and is_border):
                soft_edges.add(edge_id)

        edge_iter.next()

    # 2. Находим soft edges, у которых:
    # одна вершина соединена с 3 hard edges,
    # вторая вершина соединена с 2 hard edges.
    candidate_edges = set()

    for edge_id in soft_edges:
        v0, v1 = edge_vertices[edge_id]

        hard_count_v0 = len(vertex_to_hard_edges.get(v0, set()))
        hard_count_v1 = len(vertex_to_hard_edges.get(v1, set()))

        if sorted([hard_count_v0, hard_count_v1]) == [2, 3]:
            candidate_edges.add(edge_id)

    # 3. Оставляем только одиночные кандидаты.
    # Если рядом есть ещё один такой же soft-кандидат,
    # то это уже не одиночный пропущенный hard edge.
    final_edges = []

    edge_iter.reset()

    while not edge_iter.isDone():
        edge_id = edge_iter.index()

        if edge_id in candidate_edges:
            connected_edges = set(int(e) for e in edge_iter.getConnectedEdges())
            connected_candidates = connected_edges.intersection(candidate_edges)

            if not connected_candidates:
                final_edges.append(edge_id)

        edge_iter.next()

    return sorted(final_edges)


def select_missing_single_hard_edges():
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

        missing_edges = _get_missing_single_hard_edges_on_shape(shape)

        for edge_id in missing_edges:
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

        msg = "Selected {} possible missing single hard edge(s).".format(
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
        cmds.warning("No possible missing single hard edges found.")

    return result_components