"""Immutable status snapshots, state machine, freshness checks, and atomic persistence."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from autoconnect.constants import app_dir, status_path, ui_state_path, wake_path

try:
    import psutil
except ImportError:
    psutil = None

_PATH_LOCKS_GUARD = threading.Lock()
_PATH_LOCKS: dict[Path, threading.Lock] = {}

DEFAULT_STALE_AFTER_SECONDS = 180


class AgentState(str, Enum):
    """Canonical monitoring state machine states."""

    STARTING = "STARTING"
    CONFIGURATION_REQUIRED = "CONFIGURATION_REQUIRED"
    WAITING_FOR_ETHERNET = "WAITING_FOR_ETHERNET"
    CHECKING = "CHECKING"
    PORTAL_UNREACHABLE = "PORTAL_UNREACHABLE"
    AUTHENTICATION_REQUIRED = "AUTHENTICATION_REQUIRED"
    SESSION_ACTIVE = "SESSION_ACTIVE"
    INTERNET_AVAILABLE = "INTERNET_AVAILABLE"
    INTERNET_INCONCLUSIVE = "INTERNET_INCONCLUSIVE"
    RETRY_WAIT = "RETRY_WAIT"
    PAUSED = "PAUSED"
    STOPPING = "STOPPING"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


# Backward-compatible summary phase mapping for legacy UI/CLI consumers and tests.
STATE_TO_PHASE: dict[AgentState, str] = {
    AgentState.STARTING: "starting",
    AgentState.CONFIGURATION_REQUIRED: "needs-setup",
    AgentState.WAITING_FOR_ETHERNET: "offline",
    AgentState.CHECKING: "checking",
    AgentState.PORTAL_UNREACHABLE: "offline",
    AgentState.AUTHENTICATION_REQUIRED: "offline",
    AgentState.SESSION_ACTIVE: "connected",
    AgentState.INTERNET_AVAILABLE: "online",
    AgentState.INTERNET_INCONCLUSIVE: "connected",
    AgentState.RETRY_WAIT: "backoff",
    AgentState.PAUSED: "paused",
    AgentState.STOPPING: "stopping",
    AgentState.STOPPED: "stopped",
    AgentState.ERROR: "error",
}

STATE_SEVERITY: dict[AgentState, str] = {
    AgentState.INTERNET_AVAILABLE: "success",
    AgentState.SESSION_ACTIVE: "success",
    AgentState.INTERNET_INCONCLUSIVE: "success",
    AgentState.CHECKING: "idle",
    AgentState.STARTING: "idle",
    AgentState.STOPPING: "idle",
    AgentState.STOPPED: "idle",
    AgentState.WAITING_FOR_ETHERNET: "warning",
    AgentState.PORTAL_UNREACHABLE: "warning",
    AgentState.AUTHENTICATION_REQUIRED: "warning",
    AgentState.RETRY_WAIT: "warning",
    AgentState.PAUSED: "warning",
    AgentState.CONFIGURATION_REQUIRED: "danger",
    AgentState.ERROR: "danger",
}


def current_process_create_time() -> float | None:
    """Return the current process creation timestamp if psutil is available."""
    if psutil is None:
        return None
    try:
        return float(psutil.Process(os.getpid()).create_time())
    except (OSError, Exception):
        return None


def _lock_for_path(path: Path) -> threading.Lock:
    key = path.resolve(strict=False)
    with _PATH_LOCKS_GUARD:
        lock = _PATH_LOCKS.get(key)
        if lock is None:
            lock = threading.Lock()
            _PATH_LOCKS[key] = lock
        return lock


@dataclass(frozen=True)
class AgentSnapshot:
    """Immutable snapshot keeping network, portal, internet, and agent health separate."""

    state: str = AgentState.STARTING.value
    phase: str = "starting"
    message: str = "Agent is starting"
    ethernet_connected: bool = False
    interfaces: tuple[str, ...] = ()
    configured_interface: str = "auto"
    route_interface_mismatch: bool = False
    portal_port_open: bool | None = None
    portal_authenticated: bool | None = None
    internet_available: bool | None = None
    paused: bool = False
    last_check_at: str | None = None
    last_login_at: str | None = None
    heartbeat_at: str | None = None
    stopped_at: str | None = None
    stale_after_seconds: int = DEFAULT_STALE_AFTER_SECONDS
    consecutive_login_failures: int = 0
    retry_in_seconds: int = 0
    relogin_interval_seconds: int = 300
    next_relogin_in_seconds: int = 0
    process_id: int = 0
    process_created_at: float | None = None
    started_at: str | None = None

    def with_changes(self, **changes: Any) -> "AgentSnapshot":
        if "state" in changes:
            raw_state = changes["state"]
            if isinstance(raw_state, AgentState):
                changes["state"] = raw_state.value
                changes.setdefault("phase", STATE_TO_PHASE[raw_state])
            elif isinstance(raw_state, str) and raw_state in AgentState.__members__:
                state_enum = AgentState[raw_state]
                changes["state"] = state_enum.value
                changes.setdefault("phase", STATE_TO_PHASE[state_enum])
        return replace(self, **changes)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _parse_iso_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return None


def is_snapshot_stale(
    snapshot: dict[str, Any] | None,
    *,
    now: datetime | None = None,
    default_max_age_seconds: int = DEFAULT_STALE_AFTER_SECONDS,
) -> bool:
    """Return True if the snapshot heartbeat/timestamp is older than its freshness threshold."""
    if not snapshot or not isinstance(snapshot, dict):
        return True
    state = str(snapshot.get("state", ""))
    phase = str(snapshot.get("phase", ""))
    if state in {AgentState.STOPPED.value} or phase == "stopped":
        return False
    timestamp = _parse_iso_timestamp(snapshot.get("heartbeat_at")) or _parse_iso_timestamp(snapshot.get("last_check_at"))
    if timestamp is None:
        return state != AgentState.STARTING.value and phase != "starting"
    try:
        max_age = int(snapshot.get("stale_after_seconds") or default_max_age_seconds)
    except (TypeError, ValueError):
        max_age = default_max_age_seconds
    max_age = max(30, max_age)
    reference = now or datetime.now(timezone.utc)
    age = (reference - timestamp).total_seconds()
    return age > max_age


def snapshot_process_running(
    snapshot: dict[str, Any] | None,
    *,
    psutil_module=None,
) -> bool:
    """Verify PID existence and (when recorded) process creation time to prevent PID reuse."""
    ps = psutil_module if psutil_module is not None else psutil
    if ps is None or not isinstance(snapshot, dict):
        return False
    state = str(snapshot.get("state", ""))
    phase = str(snapshot.get("phase", ""))
    if state == AgentState.STOPPED.value or phase == "stopped":
        return False
    try:
        process_id = int(snapshot.get("process_id") or 0)
    except (TypeError, ValueError):
        return False
    if process_id <= 0:
        return False
    try:
        if not ps.pid_exists(process_id):
            return False
        expected_created = snapshot.get("process_created_at")
        if expected_created is not None:
            actual_created = float(ps.Process(process_id).create_time())
            if abs(actual_created - float(expected_created)) > 2.0:
                return False
        return True
    except (OSError, TypeError, ValueError):
        return False
    except Exception:
        return False


def describe_snapshot(
    snapshot: dict[str, Any] | AgentSnapshot | None,
    *,
    running: bool | None = None,
    stale: bool | None = None,
) -> dict[str, Any]:
    """Produce a single unified presentation dict shared by GUI, CLI, and tray."""
    data = snapshot.to_dict() if isinstance(snapshot, AgentSnapshot) else snapshot
    if not isinstance(data, dict) or not data:
        return {
            "state": AgentState.STOPPED.value,
            "phase": "stopped",
            "severity": "idle",
            "title": "No status recorded",
            "detail": "Install or start AutoConnect to begin monitoring.",
            "running": False,
            "stale": True,
            "message": "No status recorded",
        }

    is_running = snapshot_process_running(data) if running is None else running
    is_stale = is_snapshot_stale(data) if stale is None else stale
    raw_state = str(data.get("state") or "").strip().upper()
    raw_phase = str(data.get("phase") or "unknown").strip().lower()
    raw_message = str(data.get("message") or "Unknown")
    pid = data.get("process_id") or "unknown"

    if raw_state in AgentState.__members__:
        state_enum = AgentState[raw_state]
    else:
        phase_fallback = {
            "online": AgentState.INTERNET_AVAILABLE,
            "connected": AgentState.INTERNET_INCONCLUSIVE,
            "offline": AgentState.AUTHENTICATION_REQUIRED,
            "backoff": AgentState.RETRY_WAIT,
            "paused": AgentState.PAUSED,
            "needs-setup": AgentState.CONFIGURATION_REQUIRED,
            "error": AgentState.ERROR,
            "checking": AgentState.CHECKING,
            "starting": AgentState.STARTING,
            "stopping": AgentState.STOPPING,
            "stopped": AgentState.STOPPED,
        }
        state_enum = phase_fallback.get(raw_phase, AgentState.ERROR)

    if not is_running or state_enum == AgentState.STOPPED:
        return {
            "state": AgentState.STOPPED.value,
            "phase": "stopped",
            "severity": "idle",
            "title": "Agent not running" if state_enum != AgentState.STOPPED else raw_message,
            "detail": f"Last recorded state: {state_enum.value} · Process ID: {pid}",
            "running": False,
            "stale": True if state_enum != AgentState.STOPPED else False,
            "message": "Agent not running",
        }

    if is_stale:
        return {
            "state": state_enum.value,
            "phase": raw_phase,
            "severity": "warning",
            "title": f"{raw_message} (stale)",
            "detail": f"Heartbeat expired · State: {state_enum.value} · Process ID: {pid}",
            "running": True,
            "stale": True,
            "message": f"{raw_message} (status may be stale)",
        }

    return {
        "state": state_enum.value,
        "phase": STATE_TO_PHASE[state_enum],
        "severity": STATE_SEVERITY[state_enum],
        "title": raw_message,
        "detail": f"State: {state_enum.value} · Phase: {STATE_TO_PHASE[state_enum]} · Process ID: {pid}",
        "running": True,
        "stale": False,
        "message": raw_message,
    }


def atomic_write_text(
    target: Path,
    content: str,
    *,
    encoding: str = "utf-8",
    base_dir: Path | None = None,
    mode: int = 0o600,
) -> None:
    """Atomically write text to ``target`` using a unique sibling temporary file."""
    directory = base_dir or target.parent
    directory.mkdir(parents=True, exist_ok=True)
    with _lock_for_path(target):
        fd, tmp_name = tempfile.mkstemp(
            dir=str(directory),
            prefix=f".{target.stem}.",
            suffix=".tmp",
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding=encoding) as handle:
                handle.write(content)
                handle.flush()
                try:
                    os.fsync(handle.fileno())
                except OSError:
                    pass
            if os.name != "nt":
                tmp_path.chmod(mode)
            for attempt in range(5):
                try:
                    tmp_path.replace(target)
                    break
                except PermissionError:
                    if attempt == 4:
                        raise
                    time.sleep(0.01 * (attempt + 1))
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise


def write_status(
    status: dict[str, Any] | AgentSnapshot,
    *,
    target_path: Path | None = None,
    base_dir: Path | None = None,
) -> None:
    payload = status.to_dict() if isinstance(status, AgentSnapshot) else status
    path = target_path or status_path()
    directory = base_dir or (path.parent if target_path is not None else app_dir())
    atomic_write_text(path, json.dumps(payload, indent=2) + "\n", base_dir=directory)


def read_status(target_path: Path | None = None) -> dict[str, Any] | None:
    """Safely read and validate the status snapshot file."""
    path = target_path or status_path()
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            return None
        return value
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None


def load_ui_state(target_path: Path | None = None) -> dict[str, Any]:
    path = target_path or ui_state_path()
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return {}


def save_ui_state(
    state: dict[str, Any],
    *,
    target_path: Path | None = None,
    base_dir: Path | None = None,
) -> None:
    path = target_path or ui_state_path()
    directory = base_dir or (path.parent if target_path is not None else app_dir())
    atomic_write_text(path, json.dumps(state, indent=2) + "\n", base_dir=directory)


def request_external_check(
    *,
    target_path: Path | None = None,
    base_dir: Path | None = None,
) -> None:
    path = target_path or wake_path()
    directory = base_dir or (path.parent if target_path is not None else app_dir())
    atomic_write_text(path, str(time.time_ns()), encoding="ascii", base_dir=directory)


def control_path() -> Path:
    return app_dir() / "control.request"


def request_agent_control(
    command: str,
    *,
    target_path: Path | None = None,
    base_dir: Path | None = None,
) -> None:
    """Send a pause/resume control command to a running background agent."""
    normalized = command.strip().casefold()
    if normalized not in {"pause", "resume"}:
        raise ValueError(f"Unsupported agent control command: {command!r}")
    path = target_path or control_path()
    directory = base_dir or (path.parent if target_path is not None else app_dir())
    atomic_write_text(path, normalized, encoding="ascii", base_dir=directory)
    request_external_check(base_dir=directory)
