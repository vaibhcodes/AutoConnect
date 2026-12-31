from __future__ import annotations

import threading
import time
import unittest

from autoconnect.tasks import TaskManager


class TaskManagerStabilityTests(unittest.TestCase):
    def _drain_until_idle(self, manager: TaskManager, *, timeout: float = 2.0, widget_alive=None) -> None:
        deadline = time.monotonic() + timeout
        while manager.active_keys() and time.monotonic() < deadline:
            manager.drain_events(widget_alive=widget_alive)
            time.sleep(0.01)
        manager.drain_events(widget_alive=widget_alive)

    def test_duplicate_operation_prevention_blocks_rapid_clicks(self) -> None:
        gate = threading.Event()
        manager = TaskManager(max_workers=2)
        try:
            first = manager.submit("speedtest", lambda: gate.wait(2.0))
            second = manager.submit("speedtest", lambda: "duplicate")
            self.assertTrue(first)
            self.assertFalse(second)
            gate.set()
            self._drain_until_idle(manager)
        finally:
            gate.set()
            manager.shutdown(wait=True)

    def test_operation_specific_tracking_keeps_other_tasks_busy(self) -> None:
        speed_gate = threading.Event()
        results: list[str] = []
        manager = TaskManager(max_workers=2)
        try:
            manager.submit("speedtest", lambda: (speed_gate.wait(2.0), "done")[1], on_success=results.append)
            manager.submit("refresh-status", lambda: "status-ok", on_success=results.append)
            deadline = time.monotonic() + 2.0
            while "status-ok" not in results and time.monotonic() < deadline:
                manager.drain_events()
                time.sleep(0.01)
            self.assertIn("status-ok", results)
            self.assertTrue(manager.is_running("speedtest"))
            self.assertFalse(manager.is_running("refresh-status"))
            speed_gate.set()
            self._drain_until_idle(manager)
            self.assertIn("done", results)
            self.assertFalse(manager.is_running("speedtest"))
        finally:
            speed_gate.set()
            manager.shutdown(wait=True)

    def test_shutdown_during_speedtest_suppresses_callbacks(self) -> None:
        gate = threading.Event()
        called = {"success": False, "error": False, "finally": False}
        manager = TaskManager(max_workers=2)
        manager.submit(
            "speedtest",
            lambda: (gate.wait(2.0), "late-result")[1],
            on_success=lambda _v: called.__setitem__("success", True),
            on_error=lambda _e: called.__setitem__("error", True),
            on_finally=lambda: called.__setitem__("finally", True),
        )
        manager.shutdown(wait=False)
        gate.set()
        time.sleep(0.05)
        self.assertEqual(manager.drain_events(), 0)
        self.assertFalse(called["success"])
        self.assertFalse(called["error"])
        self.assertFalse(called["finally"])

    def test_widget_destroyed_guard_skips_callbacks(self) -> None:
        called = {"value": False}
        manager = TaskManager(max_workers=2)
        try:
            manager.submit("update-check", lambda: "1.2.0", on_success=lambda _v: called.__setitem__("value", True))
            self._drain_until_idle(manager, widget_alive=lambda: False)
            self.assertFalse(called["value"])
        finally:
            manager.shutdown(wait=True)

    def test_superseded_task_result_is_suppressed(self) -> None:
        first_gate = threading.Event()
        results: list[str] = []
        manager = TaskManager(max_workers=2)
        try:
            manager.submit(
                "save-ui-state",
                lambda: (first_gate.wait(2.0), "old")[1],
                on_success=results.append,
                allow_duplicate=True,
            )
            manager.submit(
                "save-ui-state",
                lambda: "new",
                on_success=results.append,
                allow_duplicate=True,
            )
            first_gate.set()
            self._drain_until_idle(manager)
            self.assertEqual(results, ["new"])
        finally:
            first_gate.set()
            manager.shutdown(wait=True)

    def test_timeout_deadline_delivers_error_and_clears_busy(self) -> None:
        now = [10.0]
        gate = threading.Event()
        errors: list[str] = []
        cleaned = {"done": False}
        manager = TaskManager(max_workers=2, clock=lambda: now[0])
        try:
            manager.submit(
                "update-check",
                lambda: gate.wait(2.0),
                on_error=errors.append,
                on_finally=lambda: cleaned.__setitem__("done", True),
                title="Update check failed",
                timeout_seconds=5.0,
            )
            now[0] = 20.0
            manager.drain_events()
            self.assertEqual(len(errors), 1)
            self.assertIn("timed out", errors[0])
            self.assertTrue(cleaned["done"])
            self.assertFalse(manager.is_running("update-check"))
        finally:
            gate.set()
            manager.shutdown(wait=False)

    def test_exception_error_is_redacted_before_callback(self) -> None:
        errors: list[str] = []
        manager = TaskManager(max_workers=2)
        try:
            def failing():
                raise RuntimeError("Failed reaching https://user:topsecret@portal.example/login")

            manager.submit("test-connection", failing, on_error=errors.append)
            self._drain_until_idle(manager)
            self.assertEqual(len(errors), 1)
            self.assertNotIn("topsecret", errors[0])
            self.assertIn("[redacted]@", errors[0])
        finally:
            manager.shutdown(wait=True)

    def test_repeated_open_close_cycles(self) -> None:
        for cycle in range(5):
            manager = TaskManager(max_workers=2)
            out: list[int] = []
            manager.submit("refresh-status", lambda c=cycle: c, on_success=out.append)
            self._drain_until_idle(manager)
            self.assertEqual(out, [cycle])
            manager.shutdown(wait=True)
            self.assertTrue(manager.closed)
            self.assertFalse(manager.submit("refresh-status", lambda: 999))


if __name__ == "__main__":
    unittest.main()
