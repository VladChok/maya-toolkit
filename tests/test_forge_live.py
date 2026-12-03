from pathlib import Path
import sys
import threading
import unittest
import io
import json
from email.message import Message
from types import SimpleNamespace
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from forge_live.authority import ARGS, HARD, LOSS, MAX_IDS, OP, LiveRead, Refused, digest
from forge_live.transport import dispatch, PREFIX


class LiveContract(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.current=True
        self.target=dict(pid=42,created=10,image='a'*64,installation=str(uuid4()),epoch=str(uuid4()),abi='forge-live/0.1')
        self.panel_key='1'*64
        self.client_key='2'*64
        self.host=LiveRead(self.target,self.panel_key,lambda:self.current,lambda:self.now)
        self.pair=str(uuid4())
        self.rid=str(uuid4())

    def panel(self,action,**extra):
        return self.host.panel(self.panel_key,{**dict(action=action,target=self.target,pair=self.pair),**extra})

    def select(self):
        return self.panel('select',client='codex',client_hash=digest(self.client_key))

    def arm(self):
        self.select()
        self.host.confirm_in_maya(self.pair)
        self.grant=self.host.metadata()['grant']

    def request(self,action,**overrides):
        req=dict(action=action,target=self.target,pair=self.pair,grant=self.grant,id=self.rid)
        if action=='submit':req.update(op=OP,args=ARGS)
        return self.host.client(self.client_key,{**req,**overrides})

    def test_positive_and_consumption(self):
        self.arm()
        self.assertEqual(self.request('submit')['state'],'QUEUED')
        self.host.tick(lambda:7)
        self.assertEqual(self.request('status'),dict(id=self.rid,state='READY'))
        self.assertEqual(self.request('take')['summary'],{'selection_count':7})
        self.assertNotIn('summary',self.request('take'))
        with self.assertRaisesRegex(Refused,'DUPLICATE'):self.request('submit')
        self.assertEqual(self.request('status',id=str(uuid4()))['state'],'UNKNOWN')

    def test_target_identity_and_one_time_owner_confirmation(self):
        for field in self.target:
            with self.assertRaisesRegex(Refused,'TARGET'):
                self.panel('select',target={**self.target,field:'other'},client='codex',client_hash=digest(self.client_key))
        self.select()
        self.assertIsNone(self.host.metadata()['grant'])
        with self.assertRaises(Refused):self.host.confirm_in_maya(str(uuid4()))
        with self.assertRaises(Refused):self.host.client(self.client_key,{})
        self.host.confirm_in_maya(self.pair)
        with self.assertRaises(Refused):self.host.confirm_in_maya(self.pair)
        self.panel('detach')
        with self.assertRaises(Refused):self.select()

    def test_client_and_registry_narrowing(self):
        self.arm()
        for key in (self.panel_key,'3'*64):
            with self.assertRaisesRegex(Refused,'CLIENT_AUTH'):self.host.client(key,{})
        with self.assertRaisesRegex(Refused,'PANEL_AUTH'):self.host.panel(self.client_key,{})
        for bad in (dict(limit=True),dict(limit=2),dict(offset=False),dict(section='geometry'),dict(extra=1)):
            with self.assertRaisesRegex(Refused,'SCOPE'):self.request('submit',args={**ARGS,**bad})
        with self.assertRaisesRegex(Refused,'SCOPE'):self.request('submit',op='model.apply')
        for wrong in ({'target':{**self.target,'epoch':'old'}},{'pair':str(uuid4())},{'grant':str(uuid4())}):
            with self.assertRaisesRegex(Refused,'BINDING'):self.request('submit',**wrong)

    def test_deadlines_and_controller_death(self):
        self.arm()
        for n in range(5,HARD,5):
            self.now=n
            self.panel('heartbeat')
        self.now=HARD
        with self.assertRaises(Refused):self.panel('heartbeat')
        with self.assertRaises(Refused):self.request('take')
        self.pair=str(uuid4());self.arm()
        self.now+=LOSS
        with self.assertRaises(Refused):self.request('status')
        with self.assertRaises(Refused):self.panel('heartbeat')

    def test_document_replacement_detach_and_epoch_invalidate_cached_results(self):
        for reason in ('replace','detach','restart','revoke','expiry'):
            self.current=True;self.pair=str(uuid4());self.arm()
            self.request('submit');self.host.tick(lambda:1)
            if reason=='replace':
                old=self.host.document
                self.host.replace_document(False);self.host.replace_document(True)
                self.assertNotEqual(old,self.host.document)
            elif reason=='detach':self.panel('detach')
            elif reason=='restart':self.current=False
            elif reason=='revoke':self.host.revoke_in_maya()
            else:self.now+=LOSS
            for action in ('status','take','submit'):
                with self.assertRaises(Refused):self.request(action)
            self.assertNotIn('summary',self.host.metadata())

    def test_delayed_thread_and_legitimate_revision(self):
        self.arm();self.request('submit')
        with self.assertRaisesRegex(Refused,'CAPACITY'):self.request('submit',id=str(uuid4()))
        self.now+=2
        self.host.tick(lambda:self.fail('expired read executed'))
        self.assertEqual(self.request('status')['state'],'EXPIRED')
        for change in ('before','during','after'):
            self.rid=str(uuid4());self.request('submit')
            if change=='before':self.host.selection_changed()
            def read():
                if change=='during':self.host.selection_changed()
                return 2
            self.host.tick(read)
            if change=='after':self.host.selection_changed()
            self.assertEqual(self.request('take')['state'],'STALE')
        self.assertEqual(self.host.metadata()['state'],'READ_ONLY')

    def test_revoke_during_running_read_and_reconnect(self):
        self.arm();self.request('submit')
        entered=threading.Event();release=threading.Event()
        def read():
            entered.set();release.wait(2);return 9
        worker=threading.Thread(target=self.host.tick,args=(read,));worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.host.revoke_in_maya()
            self.pair=str(uuid4());self.arm()
        finally:release.set();worker.join(2)
        self.assertEqual(self.request('take')['state'],'UNKNOWN')

    def test_bounded_history_and_query_count(self):
        self.arm()
        for _ in range(MAX_IDS):
            self.rid=str(uuid4());self.request('submit');self.host.tick(lambda:0);self.request('take')
        with self.assertRaisesRegex(Refused,'CAPACITY'):self.request('submit',id=str(uuid4()))

    def test_exact_transport_envelope_precedes_client_dispatch(self):
        self.arm()
        request=dict(action='status',id=self.rid,target=self.target,pair=self.pair,grant=self.grant)
        body=json.dumps(request).encode()
        def send(extra=(),path=PREFIX+'client',auth=None,method='POST',size=None):
            h=Message()
            for name,val in [('Host','127.0.0.1:32000'),('Content-Type','application/json'),
                     ('Content-Length',str(len(body) if size is None else size)),
                     ('Authorization',auth or ('FORGE-Live '+self.client_key)),*extra]:
                h[name]=val
            replies=[]
            handler=SimpleNamespace(headers=h,path=path,command=method,rfile=io.BytesIO(body),
                                    reply=lambda code,data:replies.append((code,data)))
            dispatch(handler,self.host,32000,json.loads)
            return replies[0]
        self.assertEqual(send(),(200,{'state':'UNKNOWN','id':self.rid}))
        for case in (dict(extra=[('Origin','https://example.invalid')]),dict(extra=[('Host','127.0.0.1:32000')]),
                     dict(extra=[('Transfer-Encoding','chunked')]),dict(auth='Bearer '+'1'*64),
                     dict(size=1401),dict(path=PREFIX+'other'),dict(method='GET')):
            self.assertEqual(send(**case)[1]['state'],'HOLD')

    def test_delayed_publication_does_not_cross_expiry(self):
        self.arm()
        self.request('submit')
        def delayed_read():
            self.now+=LOSS
            return 16
        self.host.tick(delayed_read)
        with self.assertRaisesRegex(Refused,'CLIENT_AUTH'):self.request('take')
        with self.assertRaisesRegex(Refused,'STALE_PAIR'):self.panel('heartbeat')

    def test_one_peer_revocation_preserves_other_authority(self):
        other=LiveRead({**self.target,'pid':84},'3'*64,lambda:True,lambda:self.now)
        pair=str(uuid4())
        other.panel('3'*64,dict(target=other.target,pair=pair,action='select',client='codex',client_hash=digest('4'*64)))
        other.confirm_in_maya(pair)
        self.arm(); self.panel('detach')
        self.assertEqual(other.metadata()['state'],'READ_ONLY')
