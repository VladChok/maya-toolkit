"""Only the byte-preserving portable exporter opts into this indexed format."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from maya_toolkit.mirror_texture_transfer.files import read_png, sha256
from maya_toolkit.mirror_texture_transfer.geometry import Diagnostic

def indexed(pixel=1, palette=True):
    def chunk(tag, payload):
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag+payload))
    return (bytes.fromhex("89504e470d0a1a0a") + chunk(b"IHDR", struct.pack(">IIBBBBB",1,1,8,3,0,0,0))
            + (chunk(b"PLTE", bytes.fromhex("000000ffe000")) if palette else b"")
            + chunk(b"IDAT",zlib.compress(bytes([0,pixel]))) + chunk(b"IEND",b""))

class PortablePaletteTests(unittest.TestCase):
    def test_verified_without_reencoding_or_enabling_texture_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"map.png"
            path.write_bytes(indexed())
            with self.assertRaises(Diagnostic):
                read_png(path)
            rgba,_,digest=read_png(path,allow_indexed=True)
            self.assertEqual(rgba.tolist(),[[[255,224,0,255]]])
            self.assertEqual(digest,sha256(path))
            self.assertEqual(path.read_bytes(),indexed())

    def test_missing_entry_palette_and_corrupt_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"bad.png"
            broken=bytearray(indexed())
            broken[45]^=1
            for data in (indexed(2),indexed(palette=False),broken,indexed()[:-12]):
                with self.subTest(data=data),self.assertRaises(Diagnostic):
                    path.write_bytes(data)
                    read_png(path,allow_indexed=True)
