"""Extend a pinned disposable P04 copy. Never import or patch the installed host."""
import hashlib
import hmac
from pathlib import Path
import secrets
import sys
import uuid

from ..p031.reconciliation import Principal
from ..p031.registry import Denied, OPERATIONS, VERSION

P04_PINS = {
    "server.py": "96d7cc8b6b34f1fbf5bb9d0266118cb91614815de5a2c82ccac4df1f87ceae37",
    "adapter.py": "da17ee7e8f873c4a6d552b866d9499d5abbf35a6cbf7114a19dcee767a3e9239",
}
ROUTES = ("context", "submit", "status", "cancel")
PREFIX = "/v1/forge/read/"
RESERVED = (17556, 17557, 45000, 50007)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError("P04_EXTENSION_SEAM_CHANGED")
    return text.replace(old, new)


def stage_service(source, destination):
    destination.mkdir(exist_ok=False)
    for name, pin in P04_PINS.items():
        raw = (source / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pin:
            raise RuntimeError("P04_SOURCE_CHANGED")
        if name == "adapter.py":
            (destination / name).write_bytes(raw)
            continue
        code = raw.decode("utf8")
        predicate = "self.path in ('/v1/forge/status', '/v1/forge/inspect', '/v1/forge/cancel')"
        code = replace_once(code, predicate, "(" + predicate + " or self.path in " +
                            repr(tuple(PREFIX + route for route in ROUTES)) + ")")
        old = "reply = companion.handle(self.path.rsplit('/', 1)[1], request)"
        code = replace_once(code, old, "op = self.path.rsplit('/', 1)[1]\n                    "
                            "reply = (companion.read.handle(op, request) if self.path.startswith("
                            + repr(PREFIX) + ") else companion.handle(op, request))")
        code = replace_once(code,"json.dumps(value, ensure_ascii=True).encode()",
                            "json.dumps(value, ensure_ascii=True, separators=(',', ':')).encode()")
        code = replace_once(code, "super().server_bind()", "companion.read.before_bind(self)\n"
                            "                super().server_bind()\n                companion.read.bound(self)")
        (destination / name).write_text(code, encoding="utf8")


class ReadRoutes:
    def __init__(self, engine, cached_context, *, before_bind, bound):
        self.engine, self.context = engine, cached_context
        self.before_bind, self.bound = before_bind, bound
        self.clients = {}

    def issue_client(self):
        if len(self.clients) >= 2:
            raise Denied("HOLD_CLIENT_LIMIT")
        secret = secrets.token_urlsafe(32)
        principal = Principal(self.context().session_id, str(uuid.uuid4()))
        self.clients[secret] = principal
        return secret, principal

    def handle(self, op, envelope):
        if (type(envelope) is not dict or set(envelope) != {"ticket", "body"}
                or type(envelope["ticket"]) is not str):
            raise Denied("HOLD_READ_SCHEMA")
        principal = next((p for key, p in self.clients.items() if
                          hmac.compare_digest(key.encode(), envelope["ticket"].encode())), None)
        if principal is None:
            raise Denied("HOLD_AUTH")
        body = envelope["body"]
        if type(body) is not dict:
            raise Denied("HOLD_READ_SCHEMA")
        if op == "context" and not body:
            return dict(schema="forge-native-read/0.1", context=self.context().wire(),
                        client_id=principal.client_id, registry_version=VERSION, operations=sorted(OPERATIONS),
                        scope="DISPOSABLE_FIXTURE")
        try:
            if op == "submit":
                row = self.engine.submit(body, principal)
            elif op in ("cancel", "status") and set(body) == {"request_id"}:
                fn = self.engine.cancel if op == "cancel" else self.engine.status
                row = fn(body["request_id"], principal)
            else:
                raise Denied("READ_SCHEMA")
        except Denied as exc:
            raise Denied("HOLD_" + str(exc)) from None
        req = row["request"]
        return dict(schema="forge-native-read/0.1", request_id=req["request_id"], binding={
            k:req[k] for k in ("session_id", "scene_id", "revision", "bridge_generation", "fingerprint", "client_id")},
            operation=req["operation"], payload_sha256=row["payload_sha256"], state=row["state"],
            reason=row["reason"], checks=row["checks"], preservation=row["preservation"], result=row["result"])


def start_owned(directory, routes, *, registered=False, bind_observer=None, control=False):
    # The disposable test process owns one Service. The original transport's
    # auth, size/JSON checks, concurrency and existing route dispatch stay intact.
    for name in ("adapter", "server"):
        if name in sys.modules:
            raise RuntimeError("P04_MODULE_NAME_IN_USE")
    sys.path.insert(0, str(directory))
    try:
        import adapter
        import server
    finally:
        sys.path.remove(str(directory))
    if Path(server.__file__).resolve().parent != directory or Path(adapter.__file__).resolve().parent != directory:
        raise RuntimeError("OWNED_P04_REQUIRED")
    class EmptyLedger:
        def resolve(self, *args, **kwargs):
            raise ValueError("HOLD_NO_LOCAL_LEDGER")
    def denied_runner(*args):
        raise RuntimeError("HOLD_NO_LOCAL_LEDGER")
    companion = adapter.Companion(EmptyLedger(), denied_runner)
    token = secrets.token_urlsafe(36)
    origin = "chrome-extension://" + "a" * 32
    if registered:
        interface = {'control_api' if control else 'read_api': routes}
        return server.Service(origin, token, companion, port=0, **interface,
                              bind_observer=bind_observer), origin, token
    companion.read = routes
    return server.Service(origin, token, companion, port=0), origin, token
