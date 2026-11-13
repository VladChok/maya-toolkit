"""Installed only as sitecustomize in the disposable copy. No Maya imports."""
import os
import sys


# Only a fixed QA-owned P04 server may consume this one-shot bind permission.
# Default-port allocation/direct socket binds have no grant, including at startup.
_authorized_socket = None
_used = False


def _audit(event, args):
    global _used
    if event == "socket.bind":
        sock, address = args
        if sock is _authorized_socket and address == ("127.0.0.1", 0) and not _used:
            _used = True
            return
        raise PermissionError("FORGE_DISPOSABLE_BIND_DENIED")


def allow_owned_service(sock):
    global _authorized_socket
    if _authorized_socket is not None or _used:
        raise RuntimeError("ONE_QA_SERVICE_ONLY")
    _authorized_socket = sock


sys.addaudithook(_audit)
FORGE_BIND_GUARD = True
