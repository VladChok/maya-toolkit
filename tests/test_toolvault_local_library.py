"""Local-library policy tests. Callbacks are test doubles, not Maya evidence."""
import json
from pathlib import Path
import tempfile
import unittest

from toolvault.core.local_library import LocalLibrary, LibraryError, MAX_OUTPUT


class LocalLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "scripts"
        self.root.mkdir()
        self.profile = self.base / "isolated-profile"
        self.library = LocalLibrary(self.profile)

    def script(self, name="hello.py", source="print('test marker')\n", **metadata):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        data = {"name": "Reviewed marker", "category": "Testing", "description": "Read-only marker",
                "dependencies": [], "maya_min": "2026", "maya_max": "2026.99"}
        data.update(metadata)
        Path(str(path) + ".toolvault.json").write_text(json.dumps(data), encoding="utf-8")
        self.library.trust_root(self.root, confirmed=True)
        return self.library.discover()[0]

    def permit(self, tool, dependencies=()):
        inspected = self.library.inspect(tool.tool_id, maya_version="2026.3", available_dependencies=dependencies)
        self.library.review(tool.tool_id, inspected.digest, confirmed=True)
        self.library.approve(tool.tool_id, inspected.digest, confirmed=True,
                             maya_version="2026.3", available_dependencies=dependencies)

    def test_root_requires_explicit_trust_and_network_rejected(self):
        with self.assertRaises(LibraryError):
            self.library.discover()
        with self.assertRaises(LibraryError):
            self.library.trust_root(self.root)
        with self.assertRaises(LibraryError):
            self.library.trust_root("//server/share", confirmed=True)

    def test_discovery_does_not_import_or_execute_and_reads_metadata(self):
        marker = self.base / "must-not-exist"
        tool = self.script(source=f"from pathlib import Path\nPath({str(marker)!r}).touch()\n")
        self.assertEqual((tool.name, tool.category, tool.language), ("Reviewed marker", "Testing", "python"))
        self.assertFalse(marker.exists())
        self.assertFalse(tool.approved)
        self.assertEqual(tool.source, "")
        self.assertIn("Path", self.library.inspect(tool.tool_id).source)
        self.assertFalse(marker.exists())

    def test_discovery_and_review_do_not_allow_execution(self):
        tool = self.script()
        called = []
        callback = lambda *args: called.append(args)
        self.assertFalse(self.library.execute(tool.tool_id, callback, maya_version="2026.3").ok)
        self.library.review(tool.tool_id, tool.digest, confirmed=True)
        self.assertFalse(self.library.execute(tool.tool_id, callback, maya_version="2026.3").ok)
        self.assertEqual(called, [])
        with self.assertRaises(LibraryError):
            self.library.approve(tool.tool_id, tool.digest, maya_version="2026.3")

    def test_hash_bound_source_metadata_and_stale_review(self):
        tool = self.script()
        self.permit(tool)
        path = self.root / tool.relative_path
        path.write_text("raise RuntimeError('changed')", encoding="utf-8")
        current = self.library.inspect(tool.tool_id)
        self.assertFalse(current.reviewed)
        self.assertFalse(current.approved)
        with self.assertRaises(LibraryError):
            self.library.review(tool.tool_id, tool.digest, confirmed=True)
        self.assertFalse(self.library.execute(tool.tool_id, lambda *_: self.fail("called"), maya_version="2026.3").ok)
        self.permit(current)
        sidecar = Path(str(path) + ".toolvault.json")
        data = json.loads(sidecar.read_text())
        data["description"] = "Changed metadata"
        sidecar.write_text(json.dumps(data))
        self.assertFalse(self.library.inspect(tool.tool_id).approved)

    def test_compatibility_and_dependencies_enforced_again_at_run(self):
        tool = self.script(dependencies=["python:math", "plugin:testPlugin"])
        self.library.review(tool.tool_id, tool.digest, confirmed=True)
        with self.assertRaises(LibraryError):
            self.library.approve(tool.tool_id, tool.digest, confirmed=True, maya_version="2025")
        with self.assertRaises(LibraryError):
            self.library.approve(tool.tool_id, tool.digest, confirmed=True, maya_version="2026.3")
        deps = ("python:math", "plugin:testPlugin")
        self.permit(tool, deps)
        result = self.library.execute(tool.tool_id, lambda *_: self.fail("called"), maya_version="2026.3")
        self.assertFalse(result.ok)
        self.assertIn("Unavailable dependencies", result.error)

    def test_missing_or_invalid_sidecar_does_not_grant_approval(self):
        tool = self.script(dependencies=["python:package.module"])
        self.assertEqual(tool.status, "BLOCKED")
        with self.assertRaises(LibraryError):
            self.library.review(tool.tool_id, tool.digest, confirmed=True)
        Path(str(self.root / tool.relative_path) + ".toolvault.json").unlink()
        current = self.library.inspect(tool.tool_id)
        self.assertIn("Missing sidecar", current.issues[0])

    def test_static_syntax_and_python_source_encoding(self):
        tool = self.script(source="def broken(:\n")
        self.assertTrue(self.library.inspect(tool.tool_id).issues)
        with self.assertRaises(LibraryError):
            self.library.review(tool.tool_id, tool.digest, confirmed=True)
        (self.root / tool.relative_path).write_bytes(b"# coding: cp1252\nlabel = 'caf\xe9'\n")
        current = self.library.inspect(tool.tool_id)
        self.assertFalse(current.issues)
        self.assertIn("caf\u00e9", current.source)

    def test_mel_requires_same_explicit_review_and_exact_text_dispatch(self):
        tool = self.script("hello.mel", 'print("MEL_MARKER");')
        self.assertEqual(tool.language, "mel")
        self.permit(tool)
        called = []
        def callback(language, source, filename):
            called.append((language, source, filename))
            return "MEL_MARKER"
        result = self.library.execute(tool.tool_id, callback, maya_version="2026.3")
        self.assertTrue(result.ok)
        self.assertEqual(called, [("mel", 'print("MEL_MARKER");', str(self.root / "hello.mel"))])
        self.assertIn("MEL_MARKER", result.message)

    def test_execution_uses_approved_bytes_even_when_path_changes_during_callback(self):
        tool = self.script()
        self.permit(tool)
        approved_text = self.library.inspect(tool.tool_id).source
        received = []
        def callback(language, source, filename):
            (self.root / filename).write_text("raise RuntimeError('new bytes')")
            received.append(source)
            print("CALLBACK_MARKER")
        result = self.library.execute(tool.tool_id, callback, maya_version="2026.3")
        self.assertTrue(result.ok)
        self.assertEqual(received, [approved_text])
        self.assertIn("CALLBACK_MARKER", result.output)
        self.assertFalse(self.library.inspect(tool.tool_id).approved)

    def test_bounded_output_and_errors_are_reported(self):
        tool = self.script()
        self.permit(tool)
        def fail(*_):
            print("x" * (MAX_OUTPUT * 2))
            raise SystemExit("TEST_EXIT")
        result = self.library.execute(tool.tool_id, fail, maya_version="2026.3")
        self.assertFalse(result.ok)
        self.assertIn("TEST_EXIT", result.error)
        self.assertLessEqual(len(result.output), MAX_OUTPUT + 32)
        self.assertIn("truncated", result.output)

    def test_reentrant_execution_denied_and_selection_digest_pinned(self):
        tool = self.script()
        self.permit(tool)
        inner = []
        def callback(*_):
            inner.append(self.library.execute(tool.tool_id, lambda *_: self.fail("reentered"), maya_version="2026.3"))
        self.assertTrue(self.library.execute(tool.tool_id, callback, maya_version="2026.3", expected_digest=tool.digest).ok)
        self.assertFalse(inner[0].ok)
        self.assertIn("already active", inner[0].error)
        result = self.library.execute(tool.tool_id, lambda *_: self.fail("called"), maya_version="2026.3", expected_digest="stale")
        self.assertFalse(result.ok)

    def test_persistence_favorites_revoke_and_root_switch(self):
        tool = self.script()
        with self.assertRaises(LibraryError):
            self.library.set_favorite(tool.tool_id, True)
        self.permit(tool)
        self.library.set_favorite(tool.tool_id, True)
        reopened = LocalLibrary(self.profile)
        current = reopened.discover()[0]
        self.assertTrue(current.approved)
        self.assertTrue(current.favorite)
        reopened.revoke(tool.tool_id)
        self.assertFalse(reopened.inspect(tool.tool_id).approved)
        second = self.base / "second"
        second.mkdir()
        reopened.trust_root(second, confirmed=True)
        self.assertEqual(reopened.discover(), [])
        reopened.trust_root(self.root, confirmed=True)
        self.assertFalse(reopened.discover()[0].approved)

    def test_state_corruption_fails_closed(self):
        self.library.state_path.write_text("{malformed")
        with self.assertRaises(LibraryError):
            LocalLibrary(self.profile)

    def test_symlink_file_and_root_are_rejected_when_creation_is_supported(self):
        tool = self.script()
        link = self.root / "linked.py"
        try:
            link.symlink_to(self.root / tool.relative_path)
        except OSError as exc:
            self.skipTest("symlink creation unavailable: " + str(exc))
        tools = self.library.discover()
        linked = next(t for t in tools if t.relative_path == "linked.py")
        self.assertEqual(linked.status, "BLOCKED")
        root_link = self.base / "root-link"
        root_link.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(LibraryError):
            self.library.trust_root(root_link, confirmed=True)


if __name__ == "__main__":
    unittest.main()
