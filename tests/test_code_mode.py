import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from maya_toolkit.code_mode.core import Executor, Fault, OPS, recipe, schema, search
from maya_toolkit.code_mode.mock import MockBridge, fixture
from maya_toolkit.code_mode.mcp_server import Audit, Gateway
from maya_toolkit.code_mode.benchmark import invoke, run
from maya_toolkit.code_mode.maya_adapter import MayaBridge, ranges


class CodeModeTests(unittest.TestCase):
    def make(self, bridge=None, **kwargs):
        self.events = []
        self.bridge = bridge or MockBridge()
        return Executor(self.bridge, self.events.append, **kwargs)

    def test_three_inspectors_preserve_all_fields(self):
        e = self.make()
        for kind in ('scene', 'uv', 'material'):
            result = e.execute(recipe(kind))
            self.assertTrue(result['complete'])
            self.assertEqual(result['internal_operations'], 2)
        self.assertEqual(len(self.bridge.calls), 6)
        self.assertEqual(len([e for e in self.events if e['event'] == 'operation']), 6)
        uv = e.execute(recipe('uv'))['data']['uv']
        self.assertIn('UNMAPPED_FACES', uv['metrics'][1]['errors'])

    def test_bad_late_step_rejected_before_any_dispatch(self):
        e = self.make()
        p = recipe('scene'); p['steps'][-1]['op'] = 'maya.eval'
        with self.assertRaises(Fault): e.execute(p)
        self.assertEqual(self.bridge.calls, [])

    def test_no_source_paths_or_dynamic_import(self):
        for extra in ('code', 'path', 'timeout', '__class__'):
            e = self.make(); p = recipe('uv'); p[extra] = 'import os'
            with self.assertRaises(Fault): e.execute(p)
            self.assertEqual(self.bridge.calls, [])

    def test_refs_duplicate_and_unused_are_rejected(self):
        changes = [lambda p: p['steps'][1].update(id='s0'),
                   lambda p: p['returns'].update(scene=['s0', 'missing']),
                   lambda p: p['steps'].append(dict(id='unused', op='uv.sets'))]
        for change in changes:
            e = self.make(); p = recipe('scene'); change(p)
            with self.assertRaises(Fault): e.execute(p)
            self.assertEqual(self.bridge.calls, [])

    def test_program_combines_three_scenarios(self):
        p = dict(version=1, steps=[], returns={})
        for kind in ('scene', 'uv', 'material'):
            part = recipe(kind)
            p['steps'].extend(dict(id=kind+s['id'], op=s['op']) for s in part['steps'])
            p['returns'][kind] = [kind+r for r in part['returns'][kind]]
        result = self.make().execute(p)
        self.assertEqual(result['internal_operations'], 6)
        self.assertEqual(set(result['data']), {'scene', 'uv', 'material'})

    def test_cancel_before_and_after_dispatch(self):
        e = self.make(cancelled=lambda: True)
        with self.assertRaisesRegex(Fault, 'CANCELLED'): e.execute(recipe('scene'))
        self.assertEqual(self.bridge.calls, [])
        ticks = iter([False, False, True])
        e = self.make(cancelled=lambda: next(ticks))
        with self.assertRaisesRegex(Fault, 'CANCELLED'): e.execute(recipe('scene'))

    def test_timeout_and_fresh_request_recovery(self):
        ticks = iter([0, 0, 6])
        e = self.make(clock=lambda: next(ticks))
        with self.assertRaisesRegex(Fault, 'TIMEOUT'): e.execute(recipe('scene'))
        self.assertEqual(len(self.bridge.calls), 1)
        self.assertTrue(self.make().execute(recipe('scene'))['complete'])

    def test_response_and_intermediate_limits_never_truncate(self):
        for kwargs, code in [({'max_response': 256}, 'RESPONSE_LIMIT'),
                             ({'max_intermediate': 1024}, 'INTERMEDIATE_LIMIT')]:
            data = fixture(); data['scene.nodes'][0]['path'] = 'x'*2000
            e = self.make(MockBridge(data), **kwargs)
            with self.assertRaisesRegex(Fault, code): e.execute(recipe('scene'))
            self.assertFalse(any(event['event'] == 'commit' for event in self.events))

    def test_bridge_fault_no_partial_success_and_recovery(self):
        def broken(op, args):
            if op == 'scene.topology': raise RuntimeError('injected')
            return []
        gateway = Gateway(self.make(broken))
        reply = gateway.handle(dict(jsonrpc='2.0', id=1, method='tools/call',
            params=dict(name='forge_execute', arguments={'program': recipe('scene')})))
        self.assertTrue(reply['result']['isError'])
        self.assertNotIn('scene', reply['result']['content'][0]['text'])
        self.assertTrue(self.make().execute(recipe('scene'))['complete'])

    def test_search_schema_and_unknown_tool(self):
        self.assertTrue(search('uv'))
        self.assertEqual(schema('uv.metrics')['version'], 1)
        with self.assertRaises(Fault): schema('exec')
        e = self.make(); gateway = Gateway(e)
        with self.assertRaises(RuntimeError): invoke(gateway, 'forge_call', {'name': 'eval'})
        self.assertEqual(self.bridge.calls, [])

    def test_thread_guard_before_maya_import(self):
        errors = []
        def wrong_thread():
            try: MayaBridge(Path.cwd())('scene.nodes', {})
            except Fault as exc: errors.append(str(exc))
        thread = threading.Thread(target=wrong_thread); thread.start(); thread.join()
        self.assertEqual(errors, ['MAIN_THREAD_REQUIRED'])

    def test_face_ranges_lossless(self):
        values = [0, 0, -1, 2, 2, 0]
        compressed = ranges(values)
        restored = [group for start, end, group in compressed for _ in range(start, end+1)]
        self.assertEqual(restored, values)

    def test_benchmark_full_equality(self):
        report = run(MockBridge(), lambda v: None, repeats=3)
        self.assertEqual(len(report['samples']), 27)
        self.assertTrue(all(r['exact_equal'] for r in report['samples']))
        self.assertTrue(all(r['model_api_calls'] == 0 for r in report['samples']))

    def test_audit_fail_closed(self):
        def denied(event): raise OSError('disk full')
        bridge = MockBridge()
        with self.assertRaises(OSError): Executor(bridge, denied).execute(recipe('scene'))
        self.assertEqual(bridge.calls, [])

    def test_stdio_initialize_discover_execute(self):
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]/'scripts'))
            messages = [dict(jsonrpc='2.0', id=1, method='initialize', params={'protocolVersion': '2025-06-18'}),
                dict(jsonrpc='2.0', method='notifications/initialized'),
                dict(jsonrpc='2.0', id=2, method='tools/list'),
                dict(jsonrpc='2.0', id=3, method='tools/call',
                     params=dict(name='forge_execute', arguments={'program': recipe('uv')}))]
            child = subprocess.run([sys.executable, '-B', '-m', 'maya_toolkit.code_mode.mcp_server',
                '--audit', str(Path(folder)/'audit.jsonl')], input='\n'.join(json.dumps(m) for m in messages)+'\n',
                capture_output=True, text=True, timeout=10, env=env)
            self.assertEqual(child.returncode, 0, child.stderr)
            replies = [json.loads(line) for line in child.stdout.splitlines()]
            self.assertEqual(len(replies), 3)
            self.assertEqual(replies[0]['result']['protocolVersion'], '2025-06-18')
            self.assertFalse(replies[-1]['result']['isError'])
            result = json.loads(replies[-1]['result']['content'][0]['text'])
            self.assertEqual(result['data']['uv']['metrics'][1]['unmapped_faces'], 6)


if __name__ == '__main__': unittest.main()
