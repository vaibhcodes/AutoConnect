"""Bounded background task manager with thread-safe UI event queue."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
import logging
import queue
import subprocess
import threading
import time
from typing import Any, Callable

from autoconnect.credentials import redact_secrets


@dataclass(frozen=True)
class TaskEvent:
    """Immutable completion or failure event posted from a worker thread."""

    key: str
    generation: int
    kind: str  # "success" | "error" | "cancelled"
    payload: Any = None
    error: str = ""


@dataclass
class _TaskEntry:
    key: str
    generation: int
    future: Future[Any] | None
    cancel_event: threading.Event
    on_success: Callable[[Any], None] | None
    on_error: Callable[[str], None] | None
    on_finally: Callable[[], None] | None
    deadline: float | None
    show_errors: bool
    title: str


class TaskManager:
    """Executes blocking work on a bounded pool and delivers callbacks on the main thread.

    Worker threads never touch Tkinter widgets or invoke ``root.after()``.
    All results are queued into a thread-safe ``queue.Queue`` and processed
    exclusively when the main thread calls :meth:`drain_events`.
    """

    def __init__(
        self,
        *,
        max_workers: int = 4,
        logger: logging.Logger | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=max(1, max_workers),
            thread_name_prefix="autoconnect-worker",
        )
        self._events: queue.Queue[TaskEvent] = queue.Queue()
        self._lock = threading.Lock()
        self._active: dict[str, _TaskEntry] = {}
        self._generations: dict[str, int] = {}
        self._closed = False
        self._logger = logger or logging.getLogger("autoconnect.tasks")
        self._clock = clock

    @property
    def closed(self) -> bool:
        with self._lock:
            return self._closed

    def is_running(self, key: str) -> bool:
        with self._lock:
            return key in self._active

    def active_keys(self) -> frozenset[str]:
        with self._lock:
            return frozenset(self._active.keys())

    def submit(
        self,
        key: str,
        work: Callable[..., Any],
        *,
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[str], None] | None = None,
        on_finally: Callable[[], None] | None = None,
        title: str = "Operation failed",
        show_errors: bool = True,
        allow_duplicate: bool = False,
        timeout_seconds: float | None = None,
        pass_cancel_event: bool = False,
    ) -> bool:
        """Submit a task under ``key``. Returns ``False`` if closed or duplicate rejected."""
        with self._lock:
            if self._closed:
                return False
            existing = self._active.get(key)
            if existing is not None:
                if not allow_duplicate:
                    return False
                existing.cancel_event.set()
            generation = self._generations.get(key, 0) + 1
            self._generations[key] = generation
            cancel_event = threading.Event()
            deadline = (self._clock() + timeout_seconds) if timeout_seconds is not None else None
            entry = _TaskEntry(
                key=key,
                generation=generation,
                future=None,
                cancel_event=cancel_event,
                on_success=on_success,
                on_error=on_error,
                on_finally=on_finally,
                deadline=deadline,
                show_errors=show_errors,
                title=title,
            )
            self._active[key] = entry

        def runner() -> None:
            try:
                if cancel_event.is_set():
                    self._events.put(TaskEvent(key=key, generation=generation, kind="cancelled"))
                    return
                result = work(cancel_event) if pass_cancel_event else work()
                if cancel_event.is_set():
                    self._events.put(TaskEvent(key=key, generation=generation, kind="cancelled"))
                    return
                self._events.put(TaskEvent(key=key, generation=generation, kind="success", payload=result))
            except Exception as exc:
                raw = (
                    exc.stderr.strip()
                    if isinstance(exc, subprocess.CalledProcessError) and exc.stderr
                    else str(exc)
                )
                detail = redact_secrets(raw)
                self._logger.debug("Background task '%s' failed: %s", key, detail)
                self._events.put(TaskEvent(key=key, generation=generation, kind="error", error=detail))

        try:
            future = self._executor.submit(runner)
        except RuntimeError:
            with self._lock:
                if self._active.get(key) is entry:
                    self._active.pop(key, None)
            return False

        with self._lock:
            if self._active.get(key) is entry:
                entry.future = future
        return True

    def cancel(self, key: str) -> bool:
        """Request cooperative cancellation for the task running under ``key``."""
        with self._lock:
            entry = self._active.get(key)
            if entry is None:
                return False
            self._generations[key] = self._generations.get(key, 0) + 1
            entry.cancel_event.set()
            if entry.future is not None:
                entry.future.cancel()
            self._active.pop(key, None)
        if entry.on_finally is not None:
            try:
                entry.on_finally()
            except Exception as exc:
                self._logger.debug("Cleanup callback failed for '%s': %s", key, exc)
        return True

    def drain_events(self, *, widget_alive: Callable[[], bool] | None = None) -> int:
        """Deliver queued worker events on the main thread. Returns number processed."""
        processed = 0
        # Enforce bounded deadlines for in-flight tasks.
        now = self._clock()
        timed_out: list[_TaskEntry] = []
        with self._lock:
            if not self._closed:
                for key, entry in list(self._active.items()):
                    if entry.deadline is not None and now >= entry.deadline:
                        entry.cancel_event.set()
                        self._generations[key] = self._generations.get(key, 0) + 1
                        self._active.pop(key, None)
                        timed_out.append(entry)
        for entry in timed_out:
            self._events.put(
                TaskEvent(
                    key=entry.key,
                    generation=entry.generation,
                    kind="error",
                    error=f"{entry.title}: operation timed out.",
                )
            )
            self._invoke_callback(entry.on_error, f"{entry.title}: operation timed out.", widget_alive)
            self._invoke_cleanup(entry.on_finally, widget_alive)
            processed += 1

        while True:
            try:
                event = self._events.get_nowait()
            except queue.Empty:
                break
            with self._lock:
                if self._closed:
                    continue
                current_gen = self._generations.get(event.key, 0)
                entry = self._active.get(event.key)
                if entry is None or entry.generation != event.generation or event.generation != current_gen:
                    # Outdated, superseded, or cancelled result — suppress cleanly.
                    continue
                self._active.pop(event.key, None)

            if event.kind == "success":
                self._invoke_callback(entry.on_success, event.payload, widget_alive)
            elif event.kind == "error":
                if entry.on_error is not None:
                    self._invoke_callback(entry.on_error, event.error, widget_alive)
                elif entry.show_errors:
                    self._logger.warning("%s: %s", entry.title, event.error)
            self._invoke_cleanup(entry.on_finally, widget_alive)
            processed += 1
        return processed

    def _invoke_callback(
        self,
        callback: Callable[[Any], None] | None,
        value: Any,
        widget_alive: Callable[[], bool] | None,
    ) -> None:
        if callback is None:
            return
        if widget_alive is not None and not widget_alive():
            return
        try:
            callback(value)
        except Exception as exc:
            self._logger.debug("UI callback error suppressed: %s", redact_secrets(str(exc)))

    def _invoke_cleanup(
        self,
        callback: Callable[[], None] | None,
        widget_alive: Callable[[], bool] | None,
    ) -> None:
        if callback is None:
            return
        if widget_alive is not None and not widget_alive():
            return
        try:
            callback()
        except Exception as exc:
            self._logger.debug("UI cleanup error suppressed: %s", redact_secrets(str(exc)))

    def shutdown(self, *, wait: bool = False) -> None:
        """Cancel all pending/running tasks and shut down the worker pool safely."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            entries = list(self._active.values())
            self._active.clear()
            for key in list(self._generations.keys()):
                self._generations[key] += 1
        for entry in entries:
            entry.cancel_event.set()
            if entry.future is not None:
                entry.future.cancel()
        while True:
            try:
                self._events.get_nowait()
            except queue.Empty:
                break
        self._executor.shutdown(wait=wait, cancel_futures=True)
