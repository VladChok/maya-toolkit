"""Build (but never deploy) the companion side of the scoped local trial."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[1])]
from forge_installation import local_pilot, plain, sha
from forge_p02_pack import emit
from p044_companion_contract import config_bytes


def encode(obj):
    return (json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(output, dependencies):
    home=local_pilot().parent
    legacy=home/"MeshScout/forge-p04"
    future=home/"MeshScout/forge-p044"
    output=plain(output)
    if not output.is_relative_to(Path.home()/"Documents/Codex") or output.exists():
        raise ValueError("FRESH_WORKSPACE_ZIP_REQUIRED")
    cfg_path=plain(legacy/"operator.json")
    if sha(cfg_path)!="f125ab0a64bcd1ec1e8e2a467523e9309babc8e26bda849866434081b4007c66":
        raise ValueError("BASE_OPERATOR_CONFIG")
    cfg=json.loads(cfg_path.read_bytes())
    contract=json.loads((Path(__file__).resolve().parents[1]/"forge_live/cohort.json").read_bytes())
    files={}
    for name,pin in cfg["runtime_code"].items():
        raw=plain(Path(cfg["runtime_root"])/name).read_bytes()
        if digest(raw)!=pin:
            raise ValueError("INSTALLED_COMPANION_PIN")
        if name=="operator_host/config.py":
            raw=config_bytes(raw,contract)
        if digest(raw)!=contract["companion"][name]:
            raise ValueError("PROPOSED_COMPANION_PIN")
        files["p04/"+name]=raw
    for name,pin in contract["receiver"].items():
        if sha(Path(cfg["scripts_root"])/name)!=pin:
            raise ValueError("CURRENT_RECEIVER_PIN")
    if sha(Path(cfg["blender"]))!=contract["blender"] or sha(Path(cfg["forge_config"]))!=cfg["forge_config_sha256"]:
        raise ValueError("NATIVE_CONFIGURATION")
    dependencies=plain(dependencies)
    deps={}
    for path in dependencies.rglob("*"):
        plain(path)
        if path.is_file() and "__pycache__" not in path.parts:
            name=path.relative_to(dependencies).as_posix()
            files["deps/"+name]=path.read_bytes()
            deps[name]=digest(files["deps/"+name])
    if digest(json.dumps(deps,sort_keys=True).encode())!=contract["pillow_tree"]:
        raise ValueError("PILLOW_TREE")
    host=json.loads(Path(cfg["forge_config"]).read_bytes())
    host.update(blender_sha256=contract["blender"],dependencies=str(future/"deps"))
    files["host.json"]=encode(host)
    cfg.update(forge_config=str(future/"host.json"),forge_config_sha256=digest(files["host.json"]),
               dependencies=host["dependencies"],runtime_root=str(future/"p04"),runtime_code=contract["companion"],
               receiver_cohort=contract["name"],receiver_code=contract["receiver"],blender_sha256=contract["blender"])
    files["operator.json"]=encode(cfg)
    # Use the original entry generator, from the separately pinned runtime.
    sys.path.insert(0,str(legacy/"p04"))
    from operator_host.prepare import render
    entries=render(future/"operator.json",digest(files["operator.json"]),future/"p04",contract["companion"],
                   config_bytes=files["operator.json"])
    files["open_companion.py"]=entries["mesh_scout_forge_p04.py"]
    files["SHA256SUMS.txt"]="".join(digest(v)+"  "+n+"\n" for n,v in sorted(files.items())).encode()
    emit(output,files)
    return {"file":str(output),"sha256":sha(output),"target":str(future),"entries":len(files)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("dependencies",type=Path)
    args=parser.parse_args()
    print(json.dumps(prepare(args.output,args.dependencies)))
