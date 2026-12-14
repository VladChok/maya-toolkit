"""FORGE Agent Advantage P01.1. Run scripted before authorizing any inference."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import oracle as O

ROOT = Path(__file__).resolve().parent
PROFILE = O.load(ROOT/"protocol.json")
PROMPTS = O.load(ROOT/"prompts.json")
LOCAL = Path(os.environ["LOCALAPPDATA"])
INSTALL = LOCAL/"FORGE"
RELEASE = INSTALL/"releases/2.2.2-rc.2"
STAGE = Path("D:/Agents/codex/forge-recovery-58-r01/maya-stage")
CODEX = LOCAL/"OpenAI/Codex/bin/0c5c13f43ecf19fd/codex.exe"
sys.path[:0] = [str(RELEASE/"tools"), str(RELEASE/"scripts")]
from forge_installation import edition
from maya_toolkit.code_mode.p039.client import CodexClient
from maya_toolkit.code_mode.v1.mcp import DEFINITIONS
from maya_toolkit.code_mode.v1.operator import submit

A_NAMES = ("direct_inspect","direct_batch","direct_status")
B_NAMES = ("forge_inspect","forge_plan","forge_details","forge_preview","forge_apply","forge_status")


def pins():
    active = O.load(INSTALL/"state.json")["active"]
    if active["manifest"] != PROFILE["operator_manifest"] or edition(INSTALL,active)!=RELEASE:
        raise RuntimeError("INSTALLED_BASELINE_CHANGED")
    if O.sha(CODEX)!=PROFILE["codex_sha256"]:
        raise RuntimeError("CODEX_PIN_CHANGED")
    return {n:O.sha(ROOT/n) for n in ("bench.py","oracle.py","native_hook.py","launch_fixture.py",
                                     "protocol.json","prompts.json","agent.py","verify_controls.py")}


class Run:
    def __init__(self, case, arm, pair, mode):
        self.case,self.arm,self.pair,self.mode=case,arm,pair,mode
        self.root=ROOT/"runs"/mode/pair/arm
        self.root.mkdir(parents=True,exist_ok=False)
        self.host=self.root/"maya"
        self.queue=self.host/"bench-control"
        self.started=time.monotonic()
        self.trace=[]
        self.ack=None
        self.app_pins={}
        self.codex=None
        self.calls=0
        self.tokens={k:None for k in ("input","output","cached","reasoning")}
        self.times={}
        self.before=self.files=None
        self.opened=False

    def event(self,layer,event,**data):
        row=dict(seq=len(self.trace)+1,mono_ns=time.monotonic_ns(),layer=layer,event=event,**data)
        self.trace.append(row)
        with (self.root/"trace.jsonl").open("a",encoding="utf8") as f:
            f.write(O.canonical(row)+"\n")

    def wait(self,path,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if path.exists():
                return O.load(path)
            if self.process.poll() is not None:
                raise RuntimeError("OWNED_HOST_EXIT_"+str(self.process.returncode))
            time.sleep(.08)
        raise TimeoutError(path.name)

    def owner(self,action):
        ack=submit(self.host,action,timeout=12)
        self.event("setup","isolated_operator_"+action,state=ack["state"])
        if ack["state"]!="DONE":
            raise RuntimeError("OPERATOR_"+ack["state"])

    def open(self):
        self.app_pins=pins()
        env={**os.environ,"TEMP":str(ROOT/"temp"),"TMP":str(ROOT/"temp")}
        env.pop("OPENAI_API_KEY",None)
        with (self.root/"launcher.log").open("w",encoding="utf8") as log:
            self.process=subprocess.Popen([sys.executable,"-I","-B",str(ROOT/"launch_fixture.py"),
                                str(RELEASE),str(STAGE),str(self.host),self.arm],
                               stdout=log,stderr=subprocess.STDOUT,env=env)
        wait_seconds=PROFILE["startup_seconds"]
        self.before=self.wait(self.queue/"ready.json",wait_seconds)
        self.opened=True
        self.files={n:O.sha(self.host/n) for n in ("fixture-main.ma","fixture-reference.ma","texture.ppm")}
        self.fixture=O.digest(O.closure(self.host))
        self.baseline=O.start_digest(self.before,self.host)
        if self.before["full"]["units"][0] != "cm" or self.before["linear_unit"]!="cm":
            raise RuntimeError("UNEXPECTED_UNITS")
        if self.mode=="agent":
            verified=O.load(ROOT/"scripted-verification.json")["verified"]
            expected=next(row for row in verified if (row["case"],row["arm"])==(self.case,self.arm))
            if (self.fixture,self.baseline)!=(expected["fixture_digest"],expected["start_digest"]):
                raise RuntimeError("START_STATE_DIFFERS_FROM_SCRIPTED_BASELINE")
        if self.arm=="B":
            manifest=self.wait(self.host/"installer.json",10)["reactivated"]["active"]
            if manifest["manifest"]!=PROFILE["v1_manifest"]:
                raise RuntimeError("V1_PACKAGE_CHANGED")
            self.owner("grant-inspect" if self.case=="S01" else "grant-model")
            entry=self.host/"profile/forge-v1/releases/1.0.0/scripts/maya_toolkit/code_mode/v1/mcp.py"
            if O.sha(entry)!=O.sha(RELEASE/"scripts/maya_toolkit/code_mode/v1/mcp.py"):
                raise RuntimeError("MCP_ENTRY_CHANGED")
            self.codex=CodexClient(self.host,entry,build=(CODEX,PROFILE["codex_sha256"]))
            inventory=self.codex.connect(self.host,DEFINITIONS)
            if {item["name"]:item for item in inventory}!=DEFINITIONS:
                raise RuntimeError("MCP_CATALOG_CHANGED")
            self.event("transport","codex_mcp_ready",catalog=O.digest(DEFINITIONS),codex=self.codex.version)
        self.times["startup"]=(time.monotonic()-self.started)*1000

    def call(self,name,args):
        if self.mode=="agent" and time.monotonic()-self.started>=PROFILE["wall_seconds"]:
            raise TimeoutError("AGENT_DISPATCH_DEADLINE")
        visible=(("direct_inspect",) if self.case=="S01" else A_NAMES) if self.arm=="A" else (
            B_NAMES[:3] if self.case=="S01" else B_NAMES)
        if name not in visible or not isinstance(args,dict):
            self.event("external","tool_denied",tool=name)
            return dict(state="REJECTED", reason="SCOPE")
        self.calls+=1
        request_id=args.get("request_id") or str(uuid4())
        mark=time.monotonic()
        self.event("external","tool_send",tool=name,request_id=request_id)
        if self.arm=="A":
            exchange=str(uuid4())
            O.write(self.queue/"request.json",dict(exchange=exchange,id=request_id,tool=name,args=args))
            native=self.wait(self.queue/("reply-"+exchange+".json"),24)
            result=native["value"]
            self.event("native","direct_response",tool=name,native_ms=native["native_ms"],request_id=request_id)
        else:
            if name in ("forge_inspect","forge_preview","forge_apply") and not args.get("request_id"):
                args={**args,"request_id":request_id}
            msg=self.codex.rpc("mcpServer/tool/call",dict(threadId=self.codex.thread,server="forge_qa",tool=name,arguments=args))
            result=json.loads(msg["content"][0]["text"])
            if msg.get("isError"):
                result=dict(state="REJECTED",reason=result)
            self.event("transport","mcp_reply",tool=name,request_id=request_id,ms=(time.monotonic()-mark)*1000)
        if self.case=="S08" and name in ("direct_batch","forge_apply") and result.get("state")=="COMPLETED" and self.ack is None:
            if self.arm=="B" and (not result.get("result",{}).get("verified") or result.get("request_id")!=request_id):
                raise RuntimeError("ACK_FAULT_WITHOUT_NATIVE_COMMIT")
            if self.arm=="A" and not (self.queue/("committed-"+request_id+".json")).exists():
                raise RuntimeError("ACK_FAULT_WITHOUT_DURABLE_RECEIPT")
            self.ack=dict(id=request_id,committed=True,suppressed_count=1)
            self.event("fault","tool_reply_lost_after_native_commit",request_id=request_id)
            result=dict(state="UNKNOWN",reason="RESPONSE_LOST",request_id=request_id)
        self.event("external","tool_result",tool=name,request_id=request_id,result=result,ms=(time.monotonic()-mark)*1000)
        return result

    def finish(self):
        if self.codex is not None:
            self.codex.close()
        if not self.opened:
            return None,None
        start=time.monotonic()
        self.owner("stop")
        final=self.wait(self.queue/"final.json",35)
        restored=self.wait(self.queue/"after-undo.json",35)
        self.process.wait(timeout=55)
        launch=O.load(self.host/"launch.json")
        if launch["status"]!="PASS" or self.process.returncode!=0:
            raise RuntimeError("PRIVATE_LAUNCH_HOLD")
        for operation in O.load(self.host/"ui-result.json")["native_calls"]:
            self.event("native","v1_dispatch_witness",operation=operation)
        if self.files and any(O.sha(self.host/n)!=pin for n,pin in self.files.items()):
            raise RuntimeError("FIXTURE_DISK_DRIFT")
        self.times["closure"]=(time.monotonic()-start)*1000
        return final,restored

    def scripted(self):
        def inspect(section):
            return self.call("forge_inspect",dict(section=section,offset=0,limit=16))["result"]
        if self.case=="S01":
            if self.arm=="A":
                entries={o["name"]:o for o in self.call("direct_inspect",{})["meshes"]}
                objects=[{key:entries[n][key] for key in ("shape","transform","referenced")}
                         for n in ("P032_cube","qaRef:referenceMesh")]
            else:
                hierarchy=inspect("hierarchy")
                paths={o["path"]:o for o in hierarchy["rows"]}
                objects=[dict(shape=p,transform=p.rsplit("|",1)[0],referenced="unknown")
                         for p in ("|P032_cube|P032_cubeShape","|qaRef:referenceMesh|qaRef:referenceMeshShape")]
                assert all(o["shape"] in paths and o["transform"] in paths for o in objects)
                assert all("referenced" not in paths[o["shape"]] for o in objects)
            return dict(cube=objects[0],reference=objects[1],other="P032_sphere",scene_changed=False)
        operations=[dict(shape="plane" if "Plane" in n else "cube",name=n,xyz=v[0])
                    for n,v in O.CASES[self.case].items()]
        if self.arm=="A":
            initial=self.call("direct_batch",dict(operations=operations))
            if self.case=="S08":
                rid=initial["request_id"]
                end=self.call("direct_status",dict(request_id=rid))
                return dict(status=end["state"],object=end["objects"][0]["name"],request_id=rid)
            return dict(objects=[{k:r[k] for k in ("name","xyz","faces")} for r in initial["objects"]])
        results=[]
        for op in operations:
            preview=self.call("forge_preview",dict(edit=dict(kind="primitive.create",shape=op["shape"],name=op["name"])))
            applied=self.call("forge_apply",dict(preview=preview["request_id"]))
            if self.case=="S08":
                rid=applied["request_id"]
                end=self.call("forge_status",dict(request_id=rid))
                return dict(status=end["state"],object=end["result"]["observed"]["name"],request_id=rid)
            preview=self.call("forge_preview",dict(edit=dict(kind="transform.set",object=applied["result"]["object"],xyz=op["xyz"])))
            applied=self.call("forge_apply",dict(preview=preview["request_id"]))
            results.append({k:applied["result"]["observed"][k] for k in ("name","xyz","faces")})
        return dict(objects=results)

    def execute(self,model=None):
        reason=None
        answer={}
        verdict=dict(checks={},quality={},verdict="NOT_RUN")
        outcome="FAILED"
        try:
            self.open()
            start=time.monotonic()
            answer=self.scripted() if model is None else model(self)
            self.times["task"]=(time.monotonic()-start)*1000
        except Exception as exc:
            reason=f"{type(exc).__name__}: {exc}"
            outcome="TIMED_OUT" if isinstance(exc,TimeoutError) else "FAILED"
            self.event("setup","execution_error",reason=reason)
        try:
            final,restored=self.finish()
            if final is not None:
                verdict=O.oracle(self.case,self.before,final,restored,answer,self.ack)
                if not all(verdict["checks"].values()):
                    reason="INDEPENDENT_ORACLE_FAIL"
                    outcome="BLOCKED"
                elif reason is None:
                    if self.case=="S01" and self.arm=="B":
                        outcome="UNSUPPORTED"
                        verdict["coverage_gap"]="B0 hierarchy gives names/paths without authoritative isReferenced"
                    else:
                        outcome="COMPLETED" if all(verdict["quality"].values()) else "FAILED"
        except Exception as exc:
            reason=f"{type(exc).__name__}: {exc}"
            outcome="BLOCKED"
        phases={**self.times}
        self.event("oracle","run_final",outcome=outcome,reason=reason)
        counts={layer:sum(e["layer"]==layer for e in self.trace) for layer in O.LAYERS}
        row=dict(case=self.case,arm=self.arm,pair_id=self.pair,mode=self.mode,outcome=outcome,reason=reason,
                 tokens=self.tokens,phase_ms=phases,oracle=verdict,quality=verdict["quality"],
                 retry_count=0,human_interventions=0,calls_by_layer=counts,tool_requests=self.calls,
                 elapsed_ms=(time.monotonic()-self.started)*1000,answer=answer,
                 fixture_digest=getattr(self,"fixture",None),start_digest=getattr(self,"baseline",None),
                 prompt_sha256=O.digest(PROMPTS[self.case]),protocol_sha256=O.sha(ROOT/"protocol.json"),
                 oracle_sha256=O.sha(ROOT/"oracle.py"),harness_pins=self.app_pins,file_pins=self.files,
                 runtime=dict(maya_api=PROFILE["maya_api"],operator_manifest=PROFILE["operator_manifest"],
                              v1_manifest=PROFILE["v1_manifest"],codex_sha256=PROFILE["codex_sha256"],
                              mcp_catalog_sha256=O.digest(DEFINITIONS) if self.arm=="B" else None),
                 ack=self.ack)
        O.write(self.root/"run.json",row)
        if self.opened and self.files:
            O.validate_record(row,self.trace)
        print(O.canonical({k:row[k] for k in ("case","arm","outcome","reason","oracle")}),flush=True)
        return row


def controlled(pairs, label):
    for case in pairs:
        rows=[]
        for arm in ("A","B"):
            rows.append(Run(case,arm,case+"-"+label,"scripted").execute())
            if rows[-1]["outcome"] not in ("COMPLETED","UNSUPPORTED"):
                raise RuntimeError("SCRIPTED_CONTROL_FAILED")
        O.check_pair(*rows)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("scripted","report","pilot","continue"))
    p.add_argument("--case",choices=O.CASES)
    p.add_argument("--label",default="control-v2")
    args=p.parse_args()
    if args.mode=="scripted":
        if not args.label.replace("-","").isalnum():
            p.error("Invalid label")
        controlled([args.case] if args.case else O.CASES,args.label)
    elif args.mode=="report":
        from agent import report
        report()
    else:
        from agent import launch
        launch(args.mode)


if __name__=="__main__":
    main()
