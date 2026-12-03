"""Render a one-process Maya Source Script file. Called by the private fixture controller."""
import base64
import hashlib
import json


def render(entry, ticket, target):
    # Embed the reviewed bytes. Maya never resolves a relative Python module or a second script on disk.
    raw = entry.read_bytes()
    pin = hashlib.sha256(raw).hexdigest()
    payload = base64.b64encode(raw).decode("ascii")
    command = "\n".join((
        "def _forge_open_reviewed():",
        "    import base64, hashlib, json",
        f"    source = base64.b64decode({payload!r})",
        f"    if hashlib.sha256(source).hexdigest() != {pin!r}: raise ValueError('ENTRY_HASH')",
        "    scope = {'__name__': 'forge_reviewed_owner_entry'}",
        "    exec(compile(source, '<FORGE reviewed owner entry>', 'exec'), scope)",
        f"    scope['preview'](json.loads({json.dumps(ticket, sort_keys=True)!r}))",
        "_forge_open_reviewed()",
    ))
    # No global Maya name is installed. 'source' invokes only this fixed payload.
    snippet = "exec(" + repr(command) + ", {})"
    with target.open("x", encoding="ascii", newline="\n") as stream:
        stream.write("python(" + json.dumps(snippet, ensure_ascii=True) + ");\n")
    return hashlib.sha256(target.read_bytes()).hexdigest()
