"""Drive the actual local Codex protocol without a model turn."""
import json
from pathlib import Path
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from maya_toolkit.code_mode.core import encoded
from maya_toolkit.code_mode.p02.reducers import Findings, apply
from maya_toolkit.code_mode.p035.stdio_runner import PipeClient, graph, server
from maya_toolkit.code_mode.p036.admission import HostClient
from maya_toolkit.code_mode.p039.client import CodexClient, CODEX_SHA


class RegisteredPipe(PipeClient, HostClient):
    """Use the old trusted PID/port check plus the new host registry version."""


def direct(client, plan, out):
    rows = client.read('geometry.inspect',client.expected)['mesh.geometry']
    (out/'geometry-operations.json').write_bytes(encoded({'mesh.geometry':rows}))
    ledger = Findings()
    ledger.observe('mesh.geometry',rows)
    values = {'source':rows}
    for step in plan['steps'][1:]:
        values[step['id']] = apply(step['op'],[values[k] for k in step['inputs']],step['spec'])
    return encoded(rows).decode(), values['summary'], ledger.summary()['findings']['UNMAPPED_FACES']


def drive(cfg, out):
    client = RegisteredPipe(cfg,out)
    # Only an ephemeral fixture grant goes into this owner-controlled workspace
    # file. It is removed on teardown and excluded from all shared artifacts.
    grant_path = out/'codex-grant.private'
    with grant_path.open('xb') as fp:
        fp.write(encoded(cfg))
    codex = None
    try:
        codex = CodexClient(out,Path(__file__).resolve())
        definitions = codex.connect(out)
        samples = []
        for count in (20,50):
            plan = graph(count)
            for mode in (('A','B','C') if count==20 else ('C','B','A')):
                texts, calls = [], []
                start = time.perf_counter_ns()
                if mode == 'A':
                    value, result, unmapped = direct(client,plan,out)
                    calls.append(dict(operation='geometry.inspect'))
                    texts.append(value)
                else:
                    for idx in range(count if mode=='B' else 1):
                        args = (dict(name='p02_qa_step', arguments=dict(case=count,index=idx)) if mode=='B'
                                else dict(name='forge_p02_execute', arguments={'program':plan}))
                        calls.append(args)
                        texts.append(codex.call(args))
                    data = json.loads(texts[-1])
                    result = data['value'] if mode=='B' else data['results']['summary']
                    unmapped = data['coverage']['findings']['UNMAPPED_FACES']
                samples.append(dict(steps=count,mode=mode,latency_ms=(time.perf_counter_ns()-start)/1e6,
                    result=result,unmapped_faces=unmapped,visible_text=texts,visible_calls=calls,
                    model_calls=0,native_reads=1,tool_outputs=len(texts)))
        data = dict(samples=samples, definitions=definitions, codex_version=codex.version, codex_sha256=CODEX_SHA,
                    app_server_requests=codex.serial, notification_counts=codex.notifications,
                    model_usage='NO_MODEL_TURN',remaining_model_context=None)
        (out/'stdio-samples.json').write_bytes(encoded(data))
    finally:
        try:
            if codex:
                codex.close()
        finally:
            grant_path.unlink(missing_ok=True)


if __name__=='__main__':
    folder = Path(sys.argv[1]).resolve()
    if len(sys.argv)==3 and sys.argv[2]=='serve':
        cfg = json.loads((folder/'codex-grant.private').read_bytes())
        server(cfg,folder,client_cls=RegisteredPipe)
    else:
        drive(json.loads(sys.stdin.buffer.readline(8193)),folder)
        print('CODEX_NATIVE_PASS')
