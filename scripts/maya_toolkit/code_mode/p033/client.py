"""Bound client for one owned P04 service. Lost submit results resolve by status."""
import http.client
import json
import time

from ..core import Fault
from ..p031.reconciliation import Baseline, canonical, digest, request_for
from ..p031.registry import VERSION, OPERATIONS
from .service import PREFIX, RESERVED, ROUTES


class OwnedClient:
    schema = "forge-native-read/0.1"
    prefix = PREFIX
    routes = ROUTES
    def __init__(self, service, origin, token, ticket, principal):
        self.service, self.origin, self.token, self.ticket = service, origin, token, ticket
        self.principal = principal
        self.port = service.server.server_port
        if self.port in RESERVED or service.server.server_address != ("127.0.0.1", self.port):
            raise Fault("OWNED_EPHEMERAL_P04_REQUIRED")

    def available(self):
        return self.service.thread.is_alive()

    def wire(self, route, body):
        if route not in self.routes or not self.available():
            raise Fault("OWNED_P04_UNAVAILABLE")
        encoded = canonical(dict(ticket=self.ticket, body=body))
        if len(encoded) > 1024:
            raise Fault("REQUEST_LIMIT")
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            conn.request("POST", self.prefix + route, body=encoded, headers={
                "Origin": self.origin, "Authorization": "Bearer " + self.token,
                "Content-Type": "application/json", "Host": f"127.0.0.1:{self.port}"})
            response = conn.getresponse()
            raw = response.read(160 * 1024 + 1)
            if len(raw) > 160 * 1024:
                raise Fault("REPLY_LIMIT")
            data = json.loads(raw)
            if response.status != 200:
                raise Fault(data.get("reason", "RPC_REJECTED"))
            if data.get("schema") != self.schema:
                raise Fault("RPC_SCHEMA")
            return data
        except (OSError, http.client.HTTPException, ValueError) as exc:
            if isinstance(exc, Fault):
                raise
            raise Fault("RPC_TRANSPORT_UNCONFIRMED") from exc
        finally:
            conn.close()

    def context(self):
        data = self.wire("context", {})
        context = Baseline(**data["context"])
        if (data.get("client_id") != self.principal.client_id or context.session_id != self.principal.session_id
                or data.get("registry_version") != VERSION or data.get("operations") != sorted(OPERATIONS)
                or data.get("scope") != "DISPOSABLE_FIXTURE"):
            raise Fault("RPC_CONTEXT")
        return context

    def request(self, operation, baseline=None):
        return request_for(baseline or self.context(), self.principal, operation, timeout=30)

    def receipt(self, route, request):
        row = self.wire(route, request if route == "submit" else {"request_id": request["request_id"]})
        expected = {k:request[k] for k in ("session_id","scene_id","revision","bridge_generation","fingerprint","client_id")}
        if (row.get("request_id") != request["request_id"] or row.get("operation") != request["operation"]
            or row.get("binding") != expected or row.get("payload_sha256") != digest(request)):
            raise Fault("RPC_RECEIPT_BINDING")
        return row

    def read(self, operation, baseline=None):
        request = self.request(operation, baseline)
        try:
            row = self.receipt("submit", request)
        except Fault as exc:
            if str(exc) != "RPC_TRANSPORT_UNCONFIRMED":
                raise
            row = self.receipt("status", request)
        deadline = time.monotonic() + 30
        while row.get("state") in ("ACCEPTED", "QUEUED", "RUNNING"):
            if time.monotonic() >= deadline:
                raise Fault("RPC_TIMEOUT_UNCONFIRMED")
            time.sleep(.04)
            row = self.receipt("status", request)
        if row.get("state") != "COMPLETED" or row.get("checks") != "COMPLETE" or row.get("preservation") != "PASS":
            raise Fault("RPC_READ_UNCONFIRMED")
        return row["result"]
