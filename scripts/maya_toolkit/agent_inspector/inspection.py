"""Read-only scene inventory on Maya's main thread. Severity is relative to a copy-only bake."""
from collections import Counter
from pathlib import Path
import os
import re
import numpy as np
from ..mirror_texture_transfer import maya
from ..mirror_texture_transfer.geometry import Diagnostic, overlap_pairs
from .policy import issue

DOMAINS = ("geometry", "uv", "materials_textures", "names", "pivots_transforms")


def object_issues(name, occurrences, matrix, pivots, bounds):
    found = []
    if occurrences > 1:
        found.append(issue("DUPLICATE_SHORT_NAME", "names", name, "Use the full DAG path to disambiguate.",
                           severity="review", occurrences=occurrences))
    if re.fullmatch(r"p(?:Cube|Sphere|Cylinder|Plane|Cone|Torus)\d+", name.rsplit("|",1)[-1].split(":")[-1]):
        found.append(issue("DEFAULT_OBJECT_NAME", "names", name, "Default primitive name.", severity="review"))
    linear = np.asarray(matrix, dtype=float).reshape(4,4)[:3,:3]
    determinant = float(np.linalg.det(linear))
    if not np.isfinite(determinant) or abs(determinant) < 1e-12:
        found.append(issue("SINGULAR_TRANSFORM", "pivots_transforms", name, "World transform is singular."))
    elif determinant < 0:
        found.append(issue("REFLECTED_TRANSFORM", "pivots_transforms", name, "Negative world determinant.",
                           severity="review", determinant=determinant))
    lo, hi = np.asarray(bounds, dtype=float).reshape(2,3)
    for kind, position in pivots.items():
        point = np.asarray(position, dtype=float)
        if not np.all(np.isfinite(point)):
            found.append(issue("NONFINITE_PIVOT", "pivots_transforms", name, "Pivot is nonfinite.", kind=kind))
        elif (point < lo-1e-5).any() or (point > hi+1e-5).any():
            found.append(issue("EXTERNAL_PIVOT", "pivots_transforms", name,
                               "Pivot outside world bounds; verify intended articulation.", severity="review", kind=kind))
    return found


def scan_scene(asset_dir):
    om, cmds = maya._api()
    shapes = sorted(cmds.ls(type="mesh", long=True, noIntermediate=True) or [])
    objects = sorted({s.rsplit("|",1)[0] for s in shapes})
    counts = Counter(n.rsplit("|",1)[-1] for n in objects)
    found = []
    if not shapes:
        found.append(issue("EMPTY_MODEL", "geometry", "scene", "No evaluated polygon meshes."))
    for name in objects:
        matrix = cmds.xform(name, q=True, ws=True, matrix=True)
        pivots = dict(rotate=cmds.xform(name,q=True,ws=True,rp=True), scale=cmds.xform(name,q=True,ws=True,sp=True))
        found.extend(object_issues(name, counts[name.rsplit("|",1)[-1]], matrix, pivots, cmds.exactWorldBoundingBox(name)))
    for shape in shapes:
        try:
            fn = om.MFnMesh(maya._shape(shape))
            if fn.numPolygons == 0:
                found.append(issue("EMPTY_MESH", "geometry", shape, "Mesh has no polygons."))
                continue
            edges = cmds.polyInfo(shape, nonManifoldEdges=True) or []
            if edges:
                found.append(issue("NONMANIFOLD_EDGES", "geometry", shape, "Inspect nonmanifold edges.",
                                   severity="review", count=len(edges)))
            mesh = maya.snapshot(shape)
            mesh.validate()
            # Stacks may be authored. Only the designated writable region can make this a bake blocker.
            pair = next(overlap_pairs(mesh.uv), None)
            if pair:
                found.append(issue("UV_STACK_REVIEW", "uv", shape, "Positive-area UV intersection.",
                                   severity="review", triangles=list(pair[:2]), area=float(pair[3])))
        except (Diagnostic, RuntimeError, ValueError) as exc:
            info = exc.issue if isinstance(exc, Diagnostic) else dict(code="MESH_READ_FAILED",message=str(exc),details={})
            code = info["code"]
            domain = "materials_textures" if code == "MISSING_MATERIAL" else "uv" if "UV" in code else "geometry"
            found.append(issue(code, domain, shape, info["message"], **info["details"]))
    files = sorted(cmds.ls(type="file") or [])
    for node in files:
        path = cmds.getAttr(node+".fileTextureName") or ""
        if not path or path.startswith(("//", chr(92)*2)) or any(token in path for token in ("<", ">", "#", "%")):
            found.append(issue("TEXTURE_PATH_UNRESOLVED", "materials_textures", node,
                               "File node requires an explicit local texture path.", severity="review"))
        else:
            resolved = Path(os.path.expandvars(path))
            if not resolved.is_absolute():
                resolved = asset_dir/resolved
            if not resolved.is_file():
                found.append(issue("MISSING_TEXTURE_FILE", "materials_textures", node,
                                   "File node references a missing image.", severity="review", filename=resolved.name))
    return dict(meshes=len(shapes), objects=len(objects), file_nodes=len(files),
                domains=list(DOMAINS), issues=found)
