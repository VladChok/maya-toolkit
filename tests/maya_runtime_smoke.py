"""Run with mayapy in a disposable, isolated standalone process, NEVER via exec in a live scene.

mayapy tests/maya_runtime_smoke.py --output <new-artifact-directory>
Optional local acceptance asset: --mesh <fixture.fbx> --texture <BaseColor.png>.
No proprietary mesh, textures, absolute paths or scene files enter Git.
"""
import argparse
import json
from pathlib import Path
import sys
import time
import traceback
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"));sys.path.insert(0,str(ROOT/"tests"))
from test_mirror_texture_transfer import fixture
from maya_toolkit.mirror_texture_transfer import maya as adapter
from maya_toolkit.mirror_texture_transfer.files import sha256
from maya_toolkit.mirror_texture_transfer.geometry import Diagnostic


def create_mesh(mesh,name):
    import maya.api.OpenMaya as om
    import maya.cmds as cmds
    fn=om.MFnMesh()
    obj=fn.create([om.MPoint(*p) for p in mesh.vertices],[3]*len(mesh.triangles),mesh.triangles.ravel().tolist())
    parent=cmds.listRelatives(fn.fullPathName(),parent=True,fullPath=True)[0]
    transform=cmds.rename(parent,name)
    shape=cmds.listRelatives(transform,shapes=True,fullPath=True)[0]
    fn=om.MFnMesh(adapter._shape(shape))
    uv=mesh.uv.reshape(-1,2)
    fn.setUVs(uv[:,0].tolist(),uv[:,1].tolist(),"map1")
    fn.assignUVs([3]*len(mesh.triangles),list(range(len(uv))),"map1")
    cmds.sets(shape,edit=True,forceElement="initialShadingGroup")
    return transform


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--mesh",type=Path)
    parser.add_argument("--texture",type=Path)
    parser.add_argument("--expect-diagnostic",help="Explicit expected rejection code for a known unsafe acceptance fixture")
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    import maya.standalone
    maya.standalone.initialize(name="python")
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    checks=[]
    evidence=dict(maya_version=cmds.about(version=True),maya_api=cmds.about(apiVersion=True),
                  batch=cmds.about(batch=True),python=sys.version,numpy=np.__version__,pillow=Image.__version__,
                  checks=checks,status="FAILED",visual_qa="NOT_REVIEWED",production="NOT_READY")
    source,target,image=fixture();texture=args.output/"fixture.png";Image.fromarray(image).save(texture)

    def build():
        cmds.file(new=True,force=True)
        return create_mesh(source,"source"),create_mesh(target,"target")

    def check(name,condition,**details):
        checks.append(dict(name=name,status="PASS" if condition else "FAIL",**details))
        if not condition:
            raise AssertionError(name)

    try:
        src,dst=build();before=adapter.scene_signature()
        preview=adapter.prepare(src,dst,texture,args.output/"synthetic_preview")
        report=json.loads((preview/"Transfer_Report.json").read_text())
        check("different_uv_prepare",report["status"]=="READY_FOR_REVIEW",issues=report["issues"])
        check("scene_geometry_uv_normals_materials_selection_unchanged",before==adapter.scene_signature())
        published=adapter.publish_preview(preview,args.output/"synthetic_published",reviewed=True)
        check("publish_new_copy",published.is_file() and sha256(published)==sha256(preview/"BaseColor_Preview.png"))
        fn=om.MFnMesh(adapter._shape(dst));p=fn.getPoint(0);p.y+=.1;fn.setPoint(0,p)
        try:
            adapter.publish_preview(preview,args.output/"stale_publish",reviewed=True)
            check("stale_geometry_rejected",False)
        except Diagnostic as exc:
            check("stale_geometry_rejected",exc.issue["code"]=="SCENE_CHANGED")

        src,dst=build();fn=om.MFnMesh(adapter._shape(dst));p=fn.getPoint(0);p.y+=.1;fn.setPoint(0,p)
        preview=adapter.prepare(src,dst,texture,args.output/"asymmetric",render_views=False)
        report=json.loads((preview/"Transfer_Report.json").read_text())
        check("asymmetry_diagnostic",report["status"]=="DIAGNOSTIC" and not(preview/"BaseColor_Preview.png").exists())

        src,dst=build();fn=om.MFnMesh(adapter._shape(dst));uv=source.uv.reshape(-1,2)
        fn.setUVs(uv[:,0].tolist(),uv[:,1].tolist(),"map1")
        preview=adapter.prepare(src,dst,texture,args.output/"overlapping_uv",render_views=False)
        report=json.loads((preview/"Transfer_Report.json").read_text())
        check("uv_overlap_diagnostic",report["status"]=="DIAGNOSTIC" and "OVERLAPPING_UV" in json.dumps(report))

        src,dst=build();cmds.sets(dst,edit=True,remove="initialShadingGroup")
        preview=adapter.prepare(src,dst,texture,args.output/"missing_material",render_views=False)
        report=json.loads((preview/"Transfer_Report.json").read_text())
        check("missing_material_diagnostic",report["status"]=="DIAGNOSTIC" and "MISSING_MATERIAL" in json.dumps(report))

        src,dst=build()
        empty=cmds.sets(renderable=True,noSurfaceShader=True,empty=True,name="emptyMaterialSG")
        cmds.sets(dst,edit=True,forceElement=empty)
        preview=adapter.prepare(src,dst,texture,args.output/"empty_material_group",render_views=False)
        report=json.loads((preview/"Transfer_Report.json").read_text())
        check("unconnected_shading_group_diagnostic",report["status"]=="DIAGNOSTIC" and "MISSING_MATERIAL" in json.dumps(report))

        # Two regions in one mesh exercise face IDs and protection of the remainder.
        from maya_toolkit.mirror_texture_transfer import Mesh
        cmds.file(new=True,force=True)
        combined=Mesh("combined",np.vstack([source.vertices,target.vertices]),
                      np.vstack([source.triangles,target.triangles+len(source.vertices)]),
                      np.vstack([source.uv,target.uv]),("atlas",)*8)
        node=create_mesh(combined,"combined")
        preview=adapter.prepare(node,node,texture,args.output/"combined_regions",
                                source_faces=[0,1,2,3],target_faces=[4,5,6,7],render_views=False)
        report=json.loads((preview/"Transfer_Report.json").read_text())
        check("combined_face_regions",report["status"]=="READY_FOR_REVIEW",issues=report["issues"])

        if args.mesh and args.texture:
            mesh_hash,texture_hash=sha256(args.mesh),sha256(args.texture)
            cmds.file(new=True,force=True)
            cmds.loadPlugin("fbxmaya",quiet=True)
            cmds.file(str(args.mesh),i=True,type="FBX",namespace="MirrorFixture",executeScriptNodes=False,ignoreVersion=True)
            # FBX may retain its own namespace instead of the import namespace.
            transforms=cmds.ls(type="transform",long=True) or []
            matches=[n for n in transforms if n.rsplit("|",1)[-1].rsplit(":",1)[-1]=="squid_leg_r"]
            targets=[n for n in transforms if n.rsplit("|",1)[-1].rsplit(":",1)[-1]=="squid_leg_l"]
            check("local_asset_import",len(matches)==len(targets)==1)
            preview=adapter.prepare(matches[0],targets[0],args.texture,args.output/"local_asset_preview")
            report=json.loads((preview/"Transfer_Report.json").read_text())
            evidence["local_asset_transfer_status"]=report["status"]
            if args.expect_diagnostic:
                check("local_asset_expected_diagnostic",report["status"]=="DIAGNOSTIC" and
                      args.expect_diagnostic in json.dumps(report["issues"]) and
                      not(preview/"BaseColor_Preview.png").exists(),issues=report["issues"])
            else:
                check("local_asset_transfer",report["status"]=="READY_FOR_REVIEW",issues=report["issues"],
                      metrics=report.get("metrics"),symmetry=report.get("symmetry"))
            check("local_original_files_unchanged",mesh_hash==sha256(args.mesh) and texture_hash==sha256(args.texture))
        evidence["status"]="VERIFIED"
    except Exception:
        evidence["error"]=traceback.format_exc()
    finally:
        (args.output/"Maya_Runtime_Evidence.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
        print(json.dumps(evidence,indent=2),flush=True)
        maya.standalone.uninitialize()
    return 0 if evidence["status"]=="VERIFIED" else 1


if __name__=="__main__":
    raise SystemExit(main())
