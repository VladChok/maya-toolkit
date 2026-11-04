"""MAYA-025. Read-only, single-tile UV inspection at the supplied texture size."""
from collections import defaultdict
import numpy as np

from .mirror_texture_transfer.geometry import Diagnostic, Settings, correspondence, overlap_pairs, require
from .mirror_texture_transfer.transfer import dilate, raster, sample


def _shells(mesh):
    """Edge-connected shells by vertex ID and exact per-corner UV coordinate."""
    edges = defaultdict(list)
    parent = list(range(len(mesh.uv)))

    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, (ids, uv) in enumerate(zip(mesh.triangles, mesh.uv)):
        corners = [(int(v), *map(float, p)) for v, p in zip(ids, uv)]
        for k in range(3):
            edge = tuple(sorted((corners[k], corners[(k+1) % 3])))
            if edges[edge]:
                parent[root(i)] = root(edges[edge][0])
            edges[edge].append(i)
    labels = [root(i) for i in range(len(parent))]
    boundary = defaultdict(int)
    boundary_by_triangle = defaultdict(list)
    for edge, indices in edges.items():
        if len(indices) == 1:
            boundary[labels[indices[0]]] += 1
            boundary_by_triangle[indices[0]].append([list(corner) for corner in edge])
    return labels, boundary_by_triangle, dict(count=len(set(labels)), boundary_edges=sum(boundary.values()),
                        by_shell={str(k): v for k, v in sorted(boundary.items())},
                        nonmanifold_uv_edges=sum(len(ids) > 2 for ids in edges.values()))


def _pixels(uv, width, height):
    return uv * [width, -height] + [0, height]


def _support(tri, width, height):
    """Centers whose bilinear kernel reaches the closed triangle (conservative at ties).

    The kernel support is an axis-aligned square of radius one about each texel
    center. Separating axes are X, Y and normals to the three triangle edges.
    """
    lo = np.maximum(np.ceil(tri.min(0)-1.5).astype(int), 0)
    hi = np.minimum(np.floor(tri.max(0)+.5).astype(int), [width-1, height-1])
    x, y = np.meshgrid(np.arange(lo[0], hi[0]+1), np.arange(lo[1], hi[1]+1))
    keep = np.ones(x.shape, bool)
    for edge in np.roll(tri, -1, axis=0)-tri:
        nx, ny = -edge[1], edge[0]
        projections = tri @ [nx, ny]
        p = (x+.5)*nx + (y+.5)*ny
        radius = abs(nx)+abs(ny)
        keep &= (p >= projections.min()-radius-1e-10) & (p <= projections.max()+radius+1e-10)
    return x[keep], y[keep]


def _coverage(mesh, width, height):
    count = np.zeros((height, width), np.int32)
    support = np.zeros((height, width), bool)
    for tri in _pixels(mesh.uv, width, height):
        hit = raster(tri, width, height)
        if hit is not None:
            count[hit[1], hit[0]] += 1
        x, y = _support(tri, width, height)
        support[y, x] = True
    return count, support


def _shared(tri_a, tri_b, width, height, *, footprint=False):
    sets = []
    for tri in _pixels(np.stack((tri_a, tri_b)), width, height):
        hit = _support(tri, width, height) if footprint else raster(tri, width, height)
        sets.append([] if hit is None else hit[1]*width + hit[0])
    return np.intersect1d(*sets).astype(np.int64)


def _mapped_samples(uv, corners, source_uv, image):
    frac = np.linalg.solve((corners[1:]-corners[0]).T, (uv-corners[0]).T).T
    weights = np.column_stack((1-frac.sum(1), frac))
    return sample(image, weights @ source_uv)


def _duplicate_writes(uvs, mapped, image, count):
    """Independently check *all* multi-owner centers, including zero-area contacts."""
    h, w = count.shape
    ambiguous = count > 1
    if not ambiguous.any() or mapped is None:
        return None if ambiguous.any() else dict(unequal_centers=0, examples_xy=[])
    seen = np.zeros_like(ambiguous)
    unequal = np.zeros_like(ambiguous)
    first = np.empty_like(image)
    for uv, source_uv in zip(uvs, mapped):
        hit = raster(_pixels(uv, w, h), w, h)
        if hit is None:
            continue
        x, y, weights = hit
        overlap = ambiguous[y, x]
        x, y = x[overlap], y[overlap]
        values = sample(image, weights[overlap] @ source_uv)
        previous = seen[y, x]
        xp, yp = x[previous], y[previous]
        unequal[yp, xp] |= np.any(first[yp, xp] != values[previous], axis=1)
        first[y[~previous], x[~previous]] = values[~previous]
        seen[y, x] = True
    y, x = np.nonzero(unequal)
    return dict(unequal_centers=len(x), examples_xy=np.column_stack((x[:8], y[:8])).tolist())


def _pair(i, j, polygon, area, a, b, size, mapped, image, comparison_sizes):
    width, height = size
    centers = _shared(a, b, width, height)
    xy = np.column_stack((centers % width, centers // width))
    record = dict(triangles=[i, j], area_uv2=area, area_texel2=area*width*height,
                  overlap_polygon_uv=polygon.tolist(), shared_centers=len(xy),
                  center_examples_xy=xy[:8].tolist(),
                  shared_bilinear_support_texels=len(_shared(a, b, width, height, footprint=True)))
    record["resolution_comparison"] = [
        dict(size=list(size), shared_centers=len(_shared(a, b, *size)),
             shared_filter_texels=len(_shared(a, b, *size, footprint=True))) for size in comparison_sizes]
    if mapped is None:
        return record
    # A differing witness proves an incompatibility. Equal samples never prove
    # the entire continuous overlap safe. The inspector grants no exemptions.
    probes = np.vstack(((xy+[.5, .5]-[0, height])/[width, -height], polygon.mean(0), polygon))
    ca = _mapped_samples(probes, a, mapped[i], image)
    cb = _mapped_samples(probes, b, mapped[j], image)
    difference = np.any(ca != cb, axis=1)
    record["conflicting_write_centers"] = int(difference[:len(xy)].sum())
    record["witnesses"] = [
        dict(kind="write_center" if k < len(xy) else "overlap_uv", uv=probes[k].tolist(),
             pixel_xy=xy[k].tolist() if k < len(xy) else None,
             first=ca[k].tolist(), second=cb[k].tolist())
        for k in np.flatnonzero(difference)[:8]]
    return record


def inspect(source, target, protected, image, *, settings=None, plane=None, atlas_complete=False,
            candidate=None, comparison_sizes=()):
    """Describe UV issues and optional candidate writes. Never authorizes or edits a texture."""
    settings = settings or Settings()
    protected = tuple(protected)
    report = dict(tool_id="MAYA-025", schema_version=1, status="DIAGNOSTIC", issues=[],
                  filter="base-level clamped bilinear; conservative closed support", mipmaps="NOT_EVALUATED")
    try:
        settings.validate()
        require(atlas_complete is True, "INCOMPLETE_ATLAS_SCOPE", "Supply all atlas consumers.")
        require(isinstance(image, np.ndarray) and image.dtype == np.uint8 and image.ndim == 3
                and image.shape[2] in (3, 4), "UNSUPPORTED_IMAGE", "Expected RGB/RGBA8.")
        h, w = image.shape[:2]
        require(0 < h*w <= settings.max_pixels, "RESOURCE_LIMIT", "Pixel budget exceeded.")
        require(isinstance(comparison_sizes, (list, tuple)) and len(comparison_sizes) <= 3 and
                all(isinstance(size, (list, tuple)) and len(size) == 2 and
                    all(type(v) is int and v > 0 for v in size) and size[0]*size[1] <= settings.max_pixels
                    for size in comparison_sizes), "INVALID_RESOLUTIONS", "Supply up to three bounded grid sizes.")
        regions = (target, source, *protected)
        for m in regions:
            m.validate()
        pairs = len(target.uv)*sum(len(m.uv) for m in regions) + len(source.uv)**2
        require(pairs <= settings.max_uv_pairs, "RESOURCE_LIMIT", "Aggregate inspection pair budget exceeded.")
        work = sum(np.prod(np.ceil(np.ptp(m.uv, axis=1)*[w, h])+4, axis=1).sum() for m in regions)
        require(work <= 64_000_000, "RESOURCE_LIMIT", "Raster footprint work budget exceeded.")
        report.update(resolution=[w, h], padding=settings.padding, regions=[
            dict(name=m.name, fingerprint=m.fingerprint(), triangles=len(m.uv)) for m in regions])
        try:
            mapped, report["symmetry"] = correspondence(source, target, settings, plane)
        except Diagnostic as exc:
            mapped = None
            report["mapping_issue"] = exc.issue
            report["issues"].append(dict(code="COLOR_CORRESPONDENCE_UNAVAILABLE"))
        labels, boundary, report["target_shells"] = _shells(target)
        _, _, report["source_shells"] = _shells(source)
        conflicts = []
        report["overlaps"] = conflicts
        # Source stacking is recorded as read-only; do not confuse it with target ownership.
        for scope, a, b in [("target", target, None), ("source_read_only", source, None),
                             *(("target_vs_source" if m is source else "target_vs_protected", target, m)
                               for m in (source, *protected))]:
            for i, j, poly, area in overlap_pairs(a.uv, None if b is None else b.uv, settings.max_uv_pairs):
                require(len(conflicts) < 256, "RESOURCE_LIMIT", "Conflict detail limit reached; inspection incomplete.")
                pair = _pair(i, j, poly, area, a.uv[i], (b or a).uv[j], (w, h),
                             mapped if scope == "target" else None, image, comparison_sizes)
                pair.update(scope=scope, regions=[a.name, (b or a).name])
                if scope == "target":
                    pair["shell_ids"] = [labels[i], labels[j]]
                    pair["boundary_edges_vertex_u_v"] = [boundary[i], boundary[j]]
                conflicts.append(pair)
        count, target_filter = _coverage(target, w, h)
        covered = count > 0
        duplicates = _duplicate_writes(target.uv, mapped, image, count)
        report["duplicate_writes"] = duplicates
        if duplicates is None or duplicates["unequal_centers"]:
            report["issues"].append(dict(code="UNRESOLVED_SHARED_WRITE"))
        protect = np.zeros_like(covered)
        protect_filter = np.zeros_like(covered)
        consumers = []
        for mesh in (source, *protected):
            centers, support = _coverage(mesh, w, h)
            protect |= centers > 0
            protect_filter |= support
            consumers.append(dict(name=mesh.name, shared_centers=int((covered & (centers > 0)).sum()),
                shared_filter_texels=int((target_filter & support).sum()),
                target_centers_in_protected_filter=int((covered & support).sum())))
        gutter = dilate(covered, settings.padding) & ~covered & ~dilate(protect, settings.padding+1)
        report["sampling"] = dict(target_centers=int(covered.sum()), multi_owner_centers_including_edges=int((count>1).sum()),
            protected_shared_centers=int((covered & protect).sum()), per_consumer=consumers,
            target_filter_texels=int(target_filter.sum()), possible_gutter=int(gutter.sum()),
            gutter_in_protected_filter=int((gutter & protect_filter).sum()),
            target_filter_outside_surface_and_gutter=int((target_filter & ~(gutter | covered)).sum()))
        if any(c["scope"] != "source_read_only" for c in conflicts):
            report["issues"].append(dict(code="WRITABLE_UV_OVERLAP"))
        if np.any(covered & protect):
            report["issues"].append(dict(code="PROTECTED_SHARED_CENTER"))
        if np.any((gutter | covered) & protect_filter):
            report["issues"].append(dict(code="PROTECTED_FILTER_EXPOSURE"))
        if candidate is not None:
            require(isinstance(candidate, np.ndarray) and candidate.dtype == image.dtype and candidate.shape == image.shape,
                    "INVALID_CANDIDATE", "Candidate must match input shape and type.")
            changed = (candidate != image).any(2)
            writes = dict(changed=int(changed.sum()), changed_surface=int((changed & covered).sum()),
                changed_gutter=int((changed & gutter).sum()), protected_centers=int((changed & protect).sum()),
                protected_filter=int((changed & protect_filter).sum()), outside_scope=int((changed & ~(covered | gutter)).sum()),
                alpha=int((candidate[..., 3] != image[..., 3]).sum()) if image.shape[2] == 4 else 0)
            report["writes"] = writes
            if any(writes[k] for k in ("protected_centers", "protected_filter", "outside_scope", "alpha")):
                report["issues"].append(dict(code="CANDIDATE_PROTECTION_FAILED"))
        report["status"] = "ISSUES_FOUND" if report["issues"] else "INSPECTED"
    except Diagnostic as exc:
        report["issues"].append(exc.issue)
    return report


def inspect_scene(source, target, texture_path, *, candidate_path=None, source_faces=None, target_faces=None,
                  settings=None, plane=None, comparison_sizes=()):
    """Read the complete evaluated Maya scene on its main thread. Return JSON-compatible data."""
    from .mirror_texture_transfer import maya
    from .mirror_texture_transfer.files import read_png, sha256
    try:
        before = maya.scene_signature()
        src, dst, protected = maya.snapshot_regions(source, target, before["meshes"],
            source_faces=None if source_faces is None else tuple(source_faces),
            target_faces=None if target_faces is None else tuple(target_faces))
        limit = (settings or Settings()).max_pixels
        image, _, digest = read_png(texture_path, max_pixels=limit)
        candidate = None
        if candidate_path is not None:
            candidate, _, candidate_digest = read_png(candidate_path, max_pixels=limit)
        report = inspect(src, dst, protected, image, atlas_complete=True, candidate=candidate,
                         plane=plane, settings=settings, comparison_sizes=comparison_sizes)
        require(before == maya.scene_signature(), "SCENE_CHANGED", "Scene changed during inspection.")
        require(sha256(texture_path) == digest, "INPUT_CHANGED", "Texture changed during inspection.")
        report.update(texture_sha256=digest, scene_readback_unchanged=True)
        if candidate_path is not None:
            require(sha256(candidate_path) == candidate_digest, "INPUT_CHANGED", "Candidate changed during inspection.")
            report["candidate_sha256"] = candidate_digest
        return report
    except (Diagnostic, OSError, RuntimeError, ValueError) as exc:
        issue = exc.issue if isinstance(exc, Diagnostic) else dict(code="ADAPTER_ERROR", message=str(exc))
        return dict(tool_id="MAYA-025", status="DIAGNOSTIC", issues=[issue])
