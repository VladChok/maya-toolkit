"""Maya-independent snapshots, symmetry analysis and continuous UV checks."""
from dataclasses import dataclass
import hashlib
import json
import numpy as np


class Diagnostic(Exception):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.issue = dict(code=code, message=message, details=details)


def require(condition, code, message, **details):
    if not condition:
        raise Diagnostic(code, message, **details)


@dataclass(frozen=True)
class Settings:
    relative_tolerance: float = 1e-6
    absolute_tolerance: float = 1e-9
    normal_limit_degrees: float = 5.0
    padding: int = 4
    max_pixels: int = 4_194_304
    max_vertex_pairs: int = 4_000_000
    max_uv_pairs: int = 20_000_000
    exact_crossing_pair: bool = False

    def validate(self):
        require(type(self.exact_crossing_pair) is bool, "INVALID_SETTINGS", "Expected a Boolean proof mode.")
        require(np.isfinite(self.relative_tolerance) and 0 <= self.relative_tolerance <= 1e-4,
                "INVALID_SETTINGS", "P01 symmetry tolerance must remain conservative.")
        require(np.isfinite(self.absolute_tolerance) and self.absolute_tolerance >= 0,
                "INVALID_SETTINGS", "Absolute tolerance must be finite and nonnegative.")
        require(np.isfinite(self.normal_limit_degrees) and 0 < self.normal_limit_degrees <= 15,
                "INVALID_SETTINGS", "Normal limit must be in (0, 15] degrees.")
        require(isinstance(self.padding, int) and 0 <= self.padding <= 16,
                "INVALID_SETTINGS", "Padding must be an integer in [0, 16].")
        require(all(isinstance(v, int) and v > 0 for v in
                    (self.max_pixels, self.max_vertex_pairs, self.max_uv_pairs)),
                "INVALID_SETTINGS", "Resource budgets must be positive integers.")


@dataclass(frozen=True)
class Plane:
    normal: tuple
    offset: float

    def normalized(self):
        n = np.asarray(self.normal, dtype=float)
        require(n.shape == (3,) and np.all(np.isfinite(n)) and np.linalg.norm(n) > 0
                and np.isfinite(self.offset), "INVALID_PLANE", "Invalid symmetry plane.")
        length = np.linalg.norm(n)
        return n / length, float(self.offset) / length

    def reflect(self, points):
        n, offset = self.normalized()
        return points - 2 * (points @ n - offset)[..., None] * n


@dataclass(frozen=True)
class Mesh:
    name: str
    vertices: np.ndarray
    triangles: np.ndarray
    uv: np.ndarray
    materials: tuple
    normals: np.ndarray | None = None

    def __post_init__(self):
        # Own every buffer, so the caller's mesh and UV arrays cannot be edited.
        for field, dtype in (("vertices", float), ("triangles", np.int64), ("uv", float)):
            raw = np.asarray(getattr(self, field))
            if field == "triangles" and raw.dtype.kind not in "iu":
                raise ValueError("Triangle indices must be integers")
            arr = np.array(raw, dtype=dtype, copy=True)
            arr.setflags(write=False)
            object.__setattr__(self, field, arr)
        object.__setattr__(self, "materials", tuple(self.materials))
        if self.normals is not None:
            arr = np.array(self.normals, dtype=float, copy=True)
            arr.setflags(write=False)
            object.__setattr__(self, "normals", arr)

    def fingerprint(self):
        h = hashlib.sha256()
        for a in (self.vertices, self.triangles, self.uv, self.normals):
            if a is not None:
                h.update(str(a.shape).encode())
                h.update(a.tobytes())
        h.update(json.dumps(self.materials).encode())
        return h.hexdigest()

    def validate(self):
        v, t, uv = self.vertices, self.triangles, self.uv
        require(isinstance(self.name, str) and bool(self.name), "INVALID_MESH", "Mesh name must be a nonempty string.")
        require(v.ndim == 2 and v.shape[1:] == (3,) and len(v) >= 3,
                "INVALID_MESH", "Expected at least three 3D vertices.", mesh=self.name)
        require(t.ndim == 2 and t.shape[1:] == (3,) and len(t) > 0,
                "INVALID_MESH", "Expected a nonempty triangle list.", mesh=self.name)
        require(np.all(t >= 0) and np.all(t < len(v)), "INVALID_MESH", "Vertex index out of range.")
        require(uv.shape == (len(t), 3, 2), "MISSING_UV", "UVs must be per triangle corner.", mesh=self.name)
        require(np.all(np.isfinite(v)) and np.all(np.isfinite(uv)), "NONFINITE_DATA", "NaN/Inf coordinates.")
        require(np.all((uv >= 0) & (uv <= 1)), "UNSUPPORTED_UV_TILE", "P01 supports only the 0–1 UV tile.")
        require(len(self.materials) == len(t) and all(isinstance(m, str) and m for m in self.materials),
                "MISSING_MATERIAL", "Every triangle needs a material identity.", mesh=self.name)
        area = np.linalg.norm(np.cross(v[t[:, 1]]-v[t[:, 0]], v[t[:, 2]]-v[t[:, 0]]), axis=1)
        scale = max(float(np.ptp(v, axis=0).max()), 1e-12)
        require(np.all(area > scale * scale * 1e-14), "DEGENERATE_GEOMETRY", "Degenerate geometry triangle.", mesh=self.name)
        ua, ub = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]
        degenerate = np.flatnonzero(np.abs(ua[:, 0]*ub[:, 1]-ua[:, 1]*ub[:, 0]) <= 1e-14)
        require(not len(degenerate), "DEGENERATE_UV", "Zero or numerically degenerate UV triangle.",
                mesh=self.name, count=len(degenerate), triangles=degenerate[:64].tolist())
        n = self.corner_normals()
        require(n.shape == (len(t), 3, 3) and np.all(np.isfinite(n)),
                "INVALID_NORMALS", "Malformed or nonfinite corner normals.", mesh=self.name)

    def surface_normals(self):
        v = self.vertices[self.triangles]
        n = np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0])
        return n/np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)

    def corner_normals(self):
        if self.normals is not None:
            return self.normals
        n = self.surface_normals()
        return np.repeat(n[:, None, :], 3, axis=1)


def _match(source, target, plane, tolerance, settings):
    n, offset = plane.normalized()
    # A plausible limb plane must put the two regions on opposite sides.
    sd = source.vertices @ n - offset
    td = target.vertices @ n - offset
    separated = ((sd.max() <= tolerance and td.min() >= -tolerance) or
                 (td.max() <= tolerance and sd.min() >= -tolerance))
    # A single tip may cross the centerline on an otherwise exact pair. Only
    # the opt-in proof accepts this case, with bit-exact reflected positions
    # and the same unique topology, winding and normal checks below.
    crossed = not separated
    depth_limit = np.ptp(np.r_[sd, td])*1e-4
    single_tip = (sd.mean()*td.mean() < 0 and
                  min((sd*np.sign(sd.mean())).min(), (td*np.sign(td.mean())).min()) >= -depth_limit and
                  np.count_nonzero(sd*np.sign(sd.mean()) < -tolerance) == 1 and
                  np.count_nonzero(td*np.sign(td.mean()) < -tolerance) == 1)
    require((separated or (settings.exact_crossing_pair and single_tip)) and abs(sd.mean()-td.mean()) > tolerance,
            "PLANE_NOT_SEPARATING", "Plane does not separate the two regions.")
    require(len(source.vertices) == len(target.vertices), "TOPOLOGY_MISMATCH", "Different vertex counts.")
    require(len(source.vertices)*len(target.vertices) <= settings.max_vertex_pairs,
            "RESOURCE_LIMIT", "Vertex matching budget exceeded; accelerator required.")
    points = plane.reflect(target.vertices)
    distance = np.linalg.norm(points[:, None, :] - source.vertices[None, :, :], axis=2)
    mapping = distance.argmin(axis=1)
    error = distance[np.arange(len(mapping)), mapping]
    if crossed:
        require(np.array_equal(points, source.vertices[mapping]), "INEXACT_CROSSING_PAIR",
                "The single-tip proof requires exactly mirrored positions for every vertex.")
    require(float(error.max()) <= tolerance, "ASYMMETRIC_GEOMETRY", "Reflected vertices exceed tolerance.",
            max_distance=float(error.max()), tolerance=tolerance)
    require(len(np.unique(mapping)) == len(mapping), "AMBIGUOUS_CORRESPONDENCE", "Vertex mapping is not bijective.")
    require(np.all(np.sum(distance <= tolerance, axis=1) == 1), "AMBIGUOUS_CORRESPONDENCE", "Coincident vertex candidates.")
    lookup = {tuple(sorted(t)): i for i, t in enumerate(source.triangles)}
    require(len(lookup) == len(source.triangles), "AMBIGUOUS_CORRESPONDENCE", "Duplicate source triangles.")
    ordered_uv, normal_angles = [], []
    sn, tn = source.corner_normals(), target.corner_normals()
    sg, tg = source.surface_normals(), target.surface_normals()
    fallback_triangles = 0
    used = []
    for i, triangle in enumerate(target.triangles):
        ids = mapping[triangle]
        si = lookup.get(tuple(sorted(ids)))
        require(si is not None, "TOPOLOGY_MISMATCH", "Reflected triangle has no exact topology pair.", triangle=i)
        order = [int(np.flatnonzero(source.triangles[si] == v)[0]) for v in ids]
        # Geometric surface orientation must agree even if authored normals lie.
        geometric_expected = tg[i]-2*np.dot(tg[i], n)*n
        geometric_angle = np.degrees(np.arccos(np.clip(np.dot(geometric_expected, sg[si]), -1, 1)))
        require(geometric_angle <= settings.normal_limit_degrees, "NORMAL_MISMATCH", "Mirrored surface winding disagrees.", triangle=i)
        authored_source, authored_target = sn[si][order], tn[i]
        if np.any(np.linalg.norm(authored_source, axis=1) < 1e-10) or np.any(np.linalg.norm(authored_target, axis=1) < 1e-10):
            # Zero normals are present in some FBX exports. Use BOTH paired
            # geometric face normals for validation, never modify the mesh.
            expected = np.repeat(geometric_expected[None, :], 3, axis=0)
            actual = np.repeat(sg[si][None, :], 3, axis=0)
            fallback_triangles += 1
        else:
            expected = authored_target - 2 * (authored_target @ n)[:, None] * n
            actual = authored_source
        dot = np.sum(expected*actual, axis=1) / (np.linalg.norm(expected, axis=1)*np.linalg.norm(actual, axis=1))
        angles = np.degrees(np.arccos(np.clip(dot, -1, 1)))
        require(np.all(angles <= settings.normal_limit_degrees), "NORMAL_MISMATCH", "Mirrored normals disagree.", triangle=i)
        ordered_uv.append(source.uv[si][order])
        normal_angles.extend(angles.tolist())
        used.append(si)
    require(len(set(used)) == len(source.triangles) == len(target.triangles),
            "TOPOLOGY_MISMATCH", "Triangle correspondence does not cover both regions once.")
    return np.array(ordered_uv), dict(normal=n.tolist(), offset=offset,
            max_vertex_distance=float(error.max()), tolerance=tolerance,
            max_normal_degrees=max(normal_angles), geometric_normal_fallback_triangles=fallback_triangles,
            vertices=len(mapping), triangles=len(used), exact_single_tip_proof=crossed,
            crossing_depth_limit=float(depth_limit) if crossed else None)


def correspondence(source, target, settings, plane=None):
    scale = float(np.ptp(np.vstack([source.vertices, target.vertices]), axis=0).max())
    tolerance = max(settings.absolute_tolerance, settings.relative_tolerance*scale)
    require(tolerance <= scale*1e-4, "INVALID_SETTINGS", "Absolute tolerance is too large relative to this geometry.")
    if plane is not None:
        return _match(source, target, plane, tolerance, settings)
    midpoint = (source.vertices.mean(axis=0)+target.vertices.mean(axis=0))/2
    delta = target.vertices.mean(axis=0)-source.vertices.mean(axis=0)
    points = np.vstack([source.vertices, target.vertices])
    _, vectors = np.linalg.eigh(np.cov((points-midpoint).T))
    candidates, failures, valid = [], [], []
    for normal in [delta, *np.eye(3), *vectors.T]:
        if np.linalg.norm(normal) < 1e-12:
            continue
        normal = normal/np.linalg.norm(normal)
        if any(abs(np.dot(normal, p.normal)) > 1-1e-10 for p in candidates):
            continue
        candidates.append(Plane(tuple(normal), float(midpoint @ normal)))
    for candidate in candidates:
        try:
            valid.append(_match(source, target, candidate, tolerance, settings))
        except Diagnostic as exc:
            failures.append(exc.issue)
    require(bool(valid), "NO_SYMMETRY_PLANE", "No safe symmetry candidate; inspect diagnostics or specify a plane.", candidates=failures)
    require(len(valid) == 1, "AMBIGUOUS_SYMMETRY_PLANE", "Several different planes fit; explicit plane required.")
    uv, report = valid[0]
    report["candidate_count"] = len(candidates)
    report["detection"] = "automatic_centroids_world_axes_pca"
    return uv, report


def intersection_polygon(a, b):
    """Convex triangle clipping; shared boundaries have zero area."""
    polygon = [p.copy() for p in a]
    u, v = b[1]-b[0], b[2]-b[0]
    signed = u[0]*v[1]-u[1]*v[0]
    direction = 1 if signed > 0 else -1
    for i in range(3):
        if not polygon:
            break
        p, q = b[i], b[(i+1) % 3]
        edge = q-p
        def side(x):
            return direction*(edge[0]*(x[1]-p[1])-edge[1]*(x[0]-p[0]))
        clipped = []
        previous = polygon[-1]
        ps = side(previous)
        for current in polygon:
            cs = side(current)
            if (cs >= 0) != (ps >= 0):
                clipped.append(previous + ps/(ps-cs)*(current-previous))
            if cs >= 0:
                clipped.append(current)
            previous, ps = current, cs
        polygon = clipped
    return np.asarray(polygon).reshape(-1, 2)


def polygon_area(p):
    if len(p) < 3:
        return 0.0
    return abs(float(np.sum(p[:, 0]*np.roll(p[:, 1], -1)-p[:, 1]*np.roll(p[:, 0], -1))))/2


def overlap_pairs(a, b=None, budget=20_000_000):
    other = a if b is None else b
    require(len(a)*len(other) <= budget, "RESOURCE_LIMIT", "UV intersection budget exceeded.")
    lo, hi = other.min(axis=1), other.max(axis=1)
    for i, triangle in enumerate(a):
        candidates = np.flatnonzero(np.all(hi > triangle.min(axis=0), axis=1) &
                                    np.all(lo < triangle.max(axis=0), axis=1))
        for j in candidates:
            if b is None and j <= i:
                continue
            polygon = intersection_polygon(triangle, other[j])
            area = polygon_area(polygon)
            if area > 1e-12:
                yield i, int(j), polygon, area


def check_overlap(a, b=None, budget=20_000_000, label="uv"):
    for i, j, _, area in overlap_pairs(a, b, budget):
        raise Diagnostic("OVERLAPPING_UV", "Positive-area UV overlap; refusing to guess.",
                         region=label, triangle=i, other_triangle=j, intersection_area_uv=area)
