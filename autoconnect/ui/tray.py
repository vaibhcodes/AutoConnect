"""Windows notification-area and macOS menu-bar integration via pystray."""

from __future__ import annotations

import sys
import threading
import time
from functools import lru_cache
from typing import Any, Callable

from autoconnect.constants import APP_DISPLAY_NAME, APP_NAME
from autoconnect.credentials import ensure_dependencies, redact_secrets
from autoconnect.logging_config import build_logger
from autoconnect.monitor import AgentMonitor
from autoconnect.platform_services import SingleInstance, spawn_setup_window
from autoconnect.state import AgentSnapshot, AgentState, describe_snapshot, load_ui_state

# Tray icon accent palette by logical state (harmonized with #131B2B / #2F4A63 / #5B91A3 / #CFEAE0)
TRAY_STATE_COLORS: dict[str, tuple[int, int, int, int]] = {
    "connected": (26, 117, 87, 255),     # Harmonized seafoam-emerald
    "checking": (91, 145, 163, 255),     # #5B91A3 Coastal Teal
    "disconnected": (47, 74, 99, 255),   # #2F4A63 Steel Slate
    "paused": (166, 74, 9, 255),         # Warm amber
    "attention": (168, 36, 36, 255),     # Restrained red
}

_ATTENTION_STATES = frozenset({
    AgentState.CONFIGURATION_REQUIRED.value,
    AgentState.ERROR.value,
    AgentState.PORTAL_UNREACHABLE.value,
    AgentState.RETRY_WAIT.value,
})


def tray_icon_state(snapshot: AgentSnapshot | dict[str, Any] | None) -> str:
    """Map an :class:`AgentSnapshot` to one of the 5 dynamic tray icon states."""
    if snapshot is None:
        return "disconnected"
    data = snapshot.to_dict() if isinstance(snapshot, AgentSnapshot) else snapshot
    raw_state = str(data.get("state") or "").upper()
    if data.get("paused") or raw_state == AgentState.PAUSED.value:
        return "paused"
    if raw_state in {AgentState.INTERNET_AVAILABLE.value, AgentState.SESSION_ACTIVE.value, AgentState.INTERNET_INCONCLUSIVE.value}:
        return "connected"
    if raw_state in {AgentState.CHECKING.value, AgentState.STARTING.value, AgentState.AUTHENTICATION_REQUIRED.value}:
        return "checking"
    if raw_state in _ATTENTION_STATES:
        return "attention"
    return "disconnected"


class NotificationGate:
    """Prevents notification spam while respecting user preferences and secret redaction."""

    def __init__(
        self,
        *,
        min_interval_seconds: float = 120.0,
        clock: Callable[[], float] = time.monotonic,
        enabled_loader: Callable[[], bool] | None = None,
    ) -> None:
        self._min_interval = max(0.0, min_interval_seconds)
        self._clock = clock
        self._enabled_loader = enabled_loader or (lambda: bool(load_ui_state().get("notifications_enabled", True)))
        self._last_state: str = ""
        self._last_notified_at: float = -1e9
        self._had_failure: bool = False
        self._cached_enabled: bool = True
        self._cached_enabled_at: float = -1e9

    def _is_enabled(self, now: float) -> bool:
        if (now - self._cached_enabled_at) >= 10.0:
            self._cached_enabled = bool(self._enabled_loader())
            self._cached_enabled_at = now
        return self._cached_enabled

    def evaluate(self, snapshot: AgentSnapshot | dict[str, Any]) -> tuple[str, str] | None:
        """Return ``(title, sanitized_message)`` if a notification should be sent."""
        now = self._clock()
        if not self._is_enabled(now):
            return None
        data = snapshot.to_dict() if isinstance(snapshot, AgentSnapshot) else snapshot
        state = str(data.get("state") or "").upper()
        message = redact_secrets(str(data.get("message") or ""))

        should_notify = False
        title = APP_DISPLAY_NAME

        if state in _ATTENTION_STATES and state != self._last_state:
            should_notify = True
            title = "AutoConnect needs attention"
            self._had_failure = True
        elif state == AgentState.INTERNET_AVAILABLE.value and self._had_failure:
            should_notify = True
            title = "AutoConnect connected"
            message = "Connection restored."
            self._had_failure = False

        self._last_state = state
        if not should_notify:
            return None
        if (now - self._last_notified_at) < self._min_interval:
            return None
        self._last_notified_at = now
        return title, message[:160]


@lru_cache(maxsize=8)
def build_tray_image(state: str = "disconnected"):
    """Render a crisp dynamic tray/menu-bar icon using both shape and color."""
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    if sys.platform == "darwin":
        # Monochrome template artwork using distinct shapes per state.
        if state == "paused":
            draw.rounded_rectangle((16, 14, 27, 50), radius=4, fill="black")
            draw.rounded_rectangle((37, 14, 48, 50), radius=4, fill="black")
        elif state == "attention":
            draw.rounded_rectangle((26, 10, 38, 38), radius=5, fill="black")
            draw.ellipse((25, 44, 39, 58), fill="black")
        else:
            draw.line((18, 48, 32, 16), fill="black", width=7)
            draw.line((46, 48, 32, 16), fill="black", width=7)
            if state != "disconnected":
                draw.line((22, 36, 42, 36), fill="black", width=5)
            draw.ellipse((12, 42, 24, 54), fill="black")
            draw.ellipse((40, 42, 52, 54), fill="black")
            draw.ellipse((26, 10, 38, 22), fill="black")
    else:
        bg = TRAY_STATE_COLORS.get(state, TRAY_STATE_COLORS["disconnected"])
        draw.rounded_rectangle((4, 4, 60, 60), radius=15, fill=bg)
        if state == "paused":
            draw.rounded_rectangle((20, 18, 29, 46), radius=3, fill="white")
            draw.rounded_rectangle((35, 18, 44, 46), radius=3, fill="white")
        elif state == "attention":
            draw.rounded_rectangle((28, 14, 36, 36), radius=4, fill="white")
            draw.ellipse((27, 42, 37, 52), fill="white")
        else:
            draw.line((18, 46, 32, 18), fill="white", width=6)
            draw.line((46, 46, 32, 18), fill="white", width=6)
            if state != "disconnected":
                draw.line((23, 35, 41, 35), fill="white", width=4)
            draw.ellipse((13, 41, 23, 51), fill="white")
            draw.ellipse((41, 41, 51, 51), fill="white")
            draw.ellipse((27, 13, 37, 23), fill="white")
    return image


def run_tray() -> int:
    if sys.platform not in {"win32", "darwin"}:
        raise RuntimeError("The menu-bar/tray interface is supported on macOS and Windows.")
    ensure_dependencies()
    try:
        import pystray
    except ImportError as exc:
        installer = "install.cmd" if sys.platform == "win32" else "./install.sh"
        raise RuntimeError(f"Menu-bar dependencies are missing. Run {installer} again.") from exc

    logger = build_logger(console=False)
    monitor_holder: dict[str, AgentMonitor] = {}
    icon_holder: dict[str, Any] = {}
    last_icon_state = {"value": "checking"}
    notifier = NotificationGate()

    def on_status(snapshot: AgentSnapshot) -> None:
        icon = icon_holder.get("icon")
        if icon is None:
            return
        presentation = describe_snapshot(snapshot, running=True, stale=False)
        icon.title = f"AutoConnect — {presentation['title']}"[:127]
        new_icon_state = tray_icon_state(snapshot)
        if new_icon_state != last_icon_state["value"]:
            last_icon_state["value"] = new_icon_state
            try:
                icon.icon = build_tray_image(new_icon_state)
            except Exception:
                pass
        try:
            icon.update_menu()
        except Exception:
            pass
        notice = notifier.evaluate(snapshot)
        if notice is not None and getattr(icon, "HAS_NOTIFICATION", True):
            try:
                icon.notify(notice[1], notice[0])
            except Exception:
                pass

    monitor = AgentMonitor(logger=logger, status_callback=on_status)
    monitor_holder["monitor"] = monitor

    def snapshot() -> AgentSnapshot:
        return monitor_holder["monitor"].current_snapshot()

    def _safe_open(pane: str | None = None, *, check_updates: bool = False) -> None:
        icon = icon_holder.get("icon")
        try:
            spawn_setup_window(pane, check_updates=check_updates)
        except OSError as exc:
            if icon is not None and getattr(icon, "HAS_NOTIFICATION", True):
                icon.notify(redact_secrets(str(exc)), "Could not open window")

    def check_now(icon, item) -> None:
        monitor.request_check()

    def toggle_pause(icon, item) -> None:
        monitor.set_paused(not monitor.pause_event.is_set())

    def pause_label(item) -> str:
        return "Resume monitoring" if monitor.pause_event.is_set() else "Pause monitoring"

    def status_label(item) -> str:
        presentation = describe_snapshot(snapshot(), running=True, stale=False)
        return str(presentation["title"])[:80]

    def quit_agent(icon, item) -> None:
        monitor.stop()
        icon.stop()

    is_macos = sys.platform == "darwin"
    pause_item = (
        pystray.MenuItem(
            "Pause monitoring",
            toggle_pause,
            checked=lambda item: monitor.pause_event.is_set(),
        )
        if is_macos
        else pystray.MenuItem(pause_label, toggle_pause)
    )
    menu = pystray.Menu(
        pystray.MenuItem(APP_DISPLAY_NAME, lambda icon, item: _safe_open("overview"), default=not is_macos),
        pystray.MenuItem(status_label, lambda icon, item: None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Open dashboard", lambda icon, item: _safe_open("overview")),
        pystray.MenuItem("Check now", check_now),
        pause_item,
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Connection settings", lambda icon, item: _safe_open("connection")),
        pystray.MenuItem("Speed test", lambda icon, item: _safe_open("speedtest")),
        pystray.MenuItem("Diagnostics", lambda icon, item: _safe_open("diagnostics")),
        pystray.MenuItem("Check for updates", lambda icon, item: _safe_open("overview", check_updates=True)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit AutoConnect", quit_agent),
    )
    icon = pystray.Icon(APP_NAME, build_tray_image("checking"), "AutoConnect — starting", menu)
    icon_holder["icon"] = icon

    with SingleInstance():
        worker = threading.Thread(target=monitor.run, name="wifi-agent-monitor", daemon=True)
        worker.start()
        try:
            icon.run()
        finally:
            monitor.stop()
            worker.join(timeout=15)
    return 0
