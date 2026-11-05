"""Offline adapter boundary. Provider output is untrusted data and cannot execute a fix."""
import json
import re
from pathlib import Path
from typing import Protocol
from PIL import Image
from ..agent_inspector.policy import digest
from ..mirror_texture_transfer.files import sha256
from .presets import MODES, VIEWS

KINDS = ("paint_asymmetry", "missing_paint", "missing_texture", "missing_material", "uv_artifact", "shading_anomaly", "other")


class MultimodalAdapter(Protocol):
    def observe(self, manifest: dict, images: dict) -> dict:
        """Receive validated metadata and local PNG paths. Return package_id and hypotheses."""


def open_package(folder, *, project_diagnostic=False):
    folder = Path(folder).resolve()
    package = json.loads((folder/"Package.json").read_text(encoding="utf-8"))
    if package.get("tool_id") != "MAYA-028" or package.get("schema_version") != 1:
        raise ValueError("Unsupported package")
    if package.get("package_id") != digest({k:v for k,v in package.items() if k!="package_id"}):
        raise ValueError("Package digest mismatch")
    expected = {view+"_"+mode:(view,mode) for view in VIEWS for mode in MODES}
    scope = package.get("project_profile")
    if scope is None:
        expected["UV_layout"] = (None,"uv_layout")
    elif not (project_diagnostic and set(scope)=={"kind","source_sha256","unavailable"}
              and scope["kind"]=="project-no-uv/1" and re.fullmatch("[0-9a-f]{64}",scope["source_sha256"])
              and scope["unavailable"]=={"UV_layout":"ABSENT_IN_SOURCE_AND_MAYA"}
              and package["meshes"] and all(s["count"]==s["assigned_corners"]==0 for r in package["meshes"].values()
                                            for s in r["uv_sets"].values())
              and package["checks"]["all_views"] is False and package["checks"]["project_camera_passes"] is True
              and not (folder/"UV_layout.png").exists()):
        raise ValueError("Unsupported or inconsistent diagnostic UV scope")
    if set(package["images"]) != set(expected) or set(package["cameras"]) != set(VIEWS):
        raise ValueError("Incomplete capture package")
    images = {}
    for key,(view,mode) in expected.items():
        frame = package["images"][key]
        if (frame["view"],frame["mode"],frame["path"]) != (view,mode,key+".png"):
            raise ValueError("Unrecognized view or path")
        path = (folder/frame["path"]).resolve()
        if path.parent!=folder or sha256(path)!=frame["sha256"]:
            raise ValueError("Image digest or location mismatch")
        with Image.open(path) as im:
            if im.format!="PNG" or im.size!=(512,512) or list(im.size)!=package["scene"]["resolution"]:
                raise ValueError("Unexpected diagnostic image format or dimensions")
            im.verify()
        images[key] = path
    return package, images


def _strings(values, allowed, maximum):
    return (isinstance(values,list) and 0<len(values)<=maximum and
            all(isinstance(v,str) and v in allowed for v in values) and len(set(values))==len(values))


def match(package, observations):
    if not isinstance(observations, dict) or set(observations)!={"package_id","hypotheses"} or observations["package_id"]!=package["package_id"]:
        raise ValueError("Observations belong to another capture or contain unsupported fields")
    items = observations["hypotheses"]
    if not isinstance(items,list) or len(items)>64:
        raise ValueError("Invalid hypothesis list")
    issues = []
    for item in items:
        if not isinstance(item,dict) or set(item)!={"kind","hypothesis","subjects","images"}:
            raise ValueError("Invalid observation fields")
        kind = item["kind"]
        subjects = item["subjects"]
        refs = item["images"]
        if (kind not in KINDS or not isinstance(item["hypothesis"],str) or not item["hypothesis"].strip() or len(item["hypothesis"])>1200
                or not _strings(subjects,package["meshes"],8) or not _strings(refs,package["images"],12)):
            raise ValueError("Unrecognized subject, image, kind or empty hypothesis")
        meshes = {s:package["meshes"][s] for s in subjects}
        mats = {m:package["materials"][m] for rec in meshes.values() for m in rec["material_faces"]}
        file_nodes = {m["file_node"] for m in mats.values() if m.get("file_node")}
        owners = {s.rsplit("|",1)[0] for s in subjects}
        findings = [f for f in package["inspector"]["issues"] if f["subject"] in set(subjects)|owners|file_nodes]
        pairs = [p for p in package["pair_checks"] if set(p.get("subjects",[]))==set(subjects)]
        allowed_modes = {"paint_asymmetry":{"textured"}, "missing_paint":{"textured"}, "missing_texture":{"textured"}, "missing_material":{"textured","material_id"},
                         "uv_artifact":{"textured"}, "shading_anomaly":{"shaded","normal"}}.get(kind,set(MODES))
        views = {package["images"][r]["view"] for r in refs if package["images"][r]["mode"] in allowed_modes}
        notes = []
        supported = False
        if len(views)<2:
            notes.append("Fewer than two distinct relevant camera directions")
        elif kind=="paint_asymmetry":
            if package["asset_profile"]["symmetry_intent"]!="expected_match":
                notes.append("Artist intent does not establish that the surfaces should match")
            elif len(pairs)==1 and pairs[0]["status"]=="GEOMETRY_MATCH" and pairs[0].get("paint_samples",{}).get("different",0)>0:
                supported = True
                notes.append("Matched surface samples differ in RGB; side attribution and artistic cause require review")
            else:
                notes.append("Insufficient paired geometry and paint evidence")
        elif kind=="missing_texture" and any(m["source"]=="missing_file" and m["capture_source"]=="missing_file" and
                any(f["subject"]==m["file_node"] and f["code"]=="MISSING_TEXTURE_FILE" for f in findings) for m in mats.values()):
            supported = True
            notes.append("Inspected material has an unresolved image on the observed mesh")
        elif kind=="missing_paint":
            notes.append("Corresponding RGB values can differ even when both surfaces were painted intentionally")
        elif kind=="missing_material" and not any(m["capture_source"]=="explicit_atlas" for m in mats.values()) and any(
                f["code"]=="MISSING_MATERIAL" and f["subject"] in subjects for f in findings):
            supported = True
            notes.append("Inspector confirmed missing surface assignment")
        else:
            notes.append("Available technical findings do not establish the visual cause")
        issues.append(dict(**item,status="TECHNICALLY_SUPPORTED" if supported else "REVIEW",
                           evidence=dict(views=sorted(views),materials=mats,mesh_metadata=meshes,
                                         inspector_findings=findings,paired_surfaces=pairs,notes=notes)))
    return dict(schema_version=1,package_id=package["package_id"],issues=issues,visual_qa="NOT_VERIFIED",
                production="NOT_READY",actions=[])


def analyze(folder, adapter: MultimodalAdapter):
    package, images = open_package(folder)
    requested_id = package["package_id"]
    observations = adapter.observe(package,images)
    verified, _ = open_package(folder)
    if verified["package_id"] != requested_id:
        raise ValueError("Capture package changed during observation")
    return match(verified, observations)
