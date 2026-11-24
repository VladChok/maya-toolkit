"""Register the accepted source archive through ToolVault ManagedLibrary."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("toolvault_checkout", type=Path)
    parser.add_argument("library", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.toolvault_checkout.resolve()))
    from toolvault.managed_p13.library import ManagedLibrary

    here = Path(__file__).resolve().parent
    repo = here.parents[1]
    manifest = json.loads((here / "manifest.json").read_bytes())
    archive = args.archive.resolve()
    files = {}
    for name, checksum in manifest["files"].items():
        if name.startswith("SmartMirror/"):
            payload = (repo / "scripts" / name).read_bytes()
            if hashlib.sha256(payload).hexdigest() != checksum:
                raise SystemExit(f"Checksum mismatch: {name}")
            files[name] = payload
    files["README.md"] = (repo / "docs/tools/smartmirror/README.md").read_bytes()
    with ZipFile(archive, "x", ZIP_DEFLATED) as handle:
        for name, payload in files.items():
            handle.writestr(name, payload)

    library = ManagedLibrary(args.library.resolve())
    packages = library.list_packages(include_removed=True)

    def is_smartmirror(package):
        title = re.sub(r"[^a-z0-9]", "", package["title"].casefold())
        return bool(re.fullmatch(r"smartmirror(?:v?[0-9]+)?", title)) or any(
            file["path"].casefold().endswith("smartmirror/ui.py")
            for version in package["versions"] for file in version["files"]
        )

    matches = [package for package in packages if is_smartmirror(package)]
    if len(matches) > 1:
        raise SystemExit("Multiple SmartMirror identities found in ToolVault")
    existing = matches[0] if matches else None
    preview = library.inspect_zip(archive)
    if preview["blocked"]:
        raise SystemExit(preview["blocked_reasons"])
    if args.dry_run:
        print(json.dumps({"candidate": existing and existing["package_id"],
                          "content_sha256": preview["content_sha256"]}))
        return
    entrypoints = ["SmartMirror/ui.py"]
    version = preview["content_sha256"]
    current = next((v for v in existing["versions"] if v["version_id"] == version), None) if existing else None
    if (existing and not existing["removed"] and existing["current_version"] == version
            and current["entrypoints"] == entrypoints):
        package = existing
    else:
        package = library.install(
            preview["token"], "SmartMirror", "Model", entrypoints,
            update_package_id=existing["package_id"] if existing else None, confirmed=True,
        )
    description = "SmartMirror V1.0 stable (P02.1). Launch through CLEAR. Source archive for Maya 2026.3."
    if package["description"] != description:
        package = library.edit(package["package_id"], {"description": description})
    after = library.list_packages(include_removed=True)
    unrelated = [item for item in after if item["package_id"] != package["package_id"]]
    before_unrelated = [item for item in packages if item["package_id"] != package["package_id"]]
    assert unrelated == before_unrelated
    assert sum(is_smartmirror(row) for row in after) == 1
    assert package["execution_policy"] == "DENY" and package["approval"] == "NOT_GRANTED"
    print(json.dumps({"package_id": package["package_id"], "version": "1.0.0",
                      "content_sha256": package["current_version"], "category": package["category"],
                      "execution_policy": package["execution_policy"], "entries": 1}, indent=2))


if __name__ == "__main__":
    main()
