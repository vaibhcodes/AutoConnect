from __future__ import annotations

import unittest

from autoconnect.ui.application import normalize_pane_name, preview_fixture_snapshot
from autoconnect.ui.theme import (
    DARK_THEME,
    LIGHT_THEME,
    SPACING,
    contrast_ratio,
    get_theme_palette,
    initial_window_geometry,
    resolve_theme_mode,
    typography_scale,
)


class DesignSystemTests(unittest.TestCase):
    def test_exact_light_theme_tokens(self) -> None:
        self.assertEqual(LIGHT_THEME["background"], "#F5F7FA")
        self.assertEqual(LIGHT_THEME["sidebar"], "#FFFFFF")
        self.assertEqual(LIGHT_THEME["surface"], "#FFFFFF")
        self.assertEqual(LIGHT_THEME["text"], "#101828")
        self.assertEqual(LIGHT_THEME["muted"], "#475467")
        self.assertEqual(LIGHT_THEME["border"], "#E4E7EC")
        self.assertEqual(LIGHT_THEME["primary"], "#2563EB")
        self.assertEqual(LIGHT_THEME["primary_hover"], "#1D4ED8")
        self.assertEqual(LIGHT_THEME["success"], "#067647")
        self.assertEqual(LIGHT_THEME["warning"], "#B54708")
        self.assertEqual(LIGHT_THEME["danger"], "#B42318")

    def test_exact_dark_theme_tokens(self) -> None:
        self.assertEqual(DARK_THEME["background"], "#0D1117")
        self.assertEqual(DARK_THEME["sidebar"], "#101720")
        self.assertEqual(DARK_THEME["surface"], "#161D27")
        self.assertEqual(DARK_THEME["elevated"], "#1C2532")
        self.assertEqual(DARK_THEME["text"], "#F0F4F8")
        self.assertEqual(DARK_THEME["muted"], "#A9B6C8")
        self.assertEqual(DARK_THEME["border"], "#2B3748")
        self.assertEqual(DARK_THEME["primary"], "#60A5FA")
        self.assertEqual(DARK_THEME["success"], "#34D399")
        self.assertEqual(DARK_THEME["warning"], "#FBBF24")
        self.assertEqual(DARK_THEME["danger"], "#FB7185")

    def test_wcag_aa_contrast_light_and_dark(self) -> None:
        for palette in (LIGHT_THEME, DARK_THEME):
            self.assertGreaterEqual(contrast_ratio(palette["text"], palette["background"]), 4.5)
            self.assertGreaterEqual(contrast_ratio(palette["text"], palette["surface"]), 4.5)
            self.assertGreaterEqual(contrast_ratio(palette["muted"], palette["surface"]), 4.5)
            self.assertGreaterEqual(contrast_ratio(palette["primary_text"], palette["primary"]), 4.5)
            self.assertGreaterEqual(contrast_ratio(palette["success"], palette["surface"]), 4.5)
            self.assertGreaterEqual(contrast_ratio(palette["warning"], palette["surface"]), 4.5)
            self.assertGreaterEqual(contrast_ratio(palette["danger"], palette["surface"]), 4.5)

    def test_theme_mode_resolution(self) -> None:
        self.assertEqual(resolve_theme_mode("light"), "light")
        self.assertEqual(resolve_theme_mode("dark"), "dark")
        self.assertIn(resolve_theme_mode("system"), {"light", "dark"})
        self.assertEqual(get_theme_palette("dark")["mode"], "dark")
        self.assertEqual(get_theme_palette("light")["mode"], "light")

    def test_spacing_and_typography_scale(self) -> None:
        self.assertEqual(SPACING["sm"], 8)
        self.assertEqual(SPACING["md"], 16)
        self.assertEqual(SPACING["lg"], 24)
        fonts = typography_scale("Segoe UI")
        self.assertGreaterEqual(fonts["page_heading"][1], 22)
        self.assertGreaterEqual(fonts["section_heading"][1], 15)
        self.assertGreaterEqual(fonts["body"][1], 11)

    def test_adaptive_window_geometry(self) -> None:
        w, h, mw, mh = initial_window_geometry(1920, 1080)
        self.assertEqual((w, h), (1000, 700))
        self.assertLessEqual(mw, w)
        self.assertLessEqual(mh, h)
        sw, sh, smw, smh = initial_window_geometry(1024, 600)
        self.assertLessEqual(sw, 1024)
        self.assertLessEqual(sh, 600)
        self.assertLessEqual(smw, sw)
        self.assertLessEqual(smh, sh)

    def test_pane_normalization_persists_speedtest_and_preferences(self) -> None:
        self.assertEqual(normalize_pane_name("speedtest"), "speedtest")
        self.assertEqual(normalize_pane_name("preferences"), "preferences")
        self.assertEqual(normalize_pane_name("general"), "overview")
        self.assertEqual(normalize_pane_name("settings"), "connection")
        self.assertEqual(normalize_pane_name("unknown"), "overview")

    def test_preview_fixture_snapshot_contains_no_credentials(self) -> None:
        snap = preview_fixture_snapshot()
        self.assertEqual(snap["state"], "INTERNET_AVAILABLE")
        self.assertNotIn("password", snap)
        self.assertIn("Preview mode", snap["message"])


if __name__ == "__main__":
    unittest.main()
