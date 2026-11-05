"""Diagnostic projections in the inspector's private standalone scene. Never saves a Maya scene."""
import colorsys
import json
from pathlib import Path
import shutil
import numpy as np
from PIL import Image, ImageDraw
from ..agent_inspector import policy
from ..mirror_texture_transfer import maya
from ..mirror_texture_transfer.files import sha256, read_bound_json
from .inventory import collect, pair_evidence
from .presets import cameras, MODES, profile

SIZE = 512


def _shader(cmds, kind="surfaceShader", color=None):
    node = cmds.shadingNode(kind, asShader=True)
    if color is not None:
        cmds.setAttr(node+(".color" if kind=="lambert" else ".outColor"), *color)
    return node


def _texture(cmds, path):
    shader = _shader(cmds)
    tex = cmds.shadingNode("file", asTexture=True)
    cmds.setAttr(tex+".fileTextureName", str(path), type="string")
    cmds.setAttr(tex+".colorSpace", "Raw", type="string")
    cmds.setAttr(tex+".filterType", 0)
    cmds.connectAttr(tex+".outColor", shader+".outColor")
    return shader


def _normals(cmds):
    shader = _shader(cmds)
    info = cmds.shadingNode("samplerInfo", asUtility=True)
    mul = cmds.shadingNode("multiplyDivide", asUtility=True)
    add = cmds.shadingNode("plusMinusAverage", asUtility=True)
    cmds.connectAttr(info+".normalCamera", mul+".input1")
    cmds.setAttr(mul+".input2", .5,.5,.5)
    cmds.connectAttr(mul+".output", add+".input3D[0]")
    cmds.setAttr(add+".input3D[1]", .5,.5,.5)
    cmds.connectAttr(add+".output3D", shader+".outColor")
    return shader


def _wire(path, geometry, cam):
    n = SIZE*2
    canvas = Image.new("RGB", (n,n), (22,26,32))
    draw = ImageDraw.Draw(canvas)
    rotation = np.array(cam["matrix"]).reshape(4,4)[:2,:3]
    for points, edges in geometry.values():
        px = (points-cam["target"]) @ rotation.T * [n/cam["width"],-n/cam["width"]] + n/2
        for a,b in edges:
            draw.line((*px[a], *px[b]), fill=(170,207,225), width=2)
    canvas.resize((SIZE,SIZE), Image.Resampling.LANCZOS).save(path)


def _review_sheet(out):
    modes = ("textured","shaded","normal","material_id","wireframe")
    from .presets import VIEWS
    scale = 196
    sheet = Image.new("RGB", (scale*len(VIEWS), (scale+19)*len(modes)), (27,32,40))
    draw = ImageDraw.Draw(sheet)
    for y, mode in enumerate(modes):
        for x, view in enumerate(VIEWS):
            with Image.open(out/(view+"_"+mode+".png")) as im:
                tile = im.convert("RGB").resize((scale,scale),Image.Resampling.LANCZOS)
            pos = x*scale, y*(scale+19)
            draw.text((pos[0]+5,pos[1]+2),view+" / "+mode,fill="white")
            sheet.paste(tile,(pos[0],pos[1]+19))
    sheet.save(out/"Contact_Sheet.png")


def capture(out, stage, args, hashes, scan, image, *, settings=None, project_material=None, sid_head=None):
    _, cmds = maya._api()
    contract = policy.select(policy.registry(), "inspect", ["VISUAL_CAPTURE_REQUEST"], {"disposable_scene":True})
    if contract is None or contract["id"] != "MAYA-028":
        raise ValueError("Missing visual capture contract")
    if settings is None:
        settings = profile(read_bound_json(args.asset_profile, hashes["asset_profile"]) if args.asset_profile else {})
    cmds.currentUnit(linear="cm")
    records, mats, geometry, members = collect(args.model.resolve().parent)
    boxes = np.array([r["bounds"] for r in records.values()])
    bounds = [boxes[:,0].min(0).tolist(),boxes[:,1].max(0).tolist()]
    up = cmds.upAxis(q=True,axis=True)
    presets = cameras(bounds, up, settings["front_axis"])
    pair_checks = pair_evidence(settings["pairs"], records, image)
    # All overrides below apply only to a disposable import. No source scene is saved.
    out.mkdir(exist_ok=False)
    workspace = stage/"render"
    workspace.mkdir()
    cmds.workspace(str(workspace),openWorkspace=True)
    cmds.workspace(fileRule=["images", str(out)])
    for name in cmds.ls(lights=True, long=True) or []:
        cmds.setAttr(name+".visibility",False)
    cmds.colorManagementPrefs(e=True, cmEnabled=False)
    cam, shape = cmds.camera(orthographic=True)
    for camera in cmds.ls(type="camera"):
        cmds.setAttr(camera+".renderable",camera==shape)
    cmds.setAttr(shape+".backgroundColor", .075,.09,.11)
    for attr, value in (("imageFormat",32),("animation",0),("enableDefaultLight",1),("jitterFinalColor",0)):
        cmds.setAttr("defaultRenderGlobals."+attr,value)
    cmds.setAttr("defaultRenderQuality.edgeAntiAliasing",3)
    cmds.setAttr("defaultRenderQuality.shadingSamples",1)
    cmds.setAttr("defaultResolution.width",SIZE)
    cmds.setAttr("defaultResolution.height",SIZE)
    cmds.setAttr("defaultResolution.deviceAspectRatio",1)
    paths = {}
    atlas = stage/"BaseColor.png" if image is not None else None
    textured = {}
    ids = {}
    material_keys = sorted({m["shader"] or "<unassigned>" for m in mats.values()})
    for group, m in sorted(mats.items()):
        idx = material_keys.index(m["shader"] or "<unassigned>")
        rgb = tuple(round(255*c) for c in colorsys.hsv_to_rgb((.09+idx*.61803398875)%1,.72,.92))
        ids[group] = _shader(cmds,color=[c/255 for c in rgb])
        m["id_rgb"] = rgb
        p = atlas or m.get("local_path")
        if project_material:
            if (atlas or len(mats)!=1 or group!=project_material["group"] or m.get("source")!="file_png"
                    or m.get("file_node")!=project_material["file"] or m.get("sha256")!=hashes.get("project_basecolor")):
                raise ValueError("HOLD_CAPTURE_NATIVE_SAMPLER")
            debug = _shader(cmds)
            cmds.connectAttr(m["file_node"]+".outColor",debug+".outColor")
            textured[group] = debug
        elif p:
            key = str(p)
            if key not in paths:
                if not atlas:
                    source = Path(p)
                    p = workspace/(m["sha256"]+".png")
                    shutil.copyfile(source,p)
                    if sha256(p)!=m["sha256"]:
                        raise ValueError("Texture changed during staging")
                paths[key] = _texture(cmds,p)
            textured[group] = paths[key]
        else:
            textured[group] = _shader(cmds,color=m.get("color",(.85,.04,.7)))
        m["capture_source"] = "bound_file_sampler" if project_material else ("explicit_atlas" if atlas else m["source"])
    shaders = {"shaded":_shader(cmds,"lambert",(.65,.65,.65)),"normal":_normals(cmds),
               "material_id":ids,"textured":textured}
    # Native Maya Software can rasterize a shared set in different member orders.
    # Keep each mesh's original face partitions fixed and switch only the shader plug.
    engines = []
    for (_, group), components in sorted(members.items()):
        engine = cmds.sets(renderable=True, noSurfaceShader=True, empty=True)
        cmds.sets(components,e=True,forceElement=engine)
        engines.append((group,engine))
    images = {}
    for mode in MODES:
        mapping = shaders.get(mode)
        if mapping is not None:
            for group, engine in engines:
                shader = mapping[group] if isinstance(mapping,dict) else mapping
                cmds.connectAttr(shader+".outColor",engine+".surfaceShader",force=True)
        for view, params in presets.items():
            stem = view+"_"+mode
            dest = out/(stem+".png")
            if mode=="wireframe":
                _wire(dest, geometry, params)
            else:
                cmds.xform(cam,ws=True,matrix=params["matrix"])
                for attr in ("orthographicWidth","nearClipPlane","farClipPlane"):
                    cmds.setAttr(shape+"."+attr,params[{"orthographicWidth":"width","nearClipPlane":"near","farClipPlane":"far"}[attr]])
                cmds.setAttr("defaultRenderGlobals.imageFilePrefix",stem,type="string")
                actual = Path(cmds.render(cam,x=SIZE,y=SIZE))
                if actual.resolve()!=dest or not actual.is_file():
                    raise ValueError("Maya did not produce "+stem)
            with Image.open(dest) as im:
                if im.size!=(SIZE,SIZE) or not any(lo<hi for lo,hi in im.convert("RGB").getextrema()):
                    raise ValueError("Empty or invalid frame "+stem)
            images[stem]=dict(path=dest.name,view=view,mode=mode,sha256=sha256(dest))
    uv = out/"UV_layout.png"
    missing_uv = getattr(args, "project_missing_uv_source", None)
    if missing_uv:
        if any(s["count"] or s["assigned_corners"] for r in records.values() for s in r["uv_sets"].values()):
            raise ValueError("HOLD_DIAGNOSTIC_SPURIOUS_UV")
    else:
        cmds.select(list(records),r=True)
        cmds.uvSnapshot(name=str(uv),xResolution=SIZE,yResolution=SIZE,fileFormat="png",
                        antiAliased=True,redColor=255,greenColor=255,blueColor=255,uMin=0,uMax=1,vMin=0,vMax=1)
        with Image.open(uv) as im:
            uv_has_lines = any(lo<hi for lo,hi in im.convert("RGB").getextrema())
            if im.size!=(SIZE,SIZE):
                raise ValueError("Invalid UV layout dimensions")
        images["UV_layout"]=dict(path=uv.name,view=None,mode="uv_layout",sha256=sha256(uv),has_lines=uv_has_lines)
    _review_sheet(out)
    for material in mats.values():
        p = material.pop("local_path",None)
        if p and sha256(Path(p))!=material["sha256"]:
            raise ValueError("Referenced material texture changed during capture")
    checks = dict(all_views=len(images)==len(presets)*len(MODES)+1,
                  images_readable=True,inputs_unchanged=all(sha256(getattr(args,k))==v for k,v in hashes.items()))
    if missing_uv:
        checks["project_camera_passes"] = len(images)==len(presets)*len(MODES)
        if not all(checks[k] for k in ("project_camera_passes","images_readable","inputs_unchanged")):
            raise ValueError("HOLD_PROJECT_CAPTURE")
    else:
        policy.verify_contract(contract,checks)
    package = dict(schema_version=1,tool_id="MAYA-028",inputs=hashes,asset_profile=settings,
                   scene=dict(maya_version=cmds.about(version=True),maya_api=cmds.about(apiVersion=True),
                              unit="cm",time=cmds.currentTime(q=True),time_unit=cmds.currentUnit(q=True,time=True),
                              up_axis=up,bounds=bounds,resolution=[SIZE,SIZE],renderer="Maya Software",color_management=False,
                              background_rgb=[.075,.09,.11],shaded_light="Maya default",normal_space="camera RGB=N*0.5+0.5",
                              jitter_final_color=False,edge_anti_aliasing=3,shading_samples=1,
                              diagnostic_shading_groups="one per mesh and source material group",
                              wireframe="all polygon edges, orthographic X-ray",uv_layout="active UV set, 0-1 tile",
                              textured="unlit RGB only, optional explicit shared atlas; unresolved bindings shown in magenta"),
                   cameras=presets,images=images,inspector=scan,meshes=records,materials=mats,pair_checks=pair_checks,
                   checks=checks,analysis_status="NOT_RUN",visual_qa="NOT_VERIFIED",production="NOT_READY")
    if project_material:
        package["project_material"] = project_material
    if sid_head:
        package["sid_head_display"] = sid_head
        package["scene"]["textured"] = "Imported shader constants; neutral vertex colors verified separately in Vertex_Color"
    if missing_uv:
        package["project_profile"] = dict(kind="project-no-uv/1", source_sha256=missing_uv,
                                          unavailable={"UV_layout":"ABSENT_IN_SOURCE_AND_MAYA"})
        package["scene"]["uv_layout"] = "unavailable: zero authored and imported UV corners"
    package["package_id"]=policy.digest(package)
    (out/"Package.json").write_text(json.dumps(package,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return dict(manifest="Visual/Package.json",package_id=package["package_id"],images=len(images),checks=checks)
