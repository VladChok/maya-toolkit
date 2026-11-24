"""Conservative seam detection and projection on the active world-space plane."""
from collections import defaultdict
from dataclasses import dataclass
from math import isfinite

from maya.api import OpenMaya as om

from .engine import EPSILON, loop_area


@dataclass(frozen=True)
class Seam:
    state: str
    vertices: tuple = ()
    edges: tuple = ()
    reason: str = ""


def topology(path):
    edges = []
    boundary = set()
    iterator = om.MItMeshEdge(path)
    while not iterator.isDone():
        edge = tuple(sorted((iterator.vertexId(0), iterator.vertexId(1))))
        edges.append(edge)
        if iterator.onBoundary():
            boundary.add(edge)
        iterator.next()
    return edges, boundary


def resolve(path, plane, tolerance, selected=None):
    if not isfinite(tolerance) or tolerance <= EPSILON:
        raise ValueError("Set a positive seam tolerance.")
    points = om.MFnMesh(path).getPoints(om.MSpace.kWorld)
    distances = [plane.distance(point) for point in points]
    edges, boundary = topology(path)
    neighbors = defaultdict(set)
    for a, b in edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    near = {i for i, distance in enumerate(distances) if abs(distance) <= tolerance}
    manual = selected is not None
    if manual:
        candidates = set(selected)
        if not candidates or not candidates <= near:
            raise ValueError("Select seam vertices or edges within Seam Tolerance.")
    else:
        candidates = {vertex for vertex in near if neighbors[vertex] & near}
    chain_edges = tuple((a, b) for a, b in edges if a in candidates and b in candidates)
    if not chain_edges:
        if manual:
            raise ValueError("Select a connected seam of at least one edge.")
        return Seam("none", reason="No existing seam. Align & Mirror will use the ordinary cut.")
    chain = defaultdict(set)
    for a, b in chain_edges:
        chain[a].add(b)
        chain[b].add(a)
    visited = set()
    pending = [chain_edges[0][0]]
    while pending:
        vertex = pending.pop()
        if vertex not in visited:
            visited.add(vertex)
            pending.extend(chain[vertex] - visited)
    def ambiguous(reason):
        if manual:
            raise ValueError(reason)
        return Seam("ambiguous", tuple(sorted(candidates)), reason=reason + " Use Selected Seam.")
    if visited != candidates or any(len(chain[v]) not in (1, 2) for v in candidates):
        return ambiguous("Multiple, branched or disconnected seam candidates.")
    ends = {v for v in candidates if len(chain[v]) == 1}
    rim = {v for edge in boundary for v in edge}
    if ends and (len(ends) != 2 or not ends <= rim):
        return ambiguous("The seam ends inside the surface.")
    boundary_chain = all(edge in boundary for edge in chain_edges)
    if not boundary_chain and any(edge in boundary for edge in chain_edges):
        return ambiguous("The seam mixes boundary and interior edges.")
    for vertex in candidates:
        sides = [distances[index] for index in neighbors[vertex] - candidates]
        if boundary_chain:
            supported = sides and min(sides) > EPSILON
        else:
            supported = sides and min(sides) < -EPSILON and max(sides) > EPSILON
        if not supported:
            if not manual and not boundary_chain:
                return ambiguous("The candidate does not separate both sides of the mesh.")
            return ambiguous("The seam is unsupported by its adjacent faces on the active source side.")
        if not manual and abs(distances[vertex]) > .45 * min(abs(d) for d in sides):
            return ambiguous("The candidate is too far from the plane for the local edge spacing.")
    return Seam("found", tuple(sorted(candidates)), chain_edges)


def winding_area_vector(points):
    """Twice the oriented polygon area, using the supplied vertex order."""
    origin = points[0]
    vector = om.MVector()
    for a, b in zip(points[1:-1], points[2:]):
        vector += (a - origin) ^ (b - origin)
    return vector


def projected(path, plane, vertices):
    points = om.MFnMesh(path).getPoints(om.MSpace.kWorld)
    aligned = {}
    for index in vertices:
        point = points[index]
        distance = plane.distance(point)
        if abs(distance) > EPSILON:
            aligned[index] = point - plane.source * distance
    if not aligned:
        return aligned

    polys = om.MItMeshPolygon(path)
    while not polys.isDone():
        ids = list(polys.getVertices())
        if aligned.keys().isdisjoint(ids):
            polys.next()
            continue
        before = [points[i] for i in ids]
        after = [aligned.get(i, points[i]) for i in ids]
        old_area = winding_area_vector(before)
        new_area = winding_area_vector(after)
        if (new_area.length() <= max(2 * EPSILON**2, old_area.length() * .05)
                or any((a - b).length() <= EPSILON for a, b in zip(after, after[1:] + after[:1]))):
            raise ValueError(f"Alignment would collapse or thin face {polys.index()}.")
        if new_area * old_area.normal() <= 2 * EPSILON**2:
            raise ValueError(f"Alignment would invert face {polys.index()}.")

        # A fold within a polygon can leave its total winding unchanged.
        _, triangle_ids = polys.getTriangles(om.MSpace.kWorld)
        for offset in range(0, len(triangle_ids), 3):
            triangle = triangle_ids[offset:offset + 3]
            if aligned.keys().isdisjoint(triangle):
                continue
            old_triangle = winding_area_vector([points[i] for i in triangle])
            if old_triangle.length() <= 2 * EPSILON**2:
                continue
            new_triangle = winding_area_vector([aligned.get(i, points[i]) for i in triangle])
            if new_triangle.length() <= 2 * EPSILON**2:
                raise ValueError(f"Alignment would collapse a triangle on face {polys.index()}.")
            if new_triangle * old_triangle.normal() <= 2 * EPSILON**2:
                raise ValueError(f"Alignment would invert a triangle on face {polys.index()}.")
        polys.next()
    return aligned


def selected_vertices(path):
    selected = om.MGlobal.getActiveSelectionList()
    vertices = set()
    for index in range(selected.length()):
        try:
            shape, component = selected.getComponent(index)
        except (RuntimeError, TypeError):
            continue
        if shape != path or component.isNull():
            continue
        ids = om.MFnSingleIndexedComponent(component).getElements()
        if component.apiType() == om.MFn.kMeshVertComponent:
            vertices.update(ids)
        elif component.apiType() == om.MFn.kMeshEdgeComponent:
            mesh = om.MFnMesh(path)
            for edge in ids:
                vertices.update(mesh.getEdgeVertices(edge))
    return vertices


def inspect(path):
    from maya import cmds

    mesh = om.MFnMesh(path)
    points = mesh.getPoints(om.MSpace.kWorld)
    _, boundary = topology(path)
    face_keys = set()
    duplicate_faces, degenerate_faces = 0, 0
    for index in range(mesh.numPolygons):
        vertices = mesh.getPolygonVertices(index)
        key = frozenset(vertices)
        duplicate_faces += key in face_keys
        face_keys.add(key)
        degenerate_faces += len(key) != len(vertices) or loop_area([points[i] for i in vertices]) <= EPSILON**2
    report = {flag: len(cmds.polyInfo(path.fullPathName(), **{flag: True}) or [])
              for flag in ("laminaFaces", "nonManifoldEdges", "nonManifoldVertices")}
    return dict(report, vertices=mesh.numVertices, edges=mesh.numEdges, faces=mesh.numPolygons,
                boundary=len(boundary), duplicate_faces=duplicate_faces, degenerate_faces=degenerate_faces)
