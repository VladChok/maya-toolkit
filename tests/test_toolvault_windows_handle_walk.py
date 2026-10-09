"""Real Windows/NTFS synthetic-tree proof and explicitly labeled mock checks."""
import ctypes
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from toolvault.core import windows_handle_walk as walker


@unittest.skipUnless(os.name == "nt", "real Windows proof requires Windows")
class WindowsHandleWalkProof(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / "root"
        self.root.mkdir()
        self.fs = ctypes.create_unicode_buffer(64)
        serial = ctypes.c_ulong()
        maximum = ctypes.c_ulong()
        flags = ctypes.c_ulong()
        ok = ctypes.windll.kernel32.GetVolumeInformationW(
            self.root.anchor, None, 0, ctypes.byref(serial),
            ctypes.byref(maximum), ctypes.byref(flags), self.fs, len(self.fs))
        if not ok or self.fs.value != "NTFS":
            self.skipTest("real proof requires local NTFS")
        self.handle = walker.open_root(self.root)
        self.addCleanup(walker._close, self.handle)

    def test_real_ntfs_metadata_only_unicode_and_nested_tree(self):
        (self.root / "Nested").mkdir()
        (self.root / "Nested" / "工具.mel").write_text(
            "synthetic inert text", encoding="utf-8")
        (self.root / "normal.py").write_text("synthetic inert text", encoding="utf-8")
        with mock.patch.object(Path, "read_bytes", side_effect=AssertionError("content read")), mock.patch.object(
                Path, "read_text", side_effect=AssertionError("content read")):
            rows = walker.walk_handle(self.handle)
        self.assertEqual([item.relative_path for item in rows],
                         ["Nested", "Nested/工具.mel", "normal.py"])
        self.assertEqual([item.kind for item in rows], ["directory", "file", "file"])
        self.assertEqual(rows[1].size_bytes, len("synthetic inert text".encode("utf-8")))
        self.assertEqual(len({item.file_id for item in rows}), 3)
        self.assertEqual(len({item.volume_serial for item in rows}), 1)
        self.assertTrue(all(not Path(item.relative_path).is_absolute() for item in rows))

    def test_real_ntfs_depth_entry_and_time_bounds(self):
        (self.root / "nested").mkdir()
        (self.root / "nested" / "inside.py").write_text("synthetic", encoding="utf-8")
        with self.assertRaises(walker.WalkError) as depth:
            walker.walk_handle(self.handle, max_depth=0)
        self.assertEqual(depth.exception.reason, "depth_limit")
        with self.assertRaises(walker.WalkError) as entries:
            walker.walk_handle(self.handle, max_entries=1)
        self.assertEqual(entries.exception.reason, "entry_limit")
        with self.assertRaises(walker.WalkError) as elapsed:
            walker.walk_handle(self.handle, max_seconds=1e-12)
        self.assertEqual(elapsed.exception.reason, "time_limit")

    def test_real_ntfs_file_access_denied_is_fail_closed(self):
        target = self.root / "blocked.py"
        target.write_text("synthetic", encoding="utf-8")
        applied = subprocess.run(
            ["icacls", str(target), "/deny", "*S-1-1-0:(R)"],
            capture_output=True, text=True)
        if applied.returncode:
            self.skipTest("synthetic ACL deny unavailable")
        try:
            with self.assertRaises(walker.WalkError) as caught:
                walker.walk_handle(self.handle)
            self.assertEqual(caught.exception.reason, "relative_open_failed")
            self.assertEqual(caught.exception.ntstatus, 0xC0000022)
        finally:
            target.unlink(missing_ok=True)

    def test_real_ntfs_directory_symlink_rejected(self):
        outside = Path(self.temporary.name) / "outside"
        outside.mkdir()
        (outside / "external.py").write_text("synthetic", encoding="utf-8")
        try:
            os.symlink(outside, self.root / "linked", target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"directory symlink unavailable: {type(exc).__name__}")
        with self.assertRaises(walker.WalkError) as caught:
            walker.walk_handle(self.handle)
        self.assertIn(caught.exception.reason, {"reparse_point", "relative_open_failed"})

    def test_real_ntfs_junction_rejected(self):
        outside = Path(self.temporary.name) / "junction-target"
        outside.mkdir()
        (outside / "external.py").write_text("synthetic", encoding="utf-8")
        link = self.root / "junction"
        command = ["cmd", "/c", "mklink", "/J", str(link), str(outside)]
        made = subprocess.run(command, capture_output=True, text=True)
        if made.returncode:
            self.skipTest("junction creation unavailable in synthetic tree")
        with self.assertRaises(walker.WalkError) as caught:
            walker.walk_handle(self.handle)
        self.assertIn(caught.exception.reason, {"reparse_point", "relative_open_failed"})

    def test_real_ntfs_concurrent_swap_to_external_symlink_rejected(self):
        target = self.root / "switch.py"
        target.write_text("synthetic", encoding="utf-8")
        outside = Path(self.temporary.name) / "external.py"
        outside.write_text("synthetic outside", encoding="utf-8")
        original = walker._open_relative
        swapped = False

        def swap_then_open(parent, name, directory):
            nonlocal swapped
            if name == "switch.py" and not swapped:
                renamed = self.root / "old.py"
                target.rename(renamed)
                try:
                    os.symlink(outside, target)
                except OSError as exc:
                    renamed.rename(target)
                    self.skipTest(f"file symlink unavailable: {type(exc).__name__}")
                swapped = True
            return original(parent, name, directory)

        with mock.patch.object(walker, "_open_relative", side_effect=swap_then_open):
            with self.assertRaises(walker.WalkError) as caught:
                walker.walk_handle(self.handle)
        self.assertTrue(swapped)
        self.assertIn(caught.exception.reason, {"reparse_point", "relative_open_failed",
                                                "identity_mismatch"})

    def test_real_ntfs_concurrent_file_replacement_rejected_by_identity(self):
        target = self.root / "switch.py"
        target.write_text("synthetic A", encoding="utf-8")
        replacement = self.root / "replacement.tmp"
        replacement.write_text("synthetic B", encoding="utf-8")
        original = walker._open_relative
        swapped = False

        def swap_then_open(parent, name, directory):
            nonlocal swapped
            if name == "switch.py" and not swapped:
                target.unlink()
                replacement.rename(target)
                swapped = True
            return original(parent, name, directory)

        with mock.patch.object(walker, "_open_relative", side_effect=swap_then_open):
            with self.assertRaises(walker.WalkError) as caught:
                walker.walk_handle(self.handle)
        self.assertTrue(swapped)
        self.assertEqual(caught.exception.reason, "identity_mismatch")

    def test_real_ntfs_missing_root_reports_win32_error(self):
        missing = self.root / "missing"
        with self.assertRaises(walker.WalkError) as caught:
            walker.open_root(missing)
        self.assertEqual(caught.exception.reason, "root_open_failed")
        self.assertEqual(caught.exception.win32_error, 2)

    def test_real_ntfs_long_name_when_supported(self):
        name = "x" * 220 + ".py"
        try:
            (self.root / name).write_text("synthetic", encoding="utf-8")
        except OSError as exc:
            self.skipTest(f"long synthetic name unavailable: {type(exc).__name__}")
        rows = walker.walk_handle(self.handle)
        self.assertEqual([item.relative_path for item in rows], [name])

    def test_mocked_identity_and_volume_mismatch_fail_closed(self):
        (self.root / "item.py").write_text("synthetic", encoding="utf-8")
        original = walker._info

        def changed(handle):
            info = original(handle)
            if handle != self.handle:
                info["volume"] ^= 1
            return info

        with mock.patch.object(walker, "_info", side_effect=changed):
            with self.assertRaises(walker.WalkError) as caught:
                walker.walk_handle(self.handle)
        self.assertEqual(caught.exception.reason, "volume_mismatch")


if __name__ == "__main__":
    unittest.main()
