"""Pinned native handoff of a P09 single-mesh BaseColor clean scene in isolated mayapy."""
from pathlib import Path
import json
import os
import shutil
import sys
from uuid import UUID
import numpy as np

from . import shared_asset as shared
from .agent_inspector import scene_proof as proof
from .agent_inspector.policy import digest
from .mirror_texture_transfer import maya
from .mirror_texture_transfer.files import read_bound_json, read_png, sha256
from .visual_inspector.inventory import collect

SCHEMA = "normalized-clean-scene/1"
SEAL = "SCENE_HANDOFF_CONTRACT.json"
SCENE = "Normalized_Clean.mb"
PNG = "textures/BaseColor.png"
require = shared.require


def qa_host(root, manifest, *, initialized=True):
    """Operator-selected QA root. Do this before Maya startup as well as before native IO."""
    root = Path(root).resolve(strict=True)
    exe = Path(sys.executable).resolve(strict=True)
    require(exe.name.lower() == "mayapy.exe" and sha256(exe) == manifest["mayapy_sha256"]
            and sha256(exe.with_name("maya.exe")) == manifest["maya_exe_sha256"], "HOLD_MAYA_BINARY")
    require(Path(os.environ.get("MAYA_APP_DIR", "")).resolve() == root/"profile"
            and Path.cwd().resolve() == root/"workspace" and os.environ.get("MAYA_SKIP_USERSETUP_PY") == "1"
            and os.environ.get("PYTHONNOUSERSITE") == "1", "HOLD_WORKING_MAYA")
    if initialized:
        import maya.cmds as cmds
        shared.verify_qa(exe, exe, cmds.internalVar(userAppDir=True), root, batch=cmds.about(batch=True),
                         api=cmds.about(apiVersion=True), autosave=cmds.autoSave(q=True,enable=True),
                         workspace=cmds.workspace(q=True,rootDirectory=True))


def snapshot(asset_dir):
    """Full static P01 scope, including Maya shader slots per face and UV placement graph."""
    om, cmds = maya._api()
    states = proof.capture()
    meshes, mats, _, _ = collect(asset_dir)
    require(len(states) == len(meshes) == len(mats) == 1, "HOLD_MESH_OR_MATERIAL_SCOPE")
    shape_id, state = next(iter(states.items()))
    shape, node = state["shape"], state["node"]
    require(not proof.static_risks(cmds,node), "HOLD_NONSTATIC_SCENE")
    dag = maya._shape(shape)
    fn = om.MFnMesh(dag)
    groups, indices = fn.getConnectedShaders(dag.instanceNumber())
    require(len(indices) == fn.numPolygons and list(set(indices)) == [0] and len(groups) == 1,
            "HOLD_FACE_ASSIGNMENTS")
    group = om.MFnDependencyNode(groups[0]).name()
    graph = material_graph(cmds, group, mats[group])
    require(os.path.isabs(graph["texture_path"]) and Path(graph["texture_path"]).resolve() == Path(mats[group]["local_path"]),
            "HOLD_TEXTURE_PATH")
    graph.update(face_sg_uuids=[proof.uuid(cmds,group)]*len(indices), shape_uuid=shape_id, active_uv=fn.currentUVSetName())
    result = mesh_data(om, cmds, fn, state, shape_id)
    result.update(material=graph, dag=proof.surroundings(cmds))
    return json.loads(json.dumps(result, allow_nan=False))


def material_graph(cmds, group, mat):
    require(mat["source"] == "file_png" and mat["shader_type"] == "standardSurface", "HOLD_MATERIAL_BINDING")
    shader, tex = mat["shader"], mat["file_node"]
    source = lambda plug: cmds.connectionInfo(plug, sourceFromDestination=True)
    place_plug = source(tex+".uvCoord")
    place = place_plug.partition(".")[0]
    require(place and cmds.nodeType(place) == "place2dTexture" and place_plug == place+".outUV"
            and source(tex+".uvFilterSize") == place+".outUvFilterSize"
            and source(group+".surfaceShader") == shader+".outColor"
            and source(shader+".baseColor") == tex+".outColor", "HOLD_SHADER_GRAPH")
    raw = cmds.getAttr(tex+".fileTextureName")

    placement = {key:cmds.getAttr(place+"."+key) for key in
                 ("coverage","translateFrame","rotateFrame","mirrorU","mirrorV","stagger","wrapU",
                  "wrapV","repeatUV","offset","rotateUV","noiseUV")}
    graph = {role:{"name":name,"uuid":proof.uuid(cmds,name),"type":cmds.nodeType(name)}
             for role,name in (("sg",group),("shader",shader),("file",tex),("placement",place))}
    graph.update(links=[source(group+".surfaceShader"),source(shader+".baseColor"),place_plug,source(tex+".uvFilterSize")],
                 texture_path=raw, sha256=mat["sha256"], color_space=cmds.getAttr(tex+".colorSpace"),
                 placement_values=placement,
                 uv_links=sorted(cmds.uvLink(query=True,texture=tex) or []))
    return graph


def mesh_data(om, cmds, fn, state, shape_id):
    shape, node = state["shape"], state["node"]
    uv = {}
    for name in fn.getUVSetNames():
        u,v = fn.getUVs(name)
        counts,ids = fn.getAssignedUVs(name)
        uv[name] = dict(u=list(u),v=list(v),face_counts=list(counts),corner_indices=list(ids))
    counts,ids = fn.getVertices()
    normals = [list(n) for n in fn.getNormals(om.MSpace.kWorld)]
    normal_counts, normal_ids = fn.getNormalIds()
    coords = dict(shape=shape, shape_uuid=shape_id, node=node, transform_uuid=state["transform_uuid"],
                  parent_uuid=state["parent_uuid"], local_matrix=cmds.xform(node,q=True,os=True,matrix=True),
                  world_matrix=state["matrix"], trs=state["trs"], world_pivots=state["pivots"],
                  local_pivots=state["local_pivots"], bounds=state["bounds"], world_points=state["points"].tolist(),
                  local_points=state["local_points"].tolist(), up=cmds.upAxis(q=True,axis=True),
                  units=cmds.currentUnit(q=True,linear=True))
    # Normalize Maya's tuples to their JSON representation before comparing processes.
    return json.loads(json.dumps(dict(coordinates=coords, uv=uv, normals=normals,
           normal_counts=list(normal_counts), normal_ids=list(normal_ids),
           normal_locks=[fn.isNormalLocked(i) for i in range(fn.numNormals)],
           smooth_edges=[fn.isEdgeSmooth(i) for i in range(fn.numEdges)], faces=list(ids), face_counts=list(counts)),allow_nan=False))


def assert_equal(expected, actual):
    for key, value in expected.items():
        # The binary round trip also perturbs evaluated locked face normals.
        # Preserve assignments, lock bits and smoothing exactly; bound each
        # component by one binary32 epsilon at unit magnitude.
        if key == "normals":
            require(proof.delta(value,actual.get(key,[])) <= np.finfo(np.float32).eps,
                    "HOLD_SCENE_MISMATCH normals")
            continue
        if value != actual.get(key):
            differences = [k for k in value if value[k] != actual.get(key,{}).get(k)] if isinstance(value,dict) else []
            raise ValueError("HOLD_SCENE_MISMATCH "+key+" "+str(differences))
    require(expected.keys() == actual.keys(), "HOLD_MEASUREMENT_FIELDS")


def verify_receipt(fresh, base, fresh_id):
    clean = fresh["clean_maya_receipt"]
    require(fresh["job_id"] == fresh_id == fresh["transaction_journal"]["job_id"]
            and fresh["status"] == "done" and fresh["clean_status"] == "CLEAN_PASS" and fresh["clean_delivered"] is True
            and fresh["payload_sha256"] == clean["source_glb_sha256"] == base["asset_id"]
            and clean["status"] == "SOURCE_QA_PASS" and fresh["missing_assets"] == 0
            and not fresh["transaction_journal"]["outside_dependencies"]
            and clean["meshes"] == [base["geometry"]] and clean["materials"] == [base["material"]]
            and clean["root"] == base["clean_root"] and clean["resulting_bbox"] == base["maya_coordinates"]["bounds"]
            and fresh["rollback"]["status"] == "NOT_REQUIRED" and clean["old_uuid_matrix_preserved"] is True,
            "HOLD_STALE_RECEIPT")


def custody(folder, contract_sha):
    folder = Path(folder).absolute()
    seal = read_bound_json(shared.artifact(folder, SEAL),contract_sha)
    require(seal["schema"] == SCHEMA and seal["state"] == "SEALED" and
            str(UUID(seal["job_id"])) == seal["job_id"], "HOLD_INCOMPLETE_HANDOFF")
    manifest = read_bound_json(shared.artifact(folder,"PILOT_INPUT_MANIFEST.json"),seal["manifest_sha256"])
    require(manifest["job_id"] == seal["job_id"], "HOLD_JOB_ID")
    base = shared.bind(folder/"intake"/seal["job_id"],manifest["pins"])
    fresh = read_bound_json(shared.artifact(folder,"Clean_Receipt.json"),seal["fresh_receipt_sha256"])
    verify_receipt(fresh,base,seal["fresh_job_id"])
    require(seal["source_sha256"] == base["asset_id"] and
            seal["original_receipt_sha256"] == manifest["pins"]["receipt.json"], "HOLD_ORIGINAL_RECEIPT")
    require(sha256(shared.artifact(folder,SCENE)) == seal["scene_sha256"], "HOLD_MB_DIGEST")
    require(sha256(shared.artifact(folder,PNG)) == seal["texture_sha256"] == base["material"]["png_sha256"],
            "HOLD_TEXTURE_DIGEST")
    require(Path(seal["baseline"]["material"]["texture_path"]) == folder/PNG, "HOLD_PACKAGE_LOCATION")
    return seal, manifest


def export_clean(folder, manifest, receipt_path, mesh_readback, before_ids, qa_root):
    """Called after the trusted bridge returns, in a fresh QA scene owning only this job."""
    qa_host(qa_root,manifest)
    _,cmds = maya._api()
    folder = Path(folder).absolute()
    require(not (folder/SEAL).exists() and not (folder/SCENE).exists(), "HOLD_EXISTING_HANDOFF")
    job = folder/"intake"/manifest["job_id"]
    base = shared.bind(job,manifest["pins"])
    require(shared.compare(base,mesh_readback)["status"] == "MATCH", "HOLD_CLEAN_RECEIPT_READBACK")
    receipt_hash = sha256(receipt_path)
    receipt = read_bound_json(receipt_path,receipt_hash)
    verify_receipt(receipt,base,receipt_path.parent.name)
    live_ids = {proof.uuid(cmds,n) for n in cmds.ls(long=True)}
    foreign = live_ids - before_ids - set(receipt["transaction_journal"]["owned"])
    require(before_ids <= live_ids and not foreign, "HOLD_FOREIGN_NODES")
    before = snapshot(receipt_path.parent)
    material = before["material"]
    expected = base["material"]
    require(before["coordinates"]["shape"] == base["geometry"]["name"] and
            all(material[role]["name"] == expected[field].lstrip(":") for role,field in
                (("sg","sg"),("shader","shader"),("file","file"),("placement","place"))) and
            material["sha256"] == expected["png_sha256"] and material["color_space"] == expected["color_space"],
            "HOLD_GRAPH_RECEIPT")
    source_texture = Path(material["texture_path"])
    texture = folder/PNG
    texture.parent.mkdir(exist_ok=False)
    shutil.copyfile(source_texture,texture)
    require(sha256(texture) == material["sha256"], "HOLD_TEXTURE_COPY")
    read_png(texture)
    # Only the storage location changes on the job-owned file node; connections remain intact.
    cmds.setAttr(material["file"]["name"]+".fileTextureName",texture.as_posix(),type="string")
    cmds.setAttr(material["file"]["name"]+".colorSpace",material["color_space"],type="string")
    packed = snapshot(folder)
    original_path = material["texture_path"]
    material["texture_path"] = packed["material"]["texture_path"]
    require(Path(material["texture_path"]) == texture, "HOLD_TEXTURE_RELOCATION")
    assert_equal(before,packed)
    cmds.file(rename=str(folder/SCENE))
    cmds.file(save=True,type="mayaBinary")
    assert_equal(packed,snapshot(folder))
    with (folder/"Clean_Receipt.json").open("xb") as dest:
        dest.write(receipt_path.read_bytes())
    require(sha256(folder/"Clean_Receipt.json") == receipt_hash, "HOLD_CHANGED_RECEIPT")
    seal = dict(schema=SCHEMA,state="SEALED",job_id=manifest["job_id"],fresh_job_id=receipt["job_id"],
                source_sha256=base["asset_id"],original_receipt_sha256=manifest["pins"]["receipt.json"],
                manifest_sha256=sha256(folder/"PILOT_INPUT_MANIFEST.json"),fresh_receipt_sha256=receipt_hash,
                scene_sha256=sha256(folder/SCENE),texture_sha256=sha256(texture),original_texture_path=original_path,
                baseline=packed,producer_pid=os.getpid(),clean_normalization=receipt["clean_maya_receipt"]["normalization_offset_cm"])
    # Check source files again before publishing the terminal record.
    require(shared.bind(job,manifest["pins"]) == base, "HOLD_SOURCE_CHANGED")
    shared.write_new(folder/SEAL,seal)
    return sha256(folder/SEAL)


def open_verified(model, staged, checksum, qa_root):
    folder = model.parent
    require(model.name == SCENE, "HOLD_UNREGISTERED_MB")
    seal, manifest = custody(folder,checksum)
    qa_host(qa_root,manifest)
    _,cmds = maya._api()
    require(not cmds.ls(type="mesh") and not cmds.file(q=True,sceneName=True)
            and os.getpid() != seal["producer_pid"], "HOLD_FRESH_PROCESS")
    require(sha256(staged) == seal["scene_sha256"], "HOLD_STAGED_MB")
    cmds.file(str(staged),open=True,force=True,type="mayaBinary",executeScriptNodes=False,loadReferenceDepth="none")
    assert_equal(seal["baseline"],snapshot(folder))
    return {"status":"VERIFIED_THIS_PROCESS","contract_sha256":checksum,
            "scene_sha256":seal["scene_sha256"],"snapshot_sha256":digest(seal["baseline"]),"pid":os.getpid()}
