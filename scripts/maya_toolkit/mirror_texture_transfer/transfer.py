"""Deterministic texel transfer; outputs are candidates for human review."""
from dataclasses import dataclass
import numpy as np
from .geometry import Diagnostic, Settings, correspondence, check_overlap, require


@dataclass
class Result:
    report: dict
    image: np.ndarray | None = None
    changed_mask: np.ndarray | None = None


def raster(triangle, width, height):
    lo = np.maximum(np.ceil(triangle.min(axis=0)-.5).astype(int), 0)
    hi = np.minimum(np.floor(triangle.max(axis=0)-.5).astype(int), [width-1, height-1])
    if np.any(lo > hi):
        return None
    x, y = np.meshgrid(np.arange(lo[0], hi[0]+1), np.arange(lo[1], hi[1]+1))
    p = np.stack([x+.5, y+.5], axis=-1)-triangle[0]
    ab, ac = triangle[1]-triangle[0], triangle[2]-triangle[0]
    determinant = ab[0]*ac[1]-ab[1]*ac[0]
    if abs(determinant) < 1e-12:
        return None
    u = (p[..., 0]*ac[1]-p[..., 1]*ac[0])/determinant
    v = (ab[0]*p[..., 1]-ab[1]*p[..., 0])/determinant
    weights = np.stack([1-u-v, u, v], axis=-1)
    inside = weights.min(axis=-1) >= -1e-9
    return x[inside], y[inside], weights[inside]


def uv_mask(mesh, width, height):
    mask = np.zeros((height, width), bool)
    for triangle in mesh.uv:
        hit = raster(triangle*[width, -height]+[0, height], width, height)
        if hit is not None:
            mask[hit[1], hit[0]] = True
    return mask


def shifted(array, dx, dy):
    height, width = array.shape[:2]
    out = np.zeros_like(array)
    out[max(0, dy):min(height, height+dy), max(0, dx):min(width, width+dx)] = array[
        max(0, -dy):min(height, height-dy), max(0, -dx):min(width, width-dx)]
    return out


def dilate(mask, radius):
    out = mask.copy()
    for dy in range(-radius, radius+1):
        for dx in range(-radius, radius+1):
            if dx*dx+dy*dy <= radius*radius:
                out |= shifted(mask, dx, dy)
    return out


def sample(image, uv, forbidden=None):
    height, width = image.shape[:2]
    p = np.clip(uv*[width, -height]+[-.5, height-.5], [0, 0], [width-1, height-1])
    a = np.floor(p).astype(int)
    b = np.minimum(a+1, [width-1, height-1])
    f = p-a
    color = np.zeros((len(uv), image.shape[2]))
    for x, y, weight in [(a[:, 0], a[:, 1], (1-f[:, 0])*(1-f[:, 1])),
                         (b[:, 0], a[:, 1], f[:, 0]*(1-f[:, 1])),
                         (a[:, 0], b[:, 1], (1-f[:, 0])*f[:, 1]),
                         (b[:, 0], b[:, 1], f[:, 0]*f[:, 1])]:
        if forbidden is not None:
            require(not np.any(forbidden[y, x] & (weight > 1e-10)), "SOURCE_FILTER_CONFLICT",
                    "Bilinear source footprint reaches another protected surface.")
        color += image[y, x]*weight[:, None]
    return np.clip(np.rint(color), 0, 255).astype(np.uint8)


def transfer(source, target, protected, image, *, settings=None, plane=None, atlas_complete=False):
    """Transfer one explicitly chosen region to another. Never selects artistry.

    protected must include every other region that consumes this atlas; source
    is added automatically. atlas_complete is a required completeness assertion.
    The Maya adapter constructs that scope from every evaluated scene mesh.
    """
    settings = settings or Settings()
    protected = tuple(protected)
    report = dict(schema_version=1, tool="mirror_texture_transfer", algorithm="mirrored_topology_v1",
                  status="DIAGNOSTIC", issues=[], warnings=[], verification=dict(unit_tests="NOT_RUN",
                  maya_runtime="NOT_RUN", visual_qa="NOT_REVIEWED", production="NOT_READY"))
    try:
        settings.validate()
        require(atlas_complete is True, "INCOMPLETE_ATLAS_SCOPE", "Full protection scope must be explicitly supplied.")
        for mesh in (source, target, *protected):
            mesh.validate()
        require(isinstance(image, np.ndarray) and image.dtype == np.uint8 and image.ndim == 3
                and image.shape[2] in (3, 4), "UNSUPPORTED_IMAGE", "Expected an 8-bit RGB/RGBA array.")
        height, width = image.shape[:2]
        require(width > 0 and height > 0 and width*height <= settings.max_pixels,
                "RESOURCE_LIMIT", "Image size exceeds configured pixel budget.")
        fingerprints = [m.fingerprint() for m in (source, target, *protected)]
        report["inputs"] = dict(source=source.name, target=target.name, resolution=[width, height],
                                fingerprints=fingerprints, protected_regions=len(protected), atlas_complete=True)
        # Source stacking is safe: each known surface point has explicit corner
        # UVs and only reads the existing atlas. It never requires inverse UV
        # selection or writing multiple colors to one destination texel.
        try:
            check_overlap(source.uv, budget=settings.max_uv_pairs, label="source:"+source.name)
        except Diagnostic as exc:
            if exc.issue["code"] != "OVERLAPPING_UV":
                raise
            report["warnings"].append(dict(code="SOURCE_UV_OVERLAP_READ_ONLY",
                message="Source UV stacking detected; direct corner-UV sampling is unambiguous and does not modify source pixels.",
                details=exc.issue["details"]))
        check_overlap(target.uv, budget=settings.max_uv_pairs, label="target:"+target.name)
        for mesh in (source, *protected):
            check_overlap(target.uv, mesh.uv, settings.max_uv_pairs, label="target vs "+mesh.name)
        mapped_uv, symmetry = correspondence(source, target, settings, plane)
        report["symmetry"] = symmetry
        if symmetry["geometric_normal_fallback_triangles"]:
            report["warnings"].append(dict(code="ZERO_AUTHORED_NORMALS", message="Geometric normals used to validate affected triangle pairs; mesh unchanged.",
                triangles=symmetry["geometric_normal_fallback_triangles"]))
        target_mask = uv_mask(target, width, height)
        source_mask = uv_mask(source, width, height)
        protected_mask = source_mask.copy()
        other_mask = target_mask.copy()
        for mesh in protected:
            mask = uv_mask(mesh, width, height)
            protected_mask |= mask
            other_mask |= mask
        require(not np.any(target_mask & protected_mask), "UV_TEXEL_CONFLICT",
                "Disjoint UVs share texel centers at this resolution.")
        require(target_mask.any(), "EMPTY_COVERAGE", "No target texels at this resolution.")
        output = image.copy()
        done = np.zeros((height, width), bool)
        subtexel_triangles = 0
        for uv, source_uv in zip(target.uv, mapped_uv):
            hit = raster(uv*[width, -height]+[0, height], width, height)
            if hit is None:
                subtexel_triangles += 1
                continue
            x, y, weights = hit
            if not len(x):
                subtexel_triangles += 1
                continue
            colors = sample(image, weights @ source_uv, other_mask)
            if image.shape[2] == 4:
                require(np.array_equal(colors[:, 3], image[y, x, 3]), "ALPHA_MISMATCH",
                        "Mapped source opacity differs from target; P01 preserves alpha and cannot guarantee this transfer.")
            duplicate = done[y, x]
            require(not duplicate.any() or np.max(np.abs(output[y[duplicate], x[duplicate]].astype(int)-
                    colors[duplicate].astype(int))) <= 1, "PIXEL_MAPPING_AMBIGUOUS", "UV-edge texel has conflicting colors.")
            output[y, x, :3] = colors[:, :3]
            done[y, x] = True
        require(np.array_equal(done, target_mask), "INCOMPLETE_COVERAGE", "Target texels were not fully covered.")
        guard = dilate(protected_mask, settings.padding+1)
        padding = np.zeros_like(done)
        for distance, dx, dy in sorted((dx*dx+dy*dy, dx, dy)
                for dy in range(-settings.padding, settings.padding+1)
                for dx in range(-settings.padding, settings.padding+1)
                if 0 < dx*dx+dy*dy <= settings.padding**2):
            take = shifted(done, dx, dy) & ~done & ~guard & ~padding
            y, x = np.nonzero(take)
            output[y, x, :3] = output[y-dy, x-dx, :3]
            padding |= take
        changed = np.any(output != image, axis=2)
        require(not np.any(changed & protected_mask), "PROTECTION_FAILED", "Protected surface changed.")
        require(not np.any(changed & ~(done | padding)), "PROTECTION_FAILED", "Unexpected write outside target/gutter.")
        require(fingerprints == [m.fingerprint() for m in (source, target, *protected)],
                "MESH_CHANGED", "Input snapshots changed during transfer.")
        if subtexel_triangles:
            report["warnings"].append(dict(code="SUBTEXEL_TRIANGLES", triangles=subtexel_triangles,
                message="Some UV triangles have no texel centers at this resolution; inspect filtering in visual review."))
        report.update(status="READY_FOR_REVIEW", metrics=dict(target_texels=int(done.sum()),
            covered_texels=int(done.sum()), uncovered_texels=0, changed_texels=int(changed.sum()),
            changed_surface_texels=int((changed & done).sum()), padding_texels=int(padding.sum()),
            protected_changed_texels=0, outside_scope_changed_texels=0, alpha_changed_texels=0))
        return Result(report, output, changed)
    except Diagnostic as exc:
        report["issues"].append(exc.issue)
        return Result(report)
