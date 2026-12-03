"""Use the existing Maya dispatcher with a read-only operator and a pinned controller."""
import os
import time

from forge_process_witness import Process
from maya_toolkit.code_mode.p033.ui import schedule
from maya_toolkit.code_mode.v1.ui import FixtureHost
from maya_toolkit.code_mode.v1.contract import require


class OperatorHost(FixtureHost):
    def __init__(self, request):
        self.controller=None
        super().__init__(request)

    def supervised(self):
        try:
            identity=self.cfg['p02_controller']
            if self.controller is None:
                self.controller=Process(identity['pid'])
            return self.controller.identity()==identity and self.controller.alive()
        except (KeyError, OSError, RuntimeError):
            return False

    def poll(self):
        if not self.supervised() and not (self.out/'launcher-hold.json').exists():
            self.save('launcher-hold.json',dict(state='HOLD',reason='CONTROLLER_LOST',pid=os.getpid()))
        return super().poll()

    def dispatch_allowed(self, request):
        return self.supervised() and super().dispatch_allowed(request)

    def issue(self, ops):
        require(self.supervised() and tuple(ops)==('scene.inspect',), 'P02_READ_ONLY')
        return super().issue(ops)

    def publish_grant(self, client):
        from forge_installation import write
        principal=client.principal.client_id
        remaining=self.authority.grants[principal].expires-self.authority.clock()
        write(self.out/'read-window.json',dict(client=principal,expires_at=time.time()+remaining))
        super().publish_grant(client)

    def configure_host(self,before_bind,bound_port):
        super().configure_host(before_bind,bound_port)
        self.save('p02-ready.json',dict(pid=os.getpid(),session_id=self.session,scope='scene.inspect'))

    def oracle(self):
        snapshot=super().oracle()
        if self.phase=='WIRE' and snapshot!=self.initial:
            if not (self.out/'first-drift.json').exists():
                self.save('first-drift.json',snapshot)
                self.save('launcher-hold.json',dict(state='HOLD',reason='READ_ONLY_SCENE_CHANGED'))
            raise RuntimeError('READ_ONLY_SCENE_CHANGED')
        return snapshot

    def on_exit(self,*args):
        try:
            return super().on_exit(*args)
        finally:
            if self.controller:
                self.controller.close()


def start(request):
    schedule(request,OperatorHost)
