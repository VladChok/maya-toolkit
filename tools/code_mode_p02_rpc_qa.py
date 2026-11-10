"""Run the unchanged installed P04 Service/Companion on a fresh test-only port.

No installed endpoint, pairing token, live receiver, Maya import or scene calls.
Fake ledger/runner limit this proof to transport, session/queue/cancel behavior.
"""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import sys
import threading
import time


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--p04-root', required=True)
    p.add_argument('--output', required=True)
    args = p.parse_args()
    out = Path(args.output); out.mkdir(parents=True, exist_ok=False)
    root = Path(args.p04_root)
    pins = {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ('adapter.py','server.py')}
    assert pins == {'adapter.py':'da17ee7e8f873c4a6d552b866d9499d5abbf35a6cbf7114a19dcee767a3e9239',
                    'server.py':'96d7cc8b6b34f1fbf5bb9d0266118cb91614815de5a2c82ccac4df1f87ceae37'}, pins
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
    from server import Service
    from adapter import Companion
    from maya_toolkit.code_mode.core import Fault
    from maya_toolkit.code_mode.p02.bridge_rpc import P04Client, HttpTransport
    expected = dict(session_id='10000000-0000-4000-8000-000000000001',
                    job_uuid='10000000-0000-4000-8000-000000000002',
                    source_glb_sha256='a'*64,receipt_sha256='b'*64)
    class Ledger:
        def resolve(self, request, **_):
            assert all(request[k] == expected[k] for k in request)
            return dict(expected)
    entered = threading.Event()
    def runner(bound, cancel):
        entered.set()
        assert cancel.wait(2), 'test cancellation not received'
        raise ValueError('HOLD_CANCELLED')
    companion = Companion(Ledger(), runner)
    origin, token = 'chrome-extension://'+'a'*32, 'T'*48
    service = Service(origin,token,companion,port=0)
    port, checks, events = service.server.server_port, [], []
    try:
        # Fresh port must not be any installed production endpoint.
        assert port not in (17556,17557,45000,50007)
        transport = HttpTransport(origin=origin,token=token,port=port,owned_test_service=service)
        client = P04Client(transport,expected,events.append,isolated_dispatch=True)
        assert client.status()['status'] == 'READY'; checks.append('bound_session_status')
        bad = HttpTransport(origin=origin,token='X'*48,port=port)
        try: bad('status',{k:v for k,v in expected.items() if k != 'receipt_sha256'})
        except Fault as e: assert str(e)=='RPC_REJECTED_403'; checks.append('bearer_rejected')
        else: raise AssertionError('bad token accepted')
        wrong_origin = HttpTransport(origin='chrome-extension://'+'b'*32,token=token,port=port)
        try: wrong_origin('status',{k:v for k,v in expected.items() if k!='receipt_sha256'})
        except Fault as e: assert str(e)=='RPC_REJECTED_403'; checks.append('origin_rejected')
        else: raise AssertionError('bad origin accepted')
        assert client.inspect()['status']=='RUNNING'
        assert entered.wait(1); checks.append('one_owned_async_request')
        other = P04Client(transport,expected,events.append,isolated_dispatch=True)
        try: other.inspect()
        except Fault as e: assert str(e)=='RPC_REJECTED_409'; checks.append('busy_no_second_dispatch')
        else: raise AssertionError('busy request accepted')
        reply = client.cancel(); assert reply['reason']=='HOLD_CANCEL_PENDING'; checks.append('owned_cancel')
        deadline = time.monotonic()+3
        while companion.active is not None and time.monotonic()<deadline: time.sleep(.01)
        assert companion.active is None
        assert client.status()['reason']=='HOLD_CANCELLED'; checks.append('cancel_terminal_observed')
        try: client.inspect()
        except Fault as e: assert str(e)=='RPC_ALREADY_ATTEMPTED'; checks.append('no_redispatch')
        else: raise AssertionError('terminal redispatched')
        c = http.client.HTTPConnection('127.0.0.1',port,timeout=2)
        c.request('POST','/v1/forge/python',body=b'{}',headers={'Origin':origin,'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        response = c.getresponse(); assert response.status==409; response.read(); c.close()
        checks.append('no_python_route')
        # Session identity is checked on every reply, including an apparently valid READY.
        def changed(op,body): return dict(body,status='READY',session_id='10000000-0000-4000-8000-000000000003')
        revoked = P04Client(changed,expected,events.append)
        try: revoked.status()
        except Fault as e: assert str(e)=='RPC_SESSION_MISMATCH'; checks.append('session_mismatch_revokes')
        else: raise AssertionError('foreign session accepted')
    finally:
        if companion.active: companion.active['cancel'].set()
        deadline = time.monotonic()+3
        while companion.active is not None and time.monotonic()<deadline: time.sleep(.01)
        service.close()
    after = {name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in pins}
    assert after==pins and not service.thread.is_alive()
    receipt = dict(status='PASS', checks=checks, count=len(checks), source_pins=pins, sources_unchanged=True,
                   transport='unchanged installed P04 Service on fresh isolated port',
                   ledger='FAKE_BOUND_FIXTURE', runner='CANCELLATION_RECORDER_NO_MAYA',
                   working_bridge='NOT_CONTACTED', scene_operations=0, rollback='owned server closed',
                   main_thread_execution='NOT_EXERCISED_BY_THIS_TRANSPORT_TEST')
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    (out/'audit.json').write_text(json.dumps(events,indent=2),encoding='utf8')
    print(json.dumps(receipt))


if __name__ == '__main__': main()
