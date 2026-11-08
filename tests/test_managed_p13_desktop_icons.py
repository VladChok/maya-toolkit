"""Native image lifetime regression isolated from the test runner process.

No Maya, UI launch, package source import or network request. The fixture is an
authored 1×1 PNG; imported code is only the reviewed desktop/core implementation.
"""
from pathlib import Path
import os
import subprocess
import sys
import unittest


class DesktopIconLifetimeTests(unittest.TestCase):
    def test_clean_icon_backing_bytes_survive_collection_in_subprocess(self):
        root = Path(__file__).resolve().parents[1]
        program = r'''
import binascii, gc, struct, sys, zlib
sys.path.insert(0, sys.argv[1])
from toolvault.managed_p13.desktop import _clean_icon
from toolvault.managed_p13.library import _png
def chunk(name, body):
    return struct.pack('>I', len(body)) + name + body + struct.pack('>I', binascii.crc32(name + body) & 0xffffffff)
raw = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b'\0\xff\0\0\xff')) + chunk(b'IEND', b'')
for count in range(32):
    gc.collect()
    result = _clean_icon(raw)
    assert _png(result) == result
    assert result.startswith(b'\x89PNG\r\n\x1a\n')
print('ICON_BUFFER_LIFETIME_PASS 32')
'''
        environment = dict(os.environ)
        environment["QT_QPA_PLATFORM"] = "offscreen"  # Test-only, no product flag.
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "faulthandler", "-c", program, str(root)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, env=environment,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0)
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode("utf-8", "replace")[-4000:])
        self.assertIn(b"ICON_BUFFER_LIFETIME_PASS 32", result.stdout)


if __name__ == "__main__":
    unittest.main()
