"""Replay JSON-RPC without instantiating a client or submitting any real turn."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modeler_lab import astra, plan, capture, bridge
from modeler_lab.test_lab import sample
sys.path.insert(0,str(astra.R4))
import route


class OfflineProtocol(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=plan.LAB/'temp')
        self.addCleanup(self.temp.cleanup)
        self.empty=Path(self.temp.name)
        # Skip __init__ completely. The transport is a tape.
        self.s=object.__new__(route.Server)
        self.s.serial=0
        self.sent=[]
        self.s.write=self.sent.append
        self.s.rpc=self.reply
        self.ordinary=True
        self.auth='chatgpt'

    def reply(self,name,params):
        if name=='thread/start':
            self.assertFalse(params['allowProviderModelFallback'])
            self.assertTrue(params['ephemeral'])
            self.assertEqual(params['config']['forced_login_method'],'chatgpt')
            self.assertEqual(params['dynamicTools'],bridge.catalog(self.arm))
            return dict(model=route.C.MODEL,modelProvider='openai',approvalPolicy='never',cwd=str(self.empty),
                        sandbox=dict(type='readOnly',networkAccess=False),reasoningEffort='high',serviceTier='default',
                        thread=dict(ephemeral=True,id='session',turns=[]))
        return {'initialize':{}, 'account/read':dict(account=dict(type=self.auth),requiresOpenaiAuth=True),
                'model/list':dict(data=[dict(id=route.C.MODEL,model=route.C.MODEL,hidden=False,
                                             supportedReasoningEfforts=[dict(reasoningEffort='high')])]),
                'config/read':dict(config=dict(features=dict.fromkeys(route.OFF,False))),
                'account/rateLimits/read':dict(ordinaryUsageAllowed=self.ordinary,
                                                rateLimits=dict(limitId='codex',credits=dict(hasCredits=False),primary=dict(usedPercent=10))),
                'mcpServerStatus/list':dict(data=[])}[name]

    def attach(self,arm):
        self.arm=arm
        return astra.bind(self.s,arm,self.empty,{})

    def test_quota(self):
        self.ordinary=False
        with self.assertRaisesRegex(ValueError,'STANDARD_QUOTA_ONLY'):
            self.attach('B')

    def test_api_forbidden(self):
        self.auth='apiKey'
        with self.assertRaisesRegex(ValueError,'CHATGPT_REQUIRED'):
            self.attach('A')

    def test_image_and_tool(self):
        for arm in ('A','B'):
            self.s.serial=0
            ask=self.attach(arm)
            items=capture.image_inputs(plan.source.VIEWS,capture.frames(plan.source.VIEWS))
            ctx=dict(threadId='session',turnId='turn')
            proposal=dict(frame='a'*64,mesh=sample(),observation='ridge')
            name=bridge.catalog(arm)[0]['name']
            sequence=iter([
                dict(id=1,result=dict(turn=dict(id='turn'))),
                dict(method='item/tool/call',id=12,params=dict(ctx,tool=name,callId='c1',arguments=proposal)),
                dict(method='thread/tokenUsage/updated',params=dict(ctx,tokenUsage=dict(total=dict(
                    inputTokens=8,outputTokens=2,cachedInputTokens=1,reasoningOutputTokens=0,totalTokens=10)))),
                dict(method='item/completed',params=dict(ctx,item=dict(type='agentMessage',
                    phase='final_answer',text=json.dumps(dict(action='inspect'))))),
                dict(method='turn/completed',params=dict(threadId='session',turn=dict(id='turn',status='completed')))])
            self.s.get=lambda end:next(sequence)
            metrics={}
            calls=[]
            def dispatch(tool,args):
                calls.append((tool,args))
                return dict(ok=True)
            self.assertEqual(ask(items,dispatch,metrics,20),dict(action='inspect'))
            self.assertEqual(calls,[(name,proposal)])
            self.assertTrue(self.sent[-2]['params']['input'][1]['url'].startswith('data:image/png;base64,'))
            self.assertEqual(metrics['tokens']['total'],10)


if __name__=='__main__':
    unittest.main()
