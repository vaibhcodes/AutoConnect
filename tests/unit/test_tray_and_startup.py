from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from autoconnect.exceptions import PlatformServiceError, SingleInstanceError
from autoconnect.platform_services import (
    SingleInstance,
    consume_ui_focus_request,
    request_ui_focus,
    spawn_setup_window,
)
from autoconnect.platform_services import windows as win_platform
from autoconnect.state import AgentState
from autoconnect.ui.tray import NotificationGate, tray_icon_state


class TrayAndStartupTests(unittest.TestCase):
    def test_tray_icon_state_maps_all_five_states(self) -> None:
        self.assertEqual(tray_icon_state({"state": AgentState.INTERNET_AVAILABLE.value}), "connected")
        self.assertEqual(tray_icon_state({"state": AgentState.SESSION_ACTIVE.value}), "connected")
        self.assertEqual(tray_icon_state({"state": AgentState.CHECKING.value}), "checking")
        self.assertEqual(tray_icon_state({"state": AgentState.WAITING_FOR_ETHERNET.value}), "disconnected")
        self.assertEqual(tray_icon_state({"state": AgentState.PAUSED.value, "paused": True}), "paused")
        self.assertEqual(tray_icon_state({"state": AgentState.CONFIGURATION_REQUIRED.value}), "attention")
        self.assertEqual(tray_icon_state({"state": AgentState.ERROR.value}), "attention")
        self.assertEqual(tray_icon_state({"state": AgentState.RETRY_WAIT.value}), "attention")
        self.assertEqual(tray_icon_state(None), "disconnected")

    def test_notification_gate_respects_preference_cooldown_and_redaction(self) -> None:
        clock = [100.0]
        enabled = [True]
        gate = NotificationGate(
            min_interval_seconds=60.0,
            clock=lambda: clock[0],
            enabled_loader=lambda: enabled[0],
        )
        # First failure triggers notification with redaction.
        notice = gate.evaluate({
            "state": AgentState.ERROR.value,
            "message": "Error reaching https://user:secret@portal.local",
        })
        self.assertIsNotNone(notice)
        assert notice is not None
        self.assertNotIn("secret", notice[1])
        self.assertIn("[redacted]@", notice[1])

        # Repeated same failure suppressed.
        clock[0] = 110.0
        self.assertIsNone(gate.evaluate({"state": AgentState.ERROR.value, "message": "still broken"}))

        # Recovery within cooldown suppressed.
        clock[0] = 120.0
        self.assertIsNone(gate.evaluate({"state": AgentState.INTERNET_AVAILABLE.value, "message": "ok"}))

        # Disabled preference suppresses everything.
        enabled[0] = False
        clock[0] = 500.0
        self.assertIsNone(gate.evaluate({"state": AgentState.CONFIGURATION_REQUIRED.value, "message": "setup"}))

    def test_ui_focus_request_round_trips_and_clears(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            req = root / "ui-focus.request"
            request_ui_focus("diagnostics", check_updates=True, target_path=req, base_dir=root)
            data = consume_ui_focus_request(req)
            self.assertIsNotNone(data)
            assert data is not None
            self.assertEqual(data["pane"], "diagnostics")
            self.assertTrue(data["check_updates"])
            self.assertIsNone(consume_ui_focus_request(req))

    def test_spawn_setup_window_focuses_existing_instance_instead_of_spawning(self) -> None:
        with (
            patch("autoconnect.platform_services.is_ui_window_running", return_value=True),
            patch("autoconnect.platform_services.request_ui_focus") as req_focus,
            patch("autoconnect.platform_services.subprocess.Popen") as popen,
        ):
            spawn_setup_window("diagnostics", check_updates=False)
            req_focus.assert_called_once_with("diagnostics", check_updates=False)
            popen.assert_not_called()

    def test_windows_install_startup_raises_if_verification_fails(self) -> None:
        def fake_run(args, **kwargs):
            # /Query returns 1 to simulate task missing after /Create
            code = 1 if "/Query" in args else 0
            return types.SimpleNamespace(returncode=code, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(PlatformServiceError):
                win_platform.install_startup(["AutoConnect.exe", "tray"], Path(directory), Path(directory), run_fn=fake_run)

    def test_windows_uninstall_startup_raises_if_task_still_exists(self) -> None:
        def fake_run(args, **kwargs):
            # /Delete returns 0 but /Query still reports task present (returncode 0)
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")

        with self.assertRaises(PlatformServiceError):
            win_platform.uninstall_startup(run_fn=fake_run)

    @unittest.skipUnless(sys.platform == "win32", "Windows named mutex test")
    def test_windows_single_instance_mutex_rejects_duplicate(self) -> None:
        name = "Local\\AutoConnect.Test.Phase10Mutex"
        with SingleInstance(mutex_name=name):
            with self.assertRaises(SingleInstanceError):
                with SingleInstance(mutex_name=name):
                    self.fail("Duplicate mutex unexpectedly acquired")


if __name__ == "__main__":
    unittest.main()
