"""Offline checks of one Forge_FlameCrest payload. Pure Python, no Maya, no file or network access.

`check(payload)` either raises `MeshError` or returns a report and a plan with everything the Maya side needs. Any
doubt is a refusal: the rules below are deliberately stricter than what Maya would accept.
"""
import hashlib
import json
import math

SCHEMA = 'forge-modeler-mesh/1'
NAME = 'Forge_FlameCrest'
SHAPE = 'Forge_FlameCrestShape'
UV_SET = 'map1'
UNITS = 'cm'
KEYS = frozenset({'name', 'vertices', 'faces', 'uvs', 'uv_faces', 'normals'})

MAX_TRIANGLES = 384
MAX_FACE_SIZE = 32
MAX_VERTICES = 1024
MAX_UVS = 4096
MAX_COORD = 1.0e4      # cm, sanity bound only. Placement on the throne is the caller's acceptance.
MIN_EDGE = 1e-3        # cm, also the smallest distance between two vertices
MIN_AREA = 1e-6        # cm2 per fan triangle
PLANAR_TOL = 1e-4      # cm, n-gon vertices off their plane
PLANE_EPS = 1e-7       # cm, a vertex this close to a plane lies on it
CONTACT_EPS = 1e-6     # cm, touching non-neighbours count as an intersection
MIN_VOLUME = 1e-3      # cm3
FOLD_COS = -0.9995     # neighbouring faces folded onto each other (about 1.8 degrees)
UV_MIN_AREA = 1e-9
UV_EPS = 1e-9
NORMAL_UNIT_TOL = 1e-3
NORMAL_MIN_DOT = 1e-3  # a face-vertex normal must point to the outer side of its own face
SOFT_DOT = 1.0 - 1e-14  # equal face-vertex normals on both sides of an edge make it soft


class MeshError(Exception):
    """`code` is stable and machine-readable. `receipt` is set by `create` and is JSON-serialisable."""
    def __init__(self, code, detail=None, receipt=None):
        super().__init__(code if detail is None else f'{code}: {detail}')
        self.code, self.detail, self.receipt = code, detail, receipt


def refuse(code, detail=None):
    raise MeshError(code, detail)


def digest(value):
    text = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(text.encode('ascii')).hexdigest()


# Vectors

def sub(a, b):
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def length(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = length(a)
    return (a[0]/n, a[1]/n, a[2]/n)


def newell(points):
    """Twice the area vector of a polygon. Its direction follows the winding."""
    x = y = z = 0.0
    for i, p in enumerate(points):
        q = points[(i+1) % len(points)]
        x += (p[1]-q[1]) * (p[2]+q[2])
        y += (p[2]-q[2]) * (p[0]+q[0])
        z += (p[0]-q[0]) * (p[1]+q[1])
    return (x, y, z)


def area2(a, b, c):
    """Signed doubled area of a 2D triangle, positive counter-clockwise."""
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


# Parsing

def number(value, what):
    if type(value) not in (int, float):  # bool is rejected too
        refuse('BAD_NUMBER', what)
    value = float(value)
    if not math.isfinite(value):
        refuse('BAD_NUMBER', what)
    return value


def vectors(value, size, what, limit):
    if type(value) is not list or not value:
        refuse('BAD_LIST', what)
    if len(value) > limit:
        refuse('TOO_LARGE', what)
    out = []
    for i, item in enumerate(value):
        if type(item) is not list or len(item) != size:
            refuse('BAD_VECTOR', f'{what}[{i}]')
        out.append(tuple(number(x, f'{what}[{i}]') for x in item))
    return out


def polygons(value, what, count, unused):
    if type(value) is not list or not value:
        refuse('BAD_LIST', what)
    if len(value) > MAX_TRIANGLES:
        refuse('TOO_MANY_TRIANGLES', what)
    out = []
    for i, item in enumerate(value):
        if type(item) is not list or not 3 <= len(item) <= MAX_FACE_SIZE:
            refuse('BAD_FACE', f'{what}[{i}]')
        if any(type(k) is not int or not 0 <= k < count for k in item):
            refuse('BAD_INDEX', f'{what}[{i}]')
        if len(set(item)) != len(item):
            refuse('REPEATED_INDEX', f'{what}[{i}]')
        out.append(tuple(item))
    seen = {k for face in out for k in face}
    for i in range(count):
        if i not in seen:
            refuse(unused, f'{i}')
    return out


# Topology

def topology(faces, count):
    """Closed, consistently wound, edge- and vertex-manifold, one piece, sphere-like (V - E + F = 2)."""
    directed = {}
    for f, face in enumerate(faces):
        for k, a in enumerate(face):
            b = face[(k+1) % len(face)]
            if (a, b) in directed:
                refuse('INCONSISTENT_WINDING', f'edge {a}-{b} faces {directed[(a, b)]},{f}')
            directed[(a, b)] = f
    for (a, b), f in directed.items():
        if (b, a) not in directed:
            refuse('OPEN_EDGE', f'edge {a}-{b} face {f}')
    sets = {}
    for f, face in enumerate(faces):
        key = frozenset(face)
        if key in sets:
            refuse('DUPLICATE_FACE', f'faces {sets[key]},{f}')
        sets[key] = f
    # Around each vertex the corners must form exactly one cycle.
    turn = {}
    for face in faces:
        for k, v in enumerate(face):
            turn.setdefault(v, {})[face[k-1]] = face[(k+1) % len(face)]
    for v, nxt in turn.items():
        start = next(iter(nxt))
        seen, at = 0, start
        while True:
            at = nxt[at]
            seen += 1
            if at == start or seen > len(nxt):
                break
        if at != start or seen != len(nxt):
            refuse('NONMANIFOLD_VERTEX', f'vertex {v}')
    parent = list(range(count))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for face in faces:
        for v in face[1:]:
            parent[root(v)] = root(face[0])
    if len({root(i) for i in range(count)}) != 1:
        refuse('DISCONNECTED')
    edges = len(directed) // 2
    if count - edges + len(faces) != 2:
        refuse('NOT_SPHERE_LIKE', f'V-E+F = {count - edges + len(faces)}')
    return directed


# Geometry

def faces_geometry(points, faces):
    """Per face: unit normal and fan triangles. N-gons must be planar and strictly convex, so any triangulation,
    Maya's included, gives the same surface."""
    normals, fans = [], []
    for f, face in enumerate(faces):
        poly = [points[k] for k in face]
        for k, p in enumerate(poly):
            if length(sub(poly[(k+1) % len(poly)], p)) < MIN_EDGE:
                refuse('SHORT_EDGE', f'face {f}')
        n = newell(poly)
        if length(n) / 2 < MIN_AREA:
            refuse('DEGENERATE_FACE', f'face {f}')
        n = unit(n)
        if len(poly) > 3:
            c = tuple(sum(p[i] for p in poly) / len(poly) for i in range(3))
            if max(abs(dot(sub(p, c), n)) for p in poly) > PLANAR_TOL:
                refuse('NONPLANAR_FACE', f'face {f}')
            for k, p in enumerate(poly):
                turn = cross(sub(p, poly[k-1]), sub(poly[(k+1) % len(poly)], p))
                if dot(turn, n) <= 2 * MIN_AREA:
                    refuse('NONCONVEX_FACE', f'face {f}')
        fan = []
        for k in range(1, len(face)-1):
            tri = (face[0], face[k], face[k+1])
            if length(cross(sub(points[tri[1]], points[tri[0]]), sub(points[tri[2]], points[tri[0]]))) / 2 < MIN_AREA:
                refuse('DEGENERATE_FACE', f'face {f}')
            fan.append(tri)
        normals.append(n)
        fans.append(fan)
    return normals, fans


def duplicates(points):
    order = sorted(range(len(points)), key=lambda i: points[i][0])
    for a, i in enumerate(order):
        for j in order[a+1:]:
            if points[j][0] - points[i][0] >= MIN_EDGE:
                break
            if length(sub(points[i], points[j])) < MIN_EDGE:
                refuse('DUPLICATE_VERTEX', f'vertices {min(i, j)},{max(i, j)}')


def volume_area(points, fans):
    volume = area = 0.0
    for fan in fans:
        for a, b, c in fan:
            pa, pb, pc = points[a], points[b], points[c]
            volume += dot(pa, cross(pb, pc)) / 6
            area += length(cross(sub(pb, pa), sub(pc, pa))) / 2
    return volume, area


def box(items):
    return tuple(min(p[i] for p in items) for i in range(len(items[0]))), \
        tuple(max(p[i] for p in items) for i in range(len(items[0])))


def boxes_apart(a, b, pad):
    return any(a[1][i] + pad < b[0][i] or b[1][i] + pad < a[0][i] for i in range(len(a[0])))


def separated_2d(a, b, threshold):
    """Separating axis test for two convex 2D polygons. True when some edge normal leaves a gap above threshold."""
    for poly in (a, b):
        for k, p in enumerate(poly):
            q = poly[(k+1) % len(poly)]
            axis = (q[1]-p[1], p[0]-q[0])
            norm = math.hypot(*axis)
            if norm == 0:
                continue
            pa = [(r[0]*axis[0] + r[1]*axis[1]) / norm for r in a]
            pb = [(r[0]*axis[0] + r[1]*axis[1]) / norm for r in b]
            if max(min(pb) - max(pa), min(pa) - max(pb)) > threshold:
                return True
    return False


def plane_cut(tri, dist):
    pts = [tri[i] for i in range(3) if dist[i] == 0]
    for i in range(3):
        j = (i+1) % 3
        if dist[i] * dist[j] < 0:
            t = dist[i] / (dist[i] - dist[j])
            pts.append(tuple(tri[i][k] + (tri[j][k]-tri[i][k]) * t for k in range(3)))
    return pts


def triangles_conflict(ta, tb, na, nb, shared, real_edge):
    """True if two triangles of different faces meet anywhere they should not."""
    if shared == 2 and real_edge and abs(dot(na, nb)) < 1 - 1e-12:
        return False  # non-coplanar neighbours meet exactly along their common edge; folds() checks the angle
    db = [dot(sub(p, ta[0]), na) for p in tb]
    da = [dot(sub(p, tb[0]), nb) for p in ta]
    db = [0.0 if abs(d) <= PLANE_EPS else d for d in db]
    da = [0.0 if abs(d) <= PLANE_EPS else d for d in da]
    if all(d == 0 for d in db) or all(d == 0 for d in da):
        axis = max(range(3), key=lambda i: abs(na[i]))
        keep = [i for i in range(3) if i != axis]
        a2 = [(p[keep[0]], p[keep[1]]) for p in ta]
        b2 = [(p[keep[0]], p[keep[1]]) for p in tb]
        return not separated_2d(a2, b2, -CONTACT_EPS if shared else CONTACT_EPS)
    if min(db) > 0 or max(db) < 0 or min(da) > 0 or max(da) < 0:
        return False
    line = cross(na, nb)
    if length(line) < 1e-12:
        return True  # parallel planes within tolerance: doubt
    line = unit(line)
    ia = [dot(p, line) for p in plane_cut(ta, da)]
    ib = [dot(p, line) for p in plane_cut(tb, db)]
    overlap = min(max(ia), max(ib)) - max(min(ia), min(ib))
    return overlap >= -CONTACT_EPS if shared == 0 else overlap > CONTACT_EPS


def intersections(points, normals, fans, directed):
    tris = [(f, t) for f, fan in enumerate(fans) for t in fan]
    boxes = [box([points[k] for k in t]) for _, t in tris]
    for i, (fa, a) in enumerate(tris):
        for j in range(i+1, len(tris)):
            fb, b = tris[j]
            if fa == fb or boxes_apart(boxes[i], boxes[j], 2 * CONTACT_EPS):
                continue
            common = set(a) & set(b)
            real_edge = False
            if len(common) == 2:
                x, y = common
                real_edge = {directed.get((x, y)), directed.get((y, x))} == {fa, fb}
            if triangles_conflict([points[k] for k in a], [points[k] for k in b], normals[fa], normals[fb],
                                  len(common), real_edge):
                refuse('SELF_INTERSECTION', f'faces {fa},{fb}')


def folds(normals, directed):
    for (a, b), f in directed.items():
        g = directed[(b, a)]
        if a < b and dot(normals[f], normals[g]) <= FOLD_COS:
            refuse('FOLDED_EDGE', f'edge {a}-{b} faces {f},{g}')


# UV

def uv_checks(faces, uv_faces, uvs):
    if len(uv_faces) != len(faces):
        refuse('UV_FACE_COUNT')
    owner = {}
    for f, (face, uvf) in enumerate(zip(faces, uv_faces)):
        if len(face) != len(uvf):
            refuse('UV_FACE_SIZE', f'face {f}')
        for v, t in zip(face, uvf):
            if owner.setdefault(t, v) != v:
                refuse('UV_SHARED_ACROSS_VERTICES', f'uv {t}')
    for i, (u, v) in enumerate(uvs):
        if not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0):
            refuse('UV_OUT_OF_RANGE', f'uv {i}')
    tris, coverage = [], 0.0
    for f, uvf in enumerate(uv_faces):
        poly = [uvs[t] for t in uvf]
        signed = sum(area2((0.0, 0.0), poly[k], poly[(k+1) % len(poly)]) for k in range(len(poly))) / 2
        if signed < -UV_MIN_AREA:
            refuse('UV_FLIPPED', f'face {f}')
        if signed <= UV_MIN_AREA:
            refuse('UV_DEGENERATE', f'face {f}')
        for k in range(len(poly)):
            if area2(poly[k-1], poly[k], poly[(k+1) % len(poly)]) <= 2 * UV_MIN_AREA:
                refuse('UV_NONCONVEX' if len(poly) > 3 else 'UV_DEGENERATE', f'face {f}')
        for k in range(1, len(poly)-1):
            tris.append((f, (poly[0], poly[k], poly[k+1])))
        coverage += signed
    boxes = [box(list(t)) for _, t in tris]
    for i, (fa, a) in enumerate(tris):
        for j in range(i+1, len(tris)):
            fb, b = tris[j]
            if fa != fb and not boxes_apart(boxes[i], boxes[j], 0.0) and not separated_2d(a, b, -UV_EPS):
                refuse('UV_OVERLAP', f'faces {fa},{fb}')
    return coverage


# Normals

def normal_checks(faces, face_normals, normals):
    total = sum(len(face) for face in faces)
    if len(normals) != total:
        refuse('NORMALS_COUNT', f'{len(normals)} != {total} face vertices')
    out, at = [], 0
    for f, face in enumerate(faces):
        for _ in face:
            n = normals[at]
            size = length(n)
            if abs(size - 1.0) > NORMAL_UNIT_TOL:
                refuse('NORMAL_NOT_UNIT', f'normal {at}')
            n = unit(n)
            if dot(n, face_normals[f]) <= NORMAL_MIN_DOT:
                refuse('NORMAL_INWARD', f'normal {at} face {f}')
            out.append(n)
            at += 1
    return out


def smoothing(faces, normals, directed):
    """An edge is soft when both of its ends carry the same normal on both sides."""
    corner, at = {}, 0
    for f, face in enumerate(faces):
        for v in face:
            corner[(f, v)] = normals[at]
            at += 1
    edges = []
    for (a, b), f in sorted(directed.items()):
        if a < b:
            g = directed[(b, a)]
            soft = all(dot(corner[(f, v)], corner[(g, v)]) >= SOFT_DOT for v in (a, b))
            edges.append((a, b, soft))
    return edges


def check(payload):
    if type(payload) is not dict:
        refuse('NOT_A_DICT')
    if set(payload) != KEYS:
        refuse('BAD_KEYS', ','.join(sorted(set(payload) ^ KEYS)))
    if payload['name'] != NAME:
        refuse('BAD_NAME')
    points =vectors(payload['vertices'], 3, 'vertices', MAX_VERTICES)
    if max(abs(x) for p in points for x in p) > MAX_COORD:
        refuse('COORDINATE_RANGE')
    faces = polygons(payload['faces'], 'faces', len(points), 'UNUSED_VERTEX')
    triangles = sum(len(face) - 2 for face in faces)
    if triangles > MAX_TRIANGLES:
        refuse('TOO_MANY_TRIANGLES', f'{triangles}')
    uvs = vectors(payload['uvs'], 2, 'uvs', MAX_UVS)
    uv_faces = polygons(payload['uv_faces'], 'uv_faces', len(uvs), 'UNUSED_UV')
    raw_normals = vectors(payload['normals'], 3, 'normals', MAX_TRIANGLES * MAX_FACE_SIZE)
    sha = digest(payload)  # every value is now a str, an int index or a finite number

    directed = topology(faces, len(points))
    duplicates(points)
    face_normals, fans = faces_geometry(points, faces)
    volume, area = volume_area(points, fans)
    if volume < -MIN_VOLUME:
        refuse('INWARD_ORIENTATION', f'volume {volume:.6g}')
    if volume < MIN_VOLUME:
        refuse('NO_VOLUME', f'volume {volume:.6g}')
    intersections(points, face_normals, fans, directed)
    folds(face_normals, directed)
    coverage = uv_checks(faces, uv_faces, uvs)
    normals = normal_checks(faces, face_normals, raw_normals)
    edges = smoothing(faces, normals, directed)

    low, high = box(points)
    report = dict(
        ok=True, schema=SCHEMA, name=NAME, payload_sha256=sha, units=UNITS, uv_set=UV_SET,
        counts=dict(vertices=len(points), faces=len(faces), triangles=triangles, edges=len(edges),
                    face_vertices=len(normals), uvs=len(uvs)),
        bbox=dict(min=list(low), max=list(high), size=[high[i] - low[i] for i in range(3)]),
        volume_cm3=volume, area_cm2=area, uv_coverage=coverage,
        soft_edges=sum(1 for e in edges if e[2]), hard_edges=sum(1 for e in edges if not e[2]))
    plan = dict(
        name=NAME, shape_name=SHAPE, payload_sha256=sha, points=points,
        counts=[len(face) for face in faces], connects=[k for face in faces for k in face],
        u=[t[0] for t in uvs], v=[t[1] for t in uvs], uv_ids=[k for uvf in uv_faces for k in uvf],
        normals=normals, normal_faces=[f for f, face in enumerate(faces) for _ in face],
        normal_vertices=[v for face in faces for v in face], edges=edges)
    return report, plan


def validate(payload):
    """Check a payload without Maya. Returns a JSON-serialisable report or raises MeshError."""
    return check(payload)[0]
