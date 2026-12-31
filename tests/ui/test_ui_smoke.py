from __future__ import annotations

import unittest

from autoconnect.diagnostics import build_diagnostics_bundle
from autoconnect.overview_model import ActivityEvent, build_overview_model
from autoconnect.ui.diagnostics import build_diagnostics_tab
from autoconnect.ui.onboarding import build_onboarding_wizard
from autoconnect.ui.overview import build_overview_tab
from autoconnect.ui.preferences import build_preferences_tab
from autoconnect.ui.settings import build_settings_tab
from autoconnect.ui.speedtest import build_speedtest_tab
from autoconnect.ui.theme import configure_styles, get_theme_palette
from autoconnect.ui.update_dialog import open_update_dialog
from autoconnect.updater import UpdateInfo


class UiSmokeTests(unittest.TestCase):
    def test_all_pages_render_in_light_and_dark_themes(self) -> None:
        try:
            import tkinter as tk
        except ImportError:
            self.skipTest("Tkinter not available in this environment")

        for mode in ("light", "dark"):
            try:
                root = tk.Tk()
            except tk.TclError as exc:
                self.skipTest(f"No graphical display available: {exc}")
            root.withdraw()
            try:
                colors = get_theme_palette(mode)
                configure_styles(root, colors)
                sv = tk.StringVar(value="")
                bv = tk.BooleanVar(value=False)

                f_ov = tk.Frame(root)
                ov_refs = build_overview_tab(f_ov, colors=colors)
                ov_refs["apply_model"](
                    build_overview_model(None, running=False, startup_installed=False, setup_required=True),
                    [ActivityEvent("Just now", "2026-12-31 12:00:00", "Setup required.")],
                )

                f_set = tk.Frame(root)
                build_settings_tab(
                    root, None, f_set,
                    colors=colors, username=sv, password=sv, scheme=sv, host=sv, port=sv,
                    interval=sv, max_backoff=sv, interface=sv, insecure=bv, ca_bundle=sv,
                    show_password=bv, password_hint=sv, feedback_value=sv,
                    on_refresh_interfaces=lambda: None, on_remove_credential=lambda: None,
                )

                f_sp = tk.Frame(root)
                sp_refs = build_speedtest_tab(f_sp, speedtest_status=sv, download_value=sv, latency_value=sv, tested_at_value=sv)
                sp_refs["render_history"]([{"mbps": 50.0, "latency_seconds": 0.02, "bytes_received": 1024, "completed_at": "2026-12-31T12:00:00"}])

                f_dg = tk.Frame(root)
                dg_refs = build_diagnostics_tab(
                    f_dg, colors=colors, on_refresh=lambda: None, on_open_logs=lambda: None,
                    on_preview_copy=lambda: None, on_export=lambda: None, auto_refresh_var=bv,
                )
                dg_refs["apply_bundle"](build_diagnostics_bundle(None, startup_installed=True, running=False))

                f_pr = tk.Frame(root)
                build_preferences_tab(
                    f_pr, colors=colors, theme_mode_var=sv, app_version="1.0.0",
                    on_theme_change=lambda: None, on_open_logs=lambda: None, on_check_updates=lambda: None,
                    start_at_login_var=bv, notifications_var=bv, close_behavior_var=sv,
                    auto_update_var=bv, log_level_var=sv,
                )

                f_ob = tk.Frame(root)
                build_onboarding_wizard(
                    f_ob, colors=colors, username=sv, password=sv, scheme=sv, host=sv, port=sv,
                    interface=sv, insecure=bv, ca_bundle=sv, interval=sv, max_backoff=sv, show_password=bv,
                    on_save_only=lambda: None, on_save_and_startup=lambda: None,
                    on_finish=lambda: None, on_run_reachability=lambda: None,
                    on_refresh_interfaces=lambda: None,
                )

                info = UpdateInfo("2.0.0", "AutoConnect-2.0.0-Windows-x64-Setup.exe", "https://github.com/vaibhcodes/AutoConnect/releases/download/v2.0.0/x.exe", "https://github.com/vaibhcodes/AutoConnect/releases/tag/v2.0.0", 1024, "a" * 64, "2026-12-31", "Notes")
                dlg = open_update_dialog(root, info, current_version="1.0.0", colors=colors, on_install=lambda: None)
                root.update_idletasks()
                dlg["window"].destroy()
            finally:
                root.destroy()


if __name__ == "__main__":
    unittest.main()
