from __future__ import annotations

import importlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from autoconnect import cli, constants
from autoconnect.platform_services import windows as win_ps

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class PackagingAndCliIntegrationTests(unittest.TestCase):
    def test_all_autoconnect_modules_import_cleanly(self) -> None:
        modules = (
            "autoconnect",
            "autoconnect.constants",
            "autoconnect.exceptions",
            "autoconnect.logging_config",
            "autoconnect.redaction",
            "autoconnect.config",
            "autoconnect.state",
            "autoconnect.credentials",
            "autoconnect.connectivity",
            "autoconnect.portal",
            "autoconnect.monitor",
            "autoconnect.tasks",
            "autoconnect.speedtest",
            "autoconnect.diagnostics",
            "autoconnect.overview_model",
            "autoconnect.updater",
            "autoconnect.platform_services",
            "autoconnect.platform_services.windows",
            "autoconnect.platform_services.macos",
            "autoconnect.platform_services.linux",
            "autoconnect.ui.theme",
            "autoconnect.ui.icons",
            "autoconnect.ui.components",
            "autoconnect.ui.overview",
            "autoconnect.ui.settings",
            "autoconnect.ui.speedtest",
            "autoconnect.ui.diagnostics",
            "autoconnect.ui.preferences",
            "autoconnect.ui.onboarding",
            "autoconnect.ui.update_dialog",
            "autoconnect.ui.tray",
            "autoconnect.ui.application",
            "autoconnect.cli",
            "wifi_agent",
        )
        for name in modules:
            with self.subTest(module=name):
                importlib.import_module(name)

    def test_install_script_references_package_and_assets(self) -> None:
        src = (REPO_ROOT / "install.py").read_text(encoding="utf-8")
        self.assertIn('"autoconnect"', src)
        self.assertIn('"assets"', src)
        self.assertIn("copytree", src)

    def test_ci_workflows_have_no_blanket_ruff_suppression(self) -> None:
        for wf in ("ci.yml", "build-installers.yml", "release.yml"):
            text = (REPO_ROOT / ".github" / "workflows" / wf).read_text(encoding="utf-8")
            self.assertNotIn("|| true", text, f"Found suppressed failure in {wf}")

    def test_packaging_scripts_bundle_autoconnect_and_new_icons(self) -> None:
        ps1 = (REPO_ROOT / "packaging" / "windows" / "build-installer.ps1").read_text(encoding="utf-8")
        iss = (REPO_ROOT / "packaging" / "windows" / "WiFiAgent.iss").read_text(encoding="utf-8")
        sh = (REPO_ROOT / "packaging" / "macos" / "build-installer.sh").read_text(encoding="utf-8")
        self.assertIn("autoconnect", ps1)
        self.assertIn("autoconnect.ico", ps1)
        self.assertIn("autoconnect.ico", iss)
        self.assertIn("autoconnect", sh)
        self.assertIn("autoconnect.icns", sh)

    def test_cli_status_json_handles_missing_status_cleanly(self) -> None:
        buf = io.StringIO()
        with (
            patch.object(cli, "read_status", return_value=None),
            patch.object(cli, "startup_is_installed", return_value=False),
            patch("sys.stdout", buf),
        ):
            rc = cli.print_status(json_output=True, log_lines=0)
        self.assertEqual(rc, 1)
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["effective_state"], "STOPPED")
        self.assertTrue(payload["stale"])

    def test_cli_check_writes_wake_file_in_isolated_dir(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            wake = root / "check.request"
            with (
                patch("autoconnect.state.app_dir", return_value=root),
                patch("autoconnect.state.wake_path", return_value=wake),
                patch("sys.stdout", io.StringIO()),
            ):
                rc = cli.main(["check"])
            self.assertEqual(rc, 0)
            self.assertTrue(wake.exists())

    def test_required_assets_exist(self) -> None:
        self.assertTrue((REPO_ROOT / "assets" / "branding" / "autoconnect.svg").is_file())
        self.assertTrue((REPO_ROOT / "assets" / "icons" / "autoconnect.ico").is_file())
        self.assertTrue((REPO_ROOT / "assets" / "icons" / "autoconnect.icns").is_file())
        self.assertTrue(constants.APP_DISPLAY_NAME == "AutoConnect")
        self.assertIsInstance(win_ps.scale_px(100, 1.5), int)


if __name__ == "__main__":
    unittest.main()
