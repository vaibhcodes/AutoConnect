from __future__ import annotations

import logging
import types
import unittest
from unittest.mock import Mock

from autoconnect import constants
from autoconnect.monitor import AgentMonitor, MonitorServices


class PerformanceOptimizationTests(unittest.TestCase):
    def test_monitor_coalesces_redundant_status_writes(self) -> None:
        writes: list[dict] = []
        clock = [100.0]
        cfg = {**constants.DEFAULT_CONFIG, "username": "student", "check_interval_seconds": 30}
        client = types.SimpleNamespace(
            host="192.168.1.2",
            port=8090,
            base_url="https://192.168.1.2:8090",
            keep_alive=Mock(return_value=(True, "LIVE")),
            login=Mock(return_value=(True, "ACK")),
        )
        logger = logging.getLogger("autoconnect-perf-test")
        logger.handlers[:] = [logging.NullHandler()]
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
        monitor = AgentMonitor(logger=logger, services=services)
        for _ in range(10):
            monitor.check_once()
        # Only the first check writes to disk during identical steady state.
        self.assertEqual(len(writes), 1)
        # Advancing past heartbeat window forces a freshness write.
        clock[0] = 120.0
        monitor.check_once()
        self.assertEqual(len(writes), 2)
        # Changing semantic state writes immediately.
        client.keep_alive.return_value = (False, "DEAD")
        client.login.return_value = (False, "DENIED")
        monitor.check_once()
        self.assertGreaterEqual(len(writes), 3)


if __name__ == "__main__":
    unittest.main()
