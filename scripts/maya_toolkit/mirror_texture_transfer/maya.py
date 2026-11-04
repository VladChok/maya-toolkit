"""Read-only Maya API 2.0 adapter. Call on Maya's main thread.

    from maya_toolkit.mirror_texture_transfer import maya as mirror
    preview = mirror.prepare('leftLeg', 'rightLeg', 'BaseColor.png', 'new_preview')
    # Inspect report and four views before explicitly publishing:
    mirror.publish_preview(preview, 'new_result', reviewed=True)

No assignment, save, import, UV edit, selection edit, or commandPort is used.
"""
import json
from pathlib import Path
import threading
import numpy as np
from .geometry import Diagnostic, Mesh, Settings, require
from .transfer import Result, transfer
from .files import read_png, write_preview, publish, sha256


def _api():
    require(threading.current_thread() is threading.main_thread(),"MAIN_THREAD_REQUIRED","Maya reads must run on its main thread.")
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    return om,cmds


def _shape(node):
    om,cmds=_api()
    matches=cmds.ls(node,long=True) or []
    require(len(matches)==1,"AMBIGUOUS_SELECTION","Expected one unambiguous mesh path.")
    node=matches[0]
    if cmds.nodeType(node)=="transform":
        matches=cmds.listRelatives(node,shapes=True,noIntermediate=True,fullPath=True,type="mesh") or []
        require(len(matches)==1,"AMBIGUOUS_SELECTION","Transform must have one evaluated mesh shape.")
        node=matches[0]
    require(cmds.nodeType(node)=="mesh" and not cmds.getAttr(node+".intermediateObject"),
            "INVALID_MESH","Expected an evaluated polygon mesh.")
    selection=om.MSelectionList();selection.add(node);dag=selection.getDagPath(0)
    require(not dag.isInstanced(),"UNSUPPORTED_INSTANCE","Instanced shapes need explicit per-instance UV/material coverage.")
    return dag


def snapshot(node,*,faces=None,uv_set=None):
    om,cmds=_api();dag=_shape(node);fn=om.MFnMesh(dag)
    sets=fn.getUVSetNames()
    require(len(sets)==1,"UNSUPPORTED_UV_SETS","P01 requires a single UV set per protected mesh.",mesh=dag.fullPathName())
    uv_set=uv_set or sets[0]
    require(uv_set in sets,"MISSING_UV","Requested UV set not found.")
    points=np.array([[p.x,p.y,p.z] for p in fn.getPoints(om.MSpace.kWorld)])
    shaders,assignments=fn.getConnectedShaders(dag.instanceNumber())
    materials=[]
    for shading_group in shaders:
        name=om.MFnDependencyNode(shading_group).name()
        surface=cmds.listConnections(name+".surfaceShader",source=True,destination=False) or []
        materials.append(name if len(surface)==1 else None)
    wanted=None if faces is None else set(faces)
    require(wanted is None or (wanted and all(isinstance(f,int) and 0<=f<fn.numPolygons for f in wanted)),
            "INVALID_FACES","Expected valid nonempty face indices.")
    iterator=om.MItMeshPolygon(dag);triangles=[];uvs=[];normals=[];mats=[]
    while not iterator.isDone():
        face=iterator.index()
        if wanted is not None and face not in wanted:
            iterator.next();continue
        local=list(iterator.getVertices())
        require(len(local)==len(set(local)),"INVALID_POLYGON","Repeated vertex in polygon; UV corner is ambiguous.")
        require(iterator.hasUVs(uv_set),"MISSING_UV","Face has no complete UV assignment.",face=face)
        _,ids=iterator.getTriangles(om.MSpace.kWorld)
        require(len(ids)>0 and len(ids)%3==0,"INVALID_POLYGON","Maya could not triangulate a polygon.")
        for start in range(0,len(ids),3):
            tri=list(ids[start:start+3]);triangles.append(tri)
            uvs.append([iterator.getUV(local.index(v),uv_set) for v in tri])
            normals.append([tuple(fn.getFaceVertexNormal(face,v,om.MSpace.kWorld)) for v in tri])
            index=int(assignments[face]);mats.append(materials[index] if index>=0 else None)
        iterator.next()
    require(bool(triangles),"EMPTY_SELECTION","Selection has no surface triangles.")
    triangles=np.array(triangles);used=np.unique(triangles)
    remap=np.full(len(points),-1,int);remap[used]=np.arange(len(used))
    return Mesh(dag.fullPathName()+("[faces]" if faces is not None else ""),points[used],remap[triangles],np.array(uvs),tuple(mats),np.array(normals))


def scene_signature():
    """Readback proof of evaluated geometry/UV/normals/materials and scene state."""
    om,cmds=_api()
    names=sorted(cmds.ls(type="mesh",long=True,noIntermediate=True) or [])
    return dict(meshes={n:snapshot(n).fingerprint() for n in names},
                identities={n:cmds.ls(n,uuid=True)[0] for n in names},
                transforms={n:cmds.xform(cmds.listRelatives(n,parent=True,fullPath=True)[0],
                                        query=True,worldSpace=True,matrix=True) for n in names},
                time=cmds.currentTime(query=True),
                selection=cmds.ls(selection=True,long=True,flatten=True) or [],
                modified=bool(cmds.file(query=True,modified=True)),scene=cmds.file(query=True,sceneName=True))


def prepare(source,target,texture_path,preview_directory,*,source_faces=None,target_faces=None,
            uv_set=None,settings=None,plane=None,render_views=True):
    """Build an unassigned candidate; every other scene mesh is protected.

    For a combined limb mesh, pass source_faces and target_faces separately.
    Unrelated UV atlases can conservatively block P01: use an isolated asset
    scene rather than excluding unknown consumers and risking their artwork.
    """
    om,cmds=_api();before_state=None
    require(not Path(preview_directory).exists(),"OUTPUT_EXISTS","Preview directory must be new; existing files are never overwritten.")
    source_faces=None if source_faces is None else tuple(source_faces)
    target_faces=None if target_faces is None else tuple(target_faces)
    context=dict(texture_path=str(Path(texture_path).resolve()),maya_version=cmds.about(version=True),
                 maya_api=cmds.about(apiVersion=True),python_version=__import__("sys").version)
    try:
        before_state=scene_signature()
        source_path=_shape(source).fullPathName();target_path=_shape(target).fullPathName()
        require(source_path!=target_path or (source_faces is not None and target_faces is not None
                and not(set(source_faces)&set(target_faces))),"OVERLAPPING_SELECTION","Same mesh needs disjoint explicit face regions.")
        src=snapshot(source_path,faces=source_faces,uv_set=uv_set)
        dst=snapshot(target_path,faces=target_faces,uv_set=uv_set)
        protected=[]
        for name in before_state["meshes"]:
            if name==target_path:
                count=om.MFnMesh(_shape(name)).numPolygons
                remaining=sorted(set(range(count))-set(range(count) if target_faces is None else target_faces))
                if remaining:
                    protected.append(snapshot(name,faces=remaining,uv_set=uv_set))
            elif name==source_path:
                if source_faces is not None:
                    count=om.MFnMesh(_shape(name)).numPolygons
                    remaining=sorted(set(range(count))-set(source_faces))
                    if remaining:
                        protected.append(snapshot(name,faces=remaining,uv_set=uv_set))
            else:
                protected.append(snapshot(name,uv_set=uv_set))
        # For one combined mesh, source is already automatically protected by
        # the core; remove it from the remaining region to avoid double reads.
        if source_path==target_path:
            protected=[]
            for name in before_state["meshes"]:
                if name!=target_path:
                    protected.append(snapshot(name,uv_set=uv_set))
                else:
                    count=om.MFnMesh(_shape(name)).numPolygons
                    remaining=sorted(set(range(count))-set(source_faces)-set(target_faces))
                    if remaining:
                        protected.append(snapshot(name,faces=remaining,uv_set=uv_set))
        image,metadata,digest=read_png(texture_path,max_pixels=(settings or Settings()).max_pixels);context["texture_sha256"]=digest
        result=transfer(src,dst,protected,image,settings=settings,plane=plane,atlas_complete=True)
        views=None
        if result.image is not None and render_views:
            from .review import comparison_views
            views=comparison_views(src,dst,protected,image,result.image,result.report["symmetry"]["normal"])
        after_state=scene_signature()
        require(before_state==after_state,"SCENE_CHANGED","Scene changed during preview; candidate discarded.")
        require(sha256(texture_path)==digest,"INPUT_CHANGED","Input texture changed during preview.")
        context.update(scene_signature=after_state,source_unchanged=True)
        result.report["verification"]["maya_runtime"]="VERIFIED_READBACK_THIS_RUN"
        return write_preview(result,preview_directory,before=image,metadata=metadata,views=views,context=context)
    except (Diagnostic,OSError,ValueError,RuntimeError,TypeError) as exc:
        issue=exc.issue if isinstance(exc,Diagnostic) else dict(code="ADAPTER_ERROR",message=str(exc),details={})
        result=Result(dict(schema_version=1,tool="mirror_texture_transfer",status="DIAGNOSTIC",issues=[issue],
            verification=dict(unit_tests="NOT_RUN",maya_runtime="NOT_VERIFIED",visual_qa="NOT_REVIEWED",production="NOT_READY")))
        return write_preview(result,preview_directory,context=context)


def publish_preview(preview_directory,destination_directory,*,reviewed=False):
    """Recheck scene AND texture before publishing a new texture file."""
    report=json.loads((Path(preview_directory)/"Transfer_Report.json").read_text(encoding="utf-8"))
    require(report.get("context",{}).get("scene_signature")==scene_signature(),
            "SCENE_CHANGED","Scene changed after preview; regenerate the candidate.")
    return publish(preview_directory,destination_directory,reviewed=reviewed)
