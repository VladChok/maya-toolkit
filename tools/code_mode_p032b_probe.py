"""Fixed pre-GUI import resolution check using the staged mayapy executable."""
import ast
import importlib.util
import json
import socket
from pathlib import Path
import sys


def inspect_runtime(stage):
    module = stage / "Python/Lib/site-packages/maya/app/general/CommandPort.py"
    resolved = Path(importlib.util.find_spec("maya.app.general.CommandPort").origin).resolve()
    body = next(n.body for n in ast.parse(resolved.read_bytes()).body
                if isinstance(n, ast.FunctionDef) and n.name == "openCommandPort")
    blocked = (len(body) == 1 and isinstance(body[0], ast.Return)
               and isinstance(body[0].value, ast.Constant)
               and body[0].value.value == "FORGE_DISPOSABLE_COMMAND_PORT_DISABLED")
    paths = [Path(p).resolve() for p in sys.path]
    guard = sys.modules.get("sitecustomize")
    if guard is None or not getattr(guard, "FORGE_BIND_GUARD", False):
        raise RuntimeError("PRE_STARTUP_BIND_GUARD_MISSING")
    # Synthetic audit notification: exercise the real hook without calling bind.
    try:
        sys.audit("socket.bind", None, ("127.0.0.1", 50007))
    except PermissionError as exc:
        denied = str(exc) == "FORGE_DISPOSABLE_BIND_DENIED"
    else:
        denied = False
    record = dict(user_site_off=bool(sys.flags.no_user_site),
                  startup_bind_denied=denied,
                  private_paths=all(p.is_relative_to(stage) or p == Path(__file__).resolve().parent for p in paths),
                  exact_guard=blocked and resolved == module,
                  executable_matches=Path(sys.executable).resolve() == stage / "bin/mayapy.exe")
    if not all(record.values()):
        raise RuntimeError("PRIVATE_RUNTIME_REQUIRED " + json.dumps(record))
    return dict(record, status="PASS", python=sys.version.split()[0])


if __name__ == "__main__":
    print(json.dumps(inspect_runtime(Path(sys.argv[1]).resolve())))
