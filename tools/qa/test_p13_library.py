"""Offline managed-library tests. Synthetic payloads are never executed/imported."""
import binascii
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from toolvault.managed_p13 import library as module
from toolvault.managed_p13.library import ManagedLibrary, LibraryError


def png():
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", binascii.crc32(kind + body) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(b"\0\x10\x20\x30\xff")) + chunk(b"IEND", b"")


class ManagedLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="toolvault-p13-qa-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.library = ManagedLibrary(self.base / "owned-library", create=True)

    def archive(self, files=None, name="Pivot_v1.zip", compression=zipfile.ZIP_DEFLATED):
        path = self.base / name
        files = files or {"pivot.py": b"raise RuntimeError('PAYLOAD_MUST_NEVER_RUN')\n", "README.md": b"Modeling fixture", "icon.png": png()}
        with zipfile.ZipFile(path, "w", compression=compression) as stream:
            for key, value in files.items():
                info = zipfile.ZipInfo(key)
                info.filename = key  # preserve hostile backslash bytes on Windows
                info.orig_filename = key
                info.compress_type = compression
                stream.writestr(info, value)
        return path

    def install(self, path=None):
        preview = self.library.inspect_zip(path or self.archive())
        return self.library.install(preview["token"], "Pivot", "Model", [preview["entrypoints"][0]["path"]], confirmed=True)

    def test_full_cycle_persistence_update_preferences_rollback_disable_remove(self):
        source = self.archive()
        original = source.read_bytes()
        preview = self.library.inspect_zip(source)
        self.assertFalse(preview["blocked"])
        self.assertEqual(preview["category_suggestion"], "Model")
        self.assertEqual(self.library.preview_text(preview["token"], "README.md"), "Modeling fixture")
        with self.assertRaises(LibraryError): self.library.install(preview["token"], "Pivot", "Model", ["pivot.py"])
        package = self.library.install(preview["token"], "Pivot", "Model", ["pivot.py"], confirmed=True)
        pid, first = package["package_id"], package["current_version"]
        edited = self.library.edit(pid, {"title": "Daily pivot", "category": "Utilities", "description": "Owner note", "tags": ["daily"], "favorite": True, "icon": "icon.png"})
        self.assertEqual(self.library.icon_bytes(pid), png())
        self.library.add_category("Empty custom category")
        self.library.set_settings({"query": "pivot", "category": "Utilities", "layout": "list", "favoritesOnly": True, "selectedId": pid})
        restarted = ManagedLibrary(self.library.root)
        self.assertEqual(restarted.get_package(pid)["title"], "Daily pivot")
        self.assertIn("Empty custom category", restarted.list_categories())
        self.assertEqual(restarted.get_settings()["layout"], "list")
        v2 = self.archive({"pivot.py": b"raise RuntimeError('V2_MUST_NEVER_RUN')\n", "README.md": b"new version"}, "Pivot_v2.zip")
        candidate = restarted.inspect_zip(v2)
        updated = restarted.install(candidate["token"], "Ignored replacement title", "Unsorted", ["pivot.py"], update_package_id=pid, confirmed=True)
        self.assertEqual(updated["title"], "Daily pivot")
        self.assertEqual(updated["category"], "Utilities")
        self.assertTrue(updated["favorite"])
        self.assertEqual(updated["icon"], "icon.png")
        self.assertIsNone(restarted.icon_bytes(pid))  # preference survives even if new ZIP lacks asset
        self.assertEqual(len(updated["versions"]), 2)
        restored = restarted.rollback(pid, first)
        self.assertEqual(restored["current_version"], first)
        self.assertEqual(restarted.icon_bytes(pid), png())
        self.assertGreater(restored["trust_revision"], edited["trust_revision"])
        self.assertFalse(restarted.set_enabled(pid, False)["enabled"])
        self.assertTrue(restarted.set_enabled(pid, True)["enabled"])
        removed = restarted.uninstall(pid)
        self.assertTrue(removed["removed"]); self.assertIsNone(removed["current_version"])
        self.assertEqual(restarted.list_packages(), [])
        retained = ManagedLibrary(self.library.root).get_package(pid)
        self.assertEqual(len(retained["versions"]), 2)
        self.assertTrue(retained["favorite"])
        self.assertEqual(retained["execution_policy"], "DENY")
        self.assertEqual(retained["approval"], "NOT_GRANTED")
        self.assertEqual(source.read_bytes(), original)
        reimport = restarted.inspect_zip(self.archive())
        restored = restarted.install(reimport["token"], "Ignored", "UV", ["pivot.py"], confirmed=True)
        self.assertTrue(restored["restored"])
        self.assertEqual(restored["package_id"], pid)
        self.assertEqual(restored["category"], "Utilities")
        self.assertTrue(restored["favorite"])

    def test_multifile_two_actions_support_and_mel_no_execution(self):
        path = self.archive({"tools/first.py": b"import support\ndef show(): pass\n", "tools/second.mel": b'error "NEVER_EXECUTE";',
                             "tools/__init__.py": b"", "tools/support/__init__.py": b"", "README.md": b"Two explicit actions"})
        preview = self.library.inspect_zip(path)
        candidates = {e["path"] for e in preview["entrypoints"]}
        self.assertEqual(candidates, {"tools/first.py", "tools/second.mel"})
        package = self.library.install(preview["token"], "Two tools", "UV", sorted(candidates), confirmed=True)
        self.assertEqual(len(package["versions"][0]["entrypoints"]), 2)
        self.assertIn("NEVER_EXECUTE", self.library.version_text(package["package_id"], package["current_version"], "tools/second.mel"))
        one = self.library.install(preview["token"], "Keep", "UV", ["tools/first.py"], update_package_id=package["package_id"], confirmed=True)
        self.assertEqual(len(one["versions"]), 1)
        self.assertEqual(one["versions"][0]["entrypoints"], ["tools/first.py"])
        two = self.library.install(preview["token"], "Keep", "UV", sorted(candidates), update_package_id=package["package_id"], confirmed=True)
        self.assertEqual(two["current_version"], one["current_version"])
        self.assertEqual(len(two["versions"]), 1)
        self.assertEqual(len(two["versions"][0]["entrypoints"]), 2)

    def test_snapshot_toctou_substitution_and_dedupe_by_content(self):
        path = self.archive()
        preview = self.library.inspect_zip(path)
        path.write_bytes(b"SOURCE_REPLACED_AFTER_INSPECT")
        package = self.library.install(preview["token"], "Original", "Model", ["pivot.py"], confirmed=True)
        text = self.library.version_text(package["package_id"], package["current_version"], "pivot.py")
        self.assertIn("PAYLOAD_MUST_NEVER_RUN", text)
        duplicate = self.library.inspect_zip(self.archive(name="renamed.zip", compression=zipfile.ZIP_STORED))
        existing = self.library.install(duplicate["token"], "Do not duplicate", "UV", ["pivot.py"], confirmed=True)
        self.assertTrue(existing["deduplicated"])
        self.assertEqual(existing["package_id"], package["package_id"])
        self.assertEqual(len(self.library.list_packages()), 1)

    def test_precommit_failure_retains_old_pointer_and_recovers_stages(self):
        package = self.install()
        before = (self.library.root / "state.json").read_bytes()
        preview = self.library.inspect_zip(self.archive({"new.py": b"raise RuntimeError('NEW_NEVER_RUN')"}, "new.zip"))
        with patch.object(self.library, "_commit_state", side_effect=OSError("injected before commit")):
            with self.assertRaises(OSError): self.library.install(preview["token"], "New", "Anim", ["new.py"], confirmed=True)
        self.assertEqual((self.library.root / "state.json").read_bytes(), before)
        restarted = ManagedLibrary(self.library.root)
        self.assertEqual(restarted.list_packages()[0]["package_id"], package["package_id"])
        self.assertEqual(list((self.library.root / "staging").iterdir()), [])
        self.assertTrue(list((self.library.root / "quarantine").iterdir()))

    def test_corrupt_payload_blocks_read_mutation_and_restart(self):
        package = self.install()
        path = self.library.root / "objects" / package["current_version"] / "payload/pivot.py"
        path.write_bytes(b"CORRUPTED")
        before = (self.library.root / "state.json").read_bytes()
        with self.assertRaises(LibraryError): self.library.edit(package["package_id"], {"title": "Must not save"})
        with self.assertRaises(LibraryError): ManagedLibrary(self.library.root)
        self.assertEqual(before, (self.library.root / "state.json").read_bytes())

    def test_concurrent_writer_refused_without_stealing_lock(self):
        with self.library._locked():
            with self.assertRaises(LibraryError): ManagedLibrary(self.library.root)
            with self.assertRaises(LibraryError): self.library.list_packages()
        self.assertEqual(self.library.list_packages(), [])

    def test_category_limit_is_enforced_before_commit_for_edit_and_install(self):
        package = self.install()
        for n in range(128 - len(self.library.list_categories())): self.library.add_category("Category " + str(n))
        before = (self.library.root / "state.json").read_bytes()
        with self.assertRaises(LibraryError): self.library.edit(package["package_id"], {"category": "129th"})
        preview = self.library.inspect_zip(self.archive({"other.py": b"pass"}, "other.zip"))
        with self.assertRaises(LibraryError): self.library.install(preview["token"], "Other", "129th", ["other.py"], confirmed=True)
        self.assertEqual(before, (self.library.root / "state.json").read_bytes())
        self.assertEqual(len(ManagedLibrary(self.library.root).list_categories()), 128)

    def test_png_icon_persists_and_rejects_crc_bombs_paths(self):
        package = self.install()
        pid = package["package_id"]
        result = self.library.set_icon(pid, png())
        self.assertTrue(result["icon"].startswith("blob:"))
        self.assertEqual(ManagedLibrary(self.library.root).icon_bytes(pid), png())
        for raw in (b"not PNG", png() + b"trailing", png()[:-1] + b"X"):
            with self.assertRaises(LibraryError): self.library.set_icon(pid, raw)
        for icon in ("../escaped.png", "C:/outside.png", "not-present.png", "icon.svg"):
            with self.assertRaises(LibraryError): self.library.edit(pid, {"icon": icon})

    def test_unsafe_names_types_collisions_and_content_refused_no_escape(self):
        cases = ["../escaped.py", "/absolute.py", "C:/absolute.py", "\\\\server\\file.py", "a\\b.py", "foo:ads.py",
                 "CON.py", "CONIN$.py", "CONOUT$.py", "con .py", "COM¹.py", "LPT².py", "trail .py ", "a/./b.py", "a/../../b.py",
                 "native.mll", "run.exe", "other.zip", "user.pth", "run.bat", "page.svg"]
        for n, member in enumerate(cases):
            with self.subTest(member=member):
                with self.assertRaises(LibraryError): self.library.inspect_zip(self.archive({member: b"pass"}, f"unsafe-{n}.zip"))
        for files in ({"A.py": b"pass", "a.py": b"pass"}, {"x": b"pass", "x/a.py": b"pass"}, {"A/a.py": b"pass", "a/b.py": b"pass"}):
            with self.assertRaises(LibraryError): self.library.inspect_zip(self.archive(files, "collision.zip"))
        for raw in (b"MZfake", b"PK\x03\x04fake", b"\0binary"):
            with self.assertRaises(LibraryError): self.library.inspect_zip(self.archive({"disguised.py": raw}, "disguised.zip"))
        self.assertFalse((self.base / "escaped.py").exists())
        self.assertEqual(self.library.list_packages(), [])

    def test_symlink_reparse_extra_encryption_ratio_and_size_limits(self):
        for n, info in enumerate([zipfile.ZipInfo("link.py"), zipfile.ZipInfo("reparse.py"), zipfile.ZipInfo("extra.py")]):
            if n == 0: info.create_system = 3; info.external_attr = (stat.S_IFLNK | 0o777) << 16
            if n == 1: info.external_attr |= 0x400
            if n == 2: info.extra = struct.pack("<HH", 0x000d, 0)
            path = self.base / f"attr-{n}.zip"
            with zipfile.ZipFile(path, "w") as stream: stream.writestr(info, b"pass")
            with self.assertRaises(LibraryError): self.library.inspect_zip(path)
        with self.assertRaises(LibraryError): self.library.inspect_zip(self.archive({"bomb.py": b"A" * 100000}, "bomb.zip"))
        encrypted = self.archive({"locked.py": b"pass"}, "encrypted.zip")
        raw = bytearray(encrypted.read_bytes())
        raw[6:8] = struct.pack("<H", struct.unpack("<H", raw[6:8])[0] | 1)
        central = raw.index(b"PK\x01\x02")
        raw[central + 8:central + 10] = struct.pack("<H", struct.unpack("<H", raw[central + 8:central + 10])[0] | 1)
        encrypted.write_bytes(raw)
        with self.assertRaises(LibraryError): self.library.inspect_zip(encrypted)
        with patch.object(module, "MAX_MEMBER", 2):
            with self.assertRaises(LibraryError): self.library.inspect_zip(self.archive({"large.py": b"pass"}, "size.zip"))
        with patch.object(module, "MAX_FILES", 1):
            with self.assertRaises(LibraryError): self.library.inspect_zip(self.archive({"one.py": b"pass", "two.py": b"pass"}, "count.zip"))

    def test_mod_and_startup_hooks_are_hold_and_no_automatic_entrypoint(self):
        for name in ("userSetup.py", "setup.py", "install.py", "plugin.mod"):
            preview = self.library.inspect_zip(self.archive({name: b"pass", "normal.py": b"pass"}, "hold.zip"))
            self.assertTrue(preview["blocked"])
            with self.assertRaises(LibraryError): self.library.install(preview["token"], "Held", "System", ["normal.py"], confirmed=True)
        with self.assertRaises(LibraryError): self.library.install("unknown-token", "Bad", "System", ["normal.py"], confirmed=True)

    def test_root_boundaries_marker_and_unowned_stage_fail_closed(self):
        if os.name == "nt":
            import ctypes
            local_zip = self.archive()
            with patch.object(ctypes.windll.kernel32, "GetDriveTypeW", return_value=4), patch.object(module, "_read") as reader:
                with self.assertRaises(LibraryError): self.library.inspect_zip(local_zip)
                reader.assert_not_called()
        with self.assertRaises(LibraryError): ManagedLibrary(Path("relative"), create=True)
        with self.assertRaises(LibraryError): ManagedLibrary(self.base / "maya/profile", create=True)
        occupied = self.base / "occupied"; occupied.mkdir(); (occupied / "keep.txt").write_text("untouched")
        with self.assertRaises(LibraryError): ManagedLibrary(occupied, create=True)
        self.assertEqual((occupied / "keep.txt").read_text(), "untouched")
        with self.assertRaises(LibraryError): ManagedLibrary(self.base / "not-initialized")
        stage = self.library.root / "staging/stage-"  # invalid name never gets moved or removed
        stage.mkdir(); (stage / "foreign.txt").write_text("retain evidence")
        with self.assertRaises(LibraryError): ManagedLibrary(self.library.root)
        self.assertTrue((stage / "foreign.txt").exists())


if __name__ == "__main__": unittest.main()
