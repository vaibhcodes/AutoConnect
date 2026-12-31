#!/usr/bin/env python3
"""Repeatable AutoConnect performance benchmark using isolated temp dirs and mocks."""

from __future__ import annotations

import json
import logging
from pathlib import Path
import tempfile
import threading
import time
import tracemalloc
import types
from unittest.mock import Mock

import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def measure_import_ms(module_name: str) -> float:
    start = time.perf_counter()
    __import__(module_name)
    return (time.perf_counter() - start) * 1000.0


def run_benchmark() -> dict[str, object]:
    results: dict[str, object] = {}

    results["import_wifi_agent_ms"] = round(measure_import_ms("wifi_agent"), 2)

    from autoconnect import constants
    from autoconnect.diagnostics import format_diagnostics, tail_log_lines
    from autoconnect.monitor import AgentMonitor, MonitorServices
    from autoconnect.tasks import TaskManager

    # 1. Monitor steady-state cycles (200 identical online checks)
    write_count = {"n": 0}
    client = types.SimpleNamespace(
        host="192.168.1.2",
        port=8090,
        base_url="https://192.168.1.2:8090",
        keep_alive=Mock(return_value=(True, "LIVE")),
        login=Mock(return_value=(True, "ACK")),
    )
    cfg = {**constants.DEFAULT_CONFIG, "username": "bench_user", "check_interval_seconds": 30}
    logger = logging.getLogger("autoconnect-bench")
    logger.handlers[:] = [logging.NullHandler()]

    def fake_write(payload: dict) -> None:
        write_count["n"] += 1

    services = MonitorServices(
        load_config=lambda: cfg,
        get_password=lambda u: "secret",
        wired_interfaces=lambda i: ["Ethernet"],
        portal_port_open=lambda h, p: True,
        internet_available=lambda: True,
        write_status=fake_write,
        client_factory=lambda c, pw: client,
    )
    monitor = AgentMonitor(logger=logger, services=services)

    tracemalloc.start()
    t0 = time.perf_counter()
    for _ in range(200):
        monitor.check_once()
    monitor_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_mem = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    results["monitor_200_cycles_ms"] = round(monitor_ms, 2)
    results["monitor_status_writes_per_200_cycles"] = write_count["n"]
    results["monitor_peak_traced_kb"] = round(peak_mem / 1024.0, 2)

    # 2. Diagnostics refresh on a ~200 KB log file (20 iterations)
    with tempfile.TemporaryDirectory() as directory:
        lg = Path(directory) / "agent.log"
        lines = [f"2026-12-31 12:00:00 | INFO | bench entry {i:05d} " + ("x" * 60) for i in range(2500)]
        lg.write_text("\n".join(lines) + "\n", encoding="utf-8")
        t0 = time.perf_counter()
        for _ in range(20):
            tail_log_lines(lg, max_lines=80)
        tail_ms = (time.perf_counter() - t0) * 1000.0
        t0 = time.perf_counter()
        for _ in range(20):
            format_diagnostics({"state": "INTERNET_AVAILABLE"}, startup_installed=True, lg_path=lg)
        diag_ms = (time.perf_counter() - t0) * 1000.0

    results["tail_80_lines_20x_ms"] = round(tail_ms, 2)
    results["format_diagnostics_20x_ms"] = round(diag_ms, 2)

    # 3. TaskManager throughput & shutdown time + thread count
    threads_before = threading.active_count()
    manager = TaskManager(max_workers=4)
    done = {"n": 0}
    t0 = time.perf_counter()
    for i in range(100):
        manager.submit(f"job-{i}", lambda v=i: v, on_success=lambda _v: done.__setitem__("n", done["n"] + 1))
    while done["n"] < 100:
        manager.drain_events()
        time.sleep(0.001)
    task_ms = (time.perf_counter() - t0) * 1000.0
    t_shut = time.perf_counter()
    manager.shutdown(wait=True)
    shutdown_ms = (time.perf_counter() - t_shut) * 1000.0
    threads_after = threading.active_count()

    results["taskmanager_100_jobs_ms"] = round(task_ms, 2)
    results["taskmanager_shutdown_ms"] = round(shutdown_ms, 2)
    results["threads_before"] = threads_before
    results["threads_after"] = threads_after

    # 4. Tray state mapping throughput (1000 calls)
    from autoconnect.ui.tray import tray_icon_state

    t0 = time.perf_counter()
    for _ in range(1000):
        tray_icon_state({"state": "INTERNET_AVAILABLE"})
    results["tray_state_1000x_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)

    return results


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
