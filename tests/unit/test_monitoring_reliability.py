from __future__ import annotations

import logging
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

from autoconnect import constants
from autoconnect.monitor import AgentMonitor, MonitorServices
from autoconnect.portal import PortalClient
from autoconnect.state import (
    AgentSnapshot,
    AgentState,
    describe_snapshot,
    is_snapshot_stale,
    read_status,
    snapshot_process_running,
)


def null_logger() -> logging.Logger:
    logger = logging.getLogger("autoconnect-phase3-tests")
    logger.handlers[:] = [logging.NullHandler()]
    return logger


def make_monitor(
    *,
    client=None,
    wired=None,
    port_open=True,
    internet=True,
    config=None,
    config_error=None,
    password="secret",
    monotonic=None,
    wall_time=None,
    default_route=None,
):
    published: list[dict] = []
    cfg = config or {**constants.DEFAULT_CONFIG, "username": "student", "check_interval_seconds": 30}
    portal_client = client or types.SimpleNamespace(
        host=str(cfg["portal_host"]),
        port=int(cfg["portal_port"]),
        base_url=f"https://{cfg['portal_host']}:{cfg['portal_port']}",
        login=Mock(return_value=(True, "ACK")),
        keep_alive=Mock(return_value=(True, "LIVE")),
    )

    def load_cfg():
        if config_error is not None:
            raise config_error
        return cfg

    internet_iter = iter(internet) if isinstance(internet, list) else None

    def check_internet():
        if internet_iter is not None:
            return next(internet_iter)
        return bool(internet)

    services = MonitorServices(
        load_config=load_cfg,
        get_password=lambda u: password,
        wired_interfaces=lambda iface: ["Ethernet"] if wired is None else wired,
        portal_port_open=lambda h, p: port_open,
        internet_available=check_internet,
        write_status=published.append,
        client_factory=lambda c, pw: portal_client,
        monotonic=monotonic or (lambda: 100.0),
        wall_time=wall_time or (lambda: 1000.0),
        uniform=lambda a, b: 1.0,
        default_route_interface=default_route,
    )
    monitor = AgentMonitor(logger=null_logger(), services=services)
    return monitor, portal_client, published


class StateMachineAndReliabilityTests(unittest.TestCase):
    def test_starting_state_is_initial_snapshot(self) -> None:
        monitor, _, _ = make_monitor()
        self.assertEqual(monitor.current_snapshot().state, AgentState.STARTING.value)

    def test_configuration_required_state(self) -> None:
        monitor, _, _ = make_monitor(config_error=ValueError("Portal username is required."))
        self.assertFalse(monitor.check_once())
        self.assertEqual(monitor.current_snapshot().state, AgentState.CONFIGURATION_REQUIRED.value)
        self.assertEqual(monitor.current_snapshot().phase, "needs-setup")

    def test_waiting_for_ethernet_state_resets_retry_countdown(self) -> None:
        monitor, _, _ = make_monitor(wired=[])
        monitor._login_failures = 3
        monitor._next_login_at = 999.0
        self.assertFalse(monitor.check_once())
        snap = monitor.current_snapshot()
        self.assertEqual(snap.state, AgentState.WAITING_FOR_ETHERNET.value)
        self.assertEqual(snap.retry_in_seconds, 0)
        self.assertEqual(snap.consecutive_login_failures, 0)

    def test_portal_unreachable_state_resets_retry_countdown(self) -> None:
        monitor, _, _ = make_monitor(port_open=False, internet=False)
        monitor._login_failures = 2
        monitor._next_login_at = 500.0
        self.assertFalse(monitor.check_once())
        snap = monitor.current_snapshot()
        self.assertEqual(snap.state, AgentState.PORTAL_UNREACHABLE.value)
        self.assertEqual(snap.retry_in_seconds, 0)
        self.assertEqual(snap.consecutive_login_failures, 0)

    def test_internet_available_when_session_active_and_probe_succeeds(self) -> None:
        monitor, _, _ = make_monitor(internet=True)
        self.assertTrue(monitor.check_once())
        snap = monitor.current_snapshot()
        self.assertEqual(snap.state, AgentState.INTERNET_AVAILABLE.value)
        self.assertTrue(snap.portal_authenticated)
        self.assertTrue(snap.internet_available)

    def test_internet_inconclusive_when_session_active_and_probe_fails(self) -> None:
        monitor, _, _ = make_monitor(internet=False)
        self.assertTrue(monitor.check_once())
        snap = monitor.current_snapshot()
        self.assertEqual(snap.state, AgentState.INTERNET_INCONCLUSIVE.value)
        self.assertEqual(snap.phase, "connected")
        self.assertTrue(snap.portal_authenticated)
        self.assertFalse(snap.internet_available)

    def test_session_active_emitted_after_login_before_probe(self) -> None:
        client = types.SimpleNamespace(
            host="192.168.1.2",
            port=8090,
            base_url="https://192.168.1.2:8090",
            keep_alive=Mock(return_value=(False, "DEAD")),
            login=Mock(return_value=(True, "ACK")),
        )
        monitor, _, published = make_monitor(client=client, internet=[False, True])
        monitor.stop_event.wait = Mock(return_value=False)
        self.assertTrue(monitor.check_once())
        states = [p["state"] for p in published]
        self.assertIn(AgentState.AUTHENTICATION_REQUIRED.value, states)
        self.assertIn(AgentState.SESSION_ACTIVE.value, states)
        self.assertEqual(monitor.current_snapshot().state, AgentState.INTERNET_AVAILABLE.value)
        self.assertEqual(monitor.current_snapshot().retry_in_seconds, 0)

    def test_retry_wait_on_login_failure_and_reset_on_recovery(self) -> None:
        clock = [100.0]
        client = types.SimpleNamespace(
            host="192.168.1.2",
            port=8090,
            base_url="https://192.168.1.2:8090",
            keep_alive=Mock(return_value=(False, "DEAD")),
            login=Mock(return_value=(False, "Invalid credentials")),
        )
        monitor, _, _ = make_monitor(client=client, internet=False, monotonic=lambda: clock[0])
        self.assertFalse(monitor.check_once())
        snap = monitor.current_snapshot()
        self.assertEqual(snap.state, AgentState.RETRY_WAIT.value)
        self.assertEqual(snap.retry_in_seconds, 30)
        # Immediate second check waits instead of hammering portal.
        clock[0] = 105.0
        self.assertFalse(monitor.check_once())
        self.assertEqual(client.login.call_count, 1)
        self.assertEqual(monitor.current_snapshot().state, AgentState.RETRY_WAIT.value)
        self.assertEqual(monitor.current_snapshot().retry_in_seconds, 25)
        # Recovery clears stale retry_in_seconds.
        client.keep_alive.return_value = (True, "LIVE")
        self.assertTrue(monitor.check_once())
        self.assertEqual(monitor.current_snapshot().retry_in_seconds, 0)
        self.assertEqual(monitor.current_snapshot().consecutive_login_failures, 0)

    def test_paused_cancels_in_flight_cycle_result(self) -> None:
        monitor, _, _ = make_monitor(internet=False)

        def pause_during_keepalive():
            monitor.set_paused(True)
            return (True, "LIVE")

        monitor._client = None
        client = types.SimpleNamespace(
            host="192.168.1.2",
            port=8090,
            base_url="https://192.168.1.2:8090",
            keep_alive=pause_during_keepalive,
            login=Mock(),
        )
        services = MonitorServices(
            load_config=lambda: {**constants.DEFAULT_CONFIG, "username": "student"},
            get_password=lambda u: "secret",
            wired_interfaces=lambda i: ["Ethernet"],
            portal_port_open=lambda h, p: True,
            internet_available=lambda: True,
            write_status=lambda p: None,
            client_factory=lambda c, pw: client,
        )
        monitor.services = services
        self.assertFalse(monitor.check_once())
        self.assertEqual(monitor.current_snapshot().state, AgentState.PAUSED.value)

    def test_stop_and_run_exit_publish_stopped_status(self) -> None:
        monitor, _, published = make_monitor(internet=True)
        monitor.check_once()
        self.assertEqual(monitor.current_snapshot().state, AgentState.INTERNET_AVAILABLE.value)
        monitor.stop()
        self.assertEqual(monitor.current_snapshot().state, AgentState.STOPPING.value)
        monitor.run(once=False)
        final = monitor.current_snapshot()
        self.assertEqual(final.state, AgentState.STOPPED.value)
        self.assertEqual(final.phase, "stopped")
        self.assertIsNotNone(final.stopped_at)
        self.assertEqual(published[-1]["state"], AgentState.STOPPED.value)

    def test_route_interface_mismatch_flag_is_recorded(self) -> None:
        monitor, _, _ = make_monitor(
            config={**constants.DEFAULT_CONFIG, "username": "student", "network_interface": "Ethernet"},
            wired=["Ethernet"],
            default_route=lambda: "Wi-Fi",
        )
        monitor.check_once()
        snap = monitor.current_snapshot()
        self.assertTrue(snap.route_interface_mismatch)
        self.assertIn("default route uses a different interface", snap.message)

    def test_pid_reuse_detected_by_creation_time(self) -> None:
        fake_psutil = types.SimpleNamespace(
            pid_exists=lambda pid: pid == 1234,
            Process=lambda pid: types.SimpleNamespace(create_time=lambda: 5000.0),
        )
        good_snap = {"process_id": 1234, "process_created_at": 5000.5, "state": "INTERNET_AVAILABLE"}
        reused_snap = {"process_id": 1234, "process_created_at": 1000.0, "state": "INTERNET_AVAILABLE"}
        stopped_snap = {"process_id": 1234, "process_created_at": 5000.0, "state": "STOPPED"}
        self.assertTrue(snapshot_process_running(good_snap, psutil_module=fake_psutil))
        self.assertFalse(snapshot_process_running(reused_snap, psutil_module=fake_psutil))
        self.assertFalse(snapshot_process_running(stopped_snap, psutil_module=fake_psutil))

    def test_snapshot_freshness_detects_stale_heartbeat(self) -> None:
        now = datetime(2026, 12, 31, 12, 0, 0, tzinfo=timezone.utc)
        fresh = {"state": "INTERNET_AVAILABLE", "heartbeat_at": (now - timedelta(seconds=30)).isoformat(), "stale_after_seconds": 180}
        stale = {"state": "INTERNET_AVAILABLE", "heartbeat_at": (now - timedelta(seconds=240)).isoformat(), "stale_after_seconds": 180}
        self.assertFalse(is_snapshot_stale(fresh, now=now))
        self.assertTrue(is_snapshot_stale(stale, now=now))
        # Active snapshot missing both heartbeat_at and last_check_at must be stale.
        self.assertTrue(is_snapshot_stale({"state": "INTERNET_AVAILABLE", "phase": "online"}, now=now))
        self.assertFalse(is_snapshot_stale({"state": "STARTING", "phase": "starting"}, now=now))

    def test_snapshot_with_changes_syncs_phase_for_string_state(self) -> None:
        snap = AgentSnapshot().with_changes(state="STOPPED")
        self.assertEqual(snap.state, "STOPPED")
        self.assertEqual(snap.phase, "stopped")

    def test_malformed_status_file_returns_none(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            bad = Path(directory) / "status.json"
            bad.write_text("{corrupt json", encoding="utf-8")
            self.assertIsNone(read_status(bad))
            bad.write_text('["not", "a", "dict"]', encoding="utf-8")
            self.assertIsNone(read_status(bad))

    def test_describe_snapshot_unifies_dead_agent_presentation(self) -> None:
        dead_online = {"state": "INTERNET_AVAILABLE", "phase": "online", "message": "Internet available", "process_id": 999}
        desc = describe_snapshot(dead_online, running=False)
        self.assertEqual(desc["state"], AgentState.STOPPED.value)
        self.assertEqual(desc["severity"], "idle")
        self.assertFalse(desc["running"])
        self.assertTrue(desc["stale"])
        self.assertEqual(desc["title"], "Agent not running")

    def test_portal_rejects_ambiguous_malformed_and_relogin_responses(self) -> None:
        self.assertFalse(PortalClient._response_summary("<r><message>Welcome to Sophos</message></r>")[0])
        self.assertFalse(PortalClient._response_summary("<html><body>Login</body></html>")[0])
        self.assertFalse(PortalClient._response_summary("<r><status>ACK</status><message>Please login again</message></r>")[0])
        self.assertTrue(PortalClient._response_summary("<r><status>LIVE</status><message>Signed in</message></r>")[0])

    def test_portal_exception_redacts_password(self) -> None:
        client = PortalClient({**constants.DEFAULT_CONFIG, "username": "student"}, "ultra-secret")
        client.opener = types.SimpleNamespace(open=Mock(side_effect=OSError("bad token ultra-secret")))
        ok, message = client.login()
        self.assertFalse(ok)
        self.assertNotIn("ultra-secret", message)
        self.assertIn("[redacted]", message)

    def test_sleep_resume_triggers_immediate_recheck(self) -> None:
        mono_values = iter([0.0, 0.0, 1.0, 1.0, 2.0])
        wall_values = iter([1000.0, 1000.0, 1001.0, 1300.0, 1301.0])
        checks = {"count": 0}
        monitor, _, _ = make_monitor(
            monotonic=lambda: next(mono_values, 2.0),
            wall_time=lambda: next(wall_values, 1301.0),
        )
        original_check = monitor.check_once

        def counting_check():
            checks["count"] += 1
            if checks["count"] >= 2:
                monitor.stop()
            return original_check()

        monitor.check_once = counting_check
        monitor.run(once=False)
        self.assertGreaterEqual(checks["count"], 2)


if __name__ == "__main__":
    unittest.main()
