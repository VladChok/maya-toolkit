"""Export reproducible source and allowlisted, sanitized V1 evidence for independent review."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import zipfile

from forge_v1_verify import ROOT, verify_run
from maya_toolkit.code_mode.p032a.privacy import sanitize

FILES = ('launch.json','pre-gui.json','runtime.json','listeners.json','peer-observations.json','p04-port.json',
         'installer.json','request-audit.jsonl','ui-events.jsonl','ui-result.json','wire-checks.json',
         'workflow-result.json','workflow-steps.json','preservation-before.json','preservation-after.json',
         'modeling-after.json','rollback-before.json','rollback-after.json','dispatch-crash.json',
         'client-intent.json','before-process-death.json','shutdown-stack.log','codex-driver.log','operator-qa.json',
         'maya.log','process.log','pre-gui/probe.log','fixture-main.ma','fixture-reference.ma')
def checksum(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(out, runs, regression):
    out.mkdir(parents=True,exist_ok=False)
    git = ['git','-c','safe.directory='+ROOT.as_posix(),'-c','core.autocrlf=false','-C',str(ROOT)]
    sha = subprocess.check_output([*git,'rev-parse','HEAD']).decode().strip()
    tree = subprocess.check_output([*git,'rev-parse','HEAD^{tree}']).decode().strip()
    subprocess.run([*git,'archive','--format=zip','--output',str(out/'source.zip'),sha],check=True)
    manifest, proofs = {}, {}
    with zipfile.ZipFile(out/'source.zip') as source:
        for run in runs:
            installed = json.loads((run/'profile/forge-v1/releases/1.0.0/manifest.json').read_bytes())
            for name,pin in installed['files'].items():
                if name.startswith('scripts/') and checksum(source.read(name)) != pin:
                    raise RuntimeError('SOURCE_ARCHIVE_PAYLOAD_MISMATCH '+name)
    with zipfile.ZipFile(out/'evidence.zip','x',zipfile.ZIP_DEFLATED) as archive:
        def include(path, name, aliases):
            raw = path.read_bytes()
            clean = sanitize(raw.decode('utf-8-sig'), aliases)
            if os.getenv('COMPUTERNAME'):
                clean = clean.replace(os.environ['COMPUTERNAME'],'<HOST>')
            data = clean.encode()
            manifest[name] = dict(raw_sha256=checksum(raw),shared_sha256=checksum(data),redacted=raw!=data)
            archive.writestr(name,data)
        aliases = [(str(ROOT),'<SOURCE>'),(str(Path.home()),'<USERPROFILE>')]
        for run in runs:
            proofs[run.name] = verify_run(run,source=ROOT)
            for name in FILES:
                path = run/name
                if path.exists():
                    include(path,run.name+'/'+name,[(str(run),'<FIXTURE>'),*aliases])
            installed = run/'profile'/'forge-v1'/'releases'/'1.0.0'/'manifest.json'
            include(installed,run.name+'/installed-manifest.json',aliases)
            for audit in run.glob('plan-audit-*'):
                for path in audit.rglob('*'):
                    if path.is_file():
                        include(path,run.name+'/'+path.relative_to(run).as_posix(),[(str(run),'<FIXTURE>'),*aliases])
        include(regression,'windows-local-unittest.log',aliases)
        archive.writestr('manifest.json',json.dumps(manifest,indent=2))
        archive.writestr('verification.json',json.dumps(dict(source=sha,tree=tree,runs=proofs),indent=2))
    with zipfile.ZipFile(out/'evidence.zip') as archive:
        if archive.testzip() or any(checksum(archive.read(n))!=v['shared_sha256'] for n,v in manifest.items()):
            raise RuntimeError('ARCHIVE_DRIFT')
    receipt = dict(source=sha,tree=tree,runs=proofs,files={n:checksum((out/n).read_bytes()) for n in
                                                        ('source.zip','evidence.zip')})
    (out/'verified.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8')
    print(json.dumps(dict(source=sha,files=receipt['files'])))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('regression',type=Path)
    p.add_argument('runs',type=Path,nargs='+')
    args = p.parse_args()
    pack(args.out.resolve(),[p.resolve() for p in args.runs],args.regression.resolve())
