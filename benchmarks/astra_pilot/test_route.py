import sys
from pathlib import Path
import os
os.environ.setdefault("LOCALAPPDATA", str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import unittest
from route import O, C, card
from turn import run_turn

class Fake:
    serial=0
    def __init__(self,events):
        self.sent=[]
        self.events=iter(events)
    def write(self,data):
        self.sent.append(data)
    def get(self,end):
        return next(self.events)

def event(method,**kwargs):
    return dict(method=method,params=dict(threadId="a",turnId="b",**kwargs))

def trace():
    return [dict(id=1,result=dict(turn=dict(id="b"))),
        event("turn/started",turn=dict(id="b")),
        dict(event("item/tool/call",tool="forge_inspect",arguments={},callId="tool"),id=1),
        event("thread/tokenUsage/updated",tokenUsage=dict(total=dict(inputTokens=40,outputTokens=4,
            reasoningOutputTokens=2,cachedInputTokens=20,totalTokens=44))),
        event("item/completed",item=dict(type="agentMessage",text='{"ok":true}')),
        event("turn/completed",turn=dict(id="b",status="completed"))]

class Tests(unittest.TestCase):
    def attempt(self,events):
        self.server=Fake(events)
        self.metrics={}
        return run_turn(self.server,dict(threadId="a"),{"forge_inspect"},lambda *a:dict(ok=True),self.metrics,limit=1)
    def test_echo(self):
        events=trace()
        self.assertTrue(self.attempt(events)["ok"])
        self.assertEqual(self.metrics["tokens"]["input"],40)
        events[2]["params"]["supportedResultFormat"]="structuredContent"
        self.attempt(events)
        self.assertEqual(self.server.sent[-1]["result"]["structuredContent"],{"ok":True})
    def test_interrupt(self):
        for bad in (event("model/rerouted"),event("account/updated"),event("item/started",item=dict(type="commandExecution")),
                    dict(event("item/tool/call",tool="shell"),id=2),trace()[2]):
            with self.assertRaises(ValueError):
                self.attempt(trace()[:3]+[bad])
            self.assertEqual(self.server.sent[-1]["method"],"turn/interrupt")
    def test_missing_usage(self):
        with self.assertRaisesRegex(ValueError,"USAGE_MISSING"):
            self.attempt(trace()[:3]+trace()[4:])
    def test_telemetry_monotonic(self):
        usage=trace()[3]
        usage["params"]["tokenUsage"]["total"]["outputTokens"]=2
        with self.assertRaisesRegex(ValueError,"INVALID_USAGE"):
            self.attempt(trace()[:4]+[usage])

class PilotTests(unittest.TestCase):
    def test_script_and_order(self):
        import pilot as P
        plan=P.frozen()
        rows=plan["rows"]
        self.assertEqual([r["arm"] for r in rows],["A","B0","B1","B0","B1","A","B1","A","B0"])
        self.assertEqual(len(set(r["run_id"] for r in rows)),9)
        for case in O.CASES:
            self.assertEqual(len(set(r["prompt_sha256"] for r in rows if r["case"]==case)),1)
        with self.assertRaisesRegex(ValueError,"APPROVAL_OR_REPEAT"):
            P.run_block(plan,"not-an-approval")
    def test_guarded_bootstrap(self):
        import tempfile,json
        from unittest.mock import patch
        import fixture as F
        def fake(root,host,arm,pin,fault):
            cmd="import runpy; runpy.run_path("+repr(str(F.PC.HOOK))+"); from maya_toolkit.code_mode.v1.ui import start"
            dest=host/"bootstrap.mel"
            dest.write_text("python("+json.dumps(cmd)+");"+chr(10))
            text=dest.read_text()
            self.assertTrue(text.endswith(");"+chr(10)))
            code=json.loads(text.rstrip()[7:-2])
            self.assertIn("block_input",code)
            compile(code,"<bootstrap>","exec")
        with tempfile.TemporaryDirectory() as temp,patch.object(F,"setup",return_value=F.REPO),patch.object(F.PC,"launch",fake):
            F.launch_private(Path(temp),"B1","test")
    def test_recovery_scope(self):
        from unittest.mock import patch
        import fixture as F
        with patch.object(F,"setup"):
            s=F.Fixture(6,{})
        rid="8af027e2-95ce-4c8a-a723-6c6a5b9b3ac9"
        s.send=lambda name,args:dict(state="COMPLETED",request_id=rid)
        s.committed=lambda key:key==rid
        self.assertEqual(s.dispatch("forge_apply",dict(request_id=rid,preview=rid))["state"],"UNKNOWN")
        with self.assertRaisesRegex(ValueError,"RECOVERY_ONLY"):
            s.dispatch("forge_apply",dict(request_id=rid,preview=rid))
        self.assertEqual(s.dispatch("forge_status",dict(request_id=rid))["state"],"COMPLETED")
    def test_no_implicit_id_or_mutation_on_inspection(self):
        import fixture as F
        from unittest.mock import patch
        with patch.object(F,"setup"):
            s=F.Fixture(2,{})
        for tool in ("forge_apply","forge_preview","forge_inspect","shell"):
            with self.assertRaisesRegex(ValueError,"TOOL_SCOPE"):
                s.dispatch(tool,{})

if __name__=="__main__":
    unittest.main()
