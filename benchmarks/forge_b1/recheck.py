"""Replay only the frozen P01.1 observations under the B1 oracle. No inference."""
import json
from pathlib import Path, PureWindowsPath
import sys
import tarfile

import oracle as O
from evidence import assess, require


def recheck(package):
    for line in (package/"SHA256SUMS").read_text().splitlines():
        digest, path = line.split("  ", 1)
        require(O.sha(package/path)==digest,"PACKAGE "+path)
    with tarfile.open(package/"observations.tar.xz","r:xz") as archive:
        files = {f.name:archive.extractfile(f).read() for f in archive if f.isfile()}

    class RecordedPath(PureWindowsPath):
        def read_bytes(self):
            return files[self.relative_to(origin).as_posix()]

    origin = RecordedPath("D:/Agents/codex/forge-agent-advantage-p011")
    rows = O.load(package/"harness/scripted-verification.json")["verified"]
    starts = set()
    for row in rows:
        arm = "A" if row["arm"]=="A" else "B0"
        folder = PureWindowsPath(row["raw_result"]).parent
        host = origin/folder/"maya"
        trace = [json.loads(s) for s in (package/folder.as_posix()/"trace.jsonl").read_bytes().splitlines()]
        obs = [O.load(host/"bench-control"/(k+".json")) for k in ("ready","final","after-undo")]
        starts.add((O.digest(O.closure(host)),O.start_digest(obs[0],host)))
        native = O.load(host/"ui-result.json")["native_calls"]
        result = assess(row["case"],arm,row["answer"],row["ack"],trace,obs,native)
        require(result["outcome"]==row["outcome"],"OUTCOME")
        print(row["case"],arm,result["outcome"],result["counts"]["tool_requests"],
              result["oracle"]["observed_undo"])
    require(len(rows)==6 and len(starts)==1,"BASELINE")
    print("Historical controls only",starts.pop())


if __name__=="__main__":
    recheck(Path(sys.argv[1]))
