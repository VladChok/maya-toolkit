"""Create inert P1.3 demonstration ZIPs; never import or execute their contents."""
from pathlib import Path
import argparse
import hashlib
import json
import struct
import zlib
from zipfile import ZipFile, ZIP_DEFLATED


def png():
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))
    pixels = b''.join(b'\0' + bytes((230, 166, 56, 255)) * 16 for _ in range(16))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', 16, 16, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(pixels)) + chunk(b'IEND', b''))


def build(destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    common = {
        'README.md': b'# Synthetic Center Pivot fixture\nModeling / pivot demonstration only.\nMaya and Qt compatibility UNKNOWN. Never execute these fixtures.\n',
        'LICENSE.txt': b'ToolVault synthetic test fixture. No third-party tool payload.\n',
        'icon.png': png(),
    }
    bundles = {
        'CenterPivot_fixture_v1.zip': {**common, 'center_pivot.py': b'"""Synthetic modeling fixture, not a real pivot tool."""\nimport maya.cmds as cmds\nraise RuntimeError("P13_FIXTURE_MUST_NEVER_EXECUTE_V1")\n'},
        'CenterPivot_fixture_v2.zip': {**common, 'center_pivot.py': b'"""Synthetic modeling fixture version 2, not a real pivot tool."""\nimport maya.cmds as cmds\nraise RuntimeError("P13_FIXTURE_MUST_NEVER_EXECUTE_V2")\n'},
        'MyUVTools_fixture.zip': {
            'README.md': b'# Synthetic UV package\nTwo explicit actions plus support modules. Compatibility UNKNOWN.\n',
            'uv_inspect.py': b'"""Synthetic UV inspect action."""\nfrom support import math_utils\nraise RuntimeError("P13_FIXTURE_MUST_NEVER_EXECUTE_UV")\n',
            'uv_layout.mel': b'// Synthetic UV action; do not execute.\nerror "P13_FIXTURE_MUST_NEVER_EXECUTE_MEL";\n',
            'support/__init__.py': b'# Synthetic support module, not an action.\n',
            'support/math_utils.py': b'def fixture_identity(value):\n    return value\n',
            'icon.png': png(),
        },
        'BenignMEL_fixture.zip': {
            'README.md': b'# Synthetic MEL modeling fixture\nNo execution authorized.\n',
            'model_fixture.mel': b'// Synthetic MEL fixture only.\nerror "P13_FIXTURE_MUST_NEVER_EXECUTE_MEL";\n',
        },
    }
    records = []
    for name, members in bundles.items():
        target = destination / name
        if target.exists():
            raise FileExistsError('Refusing to overwrite a fixture archive: ' + name)
        with ZipFile(target, 'x', compression=ZIP_DEFLATED) as archive:
            for member, content in members.items():
                archive.writestr(member, content)
        records.append({'archive': name, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
                        'members': {name: hashlib.sha256(data).hexdigest() for name, data in members.items()},
                        'execution': 'DENY', 'purpose': 'Synthetic offline intake fixture, not a working Maya tool'})
    (destination / 'fixtures.json').write_text(json.dumps({'schema': 'toolvault-p13-fixtures/1', 'archives': records}, indent=2) + '\n', encoding='utf-8')
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.out), indent=2))
