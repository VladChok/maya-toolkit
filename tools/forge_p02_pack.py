"""Build a deterministic source-bound release for the FORGE integration installer."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import zipfile

from forge_installation import ABI,PROFILE,SCOPE,PILOT,PILOT_BOOT,VERSION,check,manifest


ROOT=Path(__file__).resolve().parents[1]
TOOL_NAMES=('forge_installation','forge_p02_session','forge_p02_native','forge_p02_supervision',
            'forge_owner','forge_owner_acceptance','forge_client_builds','forge_t3','forge_t3_cases',
            'forge_t3_mcp','forge_v1_verify','forge_process_witness','code_mode_p032_ui_qa',
            'code_mode_p032a_launch','code_mode_p032b_run','code_mode_p032b_stage','code_mode_p032b_probe',
            'code_mode_p032b_site','forge_t3_observations')
PATHS=['scripts/maya_toolkit/code_mode','scripts/maya_toolkit/__init__.py','scripts/maya_toolkit/asset_paths.py',
       'tools/code_mode_vendor',*['tools/'+n+'.py' for n in TOOL_NAMES]]


def emit(out,files):
    with zipfile.ZipFile(out,'x') as z:
        for name,data in sorted(files.items()):
            entry=zipfile.ZipInfo(name,(2000,1,1,0,0,0))
            entry.create_system=3
            entry.external_attr=0o100644<<16
            z.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED)


def build(revision,version,out,*,pilot=False):
    check(VERSION.fullmatch(version),'VERSION')
    git=['git','-C',str(ROOT)]
    commit=subprocess.check_output([*git,'rev-parse','--verify',revision+'^{commit}'],text=True).strip()
    extra=['tools/forge_pilot_setup.py','tools/forge_operator.py'] if pilot else []
    if pilot and subprocess.check_output([*git,'ls-tree','--name-only',commit,'--','tools/forge_live/operator_ui.py']).strip():
        extra.extend("tools/forge_live/"+n for n in ("authority.py","client.py","windows.py","transport.py",
            "operator.py","operator_ui.py","extension.py","mcp_entry.py","cohort.json"))
    source=subprocess.check_output([*git,'archive','--format=zip',commit,'--',*PATHS,*extra])
    with zipfile.ZipFile(io.BytesIO(source)) as original:
        files={e.filename:original.read(e) for e in original.infolist() if not e.is_dir()}
    scope=PILOT if pilot else SCOPE
    meta=dict(abi=ABI,scope=scope,version=version,source=commit,profile=PROFILE,
              maya_api=20260300,transport='forge-control/1',
              files={n:hashlib.sha256(b).hexdigest() for n,b in files.items()})
    kit={}
    if pilot:
        for n in PILOT_BOOT:
            src='tools/'+n if n.endswith('.py') else n
            kit[n]=subprocess.check_output([*git,'show',commit+':'+src])
        meta['bootstrap']={n:hashlib.sha256(b).hexdigest() for n,b in kit.items()}
    spec=manifest(meta,scope)
    files['manifest.json']=(json.dumps(spec,sort_keys=True,indent=2)+'\n').encode()
    if pilot:
        payload=io.BytesIO()
        emit(payload,files)
        kit['release.zip']=payload.getvalue()
        kit['GUIDE.md']=subprocess.check_output([*git,'show',commit+':docs/architecture/forge/P03-OPERATOR.md'])
        kit['kit.json']=json.dumps(dict(version=version,source=commit,files={
            n:hashlib.sha256(b).hexdigest() for n,b in kit.items()}),sort_keys=True,indent=2).encode()
    emit(out,kit if pilot else files)
    return dict(file=str(out),version=version,source=commit,files=len(files)-1,
                sha256=hashlib.sha256(out.read_bytes()).hexdigest())


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('revision')
    p.add_argument('version')
    p.add_argument('output',type=Path)
    p.add_argument('--pilot',action='store_true')
    a=p.parse_args()
    print(json.dumps(build(a.revision,a.version,a.output,pilot=a.pilot)))
