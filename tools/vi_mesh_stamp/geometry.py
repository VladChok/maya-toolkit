"""Mesh records and world-space placement. Coordinates are in Maya internal cm."""

import math
from dataclasses import dataclass


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return (y * w - z * v, z * u - x * w, x * v - y * u)


def unit(v):
    length = math.sqrt(dot(v, v))
    if length < 1e-12:
        raise ValueError("Undefined direction")
    return tuple(n / length for n in v)


AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def bounds(points):
    coords = tuple(zip(*points))
    return tuple((min(values), max(values)) for values in coords)


@dataclass(frozen=True)
class Preset:
    """Centered or offset, +Z outward, ordered face loops, zero-based indices."""

    label: str
    points: tuple
    faces: tuple
    uvs: tuple
    uv_faces: tuple
    smooth_edges: frozenset = frozenset()

    def __post_init__(self):
        if not self.points or not self.faces or len(self.uv_faces) != len(self.faces):
            raise ValueError("Incomplete mesh or UV assignment")
        for values, width in ((self.points, 3), (self.uvs, 2)):
            if not all(len(p) == width and all(map(math.isfinite, p)) for p in values):
                raise ValueError("Invalid coordinates")
        for face, uv in zip(self.faces, self.uv_faces):
            if len(face) < 3 or len(set(face)) != len(face) or len(face) != len(uv):
                raise ValueError("Invalid polygon")
            for ids, count in ((face, len(self.points)), (uv, len(self.uvs))):
                if any(type(i) is not int or not 0 <= i < count for i in ids):
                    raise ValueError("Invalid polygon index")

    def edges(self):
        indices, edges, polygons = {}, [], []
        for face in self.faces:
            polygon = []
            for a, b in zip(face, face[1:] + face[:1]):
                key = tuple(sorted((a, b)))
                if key not in indices:
                    indices[key] = len(edges)
                    edges.append((a, b, int(key in self.smooth_edges)))
                index = indices[key]
                polygon.append(index if edges[index][0] == a else -index - 1)
            polygons.append(polygon)
        return edges, polygons


@dataclass(frozen=True)
class Settings:
    size: float = 1.0
    depth: float = 0.0
    rotation: float = 0.0
    thickness: float = 1.0
    pack_uvs: bool = True


UV_GRID = 12


def slot_uvs(uvs, slot):
    """Pack adjacent stamps left to right, then move to the next UDIM."""
    tile, cell = divmod(slot, UV_GRID * UV_GRID)
    row, column = divmod(cell, UV_GRID)
    return tuple(
        (tile % 10 + (column + u) / UV_GRID, tile // 10 + (row + v) / UV_GRID)
        for u, v in uvs
    )


def frame(normal, tangent):
    z = unit(normal)
    if abs(dot(unit(tangent), z)) > 0.999:
        tangent = min(AXES, key=lambda axis: abs(dot(axis, z)))
    y = unit(cross(z, tangent))
    return cross(y, z), y, z


def matrix(preset, axes, anchor, settings, fit=None, pivot=False):
    """Row-vector Maya matrix. +Z is outward and positive depth sinks the base."""
    x, y, z = axes
    angle = math.radians(settings.rotation)
    c, s = math.cos(angle), math.sin(angle)
    x, y = (tuple(c * a + s * b for a, b in zip(x, y)), tuple(-s * a + c * b for a, b in zip(x, y)))
    box = bounds(preset.points)
    spans = [hi - lo for lo, hi in box]
    if min(spans) <= 1e-10 or min(settings.size, settings.thickness) <= 0:
        raise ValueError("A stamp requires three positive dimensions")
    scale = [target / span for span, target in zip(spans, fit)] if fit else [1.0] * 3
    rows = [
        tuple(v * k * settings.size for v in axis)
        for axis, k in zip((x, y, z), (scale[0], scale[1], scale[2] * settings.thickness))
    ]
    center = [(lo + hi) / 2 for lo, hi in box]
    if fit is None or pivot:
        center[2] = box[2][0]
    origin = [
        anchor[i] - settings.depth * z[i] - sum(center[j] * rows[j][i] for j in range(3)) for i in range(3)
    ]
    return tuple(value for row in rows for value in (*row, 0.0)) + (*origin, 1.0)


def transform(p, m):
    return tuple(sum(p[j] * m[j * 4 + i] for j in range(3)) + m[12 + i] for i in range(3))


def principal_axes(points, reference):
    """Jacobi diagonalization of the 3x3 covariance in a target-relative frame."""
    center = [sum(coords) / len(points) for coords in zip(*points)]
    local = [tuple(dot(tuple(v - c for v, c in zip(p, center)), ax) for ax in reference) for p in points]
    cov = [[sum(p[i] * p[j] for p in local) / len(local) for j in range(3)] for i in range(3)]
    basis = [list(axis) for axis in AXES]
    for _ in range(24):
        i, j = max(((0, 1), (0, 2), (1, 2)), key=lambda ij: abs(cov[ij[0]][ij[1]]))
        a, b, off = cov[i][i], cov[j][j], cov[i][j]
        if abs(off) < 1e-12 * max(1e-20, max(abs(cov[k][k]) for k in range(3))):
            break
        angle = 0.5 * math.atan2(2 * off, b - a)
        c, s = math.cos(angle), math.sin(angle)
        for k in range(3):
            if k not in (i, j):
                u, v = cov[k][i], cov[k][j]
                cov[k][i] = cov[i][k] = c * u - s * v
                cov[k][j] = cov[j][k] = s * u + c * v
        cov[i][i], cov[j][j] = (
            c * c * a - 2 * s * c * off + s * s * b,
            s * s * a + 2 * s * c * off + c * c * b,
        )
        cov[i][j] = cov[j][i] = 0
        u, v = basis[i], basis[j]
        basis[i], basis[j] = [c * l - s * r for l, r in zip(u, v)], [s * l + c * r for l, r in zip(u, v)]
    order = sorted(range(3), key=lambda i: cov[i][i])

    def world(i):
        vector = basis[i]
        sign = 1 if max(vector, key=abs) >= 0 else -1
        return tuple(sign * sum(vector[k] * reference[k][j] for k in range(3)) for j in range(3))

    # Prefer target X as tangent for circular buttons.
    smallest, middle, largest = order
    tangent = world(largest)
    if abs(cov[largest][largest] - cov[middle][middle]) <= 1e-8 * max(cov[largest][largest], 1e-20):
        tangent = max(
            reference, key=lambda ax: (1 - abs(dot(ax, world(smallest))) > 0.99, abs(dot(ax, reference[0])))
        )
    return frame(world(smallest), tangent)


def oriented_box(points, axes):
    box = bounds([tuple(dot(p, axis) for axis in axes) for p in points])
    dims = tuple(hi - lo for lo, hi in box)
    if min(dims) <= 1e-10:
        raise ValueError("Replace needs a mesh with volume")
    center = tuple(sum((lo + hi) * 0.5 * axis[i] for (lo, hi), axis in zip(box, axes)) for i in range(3))
    return center, dims


def mesh_attributes(preset):
    """Numeric MEL attribute payloads, also used in the ASCII fixtures."""

    def flat(records):
        def token(value):
            if isinstance(value, int):
                return str(value)
            return "0" if abs(value) < 1e-12 else format(value, ".9g")

        return " ".join(token(v) for record in records for v in record)

    def array(attr, kind, records):
        n = len(records)
        return f'setAttr -s {n} ".{attr}[0:{n - 1}]" -type "{kind}" {flat(records)};'

    edges, loops = preset.edges()
    faces = []
    for loop, uv in zip(loops, preset.uv_faces):
        edge_ids = " ".join(map(str, loop))
        uv_ids = " ".join(map(str, uv))
        faces.append(f"f {len(loop)} {edge_ids} mu 0 {len(uv)} {uv_ids}")
    face_range = "0" if len(faces) == 1 else f"0:{len(faces) - 1}"
    return [
        array("vt", "float3", preset.points),
        f'setAttr -s {len(edges)} ".ed[0:{len(edges) - 1}]" {flat(edges)};',
        'setAttr ".uvst[0].uvsn" -type "string" "map1";',
        array("uvst[0].uvsp", "float2", preset.uvs),
        f'setAttr -s {len(faces)} ".fc[{face_range}]" -type "polyFaces" ' + "\n".join(faces) + ";",
    ]
