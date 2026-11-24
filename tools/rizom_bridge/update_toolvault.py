"""Attach the accepted release to the existing MAYA-015 ToolVault catalog row."""
import argparse
import json
import os
import tempfile
from pathlib import Path


def update(path):
    original = path.read_bytes()
    newline = "\r\n" if b"\r\n" in original else "\n"
    source = original.decode("utf-8").replace("\r\n", "\n")
    catalog = json.loads(source)
    entries = catalog["entries"]
    target, = (entry for entry in entries if entry["tool_id"] == "MAYA-015")
    if target["title"] != "RizomUV Bridge":
        raise ValueError("Unexpected ToolVault identity")
    before = json.dumps(target, indent=2, ensure_ascii=False).replace("\n", "\n    ")
    assert source.count(before) == 1
    spec = {"version": "v1.2.0", "status": "STABLE_ACCEPTED", "source": "P02.2",
            "tag": "rizom-bridge-v1.2.0", "repository": "VladChok/maya-toolkit",
            "entrypoint": "RizomBridge.RizomUVBridge.run", "clear_group": "UV",
            "evidence": "docs/tools/rizom-bridge/qa-evidence.json"}
    if "production_release" in target:
        if target["production_release"] == spec:
            return
        raise ValueError("A different production release is already recorded")
    target["production_release"] = spec
    target["versions"].append({
        "lane": "VERIFIED_PRODUCTION_RELEASE", "value": spec["version"],
        "source_commit": spec["tag"], "primary_git_blob_sha": None, "sha256": None,
        "hash_scope": "Per-file SHA-256 in tools/rizom_bridge/manifest.json",
        "source_refs": [], "variants": [],
    })
    target["tests"]["historical_reports"].append({
        "release": spec["version"], "basis": "Recorded native Maya 2026.3 / RizomUV 2025 regression QA",
        "launch": "CLEAR → UV", "evidence": spec["evidence"],
    })
    replacement = json.dumps(target, indent=2, ensure_ascii=False).replace("\n", "\n    ")
    updated = source.replace(before, replacement, 1)
    assert json.loads(updated) == catalog
    fd, name = tempfile.mkstemp(prefix=".toolvault-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(updated.replace("\n", newline).encode("utf-8"))
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("catalog", type=Path)
    update(cli.parse_args().catalog)
