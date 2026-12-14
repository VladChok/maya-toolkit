"""Real inspect-only bridge with synthetic tool dispatch. No model session."""
import os
from pathlib import Path
import sys
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pilot import frozen
from route import WORK,PC,O,require
from fixture import Fixture, launch_private

HOST=WORK/"bridge-read-fixed"/"B1"

if __name__=="__main__":
    for key in ("OPENAI_API_KEY","CODEX_API_KEY"):
        os.environ.pop(key,None)
    plan=frozen()
    require(HOST.resolve()==HOST and not HOST.exists(),"NO_REPEAT")
    if sys.argv[1:]==["--child"]:
        sys.exit(launch_private(HOST,"B1",plan["pins"]["B1"]["runtime"]))
    require(sys.argv[1:]==["--private-read"],"NO_MODEL")
    session=Fixture(2,plan)
    require(session.arm=="B1" and session.case=="S01","READ_SCOPE")
    session.host=HOST
    session.obs=HOST/"bench-control"
    session.launch_args=[str(Path(__file__).resolve()),"--child"]
    try:
        session.open()
        result=session.dispatch("forge_inspect",dict(request_id=str(uuid4()),section="hierarchy",offset=0,limit=16))
    finally:
        calls=session.close()
    rows={r["path"]:r["isReferenced"] for r in result["result"]["rows"]}
    require(rows["|P032_cube"] is False and rows["|qaRef:referenceMesh"] is True,"REFERENCE")
    before,final,after=[O.load(HOST/n) for n in ("ready.json","final.json","after-undo.json")]
    require(before==final==after and calls==["scene.inspect"],"STATE")
    receipt=dict(model_turns=0,grant="grant-inspect",dispatches=calls,status="PASS",
                 state=O.digest(before),row_count=len(rows),local=False,reference=True)
    PC.save(HOST.parent/"read.json",receipt)
    print(O.canonical(receipt))
