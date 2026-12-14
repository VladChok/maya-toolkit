"""Single authorized subscription smoke test. No fixture, Maya process or FORGE grant."""
import secrets
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from route import C, O, PC, WORK, Server, card, require
from turn import run_turn

PROMPT = ('Call forge_inspect exactly once with section hierarchy, offset 0, limit 1, '
          'request_id "8af027e2-95ce-4c8a-a723-6c6a5b9b3ac9". Return only a JSON object '
          'with keys proof and referenced, copying result.proof and result.rows[0].isReferenced. '
          'This is a simulated tool. Do not use any other tool or delegate.')


def smoke():
    receipt=dict(status="HOLD",scenario="mock-inspect",fixture=False,grants=False,metrics={},
                 prompt_sha256=O.digest(PROMPT),client=PC.P["codex_sha256"])
    nonce=secrets.token_hex(8)
    def inspect(tool,args):
        require(tool=="forge_inspect" and args==dict(section="hierarchy",offset=0,limit=1,
                request_id="8af027e2-95ce-4c8a-a723-6c6a5b9b3ac9"),"ARGUMENTS")
        return dict(state="COMPLETED",result=dict(proof=nonce,rows=[
             dict(path="|MockMesh",type="transform",isReferenced=True)]))
    s=Server()
    try:
        run=card("B1","S01")
        params=s.start(run,receipt,O.digest(C.dynamic_catalog(run)),mock=True)
        params["input"]=[dict(type="text",text=PROMPT)]
        PC.save(WORK/"mock-turn.lease",dict(attempt=1,scope="one mock inspect"))
        obj=run_turn(s,params,{"forge_inspect"},inspect,receipt["metrics"],limit=1,seconds=120)
        require(obj.get("proof")==nonce and obj.get("referenced") is True
                and len(receipt["metrics"]["tools"])==1,"MOCK_PROOF")
        receipt.update(proof_matched=True,status="PASS")
    except Exception as exc:
        receipt["reason"]=str(exc)[:70] if type(exc) is ValueError else type(exc).__name__
    finally:
        receipt["exit"]=s.close()
        PC.save(WORK/"mock-receipt.json",receipt)
        print(O.canonical(receipt))
    return receipt


if __name__=="__main__":
    require(sys.argv[1:]==["--one-authorized-mock"] and not (WORK/"mock-turn.lease").exists(),"NO_REPEAT")
    sys.exit(0 if smoke()["status"]=="PASS" else 1)
