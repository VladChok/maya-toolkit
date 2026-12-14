"""Check provider and run-stream contracts without inference or Maya."""
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import agent
import oracle


class ContractTests(unittest.TestCase):
    def mock_run(self):
        events=[]
        return SimpleNamespace(arm="A",case="S03",started=time.monotonic(),times={},tokens={},
                               call=lambda name,args:{"state":"COMPLETED"},events=events,
                               event=lambda *a,**k:events.append((a,k)))

    def test_provider_usage_and_tool_round_trip(self):
        run=self.mock_run()
        received=[]
        def service(route,body,timeout):
            received.append((route,body))
            if route.endswith("input_tokens"):
                return {"input_tokens":100}
            result=dict(model=agent.P["model"],status="completed",id="fixture",
                        usage=dict(input_tokens=100,output_tokens=12,input_tokens_details={"cached_tokens":0},
                                   output_tokens_details={"reasoning_tokens":3}))
            if len(received)==2:
                result["output"]=[dict(type="function_call",call_id="call_1",name="direct_inspect",arguments="{}")]
            else:
                result["output"]=[dict(type="message",content=[dict(type="output_text",text='{"ok":true}')])]
            return result
        self.assertEqual(agent.Responses(backend=service)(run),{"ok":True})
        self.assertEqual(run.tokens,dict(input=200,output=24,cached=0,reasoning=6))
        self.assertFalse(received[-1][1]["store"])
        self.assertEqual(received[-1][1]["input"][-1]["type"],"function_call_output")

    def test_over_cap_never_sends_generation(self):
        run=self.mock_run()
        routes=[]
        def service(route,body,timeout):
            routes.append(route)
            return {"input_tokens":100000}
        with self.assertRaisesRegex(RuntimeError,"TOKEN_BUDGET"):
            agent.Responses(backend=service)(run)
        self.assertEqual(routes,["/responses/input_tokens"])

    def test_missing_approval_and_caps(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(agent,"ROOT",Path(directory)):
            with self.assertRaisesRegex(RuntimeError,"EXPLICIT_APPROVAL"):
                agent.require_approval("pilot",{})
        self.assertLessEqual(agent.unit_ceiling()*6,agent.Decimal(str(agent.P["pilot_budget_usd"])))
        self.assertLessEqual(agent.unit_ceiling()*30,agent.Decimal(str(agent.P["total_budget_usd"])))

    def test_wrong_pair_is_refused(self):
        a=dict(case="S03",arm="A",pair_id="S03-control",fixture_digest="fixture",
               start_digest="start",prompt_sha256="prompt",protocol_sha256="protocol",oracle_sha256="oracle")
        b={**a,"arm":"B","start_digest":"other"}
        with self.assertRaisesRegex(ValueError,"PAIR_DRIFT_start_digest"):
            oracle.check_pair(a,b)

    def test_preservation_drift_detected(self):
        full=dict(animation={},fixture_plugin={},references={},scene="scene",selection=[],
                  textures={},time=1,units=["cm","deg","film"],meshes={},attributes={},
                  connections={},set_members={},nodes=[],modified=False)
        a=dict(meshes=[],full=full,undo_depth=0)
        b={**a,"full":{**full,"selection":["intruder"]}}
        self.assertFalse(oracle.oracle("S01",a,b,a,{},None)["checks"]["invariant"])


if __name__=="__main__":
    unittest.main()
