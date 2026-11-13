import copy
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import os
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.code_mode.core import Fault
from maya_toolkit.code_mode.p02.engine import Engine
from maya_toolkit.code_mode.p02 import reducers
from maya_toolkit.code_mode.p02.workloads import program, geometry_fixture
from maya_toolkit.code_mode.p02.bridge_rpc import P04Client, HttpTransport
from maya_toolkit.code_mode.p02.audit import AuditStore


class P02Tests(unittest.TestCase):
    def engine(self, data=None, **kw):
        self.calls, self.events = [], []
        self.identity = ['session', 'generation1']
        data = geometry_fixture() if data is None else data
        def read(tool, args): self.calls.append(tool); return copy.deepcopy(data)
        return Engine(read, self.events.append, identity=lambda: tuple(self.identity), allowed=['mesh.geometry'], **kw)

    def test_20_and_50_dependent_operations_match_independent_oracle(self):
        source = geometry_fixture()
        for count in (20, 50):
            e = self.engine(source)
            result = e.execute(program(count))
            expected = [r['polygons'] for r in source if r['polygons'] >= (count-3)*20]
            summary = result['results']['summary']
            self.assertEqual(summary['count'], len(expected))
            self.assertEqual(summary['sum'], sum(expected))
            self.assertEqual(summary['min'], min(expected))
            self.assertEqual(result['steps'], count)
            self.assertEqual(result['bridge_reads'], 1)
            self.assertEqual(len(self.calls), 1)

    def test_filtered_away_error_and_incomplete_checks_survive(self):
        result = self.engine().execute(program(50))
        self.assertEqual(result['coverage']['findings'], {'UNMAPPED_FACES': 3})
        self.assertEqual(result['coverage']['unavailable_checks'], {'overlap:NOT_CHECKED': 128})
        self.assertFalse(result['coverage']['checks_complete'])
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertNotIn('points', result['results']['summary'])

    def test_details_exact_paged_projected_and_session_bound(self):
        data = geometry_fixture(); e = self.engine(data)
        result = e.execute(program(20)); ref = result['details']['source']['ref']
        page = e.fetch(ref, offset=0, limit=1)
        self.assertEqual(page['rows'], data[:1])
        self.assertEqual(page['next_offset'], 1)
        self.assertEqual(page['total_rows'], len(data))
        projection = e.fetch(ref, offset=1, limit=2, fields=['path', 'polygons'])
        self.assertEqual(projection['rows'], [{k:r[k] for k in ('path','polygons')} for r in data[1:3]])
        self.assertEqual(projection['coverage']['findings'], {'UNMAPPED_FACES': 3})
        issues=e.fetch(ref,limit=8,fields=['path','errors'],where={'field':'errors','predicate':'nonempty'})
        self.assertEqual(issues['rows'],[{'path':data[0]['path'],'errors':['UNMAPPED_FACES']}])
        self.assertEqual(issues['source_rows'],len(data))
        self.assertEqual(issues['total_rows'],1)
        other = self.engine(data)
        with self.assertRaisesRegex(Fault, 'UNKNOWN_EXPIRED_DETAIL'): other.fetch(ref)

    def test_scene_generation_change_revokes_all_handles(self):
        e = self.engine(); ref = e.execute(program(20))['details']['source']['ref']
        self.identity[1] = 'generation2'
        with self.assertRaisesRegex(Fault, 'STALE_SESSION_SCENE'): e.fetch(ref)
        self.assertEqual(e.retained, 0)
        self.assertEqual(e.details, {})

    def test_ttl_expiry(self):
        now = [0]; e = self.engine(clock=lambda: now[0], ttl=1)
        ref = e.execute(program(20))['details']['source']['ref']
        now[0] = 1
        with self.assertRaisesRegex(Fault, 'UNKNOWN_EXPIRED_DETAIL'): e.fetch(ref)

    def test_late_unknown_or_bad_dependency_never_dispatches(self):
        for mutate in (lambda p:p['steps'][-1].update(op='python.eval'),
                       lambda p:p['steps'][1].update(inputs=['summary']),
                       lambda p:p['steps'][-1].update(spec={'field':'__class__'})):
            e = self.engine(); p = program(20); mutate(p)
            with self.assertRaises(Fault): e.execute(p)
            self.assertEqual(self.calls, [])

    def test_program_limits_unused_steps_and_foreign_capability(self):
        for p in (dict(version=2, steps=[], returns=[]),
                  dict(version=2, steps=[dict(id='r',op='read',tool='maya.eval')], returns=['r']),
                  dict(version=2, steps=[dict(id='r',op='read',tool='mesh.geometry'),dict(id='unused',op='read',tool='mesh.geometry')], returns=['r'])):
            e = self.engine()
            with self.assertRaises(Fault): e.execute(p)
            self.assertEqual(self.calls, [])

    def test_exact_integer_aggregate_above_float_precision(self):
        values = [{'n':2**53+1}, {'n':2**53+3}]
        result = reducers.apply('aggregate', [values], {'field':'n'})
        self.assertEqual(result['sum'], 2**54+4)
        with self.assertRaisesRegex(Fault,'EXACT_INTEGER_REQUIRED'):
            reducers.apply('aggregate', [[{'n':0.1}]], {'field':'n'})

    def test_compare_and_ambiguous_identity(self):
        a = [{'id':'a','v':1},{'id':'b','v':2}]
        b = [{'id':'a','v':3},{'id':'c','v':4}]
        r = reducers.apply('compare',[a,b],{'key':'id'})
        self.assertEqual((r['changed_count'],r['added_count'],r['removed_count']),(1,1,1))
        self.assertEqual(r['changed_keys'],['a'])
        with self.assertRaisesRegex(Fault,'AMBIGUOUS_COMPARE_KEY'):
            reducers.apply('compare',[a+a,b],{'key':'id'})

    def test_empty_selection_remains_explicit_and_source_errors_sticky(self):
        p = program(20); p['steps'][1]['spec']['value'] = 100000
        r = self.engine().execute(p)
        self.assertEqual(r['results']['summary']['sum'],0)
        self.assertTrue(r['results']['summary']['empty'])
        self.assertIsNone(r['results']['summary']['min'])
        self.assertEqual(r['coverage']['findings']['UNMAPPED_FACES'],3)

    def test_failed_output_and_memory_budget_publish_no_handles(self):
        for kwargs in ({'max_response':1024}, {'max_retained':1024}, {'max_intermediate':1024}):
            e = self.engine(**kwargs)
            p = program(20); p['returns'].append('source')
            with self.assertRaises(Fault): e.execute(p)
            self.assertEqual(e.details,{})
            self.assertEqual(e.retained,0)
            self.assertFalse(any(v['event']=='p02_commit' for v in self.events))

    def test_cancel_timeout_and_new_request_recovery(self):
        flag = [True]; e = self.engine(cancelled=lambda:flag[0])
        with self.assertRaisesRegex(Fault,'CANCELLED'): e.execute(program(20))
        self.assertEqual(self.calls,[])
        flag[0] = False
        self.assertTrue(e.execute(program(20))['execution_complete'])
        times = iter([0,0,0,100])
        e = self.engine(clock=lambda:next(times))
        with self.assertRaisesRegex(Fault,'TIMEOUT'): e.execute(program(20))
        self.assertEqual(e.details,{})

    def test_type_safe_filters_no_bool_integer_alias(self):
        r = reducers.apply('filter', [[{'v':True},{'v':1}]], {'field':'v','predicate':'eq','value':1})
        self.assertEqual(r,[{'v':1}])

    def test_no_code_or_paths_in_program_and_invalid_page(self):
        e = self.engine(); p = program(20); p['path'] = 'C:/private'
        with self.assertRaisesRegex(Fault,'PROGRAM_SHAPE'): e.execute(p)
        for kw in ({'offset':-1},{'limit':129},{'fields':['__class__']}):
            with self.assertRaises(Fault): e.fetch('any',**kw)

    def test_overflowing_findings_fail_closed(self):
        e = self.engine([dict(path='a',polygons=1,errors=['not valid code'])])
        with self.assertRaisesRegex(Fault,'FINDING_CODE_INVALID'): e.execute(program(20))

    def test_duplicate_source_identity_cannot_hide_errors(self):
        e=self.engine([dict(path='same',polygons=1,errors=['ERROR_A']),dict(path='same',polygons=2,errors=['ERROR_B'])])
        with self.assertRaisesRegex(Fault,'AMBIGUOUS_SOURCE_ID'):e.execute(program(20))

    def test_close_revokes_handles_and_execution(self):
        e=self.engine();ref=e.execute(program(20))['details']['source']['ref'];e.close()
        with self.assertRaisesRegex(Fault,'SESSION_CLOSED'):e.fetch(ref)
        with self.assertRaisesRegex(Fault,'SESSION_CLOSED'):e.execute(program(20))

    def test_busy_queue_does_not_dispatch_or_fetch_concurrently(self):
        entered,release=threading.Event(),threading.Event();result=[]
        def read(tool,args):entered.set();self.assertTrue(release.wait(3));return geometry_fixture()
        e=Engine(read,lambda _:None,identity=lambda:('s','g'),allowed=['mesh.geometry'])
        thread=threading.Thread(target=lambda:result.append(e.execute(program(20))));thread.start()
        try:
            self.assertTrue(entered.wait(1))
            with self.assertRaisesRegex(Fault,'REQUEST_BUSY'):e.execute(program(20))
            with self.assertRaisesRegex(Fault,'REQUEST_BUSY'):e.fetch('unknown')
        finally:release.set();thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertTrue(result[0]['execution_complete'])

    def test_audit_commit_failure_publishes_no_handles(self):
        def failed(event):
            if event['event']=='p02_commit':raise OSError('fixture disk failure')
        e=Engine(lambda tool,args:geometry_fixture(),failed,identity=lambda:('s','g'),allowed=['mesh.geometry'])
        with self.assertRaises(OSError):e.execute(program(20))
        self.assertEqual(e.details,{})
        self.assertEqual(e.retained,0)

    def test_oversized_details_refuse_then_narrow_projection_recovers(self):
        data=geometry_fixture(1,1);data[0]['points']=[[0.1]*20000]
        e=self.engine(data);ref=e.execute(program(20))['details']['source']['ref']
        with self.assertRaisesRegex(Fault,'DETAIL_RESPONSE_LIMIT'):e.fetch(ref,limit=1)
        self.assertEqual(e.fetch(ref,limit=1,fields=['path'])['rows'],[{'path':data[0]['path']}])

    def test_source_row_bound_fails_instead_of_truncating(self):
        e=self.engine(geometry_fixture(4097,0))
        with self.assertRaisesRegex(Fault,'ROWS_REQUIRED'):e.execute(program(20))
        self.assertEqual(e.details,{})

    def test_rpc_binding_missing_ack_never_redispatches(self):
        expected = dict(session_id='10000000-0000-4000-8000-000000000001',
                        job_uuid='10000000-0000-4000-8000-000000000002',
                        source_glb_sha256='a'*64, receipt_sha256='b'*64)
        calls = []
        def timeout(op,payload): calls.append(op); raise Fault('RPC_TRANSPORT_UNCONFIRMED')
        c = P04Client(timeout,expected,lambda _:None,isolated_dispatch=True)
        with self.assertRaises(Fault): c.inspect()
        with self.assertRaisesRegex(Fault,'RPC_ALREADY_ATTEMPTED'): c.inspect()
        self.assertEqual(calls,['inspect'])
        self.assertEqual(c.state,'UNCERTAIN')

    def test_rpc_production_dispatch_and_geometry_fallback_denied(self):
        expected = dict(session_id='10000000-0000-4000-8000-000000000001',
                        job_uuid='10000000-0000-4000-8000-000000000002',
                        source_glb_sha256='a'*64, receipt_sha256='b'*64)
        def forbidden(*args): self.fail('No network allowed')
        c = P04Client(forbidden,expected,lambda _:None)
        with self.assertRaisesRegex(Fault,'PRODUCTION_DISPATCH_HOLD'): c.inspect()
        with self.assertRaisesRegex(Fault,'READ_CAPABILITY_UNAVAILABLE'): c.read_capability('scene.nodes',{})
        transport=HttpTransport(origin='chrome-extension://'+'a'*32,token='T'*48)
        with self.assertRaisesRegex(Fault,'PRODUCTION_DISPATCH_HOLD'):transport('inspect',expected)
        with self.assertRaisesRegex(Fault,'PRODUCTION_DISPATCH_HOLD'):transport('cancel',expected)

    def test_rpc_late_reply_is_not_a_success_or_redispatch_authority(self):
        expected=dict(session_id='10000000-0000-4000-8000-000000000001',job_uuid='10000000-0000-4000-8000-000000000002',
                      source_glb_sha256='a'*64,receipt_sha256='b'*64)
        times=iter([0,4])
        c=P04Client(lambda op,p:dict(expected,status='RUNNING'),expected,lambda _:None,
                    isolated_dispatch=True,clock=lambda:next(times))
        with self.assertRaisesRegex(Fault,'RPC_TIMEOUT_UNCONFIRMED'):c.inspect()
        self.assertEqual(c.state,'UNCERTAIN')
        with self.assertRaisesRegex(Fault,'RPC_ALREADY_ATTEMPTED'):c.inspect()

    def test_content_audit_reconstructs_full_intermediates_without_duplication(self):
        with tempfile.TemporaryDirectory() as folder:
            audit=AuditStore(Path(folder)/'audit')
            result=[{'points':[[1.0,2.0,3.0]]}]
            audit({'event':'one','result':result});audit({'event':'two','result':result});audit.close()
            events=[json.loads(v) for v in (Path(folder)/'audit/events.jsonl').read_text().splitlines()]
            objects=list((Path(folder)/'audit/objects').iterdir())
            self.assertEqual(len(objects),1)
            self.assertEqual(json.loads(objects[0].read_text()),result)
            self.assertEqual(events[0]['result_sha256'],events[1]['result_sha256'])

    def test_p02_stdio_returns_summary_then_selected_details(self):
        p={'version':2,'steps':[{'id':'read','op':'read','tool':'scene.topology'},
           {'id':'summary','op':'aggregate','inputs':['read'],'spec':{'field':'polygons'}}],'returns':['summary']}
        with tempfile.TemporaryDirectory() as folder:
            env=dict(os.environ,PYTHONPATH=str(Path(__file__).resolve().parents[1]/'scripts'))
            child=subprocess.Popen([sys.executable,'-B','-m','maya_toolkit.code_mode.p02.gateway',
                '--audit-root',str(Path(folder)/'audit')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,text=True,env=env)
            try:
                def call(ident,name,args):
                    child.stdin.write(json.dumps({'jsonrpc':'2.0','id':ident,'method':'tools/call',
                        'params':{'name':name,'arguments':args}})+'\n');child.stdin.flush()
                    result=json.loads(child.stdout.readline())['result']
                    self.assertFalse(result['isError'])
                    return json.loads(result['content'][0]['text'])
                result=call(1,'forge_p02_execute',{'program':p})
                self.assertEqual(result['results']['summary']['sum'],6)
                detail=call(2,'forge_p02_details',{'ref':result['details']['read']['ref'],'limit':1,'fields':['path']})
                self.assertEqual(detail['rows'],[{'path':'|cube|cubeShape'}])
                child.stdin.close();child.wait(timeout=10)
                self.assertEqual(child.returncode,0,child.stderr.read())
            finally:
                if child.poll() is None:child.kill();child.wait()
                child.stdout.close();child.stderr.close()


if __name__ == '__main__': unittest.main()
