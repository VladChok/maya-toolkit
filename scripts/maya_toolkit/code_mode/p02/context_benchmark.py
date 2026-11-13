"""Measured text-token/context replay. No billing/hidden Codex usage estimates."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import queue
import statistics
import subprocess
import sys
import threading
import time

from ..core import encoded
from .workloads import geometry_fixture, program
from .gateway import TOOLS
from .reducers import apply


class Wire:
    def __init__(self,snapshot,audit):
        self.child = subprocess.Popen([sys.executable,'-B','-m','maya_toolkit.code_mode.p02.bench_worker',
            '--snapshot',str(snapshot),'--audit',str(audit)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.queue = queue.Queue(maxsize=4); self.index=0
        def read():
            while True:
                raw = self.child.stdout.readline(8*1024*1024+1)
                self.queue.put(raw)
                if not raw: return
        self.reader = threading.Thread(target=read,daemon=True); self.reader.start()
        self.rpc('initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='p02-benchmark',version='0.2')))
        self.child.stdin.write(encoded(dict(jsonrpc='2.0',method='notifications/initialized'))+b'\n');self.child.stdin.flush()
        self.definitions=self.rpc('tools/list',{})[0]['tools']

    def rpc(self,method,params):
        self.index+=1
        request = dict(jsonrpc='2.0',id=self.index,method=method,params=params)
        raw = encoded(request)+b'\n'
        self.child.stdin.write(raw); self.child.stdin.flush()
        response = self.queue.get(timeout=30)
        if not response or len(response)>8*1024*1024: raise RuntimeError('WIRE_CLOSED_OR_LIMIT')
        reply = json.loads(response)
        if reply.get('id')!=self.index or 'error' in reply: raise RuntimeError(reply)
        return reply['result'],len(raw),len(response)

    def call(self,name,args):
        result,sent,received=self.rpc('tools/call',dict(name=name,arguments=args))
        if result.get('isError',True):raise RuntimeError(result)
        text = result['content'][0]['text']
        return json.loads(text),text,sent,received

    def close(self):
        self.child.stdin.close()
        try: self.child.wait(timeout=10)
        except subprocess.TimeoutExpired: self.child.kill(); self.child.wait(timeout=5)
        stderr = self.child.stderr.read().decode('utf8',errors='replace')
        self.child.stdout.close(); self.child.stderr.close(); self.reader.join(timeout=2)
        if self.child.returncode: raise RuntimeError(stderr)


def benchmark(snapshot,out,repeats=3,label='SYNTHETIC'):
    import tiktoken
    tokenizer = tiktoken.get_encoding('o200k_base')
    data = json.loads(snapshot.read_text(encoding='utf8'))['mesh.geometry']
    measurements=[]
    for count in (20,50):
        approved = program(count)
        expected = [r['polygons'] for r in data if r['polygons']>=(count-3)*20]
        oracle=dict(count=len(expected),field='polygons',sum=sum(expected),min=min(expected) if expected else None,
                    max=max(expected) if expected else None,numeric_policy='EXACT_INTEGER',empty=not expected)
        for sample in range(repeats):
            for mode in (('B','C','B_one_read') if sample%2==0 else ('C','B_one_read','B')):
                case=out/(str(count)+'-'+mode+'-'+str(sample))
                wire=Wire(snapshot,case)
                transcript=[dict(role='system',content='Inspect the bound geometry. Return exact polygon statistics after the specified filters; preserve all source errors and unavailable checks.'),
                            dict(role='user',content=encoded(approved).decode()),
                            dict(role='tool_definitions',content=encoded([d for d in wire.definitions if
                                (d['name']!='p02_qa_step' if mode=='C' else d['name']=='p02_qa_step')]).decode())]
                texts=[];sent=received=0
                try:
                    start=time.perf_counter_ns()
                    if mode=='B':
                        for index in range(count):
                            args=dict(case=count,index=index)
                            value,text,a,b=wire.call('p02_qa_step',args)
                            texts.append(text);sent+=a;received+=b
                            transcript.append(dict(role='assistant',tool_call={'name':'p02_qa_step','arguments':args}))
                            transcript.append(dict(role='tool',content=text))
                        answer=value['value']; coverage=value['coverage']
                    elif mode=='B_one_read':
                        args=dict(case=count,index=0)
                        value,text,sent,received=wire.call('p02_qa_step',args)
                        texts.append(text);coverage=value['coverage']
                        transcript.append(dict(role='assistant',tool_call={'name':'p02_qa_step','arguments':args}))
                        transcript.append(dict(role='tool',content=text))
                        local={'source':value['value']}
                        for s in approved['steps'][1:]:local[s['id']]=apply(s['op'],[local[k] for k in s['inputs']],s['spec'])
                        answer=local['summary']
                    else:
                        value,text,sent,received=wire.call('forge_p02_execute',{'program':approved})
                        texts.append(text);answer=value['results']['summary'];coverage=value['coverage']
                        transcript.append(dict(role='assistant',tool_call={'name':'forge_p02_execute','arguments':{'program':approved}}))
                        transcript.append(dict(role='tool',content=text))
                    elapsed=(time.perf_counter_ns()-start)/1e6
                    if answer!=oracle: raise RuntimeError('ORACLE_MISMATCH')
                    # Verify source findings independently; removed rows must remain represented.
                    expected_unmapped=sum(r.get('unmapped_faces',0) for r in data)
                    if expected_unmapped and coverage['findings'].get('UNMAPPED_FACES')!=expected_unmapped:
                        raise RuntimeError('LOST_FINDING')
                    detail_tokens=0
                    if mode=='C':
                        args=dict(ref=value['details']['source']['ref'],offset=0,limit=1,fields=['path','polygons','errors'])
                        detail,detail_text,_,_=wire.call('forge_p02_details',args)
                        if detail['rows'][0]!={k:data[0][k] for k in ('path','polygons','errors')}:
                            raise RuntimeError('DETAIL_MISMATCH')
                        detail_tokens=len(tokenizer.encode(detail_text,disallowed_special=()))
                    transcript_raw=encoded(transcript)
                    with gzip.open(out/(str(count)+'-'+mode+'-'+str(sample)+'-transcript.json.gz'),'wb') as f:f.write(transcript_raw)
                    measurements.append(dict(mode=mode,steps=count,bridge_reads=1,reducer_steps=count-1,sample=sample,
                        external_tool_calls=count if mode=='B' else 1,model_api_calls=0,latency_ms=elapsed,
                        input_bytes=sent,output_bytes=received,tool_output_tokens=sum(len(tokenizer.encode(t,disallowed_special=())) for t in texts),
                        replay_context_text_tokens=len(tokenizer.encode(transcript_raw.decode(),disallowed_special=())),
                        actual_codex_context_tokens=None,token_scope='exact o200k_base BPE of recorded visible text; not API framing/hidden context',
                        optional_detail_tokens=detail_tokens,exact_equal=True,findings_preserved=True,
                        result_sha256=hashlib.sha256(encoded(answer)).hexdigest(),coverage=coverage))
                finally:wire.close()
    summary=[]
    for count in (20,50):
        for mode in ('B','B_one_read','C'):
            r=[v for v in measurements if v['steps']==count and v['mode']==mode]
            summary.append(dict(mode=mode,steps=count,samples=len(r),median_ms=statistics.median(v['latency_ms'] for v in r),
                tool_output_tokens_min=min(v['tool_output_tokens'] for v in r),tool_output_tokens_max=max(v['tool_output_tokens'] for v in r),
                replay_context_tokens_min=min(v['replay_context_text_tokens'] for v in r),replay_context_tokens_max=max(v['replay_context_text_tokens'] for v in r),
                optional_detail_tokens_max=max(v['optional_detail_tokens'] for v in r),all_equal=all(v['exact_equal'] for v in r)))
    report=dict(dataset=label,rows=len(data),snapshot_sha256=hashlib.sha256(snapshot.read_bytes()).hexdigest(),
        tokenizer='tiktoken0.12.0/o200k_base',A=dict(status='NOT_RUN',reason='installed P04 RPC lacks granular geometry reads; no live activation authorized'),
        B='benchmark-only standard granular MCP calls over recorded snapshot; same reducers',
        B_one_read='stronger baseline: one raw MCP read then same reducers in client; one tool call like C',
        C='P02 Gateway over same recorded snapshot and reducers',
        actual_codex_context='NOT_MEASURED: no controlled model/API calls; text replay measured explicitly',
        timing='warm stdio: initialize/initialized/tools-list complete before timer; includes JSON/IPC/reducers/audit, excludes tokenization',
        model_api_calls=0,summary=summary,samples=measurements)
    (out/'benchmark.json').write_bytes(encoded(report))
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument('--snapshot');p.add_argument('--output',required=True)
    p.add_argument('--label',default='SYNTHETIC');p.add_argument('--repeats',type=int,default=3)
    args=p.parse_args()
    if not 1<=args.repeats<=10:raise ValueError('REPEAT_LIMIT')
    out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=False)
    if args.snapshot:snapshot=Path(args.snapshot).resolve()
    else:
        snapshot=out/'operations.json';snapshot.write_bytes(encoded({'mesh.geometry':geometry_fixture()}))
    report=benchmark(snapshot,out,args.repeats,args.label)
    print(json.dumps(report['summary']))


if __name__=='__main__':main()
