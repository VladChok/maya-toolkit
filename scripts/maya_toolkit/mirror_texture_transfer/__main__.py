"""Portable snapshot JSON + PNG entry point, no Maya import or scene loading."""
import argparse
import json
from pathlib import Path
from . import Mesh, Plane, Settings, Result, transfer
from .geometry import Diagnostic, require
from .files import read_png, write_preview, sha256


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path,help="JSON with source, target, protected, atlas_complete")
    parser.add_argument("texture",type=Path)
    parser.add_argument("preview",type=Path,help="New preview directory")
    args=parser.parse_args()
    image=None;metadata={};context={}
    try:
        snapshot_digest=sha256(args.snapshot)
        data=json.loads(args.snapshot.read_text(encoding="utf-8"))
        require(sha256(args.snapshot)==snapshot_digest,"INPUT_CHANGED","Snapshot changed during read.")
        source,target=Mesh(**data["source"]),Mesh(**data["target"])
        protected=[Mesh(**m) for m in data["protected"]]
        settings=Settings(**data.get("settings",{}));settings.validate()
        image,metadata,digest=read_png(args.texture,max_pixels=settings.max_pixels)
        plane=Plane(**data["plane"]) if data.get("plane") else None
        result=transfer(source,target,protected,image,settings=settings,
                        plane=plane,atlas_complete=data.get("atlas_complete",False))
        require(sha256(args.snapshot)==snapshot_digest,"INPUT_CHANGED","Snapshot changed during analysis.")
        context=dict(texture_path=str(args.texture.resolve()),texture_sha256=digest,
                     snapshot_path=str(args.snapshot.resolve()),snapshot_sha256=snapshot_digest)
    except (Diagnostic,OSError,ValueError,KeyError,TypeError) as exc:
        issue=exc.issue if isinstance(exc,Diagnostic) else dict(code="INPUT_ERROR",message=str(exc))
        result=Result(dict(status="DIAGNOSTIC",issues=[issue],verification=dict(
            unit_tests="NOT_RUN",maya_runtime="NOT_RUN",visual_qa="NOT_REVIEWED",production="NOT_READY")))
    write_preview(result,args.preview,before=image,metadata=metadata,context=context)
    print(json.dumps(result.report,indent=2))
    return 0 if result.image is not None else 2


if __name__=="__main__":
    raise SystemExit(main())
