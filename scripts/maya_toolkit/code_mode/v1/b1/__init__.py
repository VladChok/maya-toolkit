"""FORGE B1, an opt-in edition of V1 for a disposable Maya session.

B1 adds two things and edits no B0 module:
* `hierarchy` rows carry authoritative Maya reference provenance;
* `assembly.create` previews and applies 1-4 primitives as one write and one Undo chunk.

A session is B1 only if its bootstrap imports `start` from `v1.b1.ui` instead of `v1.ui`, in mode `v1-session`.
It is ready once `b1-session.json` exists. Clients run `v1/b1/mcp.py SESSION serve`. The owner issues
`grant-assembly` through `v1.b1.owner.submit`. `grant-inspect` and `grant-model` keep their B0 scope and
never admit an assembly.
"""
EDITION = 'forge-b1/1'
