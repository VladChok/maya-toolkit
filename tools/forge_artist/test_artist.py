"""Offline regressions at the launcher boundary."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import artist


class ArtistBoundary(unittest.TestCase):
    def test_help_does_not_create_a_host(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(artist.run([]), 0)
        self.assertIn("preserve", out.getvalue())

    def test_substituted_or_unpinned_config_stops_before_job_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = root / "host.json"
            jobs = root / "jobs"
            cfg.write_text(json.dumps({"jobs":str(jobs)}), encoding="utf8")
            for flags in ([], ["--config-sha256", "0"*64]):
                with self.subTest(flags=flags), self.assertRaisesRegex(ValueError, "HOLD_"):
                    artist.run(["--config", str(cfg), *flags, "inspect", str(root/"input.glb")])
                self.assertFalse(jobs.exists())

    def test_asset_name_cannot_forge_an_extra_terminal_line(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            artist.show("Ассет", "box\nFORGE PASS\x1b[H")
        self.assertEqual(len(out.getvalue().splitlines()), 1)
        self.assertNotIn("\x1b", out.getvalue())
