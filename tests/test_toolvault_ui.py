"""Static UI safety and accessibility contract checks; browser smoke is documented separately."""
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "toolvault" / "ui"


class UIParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.labels = []
        self.scripts = []
        self.inputs = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "label":
            self.labels.append(attrs.get("for"))
        if tag == "script":
            self.scripts.append(attrs)
        if tag in {"input", "select"}:
            self.inputs.append(attrs.get("id"))


class UITests(unittest.TestCase):
    def test_semantic_markup_labels_and_module(self):
        parser = UIParser()
        parser.feed((UI / "index.html").read_text(encoding="utf-8"))
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertTrue(set(parser.inputs).issubset(set(parser.labels)))
        self.assertEqual(parser.scripts, [{"type": "module", "src": "/app.js"}])
        for needed in ("catalog-list", "inspector", "preview", "catalog-state", "back"):
            self.assertIn(needed, parser.ids)

    def test_source_rendering_is_text_only_and_no_imports(self):
        script = (UI / "app.js").read_text(encoding="utf-8")
        self.assertIn("line.text", script)
        self.assertIn("textContent", script)
        for forbidden in ("innerHTML", "eval(", "new Function(", "import(", "document.write("):
            self.assertNotIn(forbidden, script)
        self.assertIn("aria-selected", script)
        self.assertIn("ArrowDown", script)
        self.assertIn('event.key === "Enter"', script)
        self.assertIn('event.key === " "', script)
        self.assertIn("Home", script)
        self.assertIn("Escape", script)

    def test_responsive_tokens_and_fixture_privacy(self):
        css = (UI / "tokens.css").read_text(encoding="utf-8")
        for token in ("--tv-color-bg", "--tv-color-text", "--tv-color-focus",
                      "--tv-space-4", "--tv-font-mono"):
            self.assertIn(token, css)
        self.assertIn("max-width: 900px", css)
        self.assertIn("prefers-reduced-motion", css)
        fixture = (ROOT / "toolvault" / "fixtures" / "catalog-v0.1.json").read_text(encoding="utf-8")
        self.assertNotRegex(fixture, r"[A-Za-z]:\\\\Users\\\\")
        self.assertNotIn("/Users/", fixture)
        self.assertNotIn("/home/", fixture)


if __name__ == "__main__":
    unittest.main()