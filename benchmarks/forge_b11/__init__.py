"""FORGE B1.1, an opt-in transactional variant of the B1 `assembly.create`.

It lives outside `scripts/` because the B1 runtime digest covers everything there. A session is B1.1 only if its
bootstrap imports `start` from `forge_b11.ui`. Clients use `forge_b11.client.SessionB11`. Owner commands, grants,
previews, journal and HOLD rules are the unchanged B1 ones.
"""
EDITION = 'forge-b11/1'
