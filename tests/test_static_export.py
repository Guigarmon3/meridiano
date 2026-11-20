"""Tests de los datos estáticos exportados y del contrato del frontend."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
DATA = WEB / "data"


class StaticDataTests(unittest.TestCase):
    def test_manifest_matches_exported_assets(self):
        manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["count"], 120)
        self.assertEqual(len(manifest["tickers"]), 120)
        files = sorted(path.stem for path in (DATA / "assets").glob("*.json"))
        self.assertEqual(files, sorted(manifest["tickers"]))

    def test_every_exported_asset_parses_and_matches_its_filename(self):
        for path in (DATA / "assets").glob("*.json"):
            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(payload["ticker"], path.stem)
            self.assertIn("history", payload)
            self.assertIn("quote", payload)

    def test_core_static_files_exist(self):
        for name in ("bootstrap", "glossary", "news", "calendar", "guides", "pro-map"):
            payload = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))
            self.assertTrue(payload, name)

    def test_export_script_runs_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "export_static.py"), "--out", tmp],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=180,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            manifest = json.loads((Path(tmp) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["count"], 120)
            self.assertTrue((Path(tmp) / "assets" / "AAPL.json").exists())


class FrontendContractTests(unittest.TestCase):
    def test_index_has_required_accessibility_hooks(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        for element_id in (
            "main", "view", "theme-toggle", "explain-toggle", "search-open",
            "search-dialog", "search-input", "search-results", "info-dialog",
            "info-content", "ticker-tape", "toast",
        ):
            self.assertIn(f'id="{element_id}"', html)
        ui = (WEB / "js" / "ui.js").read_text(encoding="utf-8")
        self.assertIn('id="info-title"', ui)
        self.assertRegex(html, r'type="module" src="js/app\.js(?:\?v=[^"]+)?"')
        self.assertRegex(html, r"styles\.css\?v=\d{8}[a-z]?")

    def test_all_relative_module_imports_resolve(self):
        pattern = re.compile(r'(?:from|import)\s+"(\.[^"]+)"')
        for path in (WEB / "js").rglob("*.js"):
            source = path.read_text(encoding="utf-8")
            for specifier in pattern.findall(source):
                target = (path.parent / specifier).resolve()
                self.assertTrue(target.exists(), f"{path.name} importa {specifier}")

    def test_static_fetch_paths_exist(self):
        js = (WEB / "js" / "data.js").read_text(encoding="utf-8")
        self.assertIn("data/${name}.json", js)
        self.assertIn("data/assets/${encodeURIComponent(key)}.json", js)
        self.assertTrue((DATA / "bootstrap.json").exists())
        self.assertTrue((DATA / "assets" / "AAPL.json").exists())


if __name__ == "__main__":
    unittest.main()
