"""Benchmark-only standard MCP granularity vs P02 composition on one snapshot.

No live Maya/Bridge socket. Test-only step tool is never part of product Gateway.
Both paths use the same admitted program, input bytes, reducer code and audit.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

from ..core import Fault, encoded
from ..mock import MockBridge
from .audit import AuditStore
from .engine import Engine, validate
from .gateway import Gateway
from .reducers import Findings, apply
from .workloads import program

GRANULAR_TOOL = dict(name='p02_qa_step',
    description='QA-only standard granular reducer tool. Preapproved 20/50-step workload; ordered indices required.',
    inputSchema={'type':'object','properties':{'case':{'type':'integer','enum':[20,50]},
        'index':{'type':'integer','minimum':0,'maximum':49}},'required':['case','index'],'additionalProperties':False})


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--snapshot', required=True)
    p.add_argument('--audit', required=True)
    args = p.parse_args()
    path = Path(args.snapshot)
    if path.stat().st_size > 8*1024*1024: raise Fault('SNAPSHOT_LIMIT')
    raw = path.read_bytes(); data = json.loads(raw)
    sha = hashlib.sha256(raw).hexdigest()
    audit = AuditStore(args.audit)
    bridge = MockBridge(data)
    engine = Engine(bridge,audit,identity=lambda:('benchmark',sha),allowed=['mesh.geometry'])
    gateway = Gateway(engine,source='RECORDED_NATIVE_OR_SYNTHETIC_QA')
    state = None
    try:
        while True:
            raw = sys.stdin.buffer.readline(32770)
            if not raw: break
            if len(raw)>32768: raise Fault('REQUEST_LIMIT')
            message = json.loads(raw)
            if message.get('method')=='tools/call' and message.get('params',{}).get('name')=='p02_qa_step':
                try:
                    a = message['params']['arguments']
                    if not isinstance(a,dict) or set(a)!={'case','index'} or type(a['case']) is not int or a['case'] not in (20,50):
                        raise Fault('CASE_REQUIRED')
                    if type(a['index']) is not int or not 0<=a['index']<a['case']: raise Fault('STEP_INDEX')
                    if a['index']==0:
                        approved = program(a['case']); validate(approved,{'mesh.geometry'})
                        state = dict(program=approved,index=0,values={},ledger=Findings(),bytes=0,start=time.monotonic())
                    if state is None or state['index']!=a['index'] or len(state['program']['steps'])!=a['case']:
                        raise Fault('DEPENDENCY_ORDER')
                    if time.monotonic()-state['start']>30: raise Fault('TIMEOUT')
                    s = state['program']['steps'][a['index']]
                    if s['op']=='read':
                        value = bridge(s['tool'],{})
                        state['ledger'].observe(s['tool'],value)
                    else: value = apply(s['op'],[state['values'][k] for k in s['inputs']],s['spec'])
                    value = json.loads(encoded(value))
                    state['bytes']+=len(encoded(value))
                    if state['bytes']>64*1024*1024: raise Fault('INTERMEDIATE_LIMIT')
                    state['values'][s['id']]=value; state['index']+=1
                    result = dict(step=s['id'],value=value,coverage=state['ledger'].summary())
                    audit(dict(event='granular_step',step=s,result=result))
                    reply = dict(jsonrpc='2.0',id=message['id'],result=dict(content=[dict(type='text',text=encoded(result).decode())],isError=False))
                except Exception as exc:
                    state = None
                    reply = dict(jsonrpc='2.0',id=message['id'],result=dict(content=[dict(type='text',text=encoded(dict(code=str(exc))).decode())],isError=True))
            else:
                reply = gateway.handle(message)
                if message.get('method')=='tools/list':reply['result']['tools'].append(GRANULAR_TOOL)
            if reply is not None:
                sys.stdout.buffer.write(encoded(reply)+b'\n'); sys.stdout.buffer.flush()
    finally:
        engine.close(); audit.close()


if __name__=='__main__': main()
