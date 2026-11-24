"""Recreate the accepted CLEAR release from archived SmartMirror and matching CLEAR bytes."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clear_release", type=Path, help="Any CLEAR release matching the archived clear/ hashes")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    scripts = here.parents[1] / "scripts"
    manifest = (here / "manifest.json").read_bytes()
    entries = {"manifest.json": manifest}
    for name, checksum in json.loads(manifest)["files"].items():
        root = scripts if name.startswith("SmartMirror/") else args.clear_release
        payload = (root / name).read_bytes()
        if hashlib.sha256(payload).hexdigest() != checksum:
            raise SystemExit(f"Checksum mismatch: {name}")
        entries[name] = payload
    with ZipFile(args.output, "x", ZIP_DEFLATED) as archive:
        for name, payload in entries.items():
            archive.writestr(name, payload)


if __name__ == "__main__":
    main()
