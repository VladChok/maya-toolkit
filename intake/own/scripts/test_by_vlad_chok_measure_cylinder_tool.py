"""
Offline stub-based tests for by_vlad_chok_measure_cylinder_tool.py (v2).

No live Maya here -- this fakes just enough of maya.cmds (DAG, attributes,
message connections, polyCylinder/polyCreateFacet/annotate/shadingNode/sets/
parentConstraint node creation, listHistory, scriptJob bookkeeping) to
exercise the tool's ALGORITHMIC logic. See TEST STATUS in the report for
what this can and cannot prove.
"""

import sys
import types


# ---------------------------------------------------------------------------
# Minimal fake `maya.cmds` -- just enough DAG/attribute semantics.
# ---------------------------------------------------------------------------

class FakeNode(object):
    def __init__(self, name, node_type, parent=None):
        self.name = name
        self.type = node_type
        self.parent = parent
        self.children = []
        self.shapes = []
        self.attrs = {}
        self.attr_types = {}
        self.connections_out = {}
        self.connections_in = {}
        self.set_members = None  # for objectSet-type nodes


class FakeMayaState(object):
    def __init__(self):
        self.nodes = {}
        self._counter = 0
        self.script_jobs = {}
        self._job_id = 0
        self.selection = []
        self.windows = set()

    def unique_name(self, base):
        if base not in self.nodes:
            return base
        self._counter += 1
        return "%s%d" % (base, self._counter)


STATE = FakeMayaState()


def _full_path(node):
    parts = [node.name]
    cur = node.parent
    while cur is not None:
        parts.append(cur.name)
        cur = cur.parent
    return "|" + "|".join(reversed(parts))


def _resolve(name):
    short = name.split("|")[-1]
    return STATE.nodes.get(short)


cmds = types.ModuleType("maya.cmds")


def group(empty=False, name=None):
    n = STATE.unique_name(name or "group1")
    node = FakeNode(n, "transform")
    STATE.nodes[n] = node
    return n


def polyCylinder(radius=1.0, height=2.0, subdivisionsAxis=12,
                  subdivisionsHeight=1, subdivisionsCaps=1,
                  constructionHistory=True, name=None):
    tname = STATE.unique_name(name or "pCylinder1")
    tnode = FakeNode(tname, "transform")
    STATE.nodes[tname] = tnode

    shape_name = STATE.unique_name(tname + "Shape")
    shape = FakeNode(shape_name, "mesh", parent=tnode)
    STATE.nodes[shape_name] = shape
    tnode.shapes.append(shape_name)

    hist_name = STATE.unique_name("polyCylinder1")
    hist = FakeNode(hist_name, "polyCylinder")
    hist.attrs["subdivisionsAxis"] = subdivisionsAxis
    hist.attrs["radius"] = radius
    hist.attrs["height"] = height
    STATE.nodes[hist_name] = hist
    shape.attrs["_history"] = hist_name

    return [tname, hist_name]


def polyCreateFacet(point=None, name=None):
    n = STATE.unique_name(name or "polySurface1")
    node = FakeNode(n, "transform")
    STATE.nodes[n] = node
    shape_name = STATE.unique_name(n + "Shape")
    shape = FakeNode(shape_name, "mesh", parent=node)
    STATE.nodes[shape_name] = shape
    node.shapes.append(shape_name)
    hist_name = STATE.unique_name("polyCreateFace1")
    hist = FakeNode(hist_name, "polyCreateFace")
    STATE.nodes[hist_name] = hist
    shape.attrs["_history"] = hist_name
    return [n, hist_name]


def annotate(target, text=""):
    tgt = _resolve(target)
    n = STATE.unique_name("annotation1")
    node = FakeNode(n, "transform", parent=tgt)
    STATE.nodes[n] = node
    if tgt is not None:
        tgt.children.append(n)
    shape_name = STATE.unique_name("annotationShape1")
    shape = FakeNode(shape_name, "annotationShape", parent=node)
    shape.attrs["text"] = text
    shape.attrs["displayArrow"] = True
    STATE.nodes[shape_name] = shape
    node.shapes.append(shape_name)
    # Real Maya's documented return is a single string, not a list.
    return n


def shadingNode(node_type, asShader=False, name=None):
    n = STATE.unique_name(name or (node_type + "1"))
    node = FakeNode(n, node_type)
    STATE.nodes[n] = node
    return n


def sets(*args, **kwargs):
    if kwargs.get("empty") and kwargs.get("name"):
        n = STATE.unique_name(kwargs["name"])
        node = FakeNode(n, "shadingEngine")
        node.set_members = set()
        STATE.nodes[n] = node
        return n
    if kwargs.get("edit") and kwargs.get("forceElement"):
        sg = _resolve(kwargs["forceElement"])
        target = args[0] if args else None
        if sg is not None and target is not None:
            if sg.set_members is None:
                sg.set_members = set()
            sg.set_members.add(target)
        return kwargs["forceElement"]
    return None


def parentConstraint(driver, driven, maintainOffset=False):
    n = STATE.unique_name(driven + "_parentConstraint1")
    node = FakeNode(n, "parentConstraint", parent=_resolve(driven))
    STATE.nodes[n] = node
    d = _resolve(driven)
    d.children.append(n)
    # Record which node drives which, for click-simulation "follow" checks.
    node.attrs["_driver"] = driver
    return [n]


def xform(node, centerPivots=False, **kwargs):
    return None


def parent(child, new_parent):
    c = _resolve(child)
    p = _resolve(new_parent)
    if c.parent is not None and c.name in c.parent.children:
        c.parent.children.remove(c.name)
    c.parent = p
    if p is not None:
        p.children.append(c.name)
    return [c.name]


def rename(node, new_name):
    n = _resolve(node)
    old_name = n.name
    del STATE.nodes[old_name]
    n.name = STATE.unique_name(new_name)
    STATE.nodes[n.name] = n

    if n.parent is not None:
        if old_name in n.parent.children:
            n.parent.children[n.parent.children.index(old_name)] = n.name
        if old_name in n.parent.shapes:
            n.parent.shapes[n.parent.shapes.index(old_name)] = n.name
    for other in STATE.nodes.values():
        if old_name in other.children:
            other.children[other.children.index(old_name)] = n.name
        if old_name in other.shapes:
            other.shapes[other.shapes.index(old_name)] = n.name
        for attr, pairs in other.connections_out.items():
            other.connections_out[attr] = [
                (n.name if dst == old_name else dst, dst_attr)
                for dst, dst_attr in pairs
            ]
        for attr, (src, src_attr) in list(other.connections_in.items()):
            if src == old_name:
                other.connections_in[attr] = (n.name, src_attr)
    return n.name


def addAttr(node, longName=None, dataType=None, attributeType=None, **_kwargs):
    n = _resolve(node)
    default = _kwargs.get("defaultValue")
    n.attrs.setdefault(longName, default)
    n.attr_types[longName] = dataType or attributeType


def attributeQuery(attr, node=None, exists=False):
    n = _resolve(node)
    if n is None:
        return False
    return attr in n.attrs


def setAttr(plug, *values, **kwargs):
    node_name, attr = plug.split(".", 1)
    n = _resolve(node_name)
    if len(values) == 1:
        n.attrs[attr] = values[0]
    else:
        n.attrs[attr] = values


def getAttr(plug):
    node_name, attr = plug.split(".", 1)
    n = _resolve(node_name)
    return n.attrs.get(attr)


def connectAttr(src_plug, dst_plug, force=False):
    src_node, src_attr = src_plug.split(".", 1)
    dst_node, dst_attr = dst_plug.split(".", 1)
    s = _resolve(src_node)
    d = _resolve(dst_node)
    s.connections_out.setdefault(src_attr, [])
    s.connections_out[src_attr].append((d.name, dst_attr))
    d.connections_in[dst_attr] = (s.name, src_attr)


def listConnections(plug, source=True, destination=True, plugs=False):
    node_name, attr = plug.split(".", 1)
    n = _resolve(node_name)
    if n is None:
        return []
    result = []
    if source and attr in n.connections_in:
        src_node, _src_attr = n.connections_in[attr]
        result.append(src_node)
    if destination and attr in n.connections_out:
        for dst_node, _dst_attr in n.connections_out[attr]:
            result.append(dst_node)
    return result


def listRelatives(node, children=False, shapes=False, parent=False,
                   fullPath=False, allDescendents=False, type=None):
    n = _resolve(node)
    if n is None:
        return []
    if parent:
        return [n.parent.name] if n.parent is not None else []
    if shapes:
        return list(n.shapes)
    if children:
        kids = list(n.children)
        if type == "transform":
            kids = [k for k in kids if STATE.nodes[k].type == "transform"]
        return kids
    if allDescendents:
        out = []

        def _walk(node_name):
            nd = STATE.nodes[node_name]
            for c in list(nd.children) + list(nd.shapes):
                out.append(c)
                _walk(c)
        _walk(n.name)
        return out
    return []


def nodeType(node):
    n = _resolve(node)
    return n.type if n else None


def objExists(node):
    if node is None:
        return False
    return _resolve(node) is not None


def ls(pattern=None, selection=False, long=False, type=None):
    if selection:
        return list(STATE.selection)
    if type:
        return [name for name, n in STATE.nodes.items() if n.type == type]
    if pattern and pattern.startswith("*."):
        attr = pattern[2:]
        return ["%s.%s" % (name, attr) for name, n in STATE.nodes.items() if attr in n.attrs]
    if pattern and long:
        n = _resolve(pattern)
        return [_full_path(n)] if n else []
    return list(STATE.nodes.keys())


def listHistory(shape, pruneDagObjects=True):
    n = _resolve(shape)
    if n is None:
        return []
    hist_name = n.attrs.get("_history")
    return [hist_name] if hist_name else []


def select(*args, **kwargs):
    if kwargs.get("clear"):
        STATE.selection = []
        return
    if args:
        items = args[0] if isinstance(args[0], (list, tuple)) else list(args)
        if kwargs.get("replace", True):
            STATE.selection = list(items)
        else:
            STATE.selection.extend(items)


def delete(nodes, constructionHistory=False):
    if isinstance(nodes, str):
        nodes = [nodes]
    if constructionHistory:
        # Simulate: drop the "_history" link on shapes under these nodes,
        # and delete the referenced history node(s).
        for name in nodes:
            n = _resolve(name)
            if n is None:
                continue
            for shape_name in n.shapes:
                shape = STATE.nodes.get(shape_name)
                if shape and "_history" in shape.attrs:
                    hist_name = shape.attrs.pop("_history")
                    if hist_name in STATE.nodes:
                        del STATE.nodes[hist_name]
        return
    for name in list(nodes):
        n = _resolve(name)
        if n is None:
            continue
        for child_name in list(n.children) + list(n.shapes):
            delete([child_name])
        if n.parent is not None and n.name in n.parent.children:
            n.parent.children.remove(n.name)
        STATE.nodes.pop(n.name, None)


def warning(msg):
    print("WARNING:", msg)


def evalDeferred(func, lowestPriority=False):
    func()


def scriptJob(event=None, listJobs=False, kill=None, force=False, protected=True):
    if listJobs:
        return ["%d: SelectionChanged: %s" % (jid, cmdstr)
                for jid, cmdstr in STATE.script_jobs.items()]
    if kill is not None:
        STATE.script_jobs.pop(kill, None)
        return True
    if event is not None:
        STATE._job_id += 1
        STATE.script_jobs[STATE._job_id] = event[1]
        return STATE._job_id


def window(name, exists=False, **kwargs):
    if exists:
        return name in STATE.windows
    STATE.windows.add(name)
    return name


def deleteUI(name):
    STATE.windows.discard(name)


def columnLayout(*a, **k):
    return "col1"


def separator(*a, **k):
    return "sep1"


def button(*a, **k):
    return "btn1"


def showWindow(name):
    pass


for _fn in [group, polyCylinder, polyCreateFacet, annotate, shadingNode, sets,
            parentConstraint, xform, parent, rename, addAttr, attributeQuery,
            setAttr, getAttr, connectAttr, listConnections, listRelatives,
            nodeType, objExists, ls, listHistory, select, delete, warning,
            evalDeferred, scriptJob, window, deleteUI, columnLayout,
            separator, button, showWindow]:
    setattr(cmds, _fn.__name__, _fn)

maya_module = types.ModuleType("maya")
maya_module.cmds = cmds
sys.modules["maya"] = maya_module
sys.modules["maya.cmds"] = cmds


# ---------------------------------------------------------------------------
# Load the tool module against the fake maya
# ---------------------------------------------------------------------------

import importlib.util

MODULE_PATH = "/sessions/relaxed-stoic-wozniak/mnt/outputs/by_vlad_chok_measure_cylinder_tool.py"
spec = importlib.util.spec_from_file_location("by_vlad_chok_measure_cylinder_tool", MODULE_PATH)
tool = importlib.util.module_from_spec(spec)
sys.modules["by_vlad_chok_measure_cylinder_tool"] = tool
spec.loader.exec_module(tool)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def reset():
    STATE.nodes.clear()
    STATE.script_jobs.clear()
    STATE.selection = []
    STATE._counter = 0
    STATE._job_id = 0
    STATE.windows.clear()


def click_control(ctrl_name):
    cmds.select([ctrl_name], replace=True)
    tool._by_vlad_chok_measure_on_selection_changed()


def test_create_basic_structure():
    reset()
    root = tool.create_measure_cylinder()
    assert root == "by_vlad_chok_measureCylinder_01_ROOT", root
    children = tool.get_rig_children(root)
    assert set(children.keys()) == {"geo", "ctrl_offset", "plus_ctrl", "minus_ctrl", "label"}, children
    hist = tool.get_cylinder_history(root)
    assert cmds.getAttr(hist + ".subdivisionsAxis") == tool.DEFAULT_SIDES
    print("test_create_basic_structure: OK")


def test_controls_and_label_are_children_of_ctrl_offset():
    reset()
    root = tool.create_measure_cylinder()
    children = tool.get_rig_children(root)
    offset = children["ctrl_offset"]
    offset_kids = cmds.listRelatives(offset, children=True) or []
    assert children["plus_ctrl"] in offset_kids
    assert children["minus_ctrl"] in offset_kids
    assert children["label"] in offset_kids
    print("test_controls_and_label_are_children_of_ctrl_offset: OK")


def test_ctrl_offset_constrained_to_geo():
    reset()
    root = tool.create_measure_cylinder()
    children = tool.get_rig_children(root)
    geo = children["geo"]
    offset = children["ctrl_offset"]
    offset_node = tool.STATE.nodes[offset] if hasattr(tool, "STATE") else None
    # constraint node lives under ctrl_offset in our fake graph
    constraint_children = [c for c in STATE.nodes[offset].children
                            if STATE.nodes[c].type == "parentConstraint"]
    assert len(constraint_children) == 1
    assert STATE.nodes[constraint_children[0]].attrs["_driver"] == geo
    print("test_ctrl_offset_constrained_to_geo: OK")


def test_controls_are_filled_polygons_not_curves():
    reset()
    root = tool.create_measure_cylinder()
    children = tool.get_rig_children(root)
    for role in ("plus_ctrl", "minus_ctrl"):
        node = children[role]
        shapes = cmds.listRelatives(node, shapes=True)
        assert shapes and cmds.nodeType(shapes[0]) == "mesh", (role, shapes)
        # construction history must be gone (no orphan polyCreateFace node)
        assert "_history" not in STATE.nodes[shapes[0]].attrs
    print("test_controls_are_filled_polygons_not_curves: OK")


def test_materials_assigned_and_shared():
    reset()
    r1 = tool.create_measure_cylinder()
    r2 = tool.create_measure_cylinder()
    assert cmds.objExists(tool.PREVIEW_MATERIAL_NAME)
    assert cmds.objExists(tool.PLUS_MATERIAL_NAME)
    assert cmds.objExists(tool.MINUS_MATERIAL_NAME)
    # exactly one shared preview shadingEngine, both GEOs assigned to it
    sg = STATE.nodes[tool.PREVIEW_SG_NAME]
    g1 = tool.get_rig_children(r1)["geo"]
    g2 = tool.get_rig_children(r2)["geo"]
    assert sg.set_members == {g1, g2}
    print("test_materials_assigned_and_shared: OK")


def test_multi_instance_independent_naming():
    reset()
    r1 = tool.create_measure_cylinder()
    r2 = tool.create_measure_cylinder()
    r3 = tool.create_measure_cylinder()
    assert r1.endswith("_01_ROOT")
    assert r2.endswith("_02_ROOT")
    assert r3.endswith("_03_ROOT")
    assert len(tool.find_all_measure_roots()) == 3
    print("test_multi_instance_independent_naming: OK")


def test_change_sides_plus_minus_and_label_sync():
    reset()
    root = tool.create_measure_cylinder()
    new_val = tool.change_sides(root, 1)
    assert new_val == tool.DEFAULT_SIDES + 1, new_val
    hist = tool.get_cylinder_history(root)
    assert cmds.getAttr(hist + ".subdivisionsAxis") == tool.DEFAULT_SIDES + 1
    label = tool.get_rig_children(root)["label"]
    ann_shape = cmds.listRelatives(label, shapes=True)[0]
    assert cmds.getAttr(ann_shape + ".text") == "Sides: %d" % (tool.DEFAULT_SIDES + 1)

    new_val = tool.change_sides(root, -1)
    assert new_val == tool.DEFAULT_SIDES
    print("test_change_sides_plus_minus_and_label_sync: OK")


def test_clamp_min_max():
    reset()
    root = tool.create_measure_cylinder()
    hist = tool.get_cylinder_history(root)

    cmds.setAttr(hist + ".subdivisionsAxis", tool.MIN_SIDES)
    result = tool.change_sides(root, -1)
    assert result == tool.MIN_SIDES, result

    cmds.setAttr(hist + ".subdivisionsAxis", tool.MAX_SIDES)
    result = tool.change_sides(root, 1)
    assert result == tool.MAX_SIDES, result
    print("test_clamp_min_max: OK")


def test_find_root_from_child_and_after_rename():
    reset()
    root = tool.create_measure_cylinder()
    geo = tool.get_rig_children(root)["geo"]
    assert tool.find_measure_root_from_node(geo) == root

    renamed_child = cmds.rename(geo, "totallyDifferentName")
    assert tool.find_measure_root_from_node(renamed_child) == root

    renamed_root = cmds.rename(root, "myCustomRootName")
    assert tool.find_measure_root_from_node(renamed_child) == renamed_root
    print("test_find_root_from_child_and_after_rename: OK")


def test_find_root_component_selection_string():
    reset()
    root = tool.create_measure_cylinder()
    geo = tool.get_rig_children(root)["geo"]
    assert tool.find_measure_root_from_node(geo + ".f[0]") == root
    print("test_find_root_component_selection_string: OK")


def test_find_root_from_grandchild_control():
    reset()
    root = tool.create_measure_cylinder()
    plus_ctrl = tool.get_rig_children(root)["plus_ctrl"]
    assert tool.find_measure_root_from_node(plus_ctrl) == root
    print("test_find_root_from_grandchild_control: OK")


def test_unrelated_node_resolves_to_none():
    reset()
    tool.create_measure_cylinder()
    user_cube = cmds.group(name="userCube")
    assert tool.find_measure_root_from_node(user_cube) is None
    print("test_unrelated_node_resolves_to_none: OK")


def test_delete_selected_only_removes_that_rig():
    reset()
    r1 = tool.create_measure_cylinder()
    r2 = tool.create_measure_cylinder()
    user_cube = cmds.group(name="userCube")

    cmds.select([r1], replace=True)
    tool.delete_selected_measure()

    assert not cmds.objExists(r1)
    assert cmds.objExists(r2)
    assert cmds.objExists(user_cube)
    assert set(tool.find_all_measure_roots()) == {r2}
    print("test_delete_selected_only_removes_that_rig: OK")


def test_delete_selected_grandchild_selection_deletes_whole_rig():
    reset()
    root = tool.create_measure_cylinder()
    plus_ctrl = tool.get_rig_children(root)["plus_ctrl"]
    cmds.select([plus_ctrl], replace=True)
    tool.delete_selected_measure()
    assert not cmds.objExists(root)
    assert not cmds.objExists(plus_ctrl)
    print("test_delete_selected_grandchild_selection_deletes_whole_rig: OK")


def test_delete_all_never_touches_user_geometry():
    reset()
    tool.create_measure_cylinder()
    tool.create_measure_cylinder()
    user_cube = cmds.group(name="userCube")
    user_child = cmds.group(name="userChild")
    cmds.parent(user_child, user_cube)

    tool.delete_all_measures()

    assert tool.find_all_measure_roots() == []
    assert cmds.objExists(user_cube)
    assert cmds.objExists(user_child)
    print("test_delete_all_never_touches_user_geometry: OK")


def test_delete_all_cleans_up_shared_materials():
    reset()
    tool.create_measure_cylinder()
    assert cmds.objExists(tool.PREVIEW_MATERIAL_NAME)
    tool.delete_all_measures()
    assert not cmds.objExists(tool.PREVIEW_MATERIAL_NAME)
    assert not cmds.objExists(tool.PLUS_MATERIAL_NAME)
    assert not cmds.objExists(tool.MINUS_MATERIAL_NAME)
    print("test_delete_all_cleans_up_shared_materials: OK")


def test_history_deleted_warns_and_does_not_crash():
    reset()
    root = tool.create_measure_cylinder()
    hist = tool.get_cylinder_history(root)
    cmds.delete([hist])
    result = tool.change_sides(root, 1)
    assert result is None
    print("test_history_deleted_warns_and_does_not_crash: OK")


def test_label_deleted_is_recreated_on_next_change():
    reset()
    root = tool.create_measure_cylinder()
    label = tool.get_rig_children(root)["label"]
    cmds.delete([label])
    assert "label" not in tool.get_rig_children(root)

    tool.change_sides(root, 1)
    new_label = tool.get_rig_children(root).get("label")
    assert new_label is not None
    ann_shape = cmds.listRelatives(new_label, shapes=True)[0]
    assert cmds.getAttr(ann_shape + ".text") == "Sides: %d" % (tool.DEFAULT_SIDES + 1)
    print("test_label_deleted_is_recreated_on_next_change: OK")


def test_click_simulation_plus_and_minus():
    reset()
    root = tool.create_measure_cylinder()
    plus_ctrl = tool.get_rig_children(root)["plus_ctrl"]
    minus_ctrl = tool.get_rig_children(root)["minus_ctrl"]

    click_control(plus_ctrl)
    hist = tool.get_cylinder_history(root)
    assert cmds.getAttr(hist + ".subdivisionsAxis") == tool.DEFAULT_SIDES + 1
    assert cmds.ls(selection=True) == []

    click_control(minus_ctrl)
    assert cmds.getAttr(hist + ".subdivisionsAxis") == tool.DEFAULT_SIDES
    print("test_click_simulation_plus_and_minus: OK")


def test_click_does_not_affect_unrelated_selection():
    reset()
    root = tool.create_measure_cylinder()
    hist_before = cmds.getAttr(tool.get_cylinder_history(root) + ".subdivisionsAxis")
    user_cube = cmds.group(name="userCube")
    click_control(user_cube)
    hist_after = cmds.getAttr(tool.get_cylinder_history(root) + ".subdivisionsAxis")
    assert hist_before == hist_after
    print("test_click_does_not_affect_unrelated_selection: OK")


def test_scriptjob_registered_once_and_killed_when_empty():
    reset()
    tool._ensure_selection_watcher()
    tool._ensure_selection_watcher()
    tool._ensure_selection_watcher()
    jobs = [j for j in cmds.scriptJob(listJobs=True) if tool._JOB_FUNC_NAME in j]
    assert len(jobs) == 1, jobs

    root = tool.create_measure_cylinder()
    cmds.select([root], replace=True)
    tool.delete_selected_measure()
    jobs_after = [j for j in cmds.scriptJob(listJobs=True) if tool._JOB_FUNC_NAME in j]
    assert len(jobs_after) == 0, jobs_after
    print("test_scriptjob_registered_once_and_killed_when_empty: OK")


def test_multiple_rigs_are_independent_after_edits():
    reset()
    r1 = tool.create_measure_cylinder()
    r2 = tool.create_measure_cylinder()
    tool.change_sides(r1, 1)
    tool.change_sides(r1, 1)
    tool.change_sides(r2, -1)

    h1 = tool.get_cylinder_history(r1)
    h2 = tool.get_cylinder_history(r2)
    assert cmds.getAttr(h1 + ".subdivisionsAxis") == tool.DEFAULT_SIDES + 2
    assert cmds.getAttr(h2 + ".subdivisionsAxis") == tool.DEFAULT_SIDES - 1
    print("test_multiple_rigs_are_independent_after_edits: OK")


def _triangle_normal_z(points):
    """Sign of the Z component of the face normal for a 3-point triangle,
    right-hand rule -- positive means it faces the camera in the tool's
    default front-ish view."""
    (x1, y1, _z1), (x2, y2, _z2), (x3, y3, _z3) = points
    ax, ay = x2 - x1, y2 - y1
    bx, by = x3 - x1, y3 - y1
    return ax * by - ay * bx


def test_plus_and_minus_triangles_wind_the_same_way():
    # Regression guard for the "minus control renders black" bug: a naive
    # X-mirror of the point order flips the face normal. Both triangles
    # must produce a normal on the same side (both positive or both
    # negative), or the mirrored one will shade unlit/black.
    plus_z = _triangle_normal_z(tool.PLUS_TRI_PTS)
    minus_z = _triangle_normal_z(tool.MINUS_TRI_PTS)
    assert (plus_z > 0) == (minus_z > 0), (plus_z, minus_z)
    print("test_plus_and_minus_triangles_wind_the_same_way: OK")


def test_label_uses_index_color_override_not_rgb():
    reset()
    root = tool.create_measure_cylinder()
    label = tool.get_rig_children(root)["label"]
    ann_shape = cmds.listRelatives(label, shapes=True)[0]
    assert cmds.getAttr(ann_shape + ".overrideEnabled") == 1
    assert cmds.getAttr(ann_shape + ".overrideRGBColors") == 0
    assert cmds.getAttr(ann_shape + ".overrideColor") == tool.LABEL_COLOR_INDEX
    print("test_label_uses_index_color_override_not_rgb: OK")


def test_label_leader_arrow_is_hidden():
    reset()
    root = tool.create_measure_cylinder()
    label = tool.get_rig_children(root)["label"]
    ann_shape = cmds.listRelatives(label, shapes=True)[0]
    assert cmds.getAttr(ann_shape + ".displayArrow") == 0
    print("test_label_leader_arrow_is_hidden: OK")


def test_label_restyled_on_every_update():
    reset()
    root = tool.create_measure_cylinder()
    label = tool.get_rig_children(root)["label"]
    ann_shape = cmds.listRelatives(label, shapes=True)[0]
    # simulate a manual edit turning the arrow back on
    cmds.setAttr(ann_shape + ".displayArrow", 1)
    tool.change_sides(root, 1)
    assert cmds.getAttr(ann_shape + ".displayArrow") == 0
    print("test_label_restyled_on_every_update: OK")


def test_open_font_preferences_calls_mel():
    reset()
    calls = []
    fake_mel = types.ModuleType("maya.mel")
    fake_mel.eval = lambda s: calls.append(s)
    sys.modules["maya.mel"] = fake_mel
    tool.open_font_preferences()
    assert calls == ["PreferencesWindow;"], calls
    print("test_open_font_preferences_calls_mel: OK")


ALL_TESTS = [
    test_create_basic_structure,
    test_controls_and_label_are_children_of_ctrl_offset,
    test_ctrl_offset_constrained_to_geo,
    test_controls_are_filled_polygons_not_curves,
    test_materials_assigned_and_shared,
    test_multi_instance_independent_naming,
    test_change_sides_plus_minus_and_label_sync,
    test_clamp_min_max,
    test_find_root_from_child_and_after_rename,
    test_find_root_component_selection_string,
    test_find_root_from_grandchild_control,
    test_unrelated_node_resolves_to_none,
    test_delete_selected_only_removes_that_rig,
    test_delete_selected_grandchild_selection_deletes_whole_rig,
    test_delete_all_never_touches_user_geometry,
    test_delete_all_cleans_up_shared_materials,
    test_history_deleted_warns_and_does_not_crash,
    test_label_deleted_is_recreated_on_next_change,
    test_click_simulation_plus_and_minus,
    test_click_does_not_affect_unrelated_selection,
    test_scriptjob_registered_once_and_killed_when_empty,
    test_multiple_rigs_are_independent_after_edits,
    test_plus_and_minus_triangles_wind_the_same_way,
    test_label_uses_index_color_override_not_rgb,
    test_label_leader_arrow_is_hidden,
    test_label_restyled_on_every_update,
    test_open_font_preferences_calls_mel,
]

if __name__ == "__main__":
    failed = 0
    for t in ALL_TESTS:
        try:
            t()
        except AssertionError as e:
            failed += 1
            print("FAILED: %s -- %s" % (t.__name__, e))
        except Exception as e:
            failed += 1
            print("ERROR: %s -- %r" % (t.__name__, e))
    print("\n%d/%d tests passed" % (len(ALL_TESTS) - failed, len(ALL_TESTS)))
    if failed:
        sys.exit(1)
