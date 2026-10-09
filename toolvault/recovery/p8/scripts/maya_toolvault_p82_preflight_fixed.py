# Maya ToolVault P8.2 — read-only target collision audit
# Does not import Maya/vendor code, install, copy, or modify destination files.
import argparse, datetime, hashlib, json, os
from pathlib import Path

def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--manifest",required=True,help="P8 JSON manifest")
    ap.add_argument("--maya-dir",required=True,help="Actual userAppDir from Maya Script Editor")
    args=ap.parse_args()
    manifest=json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
    if manifest.get("schema")!="maya_toolvault_p8_source_manifest_v0.1":
        raise SystemExit("STOP: unexpected manifest schema")
    root=Path(manifest["root"])
    if str(root).lower()!=r"<LOCAL_PATH>":
        raise SystemExit("STOP: source root does not match CLEAN")
    base=Path(args.maya_dir).expanduser().resolve(strict=True)
    if not base.is_dir() or base.name.lower()!="maya":
        raise SystemExit("STOP: --maya-dir must be an existing Maya user directory")
    target=base/"2026"
    plan=[]
    for pkg in manifest["packages"]:
        name=pkg["package"]
        source=Path(pkg["source_root"])
        for f in pkg["files"]:
            rel=f["path"].replace("\\","/")
            destrel=None
            if name=="Quick Copy Paste" and rel=="Maya/idTools.py":
                destrel="scripts/idTools.py"
            elif name=="PlugIt" and rel.startswith("PlugIt/"):
                destrel="scripts/"+rel
            elif name=="ziRail":
                prefix="zi_rail_0.97/Maya2025_or_later/"
                if rel.startswith(prefix):
                    part=rel[len(prefix):]
                    if part.startswith("plug-ins/"):
                        if part in ("plug-ins/ziRail_2026.mll","plug-ins/ziWireframeViewport_2026.mll"):
                            destrel=part
                    elif part and part!="__init__.py":
                        destrel="scripts/"+part
            if destrel is None:
                continue
            src=source/Path(*rel.split("/"))
            dst=target/Path(*destrel.split("/"))
            expected=f.get("sha256")
            item={"package":name,"source":str(src),"destination":str(dst),
                  "source_manifest_sha256":expected,"manifest_hash_present":bool(expected)}
            if not src.is_file() or src.is_symlink():
                item["status"]="SOURCE_MISSING_OR_SYMLINK"
            else:
                actual=digest(src)
                item["source_actual_sha256"]=actual
                if expected and actual.lower()!=expected.lower():
                    item["status"]="SOURCE_CHANGED"
                elif any(parent.is_symlink() for parent in (dst, *dst.parents) if parent!=parent.parent):
                    item["status"]="TARGET_SYMLINK_BLOCKED"
                elif dst.is_file():
                    target_hash=digest(dst)
                    item["target_sha256"]=target_hash
                    item["status"]=("IDENTICAL" if expected else "IDENTICAL_NO_MANIFEST_HASH") if target_hash==actual else "COLLISION_DIFFERENT"
                elif dst.exists():
                    item["status"]="TARGET_NOT_FILE"
                else:
                    item["status"]="NEW" if expected else "NEW_NO_MANIFEST_HASH"
            plan.append(item)
    from collections import Counter
    counts=Counter(x["status"] for x in plan)
    duplicates=[k for k,v in Counter(x["destination"].lower() for x in plan).items() if v>1]
    report={"schema":"maya_toolvault_p82_preflight_v0.2",
            "policy":"READ_ONLY_NO_INSTALL_NO_VENDOR_EXECUTION",
            "timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "maya_user_dir_supplied":str(base),
            "maya_user_dir_verified_in_maya":False,
            "target_2026":str(target),
            "counts":dict(counts),"duplicate_destinations":duplicates,
            "files":plan,
            "notes":["--maya-dir must be copied from cmds.internalVar(userAppDir=True); not machine-verifiable by this script.",
                     "Plan is provisional, especially ziRail script layout; do not install from this report.",
                     "No file was written in CLEAN or Maya directories."]}
    out=Path(os.environ.get("TEMP",str(Path.home())))/("maya_toolvault_p82_"+datetime.datetime.now().strftime("%Y%m%d_%H%M%S")+".json")
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("P8.2:",out)
    print("Planned files:",len(plan),"Statuses:",dict(counts),"Duplicate destinations:",len(duplicates))
    print("No installation performed.")
if __name__=="__main__":
    main()
