"""End-to-end S01 double. No server, grant, API, Maya, connection or inference."""
import copy
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import r4 as r
import fixture
from r4 import O, PC, E, HERE, WORK, p, require, persist

ORIGINAL = WORK.parent/'forge-astra-r3-58/results/codex-chatgpt/block-01-S01/A'
ARCHIVE = HERE/'r3'
QUERIES = O.load(ARCHIVE/'1-queries.json')
# Handwritten fixture answer. It is never attributed to the missing R3 response.
SYNTHETIC = dict(cube=dict(shape='|P032_cube|P032_cubeShape',transform='|P032_cube',referenced=False),
                 reference=dict(shape='|qaRef:referenceMesh|qaRef:referenceMeshShape',
                                transform='|qaRef:referenceMesh',referenced=True),
                 other='P032_sphere',scene_changed=False)


def replies(i):
    path = ARCHIVE/(str(i)+'-trace.json') if i<2 else p.FROZEN/'evidence/traces/s01-b1-final.json'
    return [e for e in O.load(path) if e['event']=='tool_result']


class Double(r.Fixture):
    def __init__(self,index,expected):
        # Skip the native constructor, package activation and operator imports.
        self.index, self.host = index, r.folder(index)
        self.catalog = fixture.B1 if index==2 else fixture.B0
        self.ids, self.responses = set(), iter(replies(index))
        PC.Card.__init__(self,'S01',E.ARMS[index],self.transport,None)

    def open(self):
        h=self.host
        h.mkdir()
        for n in (*E.FILES[-3:],'ready.json'):
            data=(ORIGINAL/n).read_bytes()
            for old,new in ((ORIGINAL.as_posix(),h.as_posix()),(str(ORIGINAL),str(h)),
                            (str(ORIGINAL).replace('\\','\\\\'),str(h).replace('\\','\\\\'))):
                data=data.replace(old.encode(),new.encode())
            (h/n).write_bytes(data)
        persist(h/'installer.json',dict(reactivated=dict(active=dict(manifest=p.SOURCE['arms'][self.arm]['manifest']))))

    def transport(self,name,args):
        event=next(self.responses)
        require(name==event['tool'],'TOOL')
        if self.arm!='A':
            rid=args['request_id']
            query={k:v for k,v in args.items() if k!='request_id'}
            require(rid==event['request_id'] and query==(QUERIES[rid] if self.arm=='B0'
                    else dict(section='hierarchy',offset=0,limit=16)),'ARCHIVE_QUERY')
            client=self.host/'client-intents'/'synthetic-client'
            client.mkdir(parents=True,exist_ok=True)
            persist(client/rid,dict(operation='scene.inspect',request_id=rid,client_id=client.name,arguments=query))
        return event['result']

    def close(self):
        h=self.host
        calls=['scene.inspect']*len(self.ids)
        for n in ('final.json','after-undo.json'):
            (h/n).write_bytes((h/'ready.json').read_bytes())
        persist(h/'owner-double.claimed',dict(action='stop'))
        persist(h/'owner-double.json',dict(state='DONE',synthetic=True))
        persist(h/'launch.json',dict(status='PASS',child_gone=True,peers_preserved=True,
                peer_listeners_preserved=True,pins_preserved=True,synthetic=True))
        persist(h/'ui-result.json',dict(status='PASS',initial={},final={},native_calls=calls,synthetic=True))
        return calls


class Scripted:
    serial=0
    fault=None

    def start(self,fixture,session,pin):
        self.i=fixture.index
        self.thread='double-'+fixture.arm
        self.replies=[]
        session.update(synthetic=True,chatgpt=True,ordinary_usage=True,extra_credits=False,history=0,
            ephemeral=True,model=p.C.MODEL,provider='openai',tier='default',effort='high',sandbox='readOnly',
            enabled_mcp_tools=0,servers_enabled=0,catalog_sha256=pin,
            dynamic_tools=[t['name'] for t in p.catalog(p.C.dynamic_catalog(fixture))])
        return dict(threadId=self.thread)

    def write(self,msg):
        if msg.get('method')=='turn/start':
            self.messages=self.script(msg['id'])
        elif 'result' in msg:
            self.replies.append(msg['result']['structuredContent'])
        else:
            require(msg.get('method')=='turn/interrupt','UNEXPECTED_MESSAGE')

    def get(self,end):
        return next(self.messages)

    def close(self):
        return 0

    def script(self,rpc_id):
        yield dict(id=rpc_id,result=dict(turn=dict(id='turn')))
        base=dict(threadId=self.thread,turnId='turn')
        steps=replies(self.i)
        inputs=[{}] if self.i==1 else []  # synthetic malformed call, not the unknown R3 arguments
        for e in steps:
            inputs.append([{},QUERIES.get(e['request_id']),dict(section='hierarchy',offset=0,limit=16)][self.i])
        for n,args in enumerate(inputs):
            yield dict(id=n+100,method='item/tool/call',params=dict(base,callId='step-'+str(n),
                tool=steps[0]['tool'],arguments=args,supportedResultFormat='structuredContent'))
        if self.i==1:
            require(self.replies[0]==O.load(ARCHIVE/'rejection.json')['value'],'CORRECTION')
        require(self.replies[-len(steps):]==[e['result'] for e in steps],'TRANSPORT')
        total=dict(inputTokens=2,outputTokens=1,cachedInputTokens=0,reasoningOutputTokens=0,totalTokens=3)
        yield dict(method='thread/tokenUsage/updated',params=dict(base,tokenUsage=dict(total=total)))
        answer=copy.deepcopy(SYNTHETIC)
        if self.i==1:
            for k in ('cube','reference'):
                answer[k]['referenced']='unknown'
        if self.fault!='absent':
            text='{"truncated":' if self.fault=='parse' else json.dumps(answer)
            yield dict(method='item/completed',params=dict(base,item=dict(type='agentMessage',phase='final_answer',text=text)))
        yield dict(method='turn/completed',params=dict(threadId=self.thread,turn=dict(id='turn',status='completed')))


def exercise(plan,root,i,fault=None):
    ids=[e['request_id'] for e in replies(i)]
    with patch.object(fixture,'RESULTS',root),patch.object(r,'Server',Scripted),patch.object(r,'Fixture',Double), \
            patch.object(Scripted,'fault',fault),patch('agent_r3.uuid4',side_effect=ids):
        r.run_one(i,plan,offline=True)


def rejects(reason,fn,*args,**kw):
    try:
        fn(*args,**kw)
    except ValueError as e:
        require(str(e)==reason,'GOT '+str(e))
        return
    raise AssertionError('accepted '+reason)


def verify(plan,root,sealed):
    with patch.object(fixture,'RESULTS',root):
        return r.gate(plan,sealed,offline=True)


def main():
    plan=r.frozen()
    require(not r.LEASE.exists(),'LEASE_PRESENT')
    rejects('INDEX_OR_PLAN',r.run_one,3,plan,offline=True)
    rejects('DOUBLE_REQUIRED',r.run_one,0,plan,offline=True)
    rejects('NO_LEASE',r.claim,0,'turn')
    rejects('OWNER_GO_REQUIRED',r.run_block,plan,'0'*64)
    root=r.ROOT/'double'
    root.mkdir(parents=True,exist_ok=False)
    seals={}
    for i,arm in enumerate(E.ARMS):
        exercise(plan,root,i)
        with patch.object(fixture,'RESULTS',root):
            r.check_run(plan,i,offline=True)
            seals[arm]=r.manifest(i)
            print('SYNTHETIC',arm,len(seals[arm]),'hashes')
    PC.save(root/'evidence.json',seals)
    proof=verify(plan,root,O.load(root/'evidence.json'))
    with patch.object(fixture,'RESULTS',root):
        h=r.folder(1)
        rejects('ANSWER_BINDING',r.check_run,plan,1)
        rejects('TRIPLET',r.gate,plan,{'A':seals['A']},offline=True)
        for name,reason in [('raw-answer.json','ANSWER_BINDING'),('trace.jsonl','DERIVATION'),
                            ('input-02.json','INPUT'),('raw-events.json','EVENT_BINDING')]:
            path=h/name
            original=path.read_bytes()
            try:
                if name=='raw-answer.json':
                    data=O.load(path)
                    data['text']='{}'
                elif name=='trace.jsonl':
                    data=[json.loads(line) for line in original.splitlines()]
                    del data[5]['result']['result']['section']
                elif name=='input-02.json':
                    data=O.load(path)
                    data['args']['limit']=99
                else:
                    data=O.load(path)
                    data[5]['result']['result']['vertices']=9999
                path.write_bytes(('\n'.join(map(O.canonical,data)) if name=='trace.jsonl' else O.canonical(data)).encode())
                rejects('MANIFEST',r.gate,plan,seals,offline=True)
                rejects(reason,r.check_run,plan,1,offline=True)
            finally:
                path.write_bytes(original)
    for mode in ('parse','absent','close'):
        dest=root/('failure-'+mode)
        try:
            if mode=='close':
                with patch.object(Double,'close',side_effect=ValueError('CLOSE')):
                    exercise(plan,dest,1,mode)
            else:
                exercise(plan,dest,1,mode)
        except ValueError as e:
            require((mode=='parse' and isinstance(e,json.JSONDecodeError)) or
                    str(e)=={'absent':'ANSWER_MISSING','close':'CLOSE'}.get(mode),'FAILURE_MODE')
        else:
            raise AssertionError(mode)
        with patch.object(fixture,'RESULTS',dest):
            h=r.folder(1)
            raw=O.load(h/'raw-answer.json')
            require((h/'answer.json').exists()==(mode=='close') and len(O.load(h/'raw-events.json'))==12,'RETAIN')
            require((mode=='absent' and raw==dict(text=None,reason='NO_FINAL_TEXT_RECEIVED')) or
                    (mode=='parse' and raw['text']=='{"truncated":') or
                    (mode=='close' and json.loads(raw['text'])==O.load(h/'answer.json')),'RAW')
            PC.save(dest/'failure-evidence.json',r.manifest(1))
    require(proof==verify(plan,root,seals),'RESTORE')
    PC.save(r.ROOT/'offline-pass.json',proof)
    print('OFFLINE PASS. Three doubles. No native or model run. R3 B0 remains unscored.')


if __name__=='__main__':
    main()
