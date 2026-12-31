"""Standalone, GUI-independent download speed test service with accurate accounting."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import ssl
import threading
import time
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler, Request, build_opener

from autoconnect.constants import (
    APP_NAME,
    APP_VERSION,
    SPEED_TEST_MAX_BYTES,
    SPEED_TEST_TIMEOUT_SECONDS,
    app_dir,
)
from autoconnect.exceptions import AutoConnectError
from autoconnect.state import atomic_write_text

TRANSFER_SIZE_PRESETS_MB = (5, 10, 25)
DEFAULT_TRANSFER_MB = 10
HARD_MAX_BYTES = 50 * 1024 * 1024
DEFAULT_CHUNK_SIZE = 32768
HISTORY_LIMIT = 10


class SpeedTestError(AutoConnectError, RuntimeError):
    """Raised when a speed test response is invalid, empty, incomplete, or fails."""


class SpeedTestCancelled(SpeedTestError):
    """Raised when a speed test is cancelled cooperatively."""


@dataclass(frozen=True)
class SpeedTestResult:
    """Immutable result of a verified download speed test."""

    mbps: float
    latency_seconds: float
    bytes_received: int
    duration_seconds: float = 0.0
    completed_at: str = ""

    @property
    def ttfb_ms(self) -> float:
        return self.latency_seconds * 1000.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def speedtest_history_path() -> Path:
    return app_dir() / "speedtest-history.json"


def load_speedtest_history(target_path: Path | None = None) -> list[dict[str, Any]]:
    path = target_path or speedtest_history_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return []


def append_speedtest_history(
    result: SpeedTestResult,
    *,
    target_path: Path | None = None,
    limit: int = HISTORY_LIMIT,
) -> list[dict[str, Any]]:
    path = target_path or speedtest_history_path()
    history = load_speedtest_history(path)
    history.insert(0, result.to_dict())
    history = history[: max(1, limit)]
    atomic_write_text(path, json.dumps(history, indent=2) + "\n", base_dir=path.parent)
    return history


def format_bytes_human(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    kb = num_bytes / 1024.0
    if kb < 1024:
        return f"{kb:.1f} KB"
    mb = kb / 1024.0
    return f"{mb:.2f} MB"


def _looks_like_html(content_type: str, sample: bytes) -> bool:
    if "text/html" in content_type.casefold():
        return True
    prefix = sample.lstrip()[:32].lower()
    return prefix.startswith((b"<!doctype", b"<html", b"<head", b"<body"))


def run_speed_test(
    *,
    url: str | None = None,
    timeout: float = SPEED_TEST_TIMEOUT_SECONDS,
    max_bytes: int = SPEED_TEST_MAX_BYTES,
    deadline_seconds: float = 30.0,
    min_valid_bytes: int = 1024,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    opener=None,
    clock: Callable[[], float] = time.perf_counter,
    cancel_event: threading.Event | None = None,
    on_progress: Callable[[str, int, int], None] | None = None,
) -> SpeedTestResult:
    """Measure download throughput and HTTP time-to-first-byte accurately.

    - Reads a single initial byte to measure HTTP TTFB separately from bulk transfer.
    - Computes throughput exclusively over bytes transferred *after* TTFB.
    - Enforces an application-level byte cap, connection timeout, overall deadline,
      and cooperative cancellation via ``cancel_event``.
    - Rejects HTML captive-portal pages, empty responses, and truncated samples.
    """
    if max_bytes <= 0:
        raise SpeedTestError("Transfer size must be greater than zero.")
    capped_bytes = min(max_bytes, HARD_MAX_BYTES)
    target_url = url or f"https://speed.cloudflare.com/__down?bytes={capped_bytes}"
    effective_min = min(min_valid_bytes, capped_bytes)

    def check_cancelled() -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise SpeedTestCancelled("Speed test cancelled.")

    if on_progress is not None:
        on_progress("Connecting", 0, capped_bytes)
    check_cancelled()

    request = Request(target_url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
    test_opener = opener or build_opener(HTTPSHandler(context=ssl.create_default_context()))
    start = clock()
    overall_deadline = start + max(1.0, deadline_seconds)

    try:
        with test_opener.open(request, timeout=timeout) as response:
            check_cancelled()
            headers = getattr(response, "headers", None)
            content_type = ""
            if headers is not None and hasattr(headers, "get"):
                content_type = str(headers.get("Content-Type", "") or "")

            # Read exactly 1 byte first to capture HTTP time-to-first-byte accurately.
            first_byte = response.read(1)
            if not first_byte:
                raise SpeedTestError("The speed test server returned an empty response.")
            first_byte_at = clock()
            total_bytes = len(first_byte)
            measured_bytes = 0
            sniff = bytearray(first_byte)

            if _looks_like_html(content_type, bytes(sniff)):
                raise SpeedTestError("Unexpected HTML response received (possible captive portal redirect).")

            if on_progress is not None:
                on_progress("Measuring", total_bytes, capped_bytes)

            while total_bytes < capped_bytes:
                check_cancelled()
                if clock() >= overall_deadline:
                    raise SpeedTestError("Speed test exceeded its overall time limit.")
                to_read = min(chunk_size, capped_bytes - total_bytes)
                chunk = response.read(to_read)
                if not chunk:
                    break
                if len(sniff) < 64:
                    sniff.extend(chunk[: 64 - len(sniff)])
                    if _looks_like_html(content_type, bytes(sniff)):
                        raise SpeedTestError("Unexpected HTML response received (possible captive portal redirect).")
                total_bytes += len(chunk)
                measured_bytes += len(chunk)
                if on_progress is not None:
                    on_progress("Measuring", total_bytes, capped_bytes)

            finished = clock()
    except SpeedTestCancelled:
        raise
    except SpeedTestError:
        raise
    except (HTTPError, URLError, OSError, TimeoutError, ssl.SSLError) as exc:
        raise SpeedTestError(f"Could not complete speed test: {exc}") from exc

    if total_bytes < effective_min:
        raise SpeedTestError(
            f"Incomplete transfer: received only {format_bytes_human(total_bytes)}."
        )

    ttfb_seconds = max(0.0, first_byte_at - start)
    total_duration = max(0.001, finished - start)
    bulk_duration = max(0.001, finished - first_byte_at)
    # Exclude the initial TTFB byte from bulk throughput calculation when bulk bytes exist.
    throughput_bytes = measured_bytes if measured_bytes > 0 else total_bytes
    mbps = (throughput_bytes * 8) / bulk_duration / 1_000_000
    completed_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    return SpeedTestResult(
        mbps=mbps,
        latency_seconds=ttfb_seconds,
        bytes_received=total_bytes,
        duration_seconds=total_duration,
        completed_at=completed_at,
    )
