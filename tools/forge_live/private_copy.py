"""Build reversible hooks in fresh copies of the pinned Receiver and Companion only."""
import hashlib
from pathlib import Path

from maya_toolkit.code_mode.p033.service import P04_PINS, replace_once

BRIDGE_PINS = {
    'mesh_scout_maya.py':'e151c3a76b83e3fc14a85deded3e0912148639b0e1646d72dc2a9bf0b3ff240c',
    'mesh_scout_receiver.py':'9af1b72303ab24109cd1cf789b897e766aaca4eafe83ec4124fabee8a967e479',
    'mesh_scout_recovery.py':'14623a725cca01ecced315fd15b2cf2875f10b8a11c20a101457db1a904e61ca',
}


def copied_sources(bridge, companion, destination):
    destination.mkdir(exist_ok=False)
    pins = {}
    for name, expected in {**BRIDGE_PINS,**P04_PINS}.items():
        raw = ((bridge if name in BRIDGE_PINS else companion)/name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError('SOURCE_PIN_'+name)
        code = raw.decode('utf8')
        if name == 'mesh_scout_receiver.py':
            code = replace_once(code,'            def dispatch(self):',
                "            def dispatch(self):\n"
                "                if self.path.startswith('/v1/forge/') and hasattr(owner,'live_companion_post'):\n"
                "                    if self.command != 'POST': return self.reply(405, {'state':'HOLD'})\n"
                "                    return owner.live_companion_post(self)")
            code = replace_once(code,'                super().server_bind()',
                "                import sitecustomize\n"
                "                sitecustomize.allow_owned_service(self.socket)\n"
                "                super().server_bind()")
        if name == 'mesh_scout_maya.py':
            code = replace_once(code,'            _tick(elapsed, last, data)',
                "            _tick(elapsed, last, data)\n"
                "            if hasattr(rec,'live_after_tick'): rec.live_after_tick()")
        if name == 'adapter.py':
            code = replace_once(code,'def attach(receiver, runner, *, port=17557):',
                                'def attach(receiver, runner, *, port=17557, live=None):')
            code = replace_once(code,'Service(receiver.origin, receiver.token, companion, port=port)',
                                'Service(receiver.origin, receiver.token, companion, port=port, live=live, shared_receiver=receiver if live else None)')
        if name == 'server.py':
            code = replace_once(code,'*, port=17557):','*, port=17557, live=None, shared_receiver=None):')
            code = replace_once(code,'            def do_POST(self):',
                "            def do_POST(self):\n"
                "                if live is not None and self.path.startswith('/v1/forge/live/'):\n"
                "                    from forge_live.transport import dispatch\n"
                "                    return dispatch(self, live, owner.server.server_port, strict_json)")
            code = replace_once(code,'        class Server(ThreadingHTTPServer):',
                "        self.shared_receiver = shared_receiver\n"
                "        if shared_receiver is not None:\n"
                "            self.server = shared_receiver.server\n"
                "            self.forward = Handler.do_POST\n"
                "            shared_receiver.live_companion_post = self.forward\n"
                "            return\n\n        class Server(ThreadingHTTPServer):")
            code = replace_once(code,'        self.server.shutdown()',
                "        if self.shared_receiver is not None:\n"
                "            if getattr(self.shared_receiver, 'live_companion_post', None) is self.forward:\n"
                "                del self.shared_receiver.live_companion_post\n"
                "            if self.restore: self.restore()\n"
                "            return\n        self.server.shutdown()")
        data=code.encode()
        compile(data,name,'exec')
        (destination/name).write_bytes(data)
        pins[name]=hashlib.sha256(data).hexdigest()
    return pins
