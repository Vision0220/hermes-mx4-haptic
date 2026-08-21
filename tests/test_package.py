from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_VERSION = "1.0.0"
EXPECTED_VENDOR_SHA256 = "4b7642e5e5d9fd56a8a377a7f58cfa362710eeeee64995ea542a2fb6bbe22b82"


class PackageTests(unittest.TestCase):
    def test_versions_and_ids_are_consistent(self) -> None:
        plugin_yaml = (ROOT / "plugin.yaml").read_text(encoding="utf-8")
        manifest = json.loads(
            (ROOT / "dashboard" / "manifest.json").read_text(encoding="utf-8")
        )
        desktop = (ROOT / "desktop" / "plugin.js").read_text(encoding="utf-8")

        version_match = re.search(r'^version:\s*["\']?([^"\'\s]+)', plugin_yaml, re.M)
        self.assertIsNotNone(version_match)
        self.assertEqual(version_match.group(1), EXPECTED_VERSION)
        self.assertEqual(manifest["version"], EXPECTED_VERSION)
        self.assertEqual(manifest["name"], "mx4-haptic")
        self.assertIn("id: 'mx4-haptic'", desktop)

    def test_vendored_hidapi_binary_matches_reviewed_wheel(self) -> None:
        binary = ROOT / "dashboard" / "vendor" / "hid.cp311-win_amd64.pyd"
        self.assertTrue(binary.is_file())
        digest = hashlib.sha256(binary.read_bytes()).hexdigest()
        self.assertEqual(digest, EXPECTED_VENDOR_SHA256)

    def test_generated_python_files_are_ignored(self) -> None:
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("__pycache__/", ignore)
        self.assertIn("*.pyc", ignore)
        self.assertIn("*.pyo", ignore)

    def test_public_text_has_no_private_machine_or_work_identifiers(self) -> None:
        forbidden = [
            re.compile(r"C:[\\/]Users[\\/]", re.I),
            re.compile(r"corp\.example", re.I),
            re.compile(r"(?:^|[^0-9])192\.168\."),
            re.compile(r"AppData[\\/]Local[\\/]hermes[\\/]profiles", re.I),
        ]
        findings: list[str] = []
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or path.suffix == ".pyd":
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for pattern in forbidden:
                if pattern.search(text):
                    findings.append(f"{path.relative_to(ROOT)}: {pattern.pattern}")
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
