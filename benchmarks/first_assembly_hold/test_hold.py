"""No Maya, network or client. Exercise the real archived evidence and inherited settle predicate."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import audit, HERE, ROOT, OUT
from guard import KEY, empty_allowlist, guarded_host, require_closed_profile
from maya_toolkit.code_mode.p032b import ui
from forge_b11_mcp.host import HostB11Mcp


class Commands:
    paths = ()
    def optionVar(self, **query):
        if query == {'exists': KEY}:
            return True
        if query == {'arraySize': KEY}:
            return len(self.paths)
        if query == {'query': KEY}:
            return self.paths
        raise AssertionError('unexpected write or query')


class Base:
    cfg = {'v1_mode':'v1-session'}
    phase = 'ORIGINAL_IDLE'
    started = 10
    deadline = 55
    loaded = False
    bound = False
    granted = False
    after = ()
    settled = ui.StableHost.settled
    previous_oracle = None
    settle_samples = 0

    def log(self, *args, **kwargs):
        pass

    def setup(self):
        self.setup_plugin(self.cmds)

    def setup_plugin(self, cmds):
        self.loaded = True
        cmds.paths = self.after

    def configure_host(self):
        self.bound = True

    def publish_grant(self, client):
        self.granted = True


class Tests(TestCase):
    def setUp(self):
        self.host = guarded_host(Base)()
        self.host.cmds = Commands()

    def test_original_evidence(self):
        data = audit()
        self.assertEqual((data['current']['samples'],data['current']['ik_ready_samples']), (17,0))
        self.assertEqual([k for k,v in data['prior_smoke'].items() if v['plugin_dir_saved']], ['undo','foreign'])
        self.assertFalse(data['turn_started'] or data['grant_issued'])

    def test_saved_profiles(self):
        require_closed_profile(ROOT/'mcp-pi-redo-01/maya/profile')
        for folder in (OUT, ROOT/'mcp-pi-undo-01', ROOT/'mcp-pi-foreign-01'):
            with self.assertRaisesRegex(ValueError,'TRUST_AT_EXIT'):
                require_closed_profile(folder/'maya/profile')

    def test_unknown_profile(self):
        for data in (b'', b'-sva "SafeModeAllowedlistPaths" "something"', b'-sa "SafeModeAllowedlistPaths"\n-unknown "SafeModeAllowedlistPaths"'):
            with patch.object(Path, 'read_bytes', return_value=data), self.assertRaises(ValueError):
                require_closed_profile(HERE)

    def test_preexisting(self):
        self.host.cmds.paths = ('directory',)
        with self.assertRaisesRegex(ValueError, 'TRUST_DIRECTORY'):
            self.host.setup()
        self.assertFalse(self.host.loaded)

    def test_added_by_dialog(self):
        self.host.after = ('directory',)
        with self.assertRaisesRegex(ValueError, 'TRUST_DIRECTORY'):
            self.host.setup()
        self.assertTrue(self.host.loaded)
        self.assertFalse(self.host.bound or self.host.granted)

    def test_change_while_waiting(self):
        self.host.setup()
        self.host.cmds.paths = ('directory',)
        with self.assertRaisesRegex(ValueError, 'TRUST_DIRECTORY'):
            self.host.configure_host()
        with self.assertRaisesRegex(ValueError, 'TRUST_UNPROVEN'):
            self.host.publish_grant(None)
        self.assertFalse(self.host.bound or self.host.granted)

    def test_not_proven(self):
        for answer in (None, '0', 2):
            with self.assertRaises(ValueError):
                empty_allowlist(SimpleNamespace(optionVar=lambda **kw: answer))

    def test_clean(self):
        self.host.setup()
        self.assertEqual(self.host.deadline,70)
        self.host.configure_host()
        self.host.publish_grant(None)
        self.assertTrue(self.host.loaded and self.host.bound and self.host.granted)

    def test_drift(self):
        self.host.deadline = 75
        with self.assertRaisesRegex(ValueError, 'STARTUP_CONTRACT'):
            self.host.setup()

    def test_original_predicate(self):
        candidate = guarded_host(HostB11Mcp)
        self.assertIs(candidate.settled,ui.StableHost.settled)
        self.assertIs(candidate.poll,HostB11Mcp.poll)
        self.assertIs(candidate.start_requests,HostB11Mcp.start_requests)
        self.assertIs(candidate.verify_work,HostB11Mcp.verify_work)

    def test_late_ik_and_delta(self):
        h = self.host
        h.setup()
        h.bridge = SimpleNamespace(_STATE={})
        for ticks,(elapsed,ready,delta,expected) in enumerate([
                (35,False,0,False),(39,False,0,False),(43,False,0,False),(48,False,0,False),
                (50,True,0,False),(51,True,0,False),(52,True,1,False),(54,True,1,False),(55,True,1,True)]):
            h.bridge._STATE['ticks'] = ticks
            h.oracle = lambda: dict(extra=delta, attributes=dict(ikSystem=dict(
                handleGroupsListDirtyFlag=[not ready],handleGroupsListSortedFlag=[ready])))
            with patch.object(ui.time, 'monotonic', return_value=h.started+elapsed):
                self.assertIs(h.settled(),expected)


if __name__ == '__main__':
    main()
