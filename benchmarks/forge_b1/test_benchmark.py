"""Pure offline tests. No production dependencies, socket calls or Maya."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cards
import codex_replay as C
import evidence as E
import oracle as O
import responses_replay as R


def run_stub(arm="A", case="S03"):
    log = []
    return SimpleNamespace(case=case, arm=arm, started=time.monotonic(), times={}, log=log,
                           event=lambda *a, **kw: None, call=lambda t,a:log.append(t) or {"state":"COMPLETED"},
                           catalog={n:dict(description=n,inputSchema={"type":"object"}) for n in R.B_NAMES})


def transcript(n):
    for i in range(n+1):
        yield "/responses/input_tokens", {"input_tokens":100}
        item = (dict(type="function_call",name=("forge_preview","forge_apply")[i%2],
                     call_id=str(i),arguments="{}") if i < n else
                dict(type="message",content=[dict(type="output_text",text='{"ok":true}')]))
        yield "/responses", dict(output=[item],model=R.P["model"],usage=dict(input_tokens=100,output_tokens=22))


class Controls(unittest.TestCase):
    def test_final_answer_and_caps(self):
        self.assertEqual(R.unit_ceiling(), Decimal("0.3864"))
        for calls in (8, 11):
            run = run_stub("B0")
            self.assertTrue(R.Responses(transcript(calls))(run)["ok"])
            self.assertEqual(len(run.log), calls)
        with self.assertRaisesRegex(RuntimeError,"FINAL_ANSWER_RESERVED"):
            R.Responses(transcript(12))(run_stub("B0"))
        with self.assertRaisesRegex(RuntimeError,"TOKEN_BUDGET"):
            R.Responses([("/responses/input_tokens",dict(input_tokens=6999))])(run_stub())

    def test_gap_is_not_a_free_pass(self):
        q = dict(cube_identity=True,reference_identity=True,other=True,scene_changed=True,
                 cube_ownership=False,reference_ownership=False)
        v = dict(verdict="PASS",quality=q)
        a = dict(cube=dict(shape="a",transform="b",referenced="unknown"),
                 reference=dict(shape="c",transform="d",referenced="unknown"))
        facts = dict.fromkeys("abcd")
        score = lambda: O.outcome("S01","B0",a,v,facts)
        self.assertEqual(score(),"UNSUPPORTED")
        q["cube_identity"]=False
        self.assertEqual(score(),"FAILED")
        q["cube_identity"]=True
        a["cube"]["referenced"]=False
        self.assertEqual(score(),"FAILED")
        a["reference"]["referenced"]=True
        q.update(cube_ownership=True,reference_ownership=True)
        self.assertEqual(O.outcome("S01","B1",a,v,facts),"FAILED")
        facts.update(a=False,b=False,c=True,d=True)
        self.assertEqual(O.outcome("S01","B1",a,v,facts),"COMPLETED")

    def test_payload_is_exact(self):
        t, s = "|Forge_X", "|Forge_X|Forge_XShape"
        attrs = {k+axis:[v] for k,v in (("scale",1),("rotate",0)) for axis in "XYZ"}
        attrs.update({k:[0] for k in ("shearXY","shearXZ","shearYZ")})
        f = dict(meshes={s:dict(points=O.CUBE,topology=[[4]*6,O.WINDING])},attributes={t:attrs},
                 connections={t:[],s:["Forge_XShape.instObjGroups","initialShadingGroup.dagSetMembers[3]"]})
        self.assertTrue(O.primitive(f,"Forge_X",6))
        for kind in ("scale","point","connectivity","history"):
            x = deepcopy(f)
            if kind == "scale": x["attributes"][t]["scaleX"][0] = 2
            if kind == "point": x["meshes"][s]["points"][0][0] = 1
            if kind == "connectivity": x["meshes"][s]["topology"][1][0] = 2
            if kind == "history": x["connections"][s].extend(["Forge_XShape.inMesh","polyCube1.out"])
            self.assertFalse(O.primitive(x,"Forge_X",6),kind)

    def test_uuid_in_user_data_survives(self):
        uid = "f8c81d80-8a32-4c78-9f32-15e27013a284"
        d = dict(full=dict(nodes=[["|mesh","mesh",[uid]]]), note=uid)
        x = O.normalize(d,Path("root"))
        self.assertEqual(x["note"],uid)
        self.assertEqual(x["full"]["nodes"][0][2],["|mesh"])

    def test_gate_and_missing_telemetry(self):
        self.assertEqual(len(set(E.schedule(1))),9)
        self.assertIsNone(E.measure([])["approvals"])
        events = [dict(event="channel_open",channel="retry",seq=1),dict(event="retry",seq=2),
                  dict(event="tool_send",seq=3),dict(event="tool_result",seq=4)]
        m = E.measure(events,["model.apply"])
        self.assertEqual((m["retries"],m["native_dispatches"],m["tool_requests"]),(1,1,1))
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_EVIDENCE"):
            E.block(Path("."),"responses",dict.fromkeys(E.ARMS),{"passed":True})
        with self.assertRaisesRegex(ValueError,"ROUTE"):
            E.block(Path("."),"pooled",dict.fromkeys(E.ARMS),{})

    def test_same_cards_and_fault_binding(self):
        for case in ("S03","S08"):
            for arm in E.ARMS:
                edits, receipts, calls = {}, {}, []
                def send(name,args):
                    rid=args["request_id"]
                    if name.endswith("_status"):
                        return receipts[rid]
                    if name=="direct_batch":
                        objects=[dict(x,faces=6 if x["shape"]=="cube" else 1) for x in args["operations"]]
                        receipts[rid]=dict(state="COMPLETED",request_id=rid,objects=objects)
                    elif name=="forge_preview":
                        edits[rid]=args["edit"]
                        return dict(state="COMPLETED",request_id=rid,result=dict(dry_run=True,edit=edits[rid]))
                    else:
                        calls.append("model.apply")
                        e=edits[args["preview"]]
                        objs=[dict(name=n,xyz=x,faces=f) for n,(x,f,_) in O.CASES[case].items()]
                        obj=e.get("name",e.get("object"))
                        obs=objs if arm=="B1" else next(r for r in objs if r["name"]==obj)
                        receipts[rid]=dict(state="COMPLETED",request_id=rid,
                                           result=dict(verified=True,observed=obs,object=obj,
                                                       objects=[dict(observed=o) for o in objs]))
                    return receipts[rid]
                card=cards.Card(case,arm,send,receipts.__contains__)
                answer=card.run()
                n=E.measure(card.trace)["tool_requests"]
                if case=="S03":
                    self.assertEqual(n,dict(A=1,B0=8,B1=2)[arm])
                    self.assertEqual(len(answer["objects"]),2)
                else:
                    E.check_fault(card.trace,card.ack,arm,calls)
                    with self.assertRaises(ValueError):
                        E.check_fault(card.trace,dict(card.ack,id="different"),arm,calls)

    def test_subscription_isolation(self):
        run=run_stub()
        account=dict(requiresOpenaiAuth=True,account=dict(type="chatgpt"))
        models=dict(data=[dict(id=C.MODEL,hidden=False,supportedReasoningEfforts=[dict(reasoningEffort=C.EFFORT)])])
        args=[run,account,models,"client",O.digest(C.dynamic_catalog(run)),"empty"]
        with patch.object(O,"sha",return_value=R.P["codex_sha256"]):
            self.assertFalse(C.thread_params(*args)["allowProviderModelFallback"])
            with self.assertRaisesRegex(ValueError,"CATALOG_DRIFT"):
                C.thread_params(*args[:4],"bad","empty")
            account["account"]["type"]="apiKey"
            with self.assertRaisesRegex(ValueError,"CHATGPT_REQUIRED"):
                C.thread_params(*args)
        with patch.object(O,"sha",return_value="unpinned"):
            with self.assertRaisesRegex(ValueError,"CLIENT_PIN"):
                C.thread_params(*args)

    def test_asset_footprint(self):
        from modeler import layout, verify_layout
        bounds = O.load(R.ROOT/"evidence/modeler-p03.json")["bounds"]
        plan = layout(bounds)
        self.assertEqual(verify_layout(bounds, plan)["corners"], 4)
        plan["items"][0]["xyz"] = plan["items"][1]["xyz"][:]
        with self.assertRaisesRegex(ValueError, "CORNER_COVERAGE"):
            verify_layout(bounds,plan)
        plan["items"][0]["xyz"][0] = 0
        with self.assertRaisesRegex(ValueError, "FOOTPRINT_CLEARANCE"):
            verify_layout(bounds,plan)

    def test_full_gate_in_memory(self):
        # Synthetic identities over real observations exercise validation only.
        # Never save these records or authorize a live pilot from this test.
        import tarfile
        from pathlib import PureWindowsPath
        root = R.ROOT/"evidence"
        rows = O.load(root/"summary.json")["runs"]
        with tarfile.open(root/"observations.tar.xz","r:xz") as archive:
            raw = {m.name:archive.extractfile(m).read() for m in archive if m.isfile()}
        data = {}
        class Memory(PureWindowsPath):
            def resolve(self):
                return self
            absolute = resolve
            def is_file(self):
                return self.as_posix() in data
            def read_bytes(self):
                return data[self.as_posix()]

        route = "codex-chatgpt"
        bag = {}
        def put(path, raw):
            data[path.as_posix()] = raw
            bag[path.relative_to(route).as_posix()] = O.sha(path)
        def save(path, obj):
            put(path,O.canonical(obj).encode())

        pins = {arm:dict(client=R.P["codex_sha256"], catalog=O.digest(arm), runtime=O.digest(arm),
                         driver=O.digest(route),oracle=O.sha(R.ROOT/"oracle.py"),settings=O.digest("test"))
                for arm in E.ARMS}
        for ordinal, (pair,case,arm) in enumerate(E.schedule(1)):
            label = next(label for label,r in rows.items() if r["case"]==case and r["arm"]==arm
                         and r["runtime"]!=rows["s03-b1"]["runtime"]
                         and r["initial"]==rows["s03-a"]["initial"] and r["outcome"]!="ROLLBACK_VERIFIED")
            row = rows[label]
            folder = Memory(route)/pair/arm
            for f in E.FILES[2:]:
                source = ("bench-control/" if f in ("ready.json","final.json","after-undo.json") else "")+f
                payload = raw[f"{label}/maya/{source}"]
                original = PureWindowsPath("D:/Agents/codex/forge-advantage-b1-58")/label/"maya"
                for prefix in (original.as_posix(),str(original).replace("\\","\\\\")):
                    payload = payload.replace(prefix.encode(), folder.as_posix().encode())
                put(folder/f, payload)
            if case=="S08" and arm=="A":
                put(folder/"commit.json",raw[f"{label}/maya/bench-control/committed-{row['ack']['id']}.json"])
            trace = O.load(root/"traces"/(label+".json"))
            trace.append(dict(seq=len(trace)+1,event="run_final",layer="oracle",outcome=row["outcome"]))
            put(folder/"trace.jsonl",("\n".join(map(O.canonical,trace))+"\n").encode())
            save(folder/"run.json",dict(arm=arm,case=case,pair_id=pair,ordinal=ordinal,route=route,
                 model=C.MODEL,mode="agent",run_id=folder.as_posix(),protocol_sha256=O.sha(R.ROOT/"protocol.json"),
                 prompt_sha256=O.digest(R.PROMPTS[case]),pins=pins[arm],tokens=dict(input=20,output=1),
                 fixture_digest=row["fixture"],start_digest=row["initial"],answer=row["answer"],
                 ack=row["ack"],outcome=row["outcome"]))
        with patch.object(E,"Path",Memory):
            def check():
                return E.block(".",route,pins,bag)
            self.assertEqual(len(check()),9)
            key = folder/"run.json"
            entry = O.load(key)
            save(key,dict(entry,run_id="another"))
            with self.assertRaisesRegex(ValueError,"IDENTITY"):
                check()
            save(key,dict(entry,pins=dict(pins[arm],driver="0"*64)))
            with self.assertRaisesRegex(ValueError,"IDENTITY"):
                check()
            save(key,entry)
            data[(folder/"ready.json").as_posix()] += b" "
            with self.assertRaisesRegex(ValueError,"EVIDENCE_DRIFT"):
                check()

    def test_provider_drift_stops_before_turn(self):
        session = dict(model=C.MODEL, modelProvider="openai", approvalPolicy="never",
                       sandbox=dict(type="readOnly", networkAccess=False),
                       thread=dict(id="t", ephemeral=True), reasoningEffort="high", serviceTier="default")
        self.assertEqual(C.turn_params("S03", session)["input"][0]["text"], R.PROMPTS["S03"])
        for key, value in (("model","other"),("reasoningEffort",None),("serviceTier","priority"),
                           ("sandbox",dict(type="readOnly", networkAccess=True))):
            with self.assertRaisesRegex(ValueError,"SESSION_DRIFT"):
                C.turn_params("S03",dict(session,**{key:value}))

    def test_b1_does_not_promote_uncertain_references(self):
        trace = O.load(R.ROOT/"evidence/traces/s01-b1.json")
        facts = E.read_evidence(trace, "B1")
        self.assertIs(facts["|P032_cube"],False)
        self.assertIs(facts["|qaRef:referenceMesh|qaRef:referenceMeshShape"],True)
        for key, value in (("status","unknown"),("isReferenced",None),("source","namespace")):
            bad = deepcopy(trace)
            bad[1]["result"]["result"]["rows"][0][key] = value
            with self.assertRaisesRegex(ValueError,"REFERENCE_UNKNOWN"):
                E.read_evidence(bad,"B1")

    def test_subscription_transcript(self):
        run=run_stub()
        def event(method,**kw):
            return dict(method=method,params=dict(threadId="t",turnId="r",**kw))
        tool=dict(event("item/tool/call",tool="direct_inspect",arguments={},callId="call"),id=2)
        items=[tool]
        for n in (10,25):
            items.append(event("thread/tokenUsage/updated",tokenUsage=dict(total=dict(inputTokens=n,
                         outputTokens=3,cachedInputTokens=1,reasoningOutputTokens=1))))
        items.extend([event("item/completed",item=dict(type="agentMessage",text='{"ok":true}')),
                      event("turn/completed",turn=dict(id="r",status="completed"))])
        result=C.replay(run,"t","r",items)
        self.assertEqual(result["tokens"]["input"],25)
        self.assertEqual(result["replies"][0]["id"],2)
        self.assertIsNone(C.replay(run,"t","r",items[-2:])["tokens"])
        for bad in ([event("model/rerouted")],[tool,tool],[event("item/started",item=dict(type="commandExecution"))],
                    [dict(tool,params=dict(tool["params"],threadId="foreign"))]):
            with self.assertRaises(ValueError):
                C.replay(run,"t","r",bad)


if __name__ == "__main__":
    unittest.main()
