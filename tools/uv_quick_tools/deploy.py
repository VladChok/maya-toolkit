"""Replace only the audited UV Quick Tools source or restore its exact backup."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

BASELINE = "d2b5f9cc2977651e56a8c391bcd13a63e8b464f1682de9fe6792bff27ad375d2"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace(path, expected, data):
    if digest(path.read_bytes()) != expected:
        raise ValueError(f"Unexpected installed bytes: {path}")
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".uv_quick_tools-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        if digest(path.read_bytes()) != expected:
            raise ValueError(f"Installed file changed during staging: {path}")
        os.replace(temp, path)
        if path.read_bytes() != data:
            raise OSError(f"Replacement verification failed: {path}")
    finally:
        Path(temp).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "rollback"))
    parser.add_argument("destination", type=Path)
    parser.add_argument("backup", type=Path)
    args = parser.parse_args()
    target, backup = args.destination, args.backup
    if target.name != "uv_quick_tools.py" or target.resolve() == backup.resolve():
        parser.error("Specify distinct installation and backup paths")
    release = Path(__file__).with_name("uv_quick_tools.py").read_bytes()
    installed = target.read_bytes()
    if args.action == "install":
        if digest(installed) != BASELINE:
            raise ValueError("Installed bytes differ from the audited baseline")
        if not backup.exists():
            with backup.open("xb") as stream:
                stream.write(installed)
        if backup.read_bytes() != installed:
            raise ValueError("Backup differs from the audited baseline")
        replace(target, BASELINE, release)
    else:
        original = backup.read_bytes()
        if digest(original) != BASELINE:
            raise ValueError("Backup digest differs from the audited baseline")
        replace(target, digest(release), original)
    print(f"{args.action}: {digest(target.read_bytes())}")


if __name__ == "__main__":
    main()
