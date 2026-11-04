"""PNG-only preview and opt-in publishing. Never overwrites existing files."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
from .geometry import Diagnostic, require


def sha256(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()


def read_png(path, *, max_pixels=4_194_304):
    import numpy as np
    from PIL import Image
    path=Path(path)
    before=sha256(path)
    with path.open("rb") as stream:
        header=stream.read(26)
    require(header[:8]==b"\x89PNG\r\n\x1a\n" and len(header)==26 and header[24]==8,
            "UNSUPPORTED_IMAGE", "Only 8-bit PNG is supported; no silent bit-depth conversion.")
    width,height=struct.unpack(">II",header[16:24])
    require(0 < width*height <= max_pixels,"RESOURCE_LIMIT","PNG exceeds pixel budget before decoding.")
    with Image.open(path) as image:
        require(image.mode in ("RGB","RGBA"), "UNSUPPORTED_IMAGE", "Expected RGB/RGBA PNG.")
        pixels=np.array(image)
        metadata={k:image.info[k] for k in ("icc_profile","dpi") if k in image.info}
        if "gamma" in image.info or "srgb" in image.info:
            from PIL.PngImagePlugin import PngInfo
            info=PngInfo()
            if "gamma" in image.info:
                info.add(b"gAMA",struct.pack(">I",round(image.info["gamma"]*100000)))
            if "srgb" in image.info:
                info.add(b"sRGB",bytes([image.info["srgb"]]))
            metadata["pnginfo"]=info
    require(sha256(path)==before,"INPUT_CHANGED","Input texture changed during read.")
    return pixels,metadata,before


def write_preview(result,directory,*,before=None,metadata=None,views=None,context=None):
    """A diagnostic run writes only its JSON report. directory must be new."""
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=False)
    report=dict(result.report)
    report["context"]=context or {}
    artifacts={}
    if result.image is not None:
        from PIL import Image,ImageDraw
        Image.fromarray(result.image).save(directory/"BaseColor_Preview.png",**(metadata or {}))
        Image.fromarray((result.changed_mask*255).astype("uint8")).save(directory/"Changed_Mask.png")
        if before is not None:
            h,w=before.shape[:2]
            panel=Image.new("RGB",(2*w,h+30),(22,26,33));draw=ImageDraw.Draw(panel)
            draw.text((10,8),"BEFORE",fill="white");draw.text((w+10,8),"CANDIDATE - REVIEW REQUIRED",fill="white")
            panel.paste(Image.fromarray(before).convert("RGB"),(0,30))
            panel.paste(Image.fromarray(result.image).convert("RGB"),(w,30))
            panel.save(directory/"Atlas_Comparison.png")
        if views:
            for name,image in views.items():
                require(name==Path(name).name and name.endswith(".png"),"INVALID_ARTIFACT","Invalid review artifact name.")
                image.save(directory/name)
        artifacts={p.name:sha256(p) for p in directory.iterdir() if p.is_file()}
    report["artifacts"]=artifacts
    (directory/"Transfer_Report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding="utf-8")
    return directory


def publish(preview_directory,destination_directory,*,reviewed=False):
    """Publish files to a NEW directory after explicit review; no Maya assignment.

    Call maya.publish_preview inside Maya to also reject changed scene snapshots.
    File-only callers are responsible for checking current geometry externally.
    """
    require(reviewed is True,"REVIEW_REQUIRED","Review candidate and diagnostics before publishing.")
    preview=Path(preview_directory);destination=Path(destination_directory)
    report=json.loads((preview/"Transfer_Report.json").read_text(encoding="utf-8"))
    require(report.get("status")=="READY_FOR_REVIEW" and not report.get("issues"),
            "DIAGNOSTIC_ONLY","A diagnostic result cannot be published.")
    require(report.get("artifacts",{}).get("BaseColor_Preview.png"),"MISSING_ARTIFACT","No texture candidate.")
    for name,digest in report["artifacts"].items():
        require(name==Path(name).name,"INVALID_ARTIFACT","Artifact paths must be local filenames.")
        require(sha256(preview/name)==digest,"PREVIEW_CHANGED","Preview artifact changed after analysis.",artifact=name)
    context=report.get("context",{})
    if context.get("texture_path"):
        require(sha256(context["texture_path"])==context["texture_sha256"],"INPUT_CHANGED","Input texture changed after preview.")
    if context.get("snapshot_path"):
        require(sha256(context["snapshot_path"])==context["snapshot_sha256"],"INPUT_CHANGED","Geometry snapshot changed after preview.")
    destination.mkdir(parents=True,exist_ok=False)
    created=[]
    try:
        # Exclusive opens protect even hard links and pre-existing destinations.
        for source,name in [(preview/"BaseColor_Preview.png","BaseColor_Mirrored.png"),
                            (preview/"Transfer_Report.json","Transfer_Report.json")]:
            with source.open("rb") as src,(destination/name).open("xb") as dst:
                created.append(destination/name)
                shutil.copyfileobj(src,dst)
        require(sha256(destination/"BaseColor_Mirrored.png")==report["artifacts"]["BaseColor_Preview.png"],
                "PUBLISH_FAILED","Published texture checksum mismatch.")
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        try:
            destination.rmdir()
        except OSError:
            pass
        raise
    return destination/"BaseColor_Mirrored.png"
