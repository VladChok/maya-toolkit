import maya.cmds as cmds
import maya.api.OpenMaya as om


# Если True — игнорировать border edges / открытые края меша.
# Обычно лучше False, чтобы скрипт честно показывал всё.
EXCLUDE_BORDER_EDGES = False


def _call_or_value(attr):
    """Поддержка Maya API, где некоторые свойства могут быть method/property."""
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
            # Если выбран transform
            found = cmds.listRelatives(
                node,
                shapes=True,
                noIntermediate=True,
                type="mesh",
                fullPath=True
            ) or []

            # Если выбрана группа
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


def _get_single_hard_edges_on_shape(shape, exclude_border_edges=False):
    sel_list = om.MSelectionList()
    sel_list.add(shape)
    dag_path = sel_list.getDagPath(0)

    edge_iter = om.MItMeshEdge(dag_path)

    hard_edges = set()

    # 1. Собираем все hard edges
    while not edge_iter.isDone():
        edge_id = edge_iter.index()

        is_smooth = _call_or_value(edge_iter.isSmooth)
        is_hard = not is_smooth

        if is_hard:
            is_border = _call_or_value(edge_iter.onBoundary)

            if not (exclude_border_edges and is_border):
                hard_edges.add(edge_id)

        edge_iter.next()

    single_hard_edges = []

    # 2. Проверяем, есть ли рядом другие hard edges
    edge_iter = om.MItMeshEdge(dag_path)

    while not edge_iter.isDone():
        edge_id = edge_iter.index()

        if edge_id in hard_edges:
            connected_edges = set(int(e) for e in edge_iter.getConnectedEdges())

            # Если среди соседних edges нет hard edges — это одиночный hard edge
            if connected_edges.isdisjoint(hard_edges):
                single_hard_edges.append(edge_id)

        edge_iter.next()

    return single_hard_edges


def select_single_hard_edges(exclude_border_edges=EXCLUDE_BORDER_EDGES):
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

        single_edges = _get_single_hard_edges_on_shape(
            shape,
            exclude_border_edges=exclude_border_edges
        )

        for edge_id in single_edges:
            result_components.append("{}.e[{}]".format(transform, edge_id))

    if result_components:
        # ВАЖНО: сначала подсвечиваем объект как редактируемую геометрию
        cmds.hilite(result_transforms, replace=True)

        # Переводим Maya в component mode
        cmds.selectMode(component=True)

        # Включаем именно edge selection mode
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

        # Теперь выделяем найденные одиночные hard edges
        cmds.select(result_components, replace=True)

        msg = "Selected {} single hard edge(s).".format(len(result_components))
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
        cmds.warning("No single hard edges found.")

    return result_components