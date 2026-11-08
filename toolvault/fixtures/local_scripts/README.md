# Isolated runtime fixtures

These are authored test tools, not the user's real library and not Maya runtime evidence. No fixture is automatically reviewed or approved by ToolVault. Metadata version bounds declare the intended test target; they do not prove compatibility.

- `version_probe.py`: reads `maya.cmds.about(version=True)` and prints `TOOLVAULT_PYTHON_PROBE_OK`.
- `version_probe.mel`: reads `about -version` and prints `TOOLVAULT_MEL_PROBE_OK`.
- `expected_error.py`: deliberately raises `RuntimeError` with `TOOLVAULT_EXPECTED_ERROR` before importing Maya or changing state.

Each source has a sidecar named `<source>.toolvault.json`. Review source and sidecar hashes independently before any separately authorized Maya test. No fixture writes scenes, user preferences, shelves, modules, hotkeys, plug-ins, or files. No fixture calls a subprocess or network API. MEL's local variable is declared in the current MEL evaluation scope; use an isolated session.

See [installation and rollback](../../../docs/toolvault/V1-INSTALL-ROLLBACK.md) and [runtime gates](../../../docs/toolvault/V1-BASELINE-AND-GATES.md).
