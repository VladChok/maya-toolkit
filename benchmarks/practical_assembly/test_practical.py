"""Offline integration checks, no host, login or turn."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import practical as p
from practical import r, O, persist
from forge_b11_mcp import host, smoke_probe
from forge_b11 import native_hook


class Tests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=p.ROOT.parent/'temp')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.host=self.root/'maya'
        self.host.mkdir()

    def test_bootstrap(self):
        text=p.bootstrap("import sys; sys.path.insert(0,'x'); from maya_toolkit.code_mode.v1.ui import start; start('request')", self.host)
        self.assertNotIn('optionVar',text)
        import runpy
        original=runpy.run_path
        order=[]
        def substitute(path):
            if path.endswith('qa_guard.py'):
                return dict(attach=lambda h: order.append('qa'))
            return original(path)
        with patch.object(native_hook,'install',lambda h:order.append('native')), \
             patch.object(smoke_probe,'attach',lambda:order.append('smoke')), \
             patch.object(runpy,'run_path',substitute), patch.object(host,'schedule') as schedule, \
             patch.object(sys,'path',list(sys.path)):
            exec(compile(text,'bootstrap','exec'),{})
        self.assertEqual(order,['native','smoke','qa'])
        self.assertEqual(schedule.call_args.args,('request',))
        cls=schedule.call_args.kwargs['cls']
        self.assertIs(cls.__base__,host.HostB11Mcp)
        self.assertIs(cls.settled,host.HostB11Mcp.settled)
        self.assertIsNot(cls.setup_plugin,host.HostB11Mcp.setup_plugin)

    def test_previous(self):
        prev=self.root/'01'
        h=prev/'run-01/maya'
        h.mkdir(parents=True)
        persist(prev/'plan.json',{})
        pin=O.sha(prev/'plan.json')
        persist(prev/'approval.json',dict(plan=pin))
        persist(prev/'closed.json',dict(plan=pin,status='HOLD'))
        persist(h/'launch.json',dict(child_gone=True,peers_preserved=True,peer_listeners_preserved=True,pins_preserved=True))
        with patch.object(p,'ROOT',self.root),patch.object(r,'HOME',self.root/'02'):
            p.eligible()
            persist(h.parent/'intent-1.json',{})
            with self.assertRaisesRegex(ValueError,'PREVIOUS_APPLY'):
                p.eligible()

    def test_slots(self):
        with patch.object(p,'ROOT',self.root),patch.object(r,'HOME',self.root/'01'):
            for n in (0,4):
                with self.assertRaisesRegex(ValueError,'ATTEMPT'):
                    p.select(n)
            r.HOME.mkdir()
            persist(r.HOME/'approval.json',{})
            with self.assertRaisesRegex(ValueError,'ATTEMPT_CONSUMED'):
                p.eligible()

    def test_admission(self):
        events=[dict(event='owned_dialog_shown',title='Untrusted Plugin Loading - Security Warning'),
                dict(event='fixture_wait_budget',seconds=60),
                *[dict(event='trust_empty',stage=k,main_thread=True) for k in ('before_plugin','after_plugin','before_service')],
                dict(event='settle_sample',ik_ready=True,stable_seconds=3,equal_samples=3)]
        def save(rows):
            (self.host/'ui-events.jsonl').write_bytes(b''.join(json.dumps(e).encode()+b'\n' for e in rows))
        save(events)
        self.assertEqual(p.admission(self.host)['stable_seconds'],3)
        for i in range(5):
            save(events[:i]+events[i+1:])
            with self.assertRaises(ValueError):
                p.admission(self.host)
        for changes in (dict(ik_ready=False),dict(stable_seconds=2.9),dict(equal_samples=2)):
            save(events[:-1]+[dict(events[-1],**changes)])
            with self.assertRaisesRegex(ValueError,'IK'):
                p.admission(self.host)

    def test_failed_admission_no_turn(self):
        (self.host/'ui-events.jsonl').write_bytes(b'')
        with patch.object(r,'OUT',self.root),patch.object(r,'walk') as walk:
            with self.assertRaisesRegex(ValueError,'TRUST_STAGES'):
                p.guarded_walk()
            walk.assert_not_called()

    def test_no_pass_with_saved_trust(self):
        persist(self.host/'launch.json',dict(child_gone=True))
        prefs=self.host/'profile/2026/prefs/userPrefs.mel'
        prefs.parent.mkdir(parents=True)
        with patch.object(r,'HOME',self.root/'01'), patch.object(r,'OUT',self.root), patch.object(p,'CONTROL',return_value=0):
            for data in (b'', b'-sa "SafeModeAllowedlistPaths"\n-sva "SafeModeAllowedlistPaths" "dir"'):
                prefs.write_bytes(data)
                with self.assertRaisesRegex(ValueError,'TRUST_AT_EXIT'):
                    p.control(self.root,'redo',['--child'])
            prefs.write_bytes(b'-sa "SafeModeAllowedlistPaths"')
            self.assertEqual(p.control(self.root,'redo',['--child']),0)
            self.assertEqual(O.load(self.root/'trust-exit.json')['sha256'],O.sha(prefs))


if __name__=='__main__':
    unittest.main()
