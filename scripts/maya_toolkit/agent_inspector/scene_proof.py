"""Readback of the supported static mesh scene in Maya's world coordinate system."""
import hashlib
import os
from ..asset_paths import local_file_path
import numpy as np
from ..mirror_texture_transfer import maya
from .policy import digest
from ..mirror_texture_transfer.files import sha256

TOL = 1e-5  # Absolute world units (Maya API points use cm); unit settings are gated.


def channels(cmds, node):
    return {k:list(cmds.getAttr(node+"."+k)[0]) for k in ("translate","rotate","scale")}


def pivots(cmds, node):
    return dict(rotate=cmds.xform(node,q=True,ws=True,rp=True), scale=cmds.xform(node,q=True,ws=True,sp=True))


def uuid(cmds, node):
    ids = cmds.ls(node, uuid=True) or []
    if len(ids) != 1:
        raise ValueError("Ambiguous scene identity: "+node)
    return ids[0]


def links(cmds, node):
    edges = []
    for incoming in (True,False):
        pairs = cmds.listConnections(node, s=incoming, d=not incoming, plugs=True, connections=True) or []
        for own, remote in zip(pairs[::2], pairs[1::2]):
            remote_node, attr = remote.split(".",1)
            edges.append((incoming,own.split(".",1)[1],uuid(cmds,remote_node),attr))
    return sorted(edges)


def static_risks(cmds,node):
    reasons = []
    if cmds.ls(type=("joint","skinCluster","animCurve","constraint","expression")):
        reasons.append("ANIMATION_OR_RIG_IN_SCENE")
    shape = cmds.listRelatives(node,children=True,fullPath=True) or []
    if len(shape)!=1 or cmds.nodeType(shape[0])!="mesh":
        return reasons+["NOT_A_SINGLE_LEAF_MESH"]
    if cmds.file(q=True,reference=True) or cmds.currentUnit(q=True,linear=True)!="cm":
        reasons.append("REFERENCE_OR_UNSUPPORTED_UNITS")
    scripts = set(cmds.ls(type="script") or [])-{"sceneConfigurationScriptNode","uiConfigurationScriptNode"}
    if scripts:
        reasons.append("SCENE_SCRIPT")
    lineage = [node, shape[0]]
    while "|" in lineage[0].strip("|"):  # traverse the full parent chain
        parent = lineage[0].rsplit("|",1)[0]
        lineage.insert(0,parent)
    for member in lineage:
        if (len(cmds.ls(member,allPaths=True,long=True) or [])!=1 or cmds.lockNode(member,q=True,lock=True)[0]
                or ":" in member.rsplit("|",1)[-1] or cmds.referenceQuery(member,isNodeReferenced=True)):
            reasons.append("INSTANCED_LOCKED_NAMESPACED_OR_REFERENCED")
        if set(cmds.listAttr(member,userDefined=True) or [])-{"currentUVSet"}:
            reasons.append("CUSTOM_ATTRIBUTES")
        if cmds.nodeType(member)=="transform":
            if cmds.listConnections(member,s=True,d=True):
                reasons.append("CONNECTED_TRANSFORM")
            if any(cmds.getAttr(member+"."+attr,lock=True) for attr in
                   ("tx","ty","tz","rx","ry","rz","sx","sy","sz","rotatePivot","scalePivot")):
                reasons.append("LOCKED_CHANNEL")
    if cmds.listHistory(shape[0],pruneDagObjects=True):
        reasons.append("CONSTRUCTION_OR_DEFORMATION_HISTORY")
    for inc in (True,False):
        plugs=cmds.listConnections(shape[0],s=inc,d=not inc,plugs=True,connections=True) or []
        for own,remote in zip(plugs[::2],plugs[1::2]):
            if inc or not own.split(".",1)[1].startswith("instObjGroups") or cmds.nodeType(remote.split(".",1)[0])!="shadingEngine":
                reasons.append("UNSUPPORTED_SHAPE_CONNECTION")
    return sorted(set(reasons))


def simple_trs(cmds,node):
    scale = channels(cmds,node)["scale"]
    return (node.count("|")==1 and min(scale)>0 and np.ptp(scale)<1e-10
            and np.allclose(cmds.getAttr(node+".shear")[0],0,rtol=0,atol=1e-12)
            and np.allclose(cmds.getAttr(node+".rotateAxis")[0],0,rtol=0,atol=1e-12)
            and np.allclose(np.array(cmds.getAttr(node+".offsetParentMatrix")).reshape(4,4),np.eye(4),rtol=0,atol=1e-12))


def constant_shader(cmds,node):
    shape = cmds.listRelatives(node,shapes=True,fullPath=True)[0]
    groups = cmds.listConnections(shape,type="shadingEngine") or []
    for sg in groups:
        mats=cmds.listConnections(sg+".surfaceShader",s=True,d=False) or []
        if len(mats)!=1 or cmds.nodeType(mats[0]) not in {"lambert","phong","blinn","openPBRSurface"}:
            return False
        if cmds.listConnections(mats[0],s=True,d=False) or any(cmds.listConnections(sg+"."+slot,s=True,d=False)
                    for slot in ("volumeShader","displacementShader")):
            return False
    return bool(groups) and not cmds.polyColorSet(shape,q=True,allColorSets=True)


def texture_files(cmds, asset_dir=None):
    """Only local, absolute, single-image references survive relocation provably."""
    files={}
    for node in cmds.ls(type="file") or []:
        raw=cmds.getAttr(node+".fileTextureName") or ""
        path=local_file_path(raw, asset_dir)
        if (path is None or not path.is_file()
                or cmds.getAttr(node+".uvTilingMode") or cmds.getAttr(node+".useFrameExtension")):
            raise ValueError("Unverified texture dependency on "+node)
        if not os.path.isabs(raw):
            raise ValueError("Relative texture binding cannot be preserved on relocation")
        files[node]=(raw,sha256(path))
    return files


def capture():
    om,cmds=maya._api()
    scene={}
    for shape in sorted(cmds.ls(type="mesh",long=True,noIntermediate=True) or []):
        node=shape.rsplit("|",1)[0]
        dag=maya._shape(shape)
        fn=om.MFnMesh(dag)
        mesh=maya.snapshot(shape)
        # Preserve polygon order, face-corner UV IDs and unused UV entries too.
        arrays=[np.asarray(a) for pair in (fn.getVertices(),fn.getTriangles(),fn.getUVs(),fn.getAssignedUVs()) for a in pair]
        locks=np.array([fn.isNormalLocked(i) for i in range(fn.numNormals)],dtype=bool)
        topology=digest([hashlib.sha256(a.tobytes()).hexdigest() for a in (*arrays,locks)]+list(mesh.materials))
        points=np.array([(p.x,p.y,p.z) for p in fn.getPoints(om.MSpace.kWorld)])
        local_points=np.array([(p.x,p.y,p.z) for p in fn.getPoints(om.MSpace.kObject)])
        local_pivots={k:list(cmds.getAttr(node+"."+k)[0]) for k in
                      ("rotatePivot","scalePivot","rotatePivotTranslate","scalePivotTranslate")}
        state=dict(node=node, shape=shape, transform_uuid=uuid(cmds,node),
                   parent_uuid=uuid(cmds,node.rsplit("|",1)[0]) if node.count("|")>1 else None,
                   trs=channels(cmds,node), pivots=pivots(cmds,node),
                   bounds=cmds.exactWorldBoundingBox(node), matrix=cmds.xform(node,q=True,ws=True,matrix=True),
                   topology=topology, points=points, normals=mesh.normals,local_points=local_points,
                   local_pivots=local_pivots,
                   links=digest([links(cmds,node),links(cmds,shape)]))
        scene[uuid(cmds,shape)]=state
    return scene


def surroundings(cmds):
    """Protect non-target DAG paths, group/camera transforms and playback context."""
    mesh_shapes=set(cmds.ls(type="mesh",long=True,noIntermediate=True) or [])
    owners={s.rsplit("|",1)[0] for s in mesh_shapes}
    others=sorted(set(cmds.ls(dag=True,long=True) or [])-mesh_shapes-owners)
    matrices={n:cmds.xform(n,q=True,ws=True,matrix=True) for n in others if cmds.nodeType(n)=="transform"}
    return dict(paths=others,matrices=matrices,time=cmds.currentTime(q=True),up=cmds.upAxis(q=True,axis=True),
                linear_unit=cmds.currentUnit(q=True,linear=True),angle_unit=cmds.currentUnit(q=True,angle=True))


def public(state):
    fields=("node","shape","transform_uuid","parent_uuid","trs","pivots","local_pivots","bounds","matrix","topology","links")
    data={k:state[k] for k in fields}
    data["world_points_sha256"]=hashlib.sha256(state["points"].tobytes()).hexdigest()
    return data


def changes(before,after):
    attrs={**before["trs"],**before["local_pivots"]}
    updated={**after["trs"],**after["local_pivots"]}
    ids=np.flatnonzero((before["local_points"]!=after["local_points"]).any(1))
    return dict(transform_uuid=before["transform_uuid"],path_before=before["node"],path_after=after["node"],
                renamed=before["node"]!=after["node"],
                attributes=[k for k in attrs if attrs[k]!=updated[k]],mesh=after["shape"],
                local_vertices_changed=len(ids),first_vertex_indices=ids[:32].tolist())


def delta(a,b):
    a,b=np.asarray(a),np.asarray(b)
    if a.shape!=b.shape or not a.size or not np.isfinite(a).all() or not np.isfinite(b).all():
        return float("inf")
    return float(np.max(np.abs(a-b)))


def verify(before, after, shape_id=None, operation=None):
    """Compare every evaluated mesh. Only the declared target property may differ."""
    if before.keys()!=after.keys():
        raise ValueError("Mesh inventory or identity changed")
    maximum=0.
    for key,old in before.items():
        new=after[key]
        kind=operation["tool"] if key==shape_id and operation else ""
        for field in ("topology","links","transform_uuid","parent_uuid"):
            if old[field]!=new[field]:
                raise ValueError("Changed "+field+" on "+old["node"])
        name=old["node"]
        if kind=="MAYA-027-NAME":
            name=name.rsplit("|",1)[0]+"|"+operation["value"]
        if new["node"]!=name or new["shape"]!=name+"|"+old["shape"].rsplit("|",1)[1]:
            raise ValueError("Unexpected DAG path or shape rename")
        error=max(delta(old[f],new[f]) for f in ("points","normals","bounds"))
        maximum=max(maximum,error)
        if not np.isfinite(error) or error>TOL:
            raise ValueError(f"World geometry, normals or bounds changed on {name}: {error}")
        if kind!="MAYA-027-TRS" and delta(old["matrix"],new["matrix"])>TOL:
            raise ValueError("Unexpected matrix change")
        if kind=="MAYA-027-TRS" and delta(new["matrix"],np.eye(4).ravel())>TOL:
            raise ValueError("Residual transform after normalization")
        for field,wanted in (("translate",[0]*3),("rotate",[0]*3),("scale",[1]*3)):
            expected=wanted if kind=="MAYA-027-TRS" else old["trs"][field]
            if delta(expected,new["trs"][field])>TOL:
                raise ValueError("Unexpected "+field)
        for field,value in new["pivots"].items():
            expected=operation["value"] if kind=="MAYA-027-PIVOT" else old["pivots"][field]
            if delta(expected,value)>TOL:
                raise ValueError("Unexpected world pivot on "+name)
    return maximum
