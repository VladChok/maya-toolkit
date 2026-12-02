from pathlib import Path
import sys
import tempfile
import unittest
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from maya_toolkit.code_mode.p031.reconciliation import Baseline, Executor, Journal, request_for
from maya_toolkit.code_mode.p031.registry import Denied
from maya_toolkit.code_mode.p036.admission import Authority, HostReadAPI
from maya_toolkit.code_mode.p036.identity import ClientDirectory


class HostAdmission(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        journal = Journal(Path(folder.name)/'receipts')
        self.addCleanup(journal.close)
        self.clock = 0
        self.ctx = Baseline(*(str(uuid4()) for _ in range(2)), 1, str(uuid4()), 'a'*64)
        self.calls = []
        self.engine = Executor(journal, lambda:self.ctx, {'geometry.inspect':lambda:self.calls.append(1)}, isolated=True)
        self.auth = Authority(self.engine, lambda:self.ctx, ['geometry.inspect'], clock=lambda:self.clock)
        self.engine.authorize_dispatch = self.auth.dispatch_allowed
        self.api = HostReadAPI(self.auth)
        self.token, self.owner = self.auth.issue(str(uuid4()), ['geometry.inspect'], ttl=10)

    def send(self, name, data):
        return self.api.handle(name, {'ticket':self.token,'body':data})

    def test_revoke_before_dispatch_and_explicit_queue_cancel(self):
        one = request_for(self.ctx, self.owner, 'geometry.inspect')
        two = request_for(self.ctx, self.owner, 'geometry.inspect')
        self.send('submit', one)
        self.send('submit', two)
        self.assertEqual(self.send('cancel', {'request_id':one['request_id']})['state'], 'CANCELLED')
        self.auth.revoke(self.owner.client_id)
        with self.assertRaisesRegex(Denied, 'HOLD_AUTH'):
            self.send('status', {'request_id':two['request_id']})
        self.assertEqual(self.engine.run_next()['reason'], 'GRANT_NO_LONGER_VALID')
        self.assertEqual(self.calls, [])
        with self.assertRaisesRegex(Denied, 'IDENTITY'):
            self.auth.issue(self.owner.client_id, ['geometry.inspect'])

    def test_expiry_and_closed_registry(self):
        with self.assertRaisesRegex(Denied, 'SCOPE'):
            Authority(self.engine, lambda:self.ctx).issue(str(uuid4()), ['geometry.inspect'])
        with self.assertRaisesRegex(Denied, 'CAPABILITY'):
            self.send('submit', request_for(self.ctx, self.owner, 'scene.edit'))
        self.send('submit', request_for(self.ctx, self.owner, 'geometry.inspect'))
        self.clock = 10
        self.assertEqual(self.engine.run_next()['reason'], 'GRANT_NO_LONGER_VALID')
        with self.assertRaisesRegex(Denied, 'AUTH'):
            self.send('context', {})

    def test_durable_identity_and_revocation_after_restart(self):
        with tempfile.TemporaryDirectory() as private:
            first = ClientDirectory(private)
            try:
                client, proof = first.enroll()
            finally:
                first.close()
            directory = ClientDirectory(private)
            try:
                host = Authority(self.engine,lambda:self.ctx,['geometry.inspect'],directory=directory)
                with self.assertRaisesRegex(Denied,'CLIENT_AUTH'):
                    host.issue(client,['geometry.inspect'],credential='x'*43)
                token,owner = host.issue(client,['geometry.inspect'],credential=proof)
                self.assertEqual(HostReadAPI(host).handle('context',{'ticket':token,'body':{}})['client_id'],client)
                host.revoke_client(owner.client_id)
            finally:
                directory.close()
            reopened = ClientDirectory(private)
            try:
                with self.assertRaisesRegex(Denied,'CLIENT_AUTH'):
                    reopened.authenticate(client,proof)
                self.assertNotIn(proof.encode(), (Path(private)/'client-authority.sqlite').read_bytes())
            finally:
                reopened.close()

    def test_binding_includes_scene_generation_principal_and_scope(self):
        req = request_for(self.ctx, self.owner, 'geometry.inspect')
        self.send('submit', req)
        receipt = self.engine.run_next()
        self.assertEqual(receipt['state'], 'COMPLETED')
        self.assertEqual(self.send('submit', req)['state'], 'COMPLETED')
        self.assertEqual(self.calls, [1])
        self.ctx = Baseline(self.ctx.session_id, self.ctx.scene_id, 1, str(uuid4()), 'a'*64)
        with self.assertRaisesRegex(Denied, 'GRANT_EPOCH'):
            self.send('context', {})
        old_secret = self.token
        self.token, same_owner = self.auth.issue(self.owner.client_id, ['geometry.inspect'])
        self.assertEqual(self.owner, same_owner)
        self.assertEqual(self.send('context', {})['client_id'], self.owner.client_id)
        with self.assertRaisesRegex(Denied, 'RECEIPT_SCOPE'):
            self.send('status', {'request_id':req['request_id']})
        with self.assertRaisesRegex(Denied, 'STALE_SCENE'):
            self.send('submit', req)
        with self.assertRaisesRegex(Denied, 'AUTH'):
            self.api.handle('context', {'ticket':old_secret,'body':{}})
