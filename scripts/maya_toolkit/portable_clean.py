"""Portable, operator-sealed P09 static Clean scenes. Never open a loose native scene."""
import json
from collections import Counter
import hashlib
import os
from pathlib import Path
import re
import shutil
import struct
from uuid import UUID

from . import clean_handoff as native, shared_asset as shared
from .agent_inspector import scene_proof as proof
from .agent_inspector.policy import digest
from .mirror_texture_transfer import maya
from .mirror_texture_transfer.files import read_bound_json, read_png, sha256
from .visual_inspector.inventory import collect

SEAL = "Portable_Contract.json"
SCENE = "Portable_Clean.mb"
SCHEMA = "mesh-scout-portable-static/1"
SOURCES = {"Source.glb": "payload.glb", "Receipt.json": "receipt.json",
           "Material.json": shared.ADAPTER+"material_manifest.json",
           "Working.glb": shared.ADAPTER+"clean_working.glb", "Converter.fbx": shared.ADAPTER+"import.fbx",
           "Weld.json": shared.ADAPTER+"mesh_scout_weld_report.json"}
TYPES = {"transform","mesh","shadingEngine","standardSurface","file","place2dTexture","materialInfo","groupId"}
require = shared.require


def image_name(checksum):
    require(isinstance(checksum,str) and re.fullmatch("[0-9a-f]{64}",checksum), "HOLD_TEXTURE_ID")
    return "textures/"+checksum+".png"


def snapshot(folder):
    om, cmds = maya._api()
    require(not cmds.file(q=True,reference=True), "HOLD_REFERENCE")
    records, materials, _, _ = collect(folder)
    graphs = {sg:native.material_graph(cmds,sg,material) for sg,material in materials.items()}
    require({g["file"]["name"] for g in graphs.values()} == set(cmds.ls(type="file") or []),
            "HOLD_UNDECLARED_FILE")
    for graph in graphs.values():
        graph.pop("texture_path")  # Location is checked at the binding boundary.
    meshes = {}
    for uid,state in proof.capture().items():
        shape = state["shape"]
        dag = maya._shape(shape)
        fn = om.MFnMesh(dag)
        groups, slots = fn.getConnectedShaders(dag.instanceNumber())
        names = [om.MFnDependencyNode(sg).name() for sg in groups]
        require(len(slots)==fn.numPolygons and all(0<=slot<len(names) for slot in slots),"HOLD_FACE_BINDING")
        data = native.mesh_data(om,cmds,fn,state,uid)
        data.update(face_groups=[graphs[names[i]]["sg"]["uuid"] for i in slots],
                    active_uv=records[shape]["active_uv_set"], color_sets=list(fn.getColorSetNames()))
        if data["color_sets"]:
            data["corner_colors"] = {name:[list(c) for c in fn.getFaceVertexColors(name)]
                                     for name in data["color_sets"]}
        meshes[uid] = data
    require(len(meshes)==len(records)>0 and graphs,"HOLD_MESH_INVENTORY")
    return json.loads(json.dumps(dict(meshes=meshes,materials=graphs,dag=proof.surroundings(cmds)),allow_nan=False))


def equivalent(before, after):
    require(before["dag"]==after["dag"] and before["materials"]==after["materials"],"HOLD_DAG_OR_MATERIAL")
    require(before["meshes"].keys()==after["meshes"].keys(),"HOLD_SHAPE_IDENTITY")
    for uid, mesh in before["meshes"].items():
        native.assert_equal(mesh,after["meshes"][uid])


def bindings(record):
    result = {}
    for graph in record["materials"].values():
        name = graph["file"]["name"]
        require(name not in result,"HOLD_AMBIGUOUS_FILE")
        result[name] = (image_name(graph["sha256"]),graph["color_space"])
    return result


def copy_checked(src,dest,checksum):
    with src.open("rb") as source, dest.open("xb") as target:
        shutil.copyfileobj(source,target)
    require(sha256(dest)==checksum,"HOLD_COPY_DIGEST")


def verify_origin(receipt, manifest, source_sha, baseline):
    clean = receipt["clean_maya_receipt"]
    require(receipt["clean_status"]=="CLEAN_PASS" and receipt["status"]=="done" and receipt["clean_delivered"] is True
            and clean["status"]=="SOURCE_QA_PASS" and receipt["missing_assets"]==0
            and receipt["job_id"]==receipt["transaction_journal"]["job_id"]
            and not receipt["transaction_journal"]["outside_dependencies"] and clean["old_uuid_matrix_preserved"] is True
            and receipt["rollback"]["status"]=="NOT_REQUIRED","HOLD_CLEAN_RECEIPT")
    require(receipt["payload_sha256"]==clean["source_glb_sha256"]==manifest["source_sha256"]==source_sha
            and manifest["format"]==shared.BRIDGE and manifest["clean_maya"]["status"]=="PASS","HOLD_PROVENANCE")
    require(len(clean["meshes"])==len(baseline["meshes"]) and {r["name"]:r["faces"] for r in clean["meshes"]}==
            {v["coordinates"]["shape"]:len(v["face_groups"]) for v in baseline["meshes"].values()},"HOLD_RECEIPT_GEOMETRY")
    require(len(clean["materials"])==len(baseline["materials"])
            and {r["sg"].lstrip(":") for r in clean["materials"]}==baseline["materials"].keys(),
            "HOLD_RECEIPT_MATERIAL_COUNT")
    for row in clean["materials"]:
        graph=baseline["materials"][row["sg"].lstrip(":")]
        require(graph["sha256"]==row["png_sha256"] and graph["color_space"]==row["color_space"]
                and all(graph[k]["name"]==row[role].lstrip(":") for k,role in
                        (("shader","shader"),("file","file"),("placement","place"))),"HOLD_RECEIPT_GRAPH")


def verify_files(folder, record):
    """Bind the sealed payload, upstream converter proof and embedded BaseColor bytes."""
    provenance = folder/"provenance"
    file_pins = record["source_files"]
    receipt = read_bound_json(provenance/"Receipt.json",file_pins["Receipt.json"])
    manifest = read_bound_json(provenance/"Material.json",file_pins["Material.json"])
    weld = read_bound_json(provenance/"Weld.json",file_pins["Weld.json"])
    clean = receipt["clean_maya_receipt"]
    source = provenance/"Source.glb"
    require(str(UUID(receipt["job_id"]))==record["job_id"]==receipt["job_id"],"HOLD_JOB_ID")
    verify_origin(receipt,manifest,file_pins["Source.glb"],record["baseline"])
    require(receipt["files"]==[dict(path="payload.glb",size=source.stat().st_size,sha256=file_pins["Source.glb"])]
            and clean["source_asset_sha256"]==weld["source_glb_sha256"]==weld["source_asset_sha256"]==file_pins["Source.glb"]
            and manifest["source"]=="payload.glb" and manifest["source_format"]==".glb"
            and manifest["generated_fbx"]=="import.fbx" and manifest["weld_report"]=="mesh_scout_weld_report.json",
            "HOLD_SOURCE_BINDING")
    require(clean["normalization_mode"]=="bottom_center_static_cm_Y_up" and weld["status"]=="PASS"
            and manifest["clean_maya"]=={k:weld[k] for k in ("status","meshes","warnings")}
            and file_pins["Working.glb"]==manifest["working_glb_sha256"]
            ==clean["working_glb_sha256"]==weld["working_glb_sha256"], "HOLD_WELD_OR_WORKING_GLB")
    # Mesh Scout may reorder meshes. Bind all topology rows as a multiset.
    keys=("vertices","faces","triangles","connected_components","boundary_edges","nonmanifold_edges","uv_shells")
    require(Counter(tuple(r[k] for k in keys) for r in clean["meshes"]) ==
            Counter(tuple(r["after"][k] for k in keys) for r in weld["meshes"]), "HOLD_WELD_MESH_BINDING")
    shared.verify_binary_fbx(provenance/"Converter.fbx")
    raw = source.read_bytes()
    size, kind = struct.unpack_from("<II",raw,12)
    require(raw[:4]==b"glTF" and kind==0x4E4F534A,"HOLD_GLB")
    gltf=json.loads(raw[20:20+size])
    binary=memoryview(raw)[28+size:]
    expected=Counter()
    for material in manifest["materials"]:
        original=gltf["materials"][material["source_material_index"]]
        tex=original["pbrMetallicRoughness"]["baseColorTexture"]["index"]
        img=gltf["images"][gltf["textures"][tex]["source"]]
        require(img["mimeType"]=="image/png" and "uri" not in img,"HOLD_EMBEDDED_PNG")
        view=gltf["bufferViews"][img["bufferView"]]
        start=view.get("byteOffset",0)
        end=start+view["byteLength"]
        require(view["buffer"]==0 and 0<=start<end<=len(binary),"HOLD_TEXTURE_VIEW")
        checksum=hashlib.sha256(binary[start:end]).hexdigest()
        image, = [i for i in manifest["images"] if i["name"]==material["textures"]["baseColor"]]
        require(image["sha256"]==checksum and image["size"]==end-start
                and image["name"]==checksum[:24]+".png","HOLD_SOURCE_PNG")
        expected[(material["name"],checksum)]+=1
    require(expected==Counter((r["source_material"],r["png_sha256"]) for r in clean["materials"]
                              if r["png_exists"] and r["color_space"]=="sRGB"),"HOLD_SOURCE_MATERIALS")


def export(folder, job, before, qa, host, source_pin):
    native.qa_host(qa,host)
    _,cmds=maya._api()
    receipt_path=shared.artifact(job,"receipt.json")
    receipt=read_bound_json(receipt_path,sha256(receipt_path))
    require(job.name==receipt["job_id"],"HOLD_JOB_ID")
    live={proof.uuid(cmds,n):cmds.nodeType(n) for n in cmds.ls(long=True)}
    new=live.keys()-before
    require(before<=live.keys() and new<=set(receipt["transaction_journal"]["owned"])
            and all(live[uid] in TYPES for uid in new),"HOLD_FOREIGN_OR_UNSUPPORTED_NODES")
    base=snapshot(job)
    manifest_path=shared.artifact(job,SOURCES["Material.json"])
    manifest=read_bound_json(manifest_path,sha256(manifest_path))
    verify_origin(receipt,manifest,source_pin,base)
    require(sha256(shared.artifact(job,"payload.glb"))==source_pin,"HOLD_SOURCE_DIGEST")
    folder.mkdir(exist_ok=False)
    (folder/"textures").mkdir()
    (folder/"provenance").mkdir()
    origins={}
    for name, original in SOURCES.items():
        path=shared.artifact(job,original)
        origins[name]=sha256(path)
        copy_checked(path,folder/"provenance"/name,origins[name])
    slots=bindings(base)
    for name,(relative,space) in slots.items():
        raw=Path(cmds.getAttr(name+".fileTextureName"))
        path=shared.artifact(job,raw.relative_to(job).as_posix())
        checksum=Path(relative).stem
        require(sha256(path)==checksum,"HOLD_TEXTURE_DIGEST")
        if not (folder/relative).exists():
            copy_checked(path,folder/relative,checksum)
            read_png(folder/relative, allow_indexed=True)
        # Store graph edges but omit physical filenames in the sealed MB. Maya
        # cannot follow an old path on open. The pinned loader restores the slots.
        cmds.setAttr(name+".fileTextureName","",type="string")
        cmds.setAttr(name+".colorSpace",space,type="string")
        require(not cmds.getAttr(name+".fileTextureName"),"HOLD_DETACH")
    cmds.file(rename=str(folder/SCENE))
    cmds.file(save=True,type="mayaBinary")
    require(all(sha256(shared.artifact(job,SOURCES[n]))==v for n,v in origins.items()),"HOLD_CHANGED_ORIGIN")
    record = dict(schema=SCHEMA,state="SEALED",producer_pid=os.getpid(),job_id=job.name,
          host={k:host[k] for k in ("mayapy_sha256","maya_exe_sha256")},scene_sha256=sha256(folder/SCENE),
          source_files=origins,baseline=base)
    verify_files(folder,record)
    shared.write_new(folder/SEAL,record)


def custody(folder,pin):
    record=read_bound_json(shared.artifact(folder,SEAL),pin)
    if record.get("schema") == "mesh-scout-preserve-verified/1":
        from . import preserve_scene
        return preserve_scene.custody(folder,pin)
    require(record["schema"]==SCHEMA and record["state"]=="SEALED","HOLD_SEAL")
    origins=record["source_files"]
    require(set(origins)==set(SOURCES),"HOLD_INCOMPLETE_PROVENANCE")
    for name,checksum in origins.items():
        require(sha256(shared.artifact(folder,"provenance/"+name))==checksum,"HOLD_PROVENANCE_DIGEST")
    verify_files(folder,record)
    require(sha256(shared.artifact(folder,SCENE))==record["scene_sha256"],"HOLD_SCENE_DIGEST")
    for relative,_ in set(bindings(record["baseline"]).values()):
        require(sha256(shared.artifact(folder,relative))==Path(relative).stem,"HOLD_TEXTURE_DIGEST")
    return record, record["host"]


def open_verified(model, staged, pin, qa):
    folder=model.parent
    record,host=custody(folder,pin)
    if record.get("schema") == "mesh-scout-preserve-verified/1":
        from . import preserve_scene
        return preserve_scene.open_verified(model,staged,pin,qa)
    native.qa_host(qa,host)
    _,cmds=maya._api()
    require(model.name==SCENE and not cmds.file(q=True,sceneName=True) and not cmds.ls(type="mesh")
            and record["producer_pid"]!=os.getpid(),"HOLD_FRESH_READER")
    require(sha256(staged)==record["scene_sha256"],"HOLD_STAGED_MB")
    cmds.file(str(staged),open=True,force=True,type="mayaBinary",executeScriptNodes=False,loadReferenceDepth="none")
    slots=bindings(record["baseline"])
    require(set(cmds.ls(type="file") or [])==set(slots) and not cmds.file(q=True,reference=True),"HOLD_FILE_INVENTORY")
    for name,(relative,space) in slots.items():
        require(not cmds.getAttr(name+".fileTextureName"),"HOLD_EMBEDDED_PATH")
        require(cmds.getAttr(name+".colorSpace")==space,"HOLD_COLOR_SPACE")
        path=shared.artifact(folder,relative)
        cmds.setAttr(name+".fileTextureName",path.as_posix(),type="string")
        cmds.setAttr(name+".colorSpace",space,type="string")
        require(Path(cmds.getAttr(name+".fileTextureName"))==path,"HOLD_TEXTURE_LOCATION")
    equivalent(record["baseline"],snapshot(folder))
    custody(folder,pin)
    return dict(status="VERIFIED_THIS_PROCESS",contract_sha256=pin,scene_sha256=record["scene_sha256"],
                snapshot_sha256=digest(record["baseline"]),pid=os.getpid())
