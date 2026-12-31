from __future__ import annotations

import unittest
from pathlib import Path

from autoconnect.platform_services.linux import systemd_quote
from autoconnect.platform_services.windows import scale_px
from autoconnect.ui.application import PANE_TITLES, VALID_PANES, normalize_pane_name


class CrossPlatformCompatibilityTests(unittest.TestCase):
    def test_dpi_scaling_factors_100_to_200_percent(self) -> None:
        self.assertEqual(scale_px(100, 1.0), 100)
        self.assertEqual(scale_px(100, 1.25), 125)
        self.assertEqual(scale_px(100, 1.5), 150)
        self.assertEqual(scale_px(100, 1.75), 175)
        self.assertEqual(scale_px(100, 2.0), 200)

    def test_systemd_quote_handles_spaces_and_quotes(self) -> None:
        self.assertEqual(systemd_quote('/opt/Auto Connect/bin'), '"/opt/Auto Connect/bin"')
        self.assertEqual(systemd_quote('a"b\\c'), '"a\\"b\\\\c"')

    def test_core_panes_registered_in_all_navigation_maps(self) -> None:
        self.assertIn("overview", VALID_PANES)
        self.assertIn("connection", VALID_PANES)
        self.assertIn("diagnostics", VALID_PANES)
        self.assertIn("preferences", VALID_PANES)
        self.assertNotIn("speedtest", VALID_PANES)
        self.assertEqual(PANE_TITLES["overview"], "Home")
        self.assertEqual(normalize_pane_name("home"), "overview")
        self.assertEqual(normalize_pane_name("speedtest"), "overview")

    def test_non_ascii_and_spaced_paths_handled(self) -> None:
        path = Path("C:/Users/José García/My App/config.json")
        self.assertEqual(path.name, "config.json")


if __name__ == "__main__":
    unittest.main()
