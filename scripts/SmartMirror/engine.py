"""Clip one side, reflect it, and weld only vertices with shared seam provenance."""
from dataclasses import dataclass
from math import isfinite
from maya import cmds
from maya.api import OpenMaya as om

EPSILON = 1e-7


@dataclass(frozen=True)
class Plane:
    origin: om.MPoint
    normal: om.MVector
    flip: bool = False

    @property
    def source(self):
        return self.normal * (-1 if self.flip else 1)

    def distance(self, point):
        return (point - self.origin) * self.source


def dag(name):
    return om.MSelectionList().add(name).getDagPath(0)


def mesh_path(name):
    shapes = cmds.listRelatives(name, shapes=True, noIntermediate=True, fullPath=True, type="mesh") or []
    if len(shapes) != 1:
        raise ValueError("Select a transform with exactly one visible polygon mesh.")
    path = dag(shapes[0])
    if path.isInstanced():
        raise ValueError("Instanced meshes are unsupported. Make a unique copy first.")
    return path


def plane_for(mesh, axis="X", space="World", offset=0., flip=False, custom=""):
    normal = om.MVector(*[float(letter == axis) for letter in "XYZ"])
    origin = om.MPoint()
    if space != "World":
        reference = mesh if space == "Object" else custom
        if not reference or cmds.nodeType(reference) != "transform":
            raise ValueError("Choose a transform for the custom plane.")
        matrix = dag(reference).inclusiveMatrix()
        normal = normal.transformAsNormal(matrix)
        pivot = cmds.xform(reference, q=True, objectSpace=True, rotatePivot=True)
        unit = om.MDistance(1, om.MDistance.uiUnit()).asCentimeters()
        origin = om.MPoint(*(value * unit for value in pivot)) * matrix
    normal.normalize()
    if normal.length() < .5 or not isfinite(offset):
        raise ValueError("Invalid symmetry plane.")
    origin += normal * om.MDistance(offset, om.MDistance.uiUnit()).asCentimeters()
    return Plane(origin, normal, flip)


def loop_area(points):
    total = om.MVector()
    for a, b in zip(points, points[1:] + points[:1]):
        total += (a - points[0]) ^ (b - points[0])
    return total.length() * .5


@dataclass
class Corner:
    key: tuple
    point: om.MPoint
    normal: om.MVector
    uv: tuple
    colors: tuple
    distance: float


def intersection(a, b, plane):
    if abs(a.distance) <= EPSILON:
        return a
    if abs(b.distance) <= EPSILON:
        return b
    t = a.distance / (a.distance - b.distance)
    uv = tuple((u[0]+(v[0]-u[0])*t, u[1]+(v[1]-u[1])*t, tuple(sorted((u[2],v[2])))) if u is not None and v is not None else None
               for u,v in zip(a.uv,b.uv))
    p = a.point + (b.point - a.point) * t
    colors = tuple((tuple(u + (v-u)*t for u,v in zip(x[0],y[0])), tuple(sorted((x[1], y[1]))))
                   if x is not None and y is not None else None
                   for x, y in zip(a.colors, b.colors))
    return Corner(("edge", *sorted((a.key[1], b.key[1]))), p - plane.source * plane.distance(p),
                  (a.normal*(1-t)+b.normal*t).normal(), uv, colors, 0.)


def clip(corners, plane):
    signs = [1 if c.distance > EPSILON else -1 for c in corners if abs(c.distance) > EPSILON]
    if sum(a != b for a,b in zip(signs, signs[1:]+signs[:1])) > 2:
        raise ValueError("A face crosses the plane more than twice. Split that face explicitly before mirroring.")
    result = []
    for a, b in zip(corners[-1:] + corners[:-1], corners):
        if (a.distance >= 0) != (b.distance >= 0):
            result.append(intersection(a,b,plane))
        if b.distance >= 0:
            result.append(b)
    compact = [b for a,b in zip(result[-1:]+result[:-1],result) if a.key != b.key]
    return compact


def build(path, plane, weld=True, aligned=None, validate_seam=False):
    mesh = om.MFnMesh(path)
    if any(cmds.polyInfo(path.fullPathName(), **{flag: True})
           for flag in ("nonManifoldEdges", "nonManifoldVertices", "laminaFaces")):
        raise ValueError("Source has nonmanifold or lamina topology.")
    points = mesh.getPoints(om.MSpace.kWorld)
    if aligned:
        for vertex, point in aligned.items():
            points[vertex] = point
    inverse = path.inclusiveMatrixInverse()
    sets = mesh.getUVSetNames()
    uv_values = [mesh.getUVs(name) for name in sets]
    color_sets = mesh.getColorSetNames()
    color_values = [[tuple(color) for color in mesh.getColors(name)] for name in color_sets]
    color_meta = [(name, mesh.isColorClamped(name), mesh.getColorRepresentation(name))
                  for name in color_sets]
    shaders, shader_ids = mesh.getConnectedShaders(path.instanceNumber())
    materials = [om.MFnDependencyNode(obj).name() for obj in shaders]
    distances = [plane.distance(point) for point in points]
    loops = []
    iterator = om.MItMeshPolygon(path)
    while not iterator.isDone():
        face = iterator.index()
        vertices = list(iterator.getVertices())
        if iterator.isHoled() or not iterator.hasValidTriangulation() or loop_area([points[i] for i in vertices]) <= EPSILON**2:
            raise ValueError(f"Invalid, holed or degenerate face {face}.")
        corners = []
        for local, vertex in enumerate(vertices):
            uv = []
            for name, (us,vs) in zip(sets,uv_values):
                try:
                    i = iterator.getUVIndex(local,name)
                except RuntimeError:
                    i = -1
                uv.append((us[i],vs[i],(i,)) if i >= 0 else None)
            colors = []
            for name, values in zip(color_sets, color_values):
                try:
                    index = mesh.getColorIndex(face, local, name)
                except RuntimeError:
                    index = -1
                colors.append((values[index], index) if 0 <= index < len(values) else None)
            distance = distances[vertex]
            if abs(distance) <= EPSILON:
                p = points[vertex] - plane.source * distance
                distance = 0.
            else:
                p = points[vertex]
            corners.append(Corner(("vertex",vertex),p,iterator.getNormal(local,om.MSpace.kWorld),
                                  tuple(uv),tuple(colors),distance))
        # Coplanar caps are interior after reflection; purely planar inputs yield no source.
        if any(c.distance > EPSILON for c in corners):
            polygon = clip(corners,plane)
            if len(polygon) < 3 or loop_area([c.point for c in polygon]) <= EPSILON**2:
                raise ValueError(f"Cut would create a degenerate face {face}.")
            for index in range(len(sets)):
                assigned = [c.uv[index] is not None for c in polygon]
                if any(assigned) and not all(assigned):
                    raise ValueError(f"Partial UV mapping on face {face}, set {sets[index]}.")
            loops.append((face,polygon))
        iterator.next()
    if not loops:
        raise ValueError("The source side has no surface. Flip the direction or move the plane.")

    coords, counts, connects, normals, groups = [], [], [], [], []
    uv_arrays = [([],[],[],[]) for _ in sets]
    color_ids = [[] for _ in color_sets]
    color_intersections = [{} for _ in color_sets]
    ids = {}
    seam_vertices = set()
    provenance = {}
    equiv = [{} for _ in sets]
    for reflected in (False,True):
        for face, polygon in loops:
            face_id = len(counts)
            counts.append(len(polygon))
            groups.append(shader_ids[face])
            for index in range(len(sets)):
                uv_arrays[index][2].append(len(polygon) if polygon[0].uv[index] is not None else 0)
            for corner in (reversed(polygon) if reflected else polygon):
                key = (corner.key, reflected and not (weld and corner.distance == 0))
                if key not in ids:
                    ids[key] = len(coords)
                    provenance[len(coords)] = corner.key
                    coords.append((corner.point-plane.source*(2*corner.distance) if reflected else corner.point)*inverse)
                vertex = ids[key]
                if corner.distance == 0:
                    seam_vertices.add(vertex)
                connects.append(vertex)
                n = corner.normal
                if reflected:
                    n = n - plane.source * (2 * (n * plane.source))
                normals.append((n.transformAsNormal(inverse),face_id,vertex))
                for index,value in enumerate(corner.uv):
                    if value is not None:
                        us,vs,_,uv_ids = uv_arrays[index]
                        uv_key = (corner.key, reflected, value)
                        if uv_key not in equiv[index]:
                            equiv[index][uv_key] = len(us)
                            us.append(value[0]); vs.append(value[1])
                        uv_ids.append(equiv[index][uv_key])
                for index, entry in enumerate(corner.colors):
                    color_id = -1
                    if entry is not None:
                        color, color_provenance = entry
                        if isinstance(color_provenance, int):
                            color_id = color_provenance
                        else:
                            mapping = color_intersections[index]
                            color_key = corner.key, color_provenance
                            if color_key not in mapping:
                                mapping[color_key] = len(color_values[index])
                                color_values[index].append(color)
                            color_id = mapping[color_key]
                    color_ids[index].append(color_id)
    # Reject invalid topology before touching the DAG.
    edge_faces = {}
    start = 0
    face_vertices = set()
    for face_index, count in enumerate(counts):
        loop = connects[start:start+count]
        start += count
        face_key = frozenset(loop)
        if face_key in face_vertices:
            raise ValueError("Mirror would create duplicate or lamina faces.")
        face_vertices.add(face_key)
        if len(face_key) != count:
            raise ValueError("Cut collapsed a face.")
        for a,b in zip(loop,loop[1:]+loop[:1]):
            key=tuple(sorted((a,b)))
            edge_faces.setdefault(key, []).append(face_index)
    if any(len(faces) > 2 for faces in edge_faces.values()):
        raise ValueError("The central seam would create nonmanifold edges.")

    links = {vertex: {} for vertex in seam_vertices}
    for edge, faces in edge_faces.items():
        for vertex in edge:
            if vertex in links:
                graph = links[vertex]
                for face in faces:
                    graph.setdefault(face, set()).update(faces)
    for graph in links.values():
        if not graph:
            continue
        visited = set()
        pending = [next(iter(graph))]
        while pending:
            face = pending.pop()
            if face not in visited:
                visited.add(face)
                pending.extend(graph[face] - visited)
        if len(visited) != len(graph):
            raise ValueError("The central seam would create a nonmanifold vertex.")

    if validate_seam and weld:
        # Every welded seam edge must have a source and a reflected incident face.
        half = len(counts) // 2
        for (a, b), faces in edge_faces.items():
            if a in seam_vertices and b in seam_vertices:
                if len(faces) != 2 or (faces[0] < half) == (faces[1] < half):
                    raise ValueError("A central edge could not be welded to its reflected counterpart.")
    if validate_seam and any(key[0] == "edge" for key in provenance.values()):
        raise ValueError("The selected seam would require an additional cut beside the aligned row.")

    data = om.MFnMeshData().create()
    result = om.MFnMesh()
    result.create(coords, counts, connects, parent=data)
    source_edges = {tuple(sorted(mesh.getEdgeVertices(i))): mesh.isEdgeSmooth(i)
                    for i in range(mesh.numEdges)}
    edge_ids, smoothings = [], []
    for edge in range(result.numEdges):
        a, b = (provenance[i] for i in result.getEdgeVertices(edge))
        source_edge = tuple(sorted(set(a[1:]) | set(b[1:])))
        if source_edge in source_edges:
            edge_ids.append(edge)
            smoothings.append(source_edges[source_edge])
    if edge_ids:
        result.setEdgeSmoothings(edge_ids, smoothings)
        result.cleanupEdgeSmoothing()
    vectors, faces, vertices = zip(*normals)
    result.setFaceVertexNormals(vectors,faces,vertices)
    color_data = (color_meta, color_values, color_ids, mesh.currentColorSetName() if color_sets else "", mesh.displayColors)
    return data, materials, groups, sets, uv_arrays, color_data


def write_colors(result, color_data):
    color_meta, values, assignments, current, display = color_data
    for (name, clamped, representation), colors, ids in zip(color_meta, values, assignments):
        if result.createColorSet(name, clamped, representation) != name:
            raise RuntimeError(f"Could not preserve Color Set name {name}.")
        if colors:
            result.setColors([om.MColor(color) for color in colors], name, representation)
            result.assignColors(ids, name)
    if current:
        result.setCurrentColorSetName(current)
    result.displayColors = display


def write_uvs(result, sets, uv_arrays):
    existing = result.getUVSetNames()
    if existing and sets and existing[0] not in sets:
        result.renameUVSet(existing[0],sets[0])
    for name,(us,vs,counts_uv,ids_uv) in zip(sets,uv_arrays):
        if name not in result.getUVSetNames():
            result.createUVSet(name)
        if us:
            result.setUVs(us,vs,name)
            result.assignUVs(counts_uv,ids_uv,name)


def load_command():
    import hashlib
    import json
    import os
    from pathlib import Path

    source = Path(__file__).resolve().with_name("smart_mirror_command.py")
    if os.environ.get("CLEAR_SMART_MIRROR_ISOLATED") != "1":
        pointer = json.loads(Path("E:/CLEAR/clear_working_release.json").read_text(encoding="utf8"))
        root = Path(pointer["release_root"]).resolve()
        manifest = (root / "manifest.json").read_bytes()
        if not source.is_relative_to(root) or hashlib.sha256(manifest).hexdigest() != pointer["manifest_sha256"]:
            raise RuntimeError("Launch Smart Mirror from the installed CLEAR release.")
        expected = json.loads(manifest)["files"][source.relative_to(root).as_posix()]
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise RuntimeError("The installed Smart Mirror plug-in was changed.")
        if not cmds.pluginInfo(source.as_posix(), query=True, loaded=True):
            cmds.loadPlugin(source.as_posix(), quiet=True)
        return
    if not os.environ.get("MAYA_APP_DIR"):
        raise RuntimeError("The isolated Smart Mirror profile has no MAYA_APP_DIR.")
    profile = Path(os.environ["MAYA_APP_DIR"]).resolve()
    prefs = Path(cmds.internalVar(userPrefDir=True)).resolve()
    if not prefs.is_relative_to(profile):
        raise RuntimeError("Maya did not start in the isolated P08 profile.")
    folder = prefs.parent / "plug-ins"
    plugin = folder / source.name
    if cmds.pluginInfo(str(plugin), query=True, loaded=True):
        return
    folder.mkdir(exist_ok=True)
    if not folder.resolve().is_relative_to(profile):
        raise RuntimeError("Invalid plug-in staging folder.")
    payload = source.read_bytes()
    if not plugin.exists():
        with plugin.open("xb") as stream:
            stream.write(payload)
    if plugin.is_symlink() or plugin.read_bytes() != payload:
        raise RuntimeError("Staged Smart Mirror plug-in differs from the review package.")

    cmds.loadPlugin(str(plugin),quiet=True)


def apply(name, plane, weld=True, seam_vertices=None):
    if not cmds.undoInfo(q=True, state=True):
        raise RuntimeError("Enable Maya Undo before applying Smart Mirror.")
    load_command()
    import json
    message = (name, [plane.origin.x, plane.origin.y, plane.origin.z],
               [plane.normal.x, plane.normal.y, plane.normal.z], plane.flip, weld, seam_vertices)
    return cmds.clearSmartMirror(json.dumps(message))[0]


