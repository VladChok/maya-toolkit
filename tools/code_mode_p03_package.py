"""Make reviewable per-stage evidence without user profiles, pairing data or vendor files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from maya_toolkit.code_mode.p032a.privacy import sanitize
from code_mode_p03_verify import check


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def package(label, candidate, output, runs):
    output.mkdir(parents=True, exist_ok=False)
    receipt = {"stage":label, "candidate":git("rev-parse",candidate+"^{commit}"),
               "tree":git("rev-parse",candidate+"^{tree}"),"production":"HOLD","runs":{}}
    pins = {}
    reads = ("launch.json","runtime.json","pre-gui.json","listeners.json","ui-events.jsonl","ui-result.json",
             "request-audit.jsonl","wire-checks.json","request-receipts.json","p04-port.json",
             "preservation-before.json","preservation-after.json","fixture-before-ui-idle.json",
             "before-reopen.json","reopen-before.json","benchmark.json","shutdown-stack.log",
             "dispatch-crash.json","client-intent.json","before-process-death.json","precrash-file-pins.json")
    with zipfile.ZipFile(output/"evidence.zip","w",zipfile.ZIP_DEFLATED) as archive:
        for run in runs:
            verified = check(run)
            (run/"independent-check.json").write_text(json.dumps(verified,indent=2))
            summary = dict(verified)
            summary.pop("changes")
            receipt["runs"][run.name] = summary
            for name in (*reads,"independent-check.json"):
                source = run/name
                if not source.exists():
                    continue
                original=source.read_bytes()
                roots=[(str(run.resolve()),"<RUN>"),(str(ROOT.resolve()),"<SOURCE>"),
                       (str(Path.home()),"<USERPROFILE>")]
                text=sanitize(original.decode("utf8"),roots)
                clean=text.encode("utf8")
                entry=run.name+"/"+name
                archive.writestr(entry,clean)
                pins[entry]=dict(original_sha256=fingerprint(original),shared_sha256=fingerprint(clean),
                                 redacted=original!=clean)
            for source in (run/"process.log",run/"maya.log",run/"pre-gui/probe.log",
                           run/"geometry-operations.json"):
                if source.is_file():
                    shared=sanitize(source.read_text(encoding="utf8",errors="replace"),
                        [(str(run.resolve()),"<RUN>"),(str(ROOT.resolve()),"<SOURCE>"),
                         (str(Path.home()),"<USERPROFILE>")])
                    computer = os.environ.get("COMPUTERNAME")
                    if computer:
                        shared=shared.replace(computer,"<HOST>")
                    entry=run.name+"/"+source.relative_to(run).as_posix()
                    clean=shared.encode("utf8")
                    archive.writestr(entry,clean)
                    original=source.read_bytes()
                    pins[entry]=dict(original_sha256=fingerprint(original),shared_sha256=fingerprint(clean),
                                     redacted=original!=clean)
        archive.writestr("manifest.json",json.dumps(pins,indent=2))
        archive.writestr("independent-results.json",json.dumps(receipt,indent=2))
    with zipfile.ZipFile(output/"evidence.zip") as archive:
        if archive.testzip() is not None or any(fingerprint(archive.read(n))!=v["shared_sha256"] for n,v in pins.items()):
            raise RuntimeError("EVIDENCE_ARCHIVE_INTEGRITY")
    subprocess.run(["git","archive","--format=zip","--output",str((output/"source.zip").resolve()),
                    receipt["candidate"]],cwd=ROOT,check=True)
    for name in ("source.zip","evidence.zip"):
        receipt[name]=fingerprint((output/name).read_bytes())
    (output/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    return receipt


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("label")
    p.add_argument("candidate")
    p.add_argument("output",type=Path)
    p.add_argument("runs",nargs="+",type=Path)
    a=p.parse_args()
    result=package(a.label,a.candidate,a.output,a.runs)
    print(json.dumps({k:v for k,v in result.items() if k!="runs"}))
