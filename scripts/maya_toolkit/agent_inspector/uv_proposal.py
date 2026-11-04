"""Bounded, read-only local UV search on the supplied base-level BaseColor."""
import numpy as np
from itertools import islice
from ..mirror_texture_transfer.geometry import overlap_pairs
from ..uv_conflict_inspector import _shells, _pixels


def _signed(uv):
    a, b = uv[:, 1]-uv[:, 0], uv[:, 2]-uv[:, 0]
    return a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]


def local_proposal(mesh, protected, image):
    def stop(reason):
        return dict(status="REFUSED", reason=reason, executable=False)

    if image is None:
        return stop("NO_BASECOLOR")
    h, w = image.shape[:2]
    if len(mesh.uv)>256 or sum(len(m.uv) for m in protected)>4096:
        return stop("LOCAL_SEARCH_BUDGET")
    conflicts = list(islice(overlap_pairs(mesh.uv),5))
    if not conflicts or len(conflicts)>4 or any(area*w*h>1 for _,_,_,area in conflicts):
        return stop("NOT_A_LOCAL_SUBTEXEL_OVERLAP")
    _, boundaries, _ = _shells(mesh)
    involved = {i for i,j,_,_ in conflicts} | {j for i,j,_,_ in conflicts}
    corners = sorted({tuple(corner) for i in involved for edge in boundaries[i] for corner in edge})
    checked = 0
    for vertex, u, v in corners:
        hit = (mesh.triangles == vertex) & (mesh.uv == [u,v]).all(2)
        if np.any((mesh.uv == [u,v]).all(2) & ~hit):
            continue
        affected = hit.any(1)
        if not all(affected[i] or affected[j] for i,j,_,_ in conflicts):
            continue
        for distance in (.25,.5,1.0):
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                proposed = mesh.uv.copy()
                proposed[hit] += [dx*distance/w,dy*distance/h]
                signed=_signed(proposed)
                if (np.any((proposed < 0) | (proposed > 1)) or np.any(np.abs(signed)<=1e-14)
                        or np.any(signed*_signed(mesh.uv)<=0)):
                    continue
                if next(overlap_pairs(proposed),None) is not None:
                    continue
                if any(next(overlap_pairs(proposed[affected], other.uv),None) is not None for other in protected):
                    continue
                checked += 1
                # The padded rectangle encloses every clamped bilinear tap of both
                # parameterizations at every point of each affected triangle.
                for old, new in zip(mesh.uv[affected],proposed[affected]):
                    pts = _pixels(np.vstack([old,new]),w,h)-.5
                    lo = np.maximum(np.floor(pts.min(0)).astype(int),0)
                    hi = np.minimum(np.ceil(pts.max(0)).astype(int),[w-1,h-1])
                    patch = image[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
                    if not np.all(patch == patch[0,0]):
                        break
                else:
                    return dict(status="CANDIDATE_FOR_REVIEW", executable=False, vertex=int(vertex),
                                before_uv=[u,v], after_uv=proposed[hit][0].tolist(),
                                triangles=np.flatnonzero(affected).tolist(), resolution=[w,h],
                                proof="Identical RGBA across both base-level bilinear footprints per affected triangle.")
    return stop("PAINT_EQUIVALENCE_UNPROVEN" if checked else "NO_SAFE_LOCAL_DISPLACEMENT")
