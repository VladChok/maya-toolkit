"""P1.4 synthetic source archives. Creation/copy only; never execute payloads."""
from pathlib import Path
import argparse
import hashlib
import json
from zipfile import ZipFile, ZIP_DEFLATED


def build(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    metadata = json.dumps({'name': 'P1.4 harmless print fixture', 'category': 'System',
        'description': 'Synthetic top-level print; no offline execution is authorized.',
        'dependencies': [], 'maya_min': '2026.3', 'maya_max': '2026.3'}, sort_keys=True).encode()
    fixtures = {
        'readonly-print.zip': {
            'print_fixture.py': b'print("TOOLVAULT_P14_BENIGN_FIXTURE")\n',
            'print_fixture.py.toolvault.json': metadata,
            'README.md': b'# Synthetic read-only fixture\nViewing source is not execution approval.\n',
        },
        'readonly-mel.zip': {
            'print_fixture.mel': b'print "TOOLVAULT_P14_BENIGN_MEL_FIXTURE";\n',
            'print_fixture.mel.toolvault.json': metadata,
        },
        'unsupported-functions.zip': {
            'function_only.py': b'def declared_only():\n    print("NOT_AN_INVOKED_ACTION")\n',
            'function_only.py.toolvault.json': metadata,
        },
        'unsupported-package.zip': {
            'main.py': b'from helpers import support\nprint("P14_UNSUPPORTED_PACKAGE_NOT_EXECUTABLE")\n',
            'main.py.toolvault.json': metadata,
            'helpers/__init__.py': b'# support module only\n',
            'helpers/support.py': b'VALUE = "support closure"\n',
            'second.py': b'raise RuntimeError("P14_UNAPPROVED_ACTION_MUST_NEVER_RUN")\n',
        },
    }
    records = []
    for name, members in fixtures.items():
        path = destination / name
        with ZipFile(path, 'x', compression=ZIP_DEFLATED) as archive:
            for member, data in members.items(): archive.writestr(member, data)
        records.append({'file': name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                        'members': {p: hashlib.sha256(raw).hexdigest() for p, raw in members.items()},
                        'runtime_test': 'NOT_RUN', 'execution_policy': 'DENY'})
    (destination / 'fixtures.json').write_text(json.dumps(records, indent=2) + '\n', encoding='utf-8')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.out), indent=2))
