"""A fixed fault injection for one request on an owned disposable P04 service."""
import http.client
import os
import socket
import struct
import threading

from ..p031.reconciliation import canonical
from .service import PREFIX, ReadRoutes


class BeforeAck(ReadRoutes):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.request_id = None
        self.durable = threading.Event()
        self.released = threading.Event()

    def handle(self, operation, envelope):
        receipt = super().handle(operation, envelope)
        if operation == "submit" and receipt.get("request_id") == self.request_id:
            if receipt["state"] != "QUEUED":
                raise RuntimeError("EXPECTED_DURABLE_QUEUE")
            # P04 has not called Handler.reply yet. Other HTTP slots and Maya's
            # original timer remain independent of this thread.
            self.durable.set()
            if not self.released.wait(2):
                raise RuntimeError("FAULT_TEST_DEADLINE")
        return receipt


def lose_submit_response(client, request, gate):
    if not client.available() or gate.request_id is not None:
        raise RuntimeError("OWNED_FAULT_TEST_ONLY")
    gate.request_id = request["request_id"]
    connection = http.client.HTTPConnection("127.0.0.1", client.port, timeout=2)
    try:
        connection.request("POST", PREFIX+"submit", body=canonical(dict(ticket=client.ticket,body=request)),
            headers={"Host":f"127.0.0.1:{client.port}","Origin":client.origin,
                     "Authorization":"Bearer "+client.token,"Content-Type":"application/json"})
        if not gate.durable.wait(2):
            raise RuntimeError("DURABLE_BEFORE_ACK_UNCONFIRMED")
        local_port = connection.sock.getsockname()[1]
        linger = struct.pack("HH" if os.name=="nt" else "ii", 1, 0)
        connection.sock.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,linger)
        connection.close()  # Actual abortive close before the server may write the ACK.
    finally:
        connection.close()
        gate.released.set()
    return dict(request_id=request["request_id"], local_port=local_port, server_port=client.port,
                durable_before_reset=True, admission_http_replies_read=0, submit_count=1,
                socket_close="TCP_ABORTIVE_LINGER_ZERO", client_observed_state="UNKNOWN")
