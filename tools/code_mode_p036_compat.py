"""Compare legacy P04 wire bytes on two sequentially owned loopback instances."""
import argparse
import hashlib
import http.client
import importlib.util
import json
from pathlib import Path
import secrets
import sys
import threading

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.code_mode.p036.stage import file_sha, PINS
from maya_toolkit.code_mode.p033.service import P04_PINS


class FixtureCompanion:
    active = None
    lock = threading.Lock()

    def handle(self, method, body):
        return dict(operation=method, ok=True, received=body)


def call_legacy(path, origin, token):
    spec = importlib.util.spec_from_file_location('qa_p04_legacy',path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    service = module.Service(origin,token,FixtureCompanion(),port=0)
    try:
        port = service.server.server_port
        cases = [('/v1/forge/'+route,token) for route in ('inspect','status','cancel','read/context')]
        cases.append(('/v1/forge/status','incorrect'))
        observed = []
        for route, auth in cases:
            conn = http.client.HTTPConnection('127.0.0.1',port,timeout=3)
            try:
                conn.request('POST',route,body=b'{}',headers={'Origin':origin,'Host':f'127.0.0.1:{port}',
                    'Content-Type':'application/json','Authorization':'Bearer '+auth})
                reply = conn.getresponse()
                raw = reply.read(1025)
                observed.append(dict(route=route,paired=auth==token,status=reply.status,
                    sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),value=json.loads(raw)))
            finally:
                conn.close()
        return observed
    finally:
        service.close()


def compare(original, candidate):
    before, after = PINS['server.py']
    if ((file_sha(original/'server.py'),file_sha(candidate/'server.py'))!=(before,after)
            or file_sha(candidate/'adapter.py')!=P04_PINS['adapter.py']):
        raise RuntimeError('SOURCE_PIN_MISMATCH')
    sys.path.insert(0,str(candidate.resolve()))
    origin, token = 'chrome-extension://'+'a'*32, secrets.token_urlsafe(32)
    expected = call_legacy(original/'server.py',origin,token)
    actual = call_legacy(candidate/'server.py',origin,token)
    if expected!=actual or [r['status'] for r in actual]!=[200,200,200,409,403]:
        raise RuntimeError('LEGACY_COMPATIBILITY')
    return dict(status='PASS',source=before,candidate=after,registered_reads=False,
                listener_instances='SEQUENTIAL',cases=actual)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('original',type=Path)
    p.add_argument('candidate',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    result = compare(args.original,args.candidate)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(dict(status=result['status'],cases=len(result['cases']))))
