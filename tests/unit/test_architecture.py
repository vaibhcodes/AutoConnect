from __future__ import annotations

from dataclasses import FrozenInstanceError
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import wifi_agent as compat
from autoconnect import config as cfg_mod
from autoconnect import constants
from autoconnect import diagnostics as diag_mod
from autoconnect import exceptions
from autoconnect import monitor as monitor_mod
from autoconnect import speedtest as speedtest_mod
from autoconnect import state as state_mod


class FakeSpeedResponse:
    def __init__(self, chunks: list[bytes]):
        self._chunks = list(chunks)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        if not self._chunks:
            return b""
        return self._chunks.pop(0)


class FakeSpeedOpener:
    def __init__(self, chunks: list[bytes]):
        self._chunks = chunks

    def open(self, request, timeout: float):
        return FakeSpeedResponse(self._chunks)


class ArchitectureUnitTests(unittest.TestCase):
    def test_exception_hierarchy_inherits_standard_types(self) -> None:
        self.assertTrue(issubclass(exceptions.ConfigurationError, exceptions.AutoConnectError))
        self.assertTrue(issubclass(exceptions.ConfigurationError, ValueError))
        self.assertTrue(issubclass(exceptions.CredentialError, RuntimeError))
        self.assertTrue(issubclass(exceptions.UpdateError, RuntimeError))
        self.assertTrue(issubclass(exceptions.SingleInstanceError, RuntimeError))
        self.assertTrue(issubclass(exceptions.PlatformServiceError, RuntimeError))

    def test_typed_app_config_is_immutable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            cfg_path = Path(directory) / "config.json"
            cfg_mod.save_config({"username": "student", "portal_host": "10.0.0.1"}, target_path=cfg_path)
            typed = cfg_mod.load_typed_config(cfg_path, require_username=True)
            self.assertEqual(typed.username, "student")
            self.assertEqual(typed.portal_base_url, "https://10.0.0.1:8090")
            with self.assertRaises(FrozenInstanceError):
                typed.username = "other"  # type: ignore[misc]

    def test_agent_snapshot_is_immutable(self) -> None:
        snap = state_mod.AgentSnapshot(phase="starting", message="Starting")
        updated = snap.with_changes(phase="online", message="Ready")
        self.assertEqual(snap.phase, "starting")
        self.assertEqual(updated.phase, "online")
        with self.assertRaises(FrozenInstanceError):
            snap.phase = "error"  # type: ignore[misc]

    def test_concurrent_atomic_config_writes_succeed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cfg_path = root / "config.json"
            errors: list[Exception] = []

            def writer(worker_id: int) -> None:
                try:
                    for iteration in range(25):
                        cfg_mod.save_config(
                            {**constants.DEFAULT_CONFIG, "username": f"user_{worker_id}_{iteration}"},
                            target_path=cfg_path,
                            base_dir=root,
                        )
                except Exception as exc:
                    errors.append(exc)

            threads = [threading.Thread(target=writer, args=(idx,)) for idx in range(4)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

            self.assertEqual(errors, [])
            saved = json.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertIn("username", saved)

    def test_monitor_dependency_injection(self) -> None:
        client = Mock()
        client.host = "192.168.1.2"
        client.port = 8090
        client.base_url = "https://192.168.1.2:8090"
        client.keep_alive.return_value = (True, "LIVE")
        published: list[dict] = []
        services = monitor_mod.MonitorServices(
            load_config=lambda: {**constants.DEFAULT_CONFIG, "username": "di_user"},
            get_password=lambda username: "secret",
            wired_interfaces=lambda iface: ["Ethernet"],
            portal_port_open=lambda host, port: True,
            internet_available=lambda: True,
            write_status=published.append,
            client_factory=lambda cfg, pw: client,
        )
        monitor = monitor_mod.AgentMonitor(logger=Mock(), services=services)
        self.assertTrue(monitor.check_once())
        self.assertEqual(monitor.current_snapshot().phase, "online")
        self.assertTrue(published)

    def test_speedtest_module_calculates_mbps_and_latency(self) -> None:
        times = iter([10.0, 10.1, 11.1])
        opener = FakeSpeedOpener([b"a" * 125_000, b""])
        result = speedtest_mod.run_speed_test(
            opener=opener,
            clock=lambda: next(times),
            max_bytes=125_000,
        )
        self.assertEqual(result.bytes_received, 125_000)
        self.assertAlmostEqual(result.latency_seconds, 0.1, places=4)
        self.assertAlmostEqual(result.mbps, 1.0, places=3)

    def test_diagnostics_tail_reads_bounded_lines(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            lg_path = Path(directory) / "agent.log"
            lg_path.write_text("\n".join(f"line {i}" for i in range(200)) + "\n", encoding="utf-8")
            tail = diag_mod.tail_log_lines(lg_path, max_lines=5)
            self.assertEqual(len(tail), 5)
            self.assertEqual(tail[-1].strip(), "line 199")

    def test_resource_path_resolves_under_repo_root(self) -> None:
        resolved = constants.resource_path("assets", "icons")
        self.assertTrue(str(resolved).endswith(str(Path("assets") / "icons")))

    def test_compat_facade_reexports_persisted_identifiers(self) -> None:
        self.assertEqual(compat.APP_NAME, "WiFiAgent")
        self.assertEqual(compat.KEYRING_SERVICE, "WiFi Agent")
        self.assertEqual(compat.APP_DISPLAY_NAME, "AutoConnect")
        self.assertEqual(compat.APP_VERSION, constants.APP_VERSION)

    def test_cli_version_output(self) -> None:
        buf = io.StringIO()
        with patch("sys.stdout", buf), self.assertRaises(SystemExit) as ctx:
            compat.main.__globals__["main"](["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("AutoConnect", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
