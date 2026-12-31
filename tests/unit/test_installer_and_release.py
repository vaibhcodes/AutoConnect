from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path

import install as installer
from autoconnect.constants import APP_VERSION

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class InstallerAndReleaseTests(unittest.TestCase):
    def test_version_matches_across_code_pyproject_and_iss(self) -> None:
        pyproject_text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        py_match = re.search(r'^version\s*=\s*"([^"]+)"', pyproject_text, re.MULTILINE)
        self.assertIsNotNone(py_match)
        assert py_match is not None
        self.assertEqual(py_match.group(1), APP_VERSION)
        iss = (REPO_ROOT / "packaging" / "windows" / "WiFiAgent.iss").read_text(encoding="utf-8")
        match = re.search(r'#define\s+AppVersion\s+"([^"]+)"', iss)
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match.group(1), APP_VERSION)

    def test_release_workflow_enforces_least_privilege_and_overwrite_guard(self) -> None:
        rel = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("contents: read", rel)
        self.assertIn("allow_overwrite", rel)
        self.assertIn("Refusing to overwrite existing release", rel)
        self.assertIn("SHA256SUMS.txt", rel)
        self.assertIn(".github/release-notes/${TAG}.md", rel)

    def test_stage_runtime_files_copies_package_and_assets_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            runtime = Path(directory) / "runtime"
            script = installer.stage_runtime_files(REPO_ROOT, runtime)
            self.assertTrue(script.is_file())
            self.assertTrue((runtime / "requirements.txt").is_file())
            self.assertTrue((runtime / "autoconnect" / "__init__.py").is_file())
            self.assertTrue((runtime / "assets" / "icons" / "autoconnect.ico").is_file())
            # No leftover staging directories.
            leftovers = [p for p in runtime.iterdir() if p.name.startswith(".")]
            self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main()
