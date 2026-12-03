"""Supervised P02 integration QA. Both Mayas must belong to this installation."""
import argparse
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import time
import tomllib
import uuid
import xml.etree.ElementTree as ET

TOOLS=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(TOOLS),str(TOOLS.parent/'scripts')]
from forge_installation import check,plain,read,write
from forge_client_builds import STABILITY,builds
from forge_process_witness import process_table
from forge_v1_verify import receipts
from maya_toolkit.code_mode.p039.client import CodexClient

READ={'forge_health','forge_inspect','forge_status'}


def utc(): return datetime.now(timezone.utc).isoformat()


class Trial:
    def __init__(self,root,stage,out):
        self.root,self.stage,self.out=plain(root),plain(stage),plain(out)
        self.out.mkdir(exist_ok=False)
        self.sessions=[]
        self.start_utc=utc()
        self.last_event_check=self.start_utc
        self.trace=self.out/'observations.jsonl'

    def log(self,event,**fields):
        with self.trace.open('a',encoding='utf8') as fp:
            fp.write(json.dumps(dict(event=event,utc=utc(),monotonic=time.monotonic(),**fields))+'\n')

    def cli(self,*args,okay=True):
        r=subprocess.run([sys.executable,'-I','-B',str(self.root/'forge_installation.py'),'--root',str(self.root),*args],
                         capture_output=True,timeout=60)
        data=json.loads(r.stdout)
        check((r.returncode==0)==okay,(args[0],r.returncode,data.get('reason')))
        return data

    def state(self,sid): return self.cli('status','--session',sid)

    def wait(self,sid,want):
        until=time.monotonic()+150
        while time.monotonic()<until:
            stat=self.state(sid)
            if stat['state']==want: return stat
            check(stat['state'] in ('STARTING','STOPPING','DISCONNECTED','READ_ONLY'),stat)
            time.sleep(.3)
        raise RuntimeError('NATIVE_STATE_DEADLINE_'+want)

    def start(self,peer=None):
        r=self.cli('start','--stage',str(self.stage),*(['--peer',peer] if peer else []))
        sid=r['session']
        self.sessions.append(sid)
        self.wait(sid,'DISCONNECTED')
        self.log('ready',session=sid,peer=peer)
        return sid

    def config(self,sid,client):
        args=['--session',sid,'--client',client]
        self.cli('grant-read',*args)
        data=self.cli('config',*args)
        if client=='codex':
            server=tomllib.loads(data['text'])['mcp_servers']['forge']
        elif client=='t3':
            command=data['config']['mcp']['servers']['forge']['command']
            server=dict(command=command[0],args=command[1:])
        else:
            server=data['config']['mcpServers']['forge']
        return server

    def stdio(self,server,*,revoked=False):
        reqs=[dict(jsonrpc='2.0',id=1,method='initialize'),dict(jsonrpc='2.0',id=2,method='tools/list'),
              dict(jsonrpc='2.0',id=3,method='tools/call',params=dict(name='forge_health',arguments={}))]
        r=subprocess.run([server['command'],*server['args']],input=b''.join(json.dumps(q).encode()+b'\n' for q in reqs),
                         capture_output=True,timeout=50)
        if revoked:
            check(r.returncode!=0 and 'READ_GRANT_REQUIRED' in r.stdout.decode(),'OLD_CONFIG_ACCEPTED')
            return
        check(r.returncode==0,'MCP_CONNECT')
        a,b,c=[json.loads(l)['result'] for l in r.stdout.splitlines()]
        check(a['protocolVersion']=='2025-06-18' and {t['name'] for t in b['tools']}==READ and
              json.loads(c['content'][0]['text'])['operations']==['scene.inspect'],'READ_ONLY_CATALOG')

    def codex(self,sid):
        spec=self.config(sid,'codex')
        grant_args=dict(request_id=str(uuid.uuid4()),section='summary',offset=0,limit=1)
        expected=None
        for n in (1,2):
            work=self.out/f'codex-{n}'
            work.mkdir()
            conn=CodexClient(work,None,build=builds(STABILITY)['codex'],stdio_args=spec['args'])
            try:
                inventory=conn.connect(work,READ)
                check({t['name'] for t in inventory}==READ,'CODEX_CATALOG')
                args=grant_args if n==1 else dict(request_id=grant_args['request_id'])
                row=json.loads(conn.call(dict(name='forge_inspect' if n==1 else 'forge_status',arguments=args)))
                check(row['state']=='COMPLETED' and row['preservation']=='PASS','CODEX_READ')
                if n==1: expected=row
                else: check(row==expected,'RECONNECT_CHANGED')
            finally:
                conn.close()
        self.cli('revoke','--session',sid)
        self.stdio(spec,revoked=True)
        self.log('codex_reconnect',processes=2,turns=0,receipt=grant_args['request_id'])

    def events(self):
        end=utc()
        def stamp(s):
            return datetime.fromisoformat(s).isoformat(timespec='milliseconds').replace('+00:00','Z')
        query=f"*[System[TimeCreated[@SystemTime >= '{stamp(self.last_event_check)}' and @SystemTime <= '{stamp(end)}']]]"
        events=[]
        for log in ('System','Application'):
            raw=subprocess.check_output(['wevtutil','qe',log,'/q:'+query,'/f:xml','/e:Events','/uni:true'],timeout=25)
            for event in ET.fromstring(raw.decode('utf-16')):
                system=event.find('{*}System')
                provider=system.find('{*}Provider').get('Name')
                event_id=int(system.findtext('{*}EventID'))
                gpu=(log=='System' and provider in ('Display','nvlddmkm','Microsoft-Windows-DxgKrnl',
                     'Microsoft-Windows-Resource-Exhaustion-Detector') and system.findtext('{*}Level') in ('1','2','3'))
                data=' '.join(event.itertext()).lower()
                maya=log=='Application' and event_id in (1000,1001,1002) and ('maya.exe' in data or 'nvoglv64.dll' in data)
                if gpu or maya:
                    events.append(dict(log=log,provider=provider,id=event_id,record=system.findtext('{*}EventRecordID')))
        self.log('windows_events',start=self.last_event_check,end=end,events=events)
        self.last_event_check=end
        check(events==[],'GPU_OR_MAYA_EVENT')

    def sample(self,sid,peer):
        state,other=self.state(sid),self.state(peer)
        check(state['state']=='READ_ONLY' and other['state']=='DISCONNECTED','SOAK_STATE_CHANGED')
        actual={pid for pid,(_,name) in process_table().items() if name.casefold()=='maya.exe'}
        check(actual=={state['host']['pid'],other['host']['pid']},'UNEXPECTED_MAYA_PROCESS')
        rid=str(uuid.uuid4())
        row=self.cli('inspect','--session',sid,'--client','local','--request',rid)
        check(row['state']=='COMPLETED' and row['preservation']=='PASS','SOAK_READ')
        gpu=subprocess.check_output(['nvidia-smi','--query-gpu=index,name,memory.used,memory.free,utilization.gpu,temperature.gpu',
                                     '--format=csv,noheader,nounits'],timeout=10).decode().strip()
        self.log('soak_read',receipt=rid,host=state['host'],peer=other['host'],gpu=gpu)
        self.events()

    def run(self,seconds):
        check(not any(name.casefold()=='maya.exe' for _,name in process_table().values()),'OPEN_MAYA_BEFORE_TEST')
        self.events()
        peer=self.start()
        sid=self.start(peer)
        ids=['--session',sid]
        denied=self.cli('inspect',*ids,'--client','local','--request',str(uuid.uuid4()),okay=False)
        check(denied['reason']=='READ_GRANT_REQUIRED','DEFAULT_GRANT')
        self.codex(sid)
        for name in ('claude','t3','local'):
            spec=self.config(sid,name)
            self.stdio(spec)
            self.log('stdio_profile',client=name,tools=sorted(READ))
            if name!='local': self.cli('revoke',*ids)
        started=time.monotonic()
        # The operator deliberately cycles finite grants during this QA case.
        # An unsolicited loss of access still stops the run in sample().
        granted=started
        count=0
        while True:
            self.sample(sid,peer)
            count+=1
            if time.monotonic()-started>=seconds: break
            if time.monotonic()-granted>=480:
                previous=self.state(sid)['grant']
                old_spec=spec
                self.cli('revoke',*ids)
                self.stdio(old_spec,revoked=True)
                spec=self.config(sid,'local')
                self.stdio(spec)
                self.stdio(old_spec,revoked=True)
                current=self.state(sid)['grant']
                check(current!=previous,'GRANT_REUSED')
                self.log('operator_regrant',client='local',previous=previous,current=current)
                granted=time.monotonic()
            time.sleep(min(30,max(0,started+seconds-time.monotonic())))
        elapsed=time.monotonic()-started
        self.cli('revoke',*ids)
        self.stdio(spec,revoked=True)
        self.stop(sid)
        check(self.state(peer)['state']=='DISCONNECTED','PEER_LOST_AT_TARGET_SHUTDOWN')
        self.stop(peer)
        self.events()
        checks={}
        for candidate,expected in ((sid,count+1),(peer,0)):
            f=self.root/'sessions'/candidate/'native'
            rows=receipts(f/'request-audit.jsonl') if (f/'request-audit.jsonl').is_file() else {}
            events=[json.loads(l) for l in (f/'ui-events.jsonl').read_bytes().splitlines()]
            calls=[e for e in events if e['event']=='v1_dispatch']
            check(len(rows)==expected and Counter(e['request_id'] for e in calls)==Counter(list(rows)),'NATIVE_COUNT')
            check(all(e['operation']=='scene.inspect' and e['main_thread'] for e in calls),'UNEXPECTED_DISPATCH')
            before=read(f/'preservation-before.json')
            check(before==read(f/'preservation-after.json')==read(f/'modeling-after.json'),'FULL_SNAPSHOT_DRIFT')
            for rid in rows:
                check(before==read(f/f'inspect-{rid}-before.json')==read(f/f'inspect-{rid}-after.json'),'READ_SNAPSHOT_DRIFT')
            check(not any(e['event']=='qa_viewport_filter_installed' for e in events) and not (f/'first-drift.json').exists(),'NORMAL_VIEWPORT')
            receipt=read(f/'launch.json')
            check(receipt['status']=='PASS' and all(receipt[n] for n in ('child_gone','peers_preserved','peer_listeners_preserved','pins_preserved')),'CLEANUP')
            checks[candidate]=dict(native_reads=len(rows),launch=receipt)
        recovery=self.cli('recover',*ids)
        check(recovery['replay_count']==0 and not recovery['proof']['unknown'] and recovery['state']=='RECOVERED','OFFLINE_RECOVERY')
        return dict(status='PASS',start=self.start_utc,end=utc(),seconds=elapsed,soak_reads=count,session=sid,peer=peer,checks=checks,recovery=recovery)

    def stop(self,sid):
        self.cli('stop','--session',sid)
        self.wait(sid,'CLOSED')

    def close(self):
        for sid in reversed(self.sessions):
            try:
                if self.state(sid)['state'] in ('DISCONNECTED','READ_ONLY'): self.stop(sid)
            except Exception as exc:
                self.log('operator_hold',session=sid,reason=str(exc))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('root','stage','out'): p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--seconds',type=int,default=1800)
    a=p.parse_args()
    trial=Trial(a.root,a.stage,a.out)
    try:
        proof=trial.run(a.seconds)
    except Exception as exc:
        write(trial.out/'result.json',dict(status='HOLD',reason=str(exc),sessions=trial.sessions))
        raise
    else:
        write(trial.out/'result.json',proof)
        print(json.dumps(proof))
    finally:
        trial.close()
