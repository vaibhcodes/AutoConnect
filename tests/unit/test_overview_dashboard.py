from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from autoconnect.overview_model import (
    build_overview_model,
    format_relative_time,
    parse_recent_activity,
    truncate_adapter_name,
)
from autoconnect.state import AgentState, request_agent_control


class OverviewDashboardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = datetime(2026, 12, 31, 12, 0, 0, tzinfo=timezone.utc)
        self.fresh_ts = (self.now - timedelta(seconds=15)).isoformat()

    def _base(self, **overrides) -> dict:
        data = {
            "state": AgentState.INTERNET_AVAILABLE.value,
            "phase": "online",
            "message": "Portal session connected; internet available",
            "ethernet_connected": True,
            "interfaces": ["Ethernet"],
            "configured_interface": "auto",
            "portal_port_open": True,
            "portal_authenticated": True,
            "internet_available": True,
            "paused": False,
            "last_check_at": self.fresh_ts,
            "last_login_at": (self.now - timedelta(minutes=5)).isoformat(),
            "heartbeat_at": self.fresh_ts,
            "stale_after_seconds": 180,
            "retry_in_seconds": 0,
            "process_id": 4321,
        }
        data.update(overrides)
        return data

    def test_loading_state(self) -> None:
        vm = build_overview_model(None, running=False, startup_installed=False, loading=True, now=self.now)
        self.assertEqual(vm.primary_title, "Checking connection")
        self.assertEqual(vm.primary_tone, "idle")

    def test_first_launch_setup_required_state(self) -> None:
        vm = build_overview_model(None, running=False, startup_installed=False, setup_required=True, now=self.now)
        self.assertEqual(vm.primary_title, "Connection requires attention")
        self.assertEqual(vm.primary_tone, "danger")
        self.assertEqual(vm.primary_action_key, "settings")

    def test_healthy_connection_state_has_no_pid(self) -> None:
        vm = build_overview_model(self._base(), running=True, startup_installed=True, now=self.now)
        self.assertEqual(vm.primary_title, "Connected")
        self.assertEqual(vm.primary_tone, "success")
        self.assertNotIn("4321", vm.primary_explanation)
        self.assertNotIn("4321", vm.header_subtitle)
        self.assertIn("pause", vm.visible_actions)
        self.assertNotIn("resume", vm.visible_actions)

    def test_stale_online_snapshot_after_exit_shows_agent_stopped(self) -> None:
        vm = build_overview_model(self._base(), running=False, startup_installed=True, now=self.now)
        self.assertEqual(vm.primary_title, "Agent stopped")
        self.assertNotEqual(vm.primary_tone, "success")
        self.assertEqual(vm.primary_action_key, "install")

    def test_ethernet_disconnected_state(self) -> None:
        snap = self._base(
            state=AgentState.WAITING_FOR_ETHERNET.value,
            phase="offline",
            ethernet_connected=False,
            interfaces=[],
            portal_port_open=None,
            portal_authenticated=None,
            internet_available=None,
        )
        vm = build_overview_model(snap, running=True, startup_installed=True, now=self.now)
        self.assertEqual(vm.primary_title, "Waiting for Ethernet")
        self.assertEqual(vm.primary_tone, "warning")

    def test_portal_unavailable_state(self) -> None:
        snap = self._base(
            state=AgentState.PORTAL_UNREACHABLE.value,
            phase="offline",
            portal_port_open=False,
            portal_authenticated=None,
            internet_available=False,
        )
        vm = build_overview_model(snap, running=True, startup_installed=True, now=self.now)
        self.assertEqual(vm.primary_title, "Connection requires attention")
        self.assertEqual(vm.primary_tone, "warning")

    def test_credentials_require_attention_state(self) -> None:
        snap = self._base(
            state=AgentState.CONFIGURATION_REQUIRED.value,
            phase="needs-setup",
            message="No saved password was found.",
        )
        vm = build_overview_model(snap, running=True, startup_installed=True, now=self.now)
        self.assertEqual(vm.primary_title, "Connection requires attention")
        self.assertEqual(vm.primary_tone, "danger")

    def test_internet_inconclusive_state_uses_amber(self) -> None:
        snap = self._base(
            state=AgentState.INTERNET_INCONCLUSIVE.value,
            phase="connected",
            portal_authenticated=True,
            internet_available=False,
        )
        vm = build_overview_model(snap, running=True, startup_installed=True, now=self.now)
        self.assertEqual(vm.primary_title, "Portal session active")
        self.assertEqual(vm.primary_tone, "warning")

    def test_paused_state_offers_resume_action(self) -> None:
        snap = self._base(state=AgentState.PAUSED.value, phase="paused", paused=True)
        vm = build_overview_model(snap, running=True, startup_installed=True, now=self.now)
        self.assertEqual(vm.primary_title, "Monitoring paused")
        self.assertEqual(vm.primary_tone, "warning")
        self.assertEqual(vm.primary_action_key, "resume")
        self.assertIn("resume", vm.visible_actions)
        self.assertNotIn("pause", vm.visible_actions)

    def test_unexpected_error_state_uses_red(self) -> None:
        snap = self._base(state=AgentState.ERROR.value, phase="error")
        vm = build_overview_model(snap, running=True, startup_installed=True, now=self.now)
        self.assertEqual(vm.primary_title, "Connection requires attention")
        self.assertEqual(vm.primary_tone, "danger")

    def test_long_adapter_name_truncates_gracefully(self) -> None:
        full = "Realtek PCIe GbE Family Controller #2"
        truncated = truncate_adapter_name(full, max_length=24)
        self.assertLessEqual(len(truncated), 24)
        self.assertTrue(truncated.endswith("…"))

    def test_recent_activity_deduplicates_sanitizes_and_limits_to_five(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lg = Path(directory) / "agent.log"
            lg.write_text(
                "\n".join([
                    "2026-12-31 11:00:00 | INFO | Agent monitor started",
                    "2026-12-31 11:01:00 | INFO | Configuration loaded; portal=https://user:s3cr3t@192.168.1.2:8090 interface=auto",
                    "2026-12-31 11:02:00 | INFO | Configuration loaded; portal=https://192.168.1.2:8090 interface=auto",
                    "2026-12-31 11:03:00 | INFO | Status: ethernet=connected (Ethernet)",
                    "2026-12-31 11:04:00 | INFO | Portal login accepted: ACK",
                    "2026-12-31 11:05:00 | INFO | Internet became available after portal login",
                    "2026-12-31 11:59:30 | INFO | Monitoring paused",
                ]) + "\n",
                encoding="utf-8",
            )
            events = parse_recent_activity(lg, limit=5, now=self.now)
            self.assertEqual(len(events), 5)
            self.assertEqual(events[0].message, "Monitoring paused.")
            self.assertEqual(events[0].relative_time, "30s ago")
            self.assertEqual(events[1].message, "Internet check completed.")
            self.assertEqual(events[4].message, "Configuration updated.")
            for ev in events:
                self.assertNotIn("s3cr3t", ev.message)

    def test_relative_time_formatting(self) -> None:
        self.assertEqual(format_relative_time((self.now - timedelta(seconds=5)).isoformat(), now=self.now), "Just now")
        self.assertEqual(format_relative_time((self.now - timedelta(minutes=3)).isoformat(), now=self.now), "3m ago")
        self.assertEqual(format_relative_time((self.now - timedelta(hours=2)).isoformat(), now=self.now), "2h ago")

    def test_request_agent_control_writes_command_and_rejects_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ctrl = root / "control.request"
            with unittest.mock.patch("autoconnect.state.app_dir", return_value=root):
                request_agent_control("pause", target_path=ctrl, base_dir=root)
                self.assertEqual(ctrl.read_text(encoding="ascii"), "pause")
                with self.assertRaises(ValueError):
                    request_agent_control("invalid", target_path=ctrl, base_dir=root)


if __name__ == "__main__":
    unittest.main()
