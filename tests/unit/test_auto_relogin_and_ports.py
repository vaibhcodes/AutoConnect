"""Regression tests for v1.1.6: 5-min auto re-login, boot trigger, and multi-port Ethernet scan."""

from __future__ import annotations

import logging
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from autoconnect import constants
from autoconnect.config import validate_config
from autoconnect.connectivity import detect_all_ethernet_ports, wired_interfaces
from autoconnect.exceptions import ConfigurationError
from autoconnect.monitor import AgentMonitor, MonitorServices
from autoconnect.platform_services import windows as win_platform
from autoconnect.ui.settings import relogin_label_for_seconds, relogin_seconds_for_label


def _make_logger() -> logging.Logger:
    logger = logging.getLogger("autoconnect-autologin-test")
    logger.handlers[:] = [logging.NullHandler()]
    return logger


class AutoLoginAndMultiPortTests(unittest.TestCase):
    def test_default_relogin_interval_is_five_minutes(self) -> None:
        self.assertEqual(constants.DEFAULT_CONFIG["relogin_interval_seconds"], 300)
        cfg = validate_config({**constants.DEFAULT_CONFIG, "username": "student"})
        self.assertEqual(cfg["relogin_interval_seconds"], 300)

    def test_relogin_interval_validation_allows_off_or_60_to_3600(self) -> None:
        off_cfg = validate_config({**constants.DEFAULT_CONFIG, "username": "s", "relogin_interval_seconds": 0})
        self.assertEqual(off_cfg["relogin_interval_seconds"], 0)
        custom_cfg = validate_config({**constants.DEFAULT_CONFIG, "username": "s", "relogin_interval_seconds": 600})
        self.assertEqual(custom_cfg["relogin_interval_seconds"], 600)
        with self.assertRaises(ConfigurationError):
            validate_config({**constants.DEFAULT_CONFIG, "username": "s", "relogin_interval_seconds": 30})
        with self.assertRaises(ConfigurationError):
            validate_config({**constants.DEFAULT_CONFIG, "username": "s", "relogin_interval_seconds": 9999})

    def test_relogin_label_round_trip(self) -> None:
        for sec, label in ((0, "Off"), (60, "1 min"), (300, "5 min"), (600, "10 min"), (1800, "30 min")):
            self.assertEqual(relogin_label_for_seconds(sec), label)
            self.assertEqual(relogin_seconds_for_label(label), sec)

    def test_monitor_automatically_relogins_every_five_minutes(self) -> None:
        clock = [100.0]
        writes: list[dict] = []
        cfg = {**constants.DEFAULT_CONFIG, "username": "student", "relogin_interval_seconds": 300}
        client = types.SimpleNamespace(
            host="192.168.1.2",
            port=8090,
            base_url="https://192.168.1.2:8090",
            keep_alive=Mock(return_value=(True, "LIVE")),
            login=Mock(return_value=(True, "ACK")),
        )
        services = MonitorServices(
            load_config=lambda: cfg,
            get_password=lambda u: "secret",
            wired_interfaces=lambda i: ["Ethernet"],
            portal_port_open=lambda h, p: True,
            internet_available=lambda: True,
            write_status=writes.append,
            client_factory=lambda c, pw: client,
            monotonic=lambda: clock[0],
        )
        monitor = AgentMonitor(logger=_make_logger(), services=services)
        # First check confirms live session and starts the 5-min timer.
        monitor.check_once()
        self.assertEqual(client.login.call_count, 0)
        # Before 5 minutes, no forced re-login.
        clock[0] = 350.0
        monitor.check_once()
        self.assertEqual(client.login.call_count, 0)
        # At 5 minutes (100 + 300 = 400), proactively re-login even if keep_alive is LIVE.
        clock[0] = 400.0
        self.assertTrue(monitor.check_once())
        self.assertEqual(client.login.call_count, 1)
        self.assertEqual(monitor.current_snapshot().relogin_interval_seconds, 300)
        # Another 5 minutes later (400 + 300 = 700), re-logins again.
        clock[0] = 700.0
        self.assertTrue(monitor.check_once())
        self.assertEqual(client.login.call_count, 2)

    def test_monitor_skips_periodic_relogin_when_disabled(self) -> None:
        clock = [100.0]
        cfg = {**constants.DEFAULT_CONFIG, "username": "student", "relogin_interval_seconds": 0}
        client = types.SimpleNamespace(
            host="192.168.1.2",
            port=8090,
            base_url="https://192.168.1.2:8090",
            keep_alive=Mock(return_value=(True, "LIVE")),
            login=Mock(return_value=(True, "ACK")),
        )
        services = MonitorServices(
            load_config=lambda: cfg,
            get_password=lambda u: "secret",
            wired_interfaces=lambda i: ["Ethernet"],
            portal_port_open=lambda h, p: True,
            internet_available=lambda: True,
            write_status=lambda _s: None,
            client_factory=lambda c, pw: client,
            monotonic=lambda: clock[0],
        )
        monitor = AgentMonitor(logger=_make_logger(), services=services)
        monitor.check_once()
        clock[0] = 5000.0
        monitor.check_once()
        self.assertEqual(client.login.call_count, 0)

    def test_monitor_relogin_failure_backs_off_safely(self) -> None:
        clock = [100.0]
        cfg = {**constants.DEFAULT_CONFIG, "username": "student", "relogin_interval_seconds": 300}
        client = types.SimpleNamespace(
            host="192.168.1.2",
            port=8090,
            base_url="https://192.168.1.2:8090",
            keep_alive=Mock(return_value=(True, "LIVE")),
            login=Mock(return_value=(False, "DENIED")),
        )
        services = MonitorServices(
            load_config=lambda: cfg,
            get_password=lambda u: "secret",
            wired_interfaces=lambda i: ["Ethernet"],
            portal_port_open=lambda h, p: True,
            internet_available=lambda: True,
            write_status=lambda _s: None,
            client_factory=lambda c, pw: client,
            monotonic=lambda: clock[0],
            uniform=lambda a, b: 1.0,
        )
        monitor = AgentMonitor(logger=_make_logger(), services=services)
        monitor.check_once()
        clock[0] = 400.0
        monitor.check_once()
        self.assertEqual(client.login.call_count, 1)
        # Immediate next cycle respects backoff instead of hammering the portal.
        clock[0] = 405.0
        monitor.check_once()
        self.assertEqual(client.login.call_count, 1)

    def test_monitor_reconnect_resets_timer_for_immediate_login(self) -> None:
        clock = [100.0]
        eth = [["Ethernet"]]
        cfg = {**constants.DEFAULT_CONFIG, "username": "student", "relogin_interval_seconds": 300}
        client = types.SimpleNamespace(
            host="192.168.1.2",
            port=8090,
            base_url="https://192.168.1.2:8090",
            keep_alive=Mock(return_value=(False, "DEAD")),
            login=Mock(return_value=(True, "ACK")),
        )
        services = MonitorServices(
            load_config=lambda: cfg,
            get_password=lambda u: "secret",
            wired_interfaces=lambda i: eth[0],
            portal_port_open=lambda h, p: True,
            internet_available=lambda: False,
            write_status=lambda _s: None,
            client_factory=lambda c, pw: client,
            monotonic=lambda: clock[0],
        )
        monitor = AgentMonitor(logger=_make_logger(), services=services)
        monitor.check_once()
        self.assertEqual(client.login.call_count, 1)
        # Unplug Ethernet, then plug back into another port 10s later -> logs in immediately.
        eth[0] = []
        clock[0] = 110.0
        monitor.check_once()
        eth[0] = ["Ethernet 2"]
        clock[0] = 120.0
        monitor.check_once()
        self.assertEqual(client.login.call_count, 2)

    def test_auto_detect_scans_all_physical_ethernet_ports_and_excludes_virtual(self) -> None:
        fake_active = [
            "Bluetooth Network Connection",
            "Ethernet 2",
            "Ethernet",
            "Hyper-V Virtual Ethernet Adapter",
            "Npcap Loopback Adapter",
            "Realtek USB GbE Family Controller",
            "VMware Network Adapter VMnet8",
            "VirtualBox Host-Only Ethernet Adapter",
            "Wi-Fi",
            "ZeroTier One [abc]",
            "vEthernet (WSL)",
            "WireGuard Tunnel",
        ]
        with (
            patch("autoconnect.connectivity.active_interfaces", return_value=fake_active),
            patch("autoconnect.connectivity.sys.platform", "win32"),
        ):
            ports = detect_all_ethernet_ports()
            self.assertEqual(
                ports,
                ["Ethernet", "Ethernet 2", "Realtek USB GbE Family Controller"],
            )
            self.assertEqual(wired_interfaces("auto"), ports)

    def test_windows_startup_xml_includes_logon_trigger_delay(self) -> None:
        captured: list[str] = []

        def fake_run(args, **kwargs):
            if "/XML" in args:
                xml_path = Path(args[args.index("/XML") + 1])
                captured.append(xml_path.read_text(encoding="utf-16"))
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")

        with tempfile.TemporaryDirectory() as directory:
            win_platform.install_startup(["AutoConnect.exe", "tray"], Path(directory), Path(directory), run_fn=fake_run)
        self.assertTrue(captured)
        self.assertIn("<LogonTrigger>", captured[0])
        self.assertIn("<Delay>PT5S</Delay>", captured[0])


if __name__ == "__main__":
    unittest.main()
