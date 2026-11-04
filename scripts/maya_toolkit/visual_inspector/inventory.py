"""Read provenance and material membership before changing diagnostic display in the staged scene."""
from collections import Counter
from pathlib import Path
import numpy as np
from ..mirror_texture_transfer import maya, Settings
from ..mirror_texture_transfer.geometry import correspondence, Diagnostic
from ..mirror_texture_transfer.transfer import sample
from ..mirror_texture_transfer.files import sha256


def _material(cmds, group, asset_dir):
    nodes = (cmds.listConnections(group + ".surfaceShader", s=True, d=False) or []) if group else []
    data = dict(group=group, shader=None, source="unresolved", file_node=None)
    if len(nodes) != 1:
        return data
    node = nodes[0]
    data.update(shader=node, shader_type=cmds.nodeType(node))
    for attr in ("baseColor", "color", "outColor"):
        plug = node + "." + attr
        if not cmds.objExists(plug):
            continue
        links = cmds.listConnections(plug, s=True, d=False, plugs=True) or []
        if not links:
            rgb = cmds.getAttr(plug)
            if rgb and len(rgb[0]) == 3:
                data.update(source="constant", color=list(rgb[0]))
            return data
        if len(links) != 1 or not links[0].endswith(".outColor"):
            return data
        tex = links[0].rsplit(".", 1)[0]
        if cmds.nodeType(tex) != "file":
            return data
        raw = cmds.getAttr(tex + ".fileTextureName") or ""
        data.update(file_node=tex, filename=Path(raw).name)
        if not raw or raw.startswith(("//", chr(92)*2)) or any(c in raw for c in "<>#%$"):
            return data
        path = Path(raw)
        path = path if path.is_absolute() else asset_dir/path
        if not path.is_file():
            data["source"] = "missing_file"
            return data
        if path.suffix.lower() != ".png" or cmds.getAttr(tex+".uvTilingMode") or cmds.getAttr(tex+".useFrameExtension"):
            return data
        # Only the unmodified default 0-1 placement is supported by the preview shader.
        placements = cmds.listConnections(tex+".uvCoord", s=True, d=False) or []
        if placements:
            if len(placements) != 1 or cmds.nodeType(placements[0]) != "place2dTexture":
                return data
            p = placements[0]
            for key, expected in (("repeatUV",(1,1)), ("offset",(0,0)), ("coverage",(1,1)),
                                  ("translateFrame",(0,0)), ("rotateFrame",0), ("rotateUV",0),
                                  ("mirrorU",False), ("mirrorV",False), ("stagger",False), ("noiseUV",(0,0))):
                if not np.allclose(np.asarray(cmds.getAttr(p+"."+key)).ravel(), expected):
                    return data
        data.update(source="file_png", sha256=sha256(path), local_path=str(path.resolve()))
        return data
    return data


def collect(asset_dir):
    om, cmds = maya._api()
    shapes = sorted(cmds.ls(type="mesh", long=True, noIntermediate=True) or [])
    materials, records, geometry, members = {}, {}, {}, {}
    count = 0
    for shape in cmds.ls(shapes=True,visible=True,long=True,noIntermediate=True) or []:
        if cmds.nodeType(shape) in {"nurbsSurface","subdiv","gpuCache","aiStandIn","proxyShape"}:
            raise ValueError("Unsupported renderable shape "+shape)
    for shape in shapes:
        ancestors = shape.strip("|").split("|")
        if any(not cmds.getAttr("|"+"|".join(ancestors[:i])+".visibility") for i in range(1,len(ancestors)+1)):
            continue
        if not cmds.getAttr(shape+".primaryVisibility"):
            continue
        dag = maya._shape(shape)
        fn = om.MFnMesh(dag)
        count += fn.numEdges
        if count > 500000 or len(records) >= 256:
            raise ValueError("Visible polygon budget exceeded")
        points = np.array([(p.x,p.y,p.z) for p in fn.getPoints(om.MSpace.kWorld)])
        if not len(points) or not np.isfinite(points).all():
            raise ValueError("No finite evaluated points on "+shape)
        edges = np.array([fn.getEdgeVertices(i) for i in range(fn.numEdges)], dtype=int)
        groups, indices = fn.getConnectedShaders(dag.instanceNumber())
        names = [om.MFnDependencyNode(s).name() for s in groups]
        assignment = [names[i] if 0 <= i < len(names) else "<unassigned>" for i in indices]
        for group in sorted(set(assignment)):
            if group not in materials:
                materials[group] = _material(cmds, group if group != "<unassigned>" else None, asset_dir)
            ids = [i for i, g in enumerate(assignment) if g == group]
            dest = members.setdefault(group, [])
            if len(ids) == fn.numPolygons:
                dest.append(shape)
            else:
                dest.extend(shape+".f["+str(i)+"]" for i in ids)
        sets = {}
        for uv_set in fn.getUVSetNames():
            u, v = fn.getUVs(uv_set)
            sets[uv_set] = dict(count=len(u), bounds=[min(u),min(v),max(u),max(v)] if len(u) else None,
                                assigned_corners=len(fn.getAssignedUVs(uv_set)[1]))
        bounds = [points.min(0).tolist(), points.max(0).tolist()]
        records[shape] = dict(vertices=fn.numVertices, polygons=fn.numPolygons, edges=fn.numEdges, bounds=bounds,
                              uv_sets=sets, active_uv_set=fn.currentUVSetName(), material_faces=dict(Counter(assignment)))
        geometry[shape] = (points, edges)
    if not records:
        raise ValueError("No visible polygon meshes")
    return records, materials, geometry, members


def pair_evidence(pairs, shapes, image):
    results = []
    for a, b in pairs:
        record = dict(request=[a,b], status="UNVERIFIED")
        results.append(record)
        try:
            subjects = [maya._shape(s).fullPathName() for s in (a,b)]
            if any(s not in shapes for s in subjects) or subjects[0] == subjects[1]:
                raise ValueError("Pair requires distinct visible meshes")
            record["subjects"] = subjects
            left, right = [maya.snapshot(s) for s in subjects]
            left.validate()
            right.validate()
            uv, metrics = correspondence(left, right, Settings(exact_crossing_pair=True))
            record.update(status="GEOMETRY_MATCH", geometry=metrics)
            if image is not None:
                delta = abs(sample(image,uv.mean(1)).astype(int) - sample(image,right.uv.mean(1)).astype(int))
                record["paint_samples"] = dict(method="one matched triangle centroid per triangle, RGB byte values",
                                               count=len(delta), different=int(np.count_nonzero(delta[:,:3].any(1))),
                                               max_rgb_delta=int(delta[:,:3].max()))
        except (Diagnostic, RuntimeError, ValueError) as exc:
            record["reason"] = str(exc)
    return results
