from __future__ import annotations

import io
import tempfile
import threading
import unittest
from pathlib import Path

from autoconnect.speedtest import (
    SpeedTestCancelled,
    SpeedTestError,
    SpeedTestResult,
    append_speedtest_history,
    format_bytes_human,
    load_speedtest_history,
    run_speed_test,
)


class StreamResponse:
    def __init__(self, data: bytes, *, content_type: str = "application/octet-stream"):
        self._buf = io.BytesIO(data)
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        return self._buf.read(size)


class StreamOpener:
    def __init__(self, data: bytes, *, content_type: str = "application/octet-stream"):
        self._data = data
        self._content_type = content_type

    def open(self, request, timeout: float):
        return StreamResponse(self._data, content_type=self._content_type)


class SpeedTestServiceTests(unittest.TestCase):
    def test_ttfb_and_bulk_throughput_are_separated_accurately(self) -> None:
        # 1 byte TTFB + 250,000 bytes bulk in 2.0s => (250,000 * 8) / 2.0 / 1e6 = 1.0 Mbps
        data = b"x" * 250_001
        times = iter([10.0, 10.2, 12.2])
        progress: list[tuple[str, int, int]] = []
        result = run_speed_test(
            opener=StreamOpener(data),
            clock=lambda: next(times, 12.2),
            max_bytes=250_001,
            chunk_size=250_000,
            on_progress=lambda stage, got, total: progress.append((stage, got, total)),
        )
        self.assertEqual(result.bytes_received, 250_001)
        self.assertAlmostEqual(result.ttfb_ms, 200.0, places=3)
        self.assertAlmostEqual(result.mbps, 1.0, places=3)
        self.assertAlmostEqual(result.duration_seconds, 2.2, places=3)
        self.assertEqual(progress[0][0], "Connecting")
        self.assertEqual(progress[-1][1], 250_001)

    def test_enforces_max_bytes_limit(self) -> None:
        data = b"a" * 50_000
        result = run_speed_test(
            opener=StreamOpener(data),
            max_bytes=10_000,
            chunk_size=4096,
            clock=iter([0.0, 0.1, 1.1, 1.2, 1.3, 1.4, 1.5]).__next__,
        )
        self.assertEqual(result.bytes_received, 10_000)

    def test_rejects_html_content_type_and_body(self) -> None:
        with self.assertRaisesRegex(SpeedTestError, "HTML"):
            run_speed_test(opener=StreamOpener(b"plain bytes", content_type="text/html; charset=utf-8"), max_bytes=100)
        with self.assertRaisesRegex(SpeedTestError, "HTML"):
            run_speed_test(opener=StreamOpener(b"<!DOCTYPE html><html>Portal</html>"), max_bytes=100)

    def test_rejects_empty_response(self) -> None:
        with self.assertRaisesRegex(SpeedTestError, "empty"):
            run_speed_test(opener=StreamOpener(b""), max_bytes=1000)

    def test_rejects_incomplete_transfer(self) -> None:
        with self.assertRaisesRegex(SpeedTestError, "Incomplete"):
            run_speed_test(opener=StreamOpener(b"abc"), max_bytes=10_000, min_valid_bytes=1024)

    def test_cooperative_cancellation(self) -> None:
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(SpeedTestCancelled):
            run_speed_test(opener=StreamOpener(b"a" * 10_000), max_bytes=10_000, cancel_event=cancel)

    def test_overall_deadline_timeout(self) -> None:
        # start=0, first_byte=1, loop checks clock()=100 >= deadline=10
        times = iter([0.0, 1.0, 100.0])
        with self.assertRaisesRegex(SpeedTestError, "time limit"):
            run_speed_test(
                opener=StreamOpener(b"a" * 20_000),
                max_bytes=20_000,
                chunk_size=1024,
                deadline_seconds=10.0,
                clock=lambda: next(times, 100.0),
            )

    def test_history_persists_and_caps(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "speedtest-history.json"
            for i in range(6):
                append_speedtest_history(
                    SpeedTestResult(mbps=float(i + 1), latency_seconds=0.05, bytes_received=1024, completed_at=f"2026-12-31T12:0{i}:00"),
                    target_path=path,
                    limit=5,
                )
            history = load_speedtest_history(path)
            self.assertEqual(len(history), 5)
            self.assertEqual(history[0]["mbps"], 6.0)

    def test_format_bytes_human(self) -> None:
        self.assertEqual(format_bytes_human(512), "512 B")
        self.assertEqual(format_bytes_human(2048), "2.0 KB")
        self.assertEqual(format_bytes_human(5 * 1024 * 1024), "5.00 MB")


if __name__ == "__main__":
    unittest.main()
