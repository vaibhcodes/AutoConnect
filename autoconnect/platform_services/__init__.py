"""Cross-platform startup, locking, process spawning, and shell helpers."""

from __future__ import annotations

from contextlib import AbstractContextManager
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

from autoconnect.config import load_config, validate_config
from autoconnect.constants import app_dir, lock_path, log_path
from autoconnect.credentials import KeyringError, get_password
from autoconnect.exceptions import PlatformServiceError, SingleInstanceError
from autoconnect.platform_services import linux as linux_platform
from autoconnect.platform_services import macos as macos_platform
from autoconnect.platform_services import windows as windows_platform
from autoconnect.state import atomic_write_text

UI_MUTEX_NAME = "Local\\WiFiAgent.UI"


def ui_lock_path() -> Path:
    return app_dir() / "ui.lock"


def ui_focus_request_path() -> Path:
    return app_dir() / "ui-focus.request"


def request_ui_focus(
    pane: str | None = None,
    *,
    check_updates: bool = False,
    target_path: Path | None = None,
    base_dir: Path | None = None,
) -> None:
    """Signal an already-open Settings/Dashboard window to raise and switch pane."""
    path = target_path or ui_focus_request_path()
    directory = base_dir or (path.parent if target_path is not None else app_dir())
    payload = {
        "pane": pane or "",
        "check_updates": bool(check_updates),
        "requested_at": time.time_ns(),
    }
    atomic_write_text(path, json.dumps(payload), base_dir=directory)


def consume_ui_focus_request(target_path: Path | None = None) -> dict[str, Any] | None:
    """Read and remove a pending UI focus request, if present."""
    path = target_path or ui_focus_request_path()
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        data = None
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass
    return data if isinstance(data, dict) else None


class SingleInstance(AbstractContextManager):
    """A process-scoped lock that is released automatically after crashes."""

    def __init__(self, target_lock_path: Path | None = None, mutex_name: str = "Local\\WiFiAgent.Monitor") -> None:
        self._lock_path = target_lock_path
        self._mutex_name = mutex_name
        self._handle: Any = None
        self._kernel32: Any = None
        self._file: Any = None

    def __enter__(self):
        app_dir().mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            self._kernel32, self._handle = windows_platform.acquire_mutex(self._mutex_name)
            return self

        import fcntl

        resolved_lock = self._lock_path or lock_path()
        resolved_lock.parent.mkdir(parents=True, exist_ok=True)
        self._file = resolved_lock.open("a+", encoding="ascii")
        try:
            fcntl.flock(self._file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self._file.close()
            self._file = None
            raise SingleInstanceError("AutoConnect is already running.") from exc
        self._file.seek(0)
        self._file.truncate()
        self._file.write(str(os.getpid()))
        self._file.flush()
        if os.name != "nt":
            resolved_lock.chmod(0o600)
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        if self._handle is not None:
            windows_platform.release_mutex(self._kernel32, self._handle)
            self._handle = None
            self._kernel32 = None
        if self._file is not None:
            self._file.close()
            self._file = None


def open_log_location() -> None:
    directory = app_dir()
    directory.mkdir(parents=True, exist_ok=True)
    current_log = log_path()
    target = current_log if current_log.exists() else directory
    if sys.platform == "win32":
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)], start_new_session=True)
    else:
        subprocess.Popen(["xdg-open", str(target)], start_new_session=True)


def application_command(*arguments: str, script_path: Path | None = None) -> list[str]:
    """Return a command that works from source and from a frozen app bundle."""
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin" and os.name == "nt":
            # Support cross-platform unit tests simulating macOS frozen paths on Windows.
            return [str(sys.executable), *arguments]
        return [str(Path(sys.executable).resolve()), *arguments]

    executable = Path(sys.executable)
    if sys.platform == "win32":
        pythonw = executable.with_name("pythonw.exe")
        if pythonw.exists():
            executable = pythonw
    entry = script_path or (Path(__file__).resolve().parent.parent.parent / "wifi_agent.py")
    return [str(executable), str(entry), *arguments]


def application_working_directory(script_path: Path | None = None) -> Path:
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin" and os.name == "nt":
            return Path(sys.executable).parent
        return Path(sys.executable).resolve().parent
    return (script_path or (Path(__file__).resolve().parent.parent.parent / "wifi_agent.py")).parent


def service_command(script_path: Path | None = None) -> list[str]:
    mode = "tray" if sys.platform in {"win32", "darwin"} else "run"
    return application_command(mode, script_path=script_path)


def is_ui_window_running(*, target_lock_path: Path | None = None, mutex_name: str = UI_MUTEX_NAME) -> bool:
    """Probe non-blockingly whether a Settings/Dashboard window already holds the UI lock."""
    probe = SingleInstance(target_lock_path=target_lock_path or ui_lock_path(), mutex_name=mutex_name)
    try:
        probe.__enter__()
    except SingleInstanceError:
        return True
    except OSError:
        return False
    probe.__exit__(None, None, None)
    return False


def spawn_setup_window(pane: str | None = None, *, check_updates: bool = False) -> None:
    """Open the dashboard window, or focus the existing one if already open."""
    if is_ui_window_running():
        request_ui_focus(pane, check_updates=check_updates)
        return
    command = application_command("setup")
    if pane:
        command.extend(["--pane", pane])
    if check_updates:
        command.append("--check-updates")
    subprocess.Popen(
        command,
        cwd=str(application_working_directory()),
        start_new_session=True,
    )


def install_startup(
    *,
    config_loader=load_config,
    password_loader=get_password,
    run_fn=subprocess.run,
) -> str:
    raw_executable = str(sys.executable)
    if (
        sys.platform == "darwin"
        and getattr(sys, "frozen", False)
        and (
            raw_executable.startswith("/Volumes/")
            or str(Path(raw_executable).resolve()).startswith("/Volumes/")
        )
    ):
        raise PlatformServiceError(
            "Move AutoConnect to the Applications folder before enabling Install at Login."
        )
    username = str(config_loader().get("username", "")).strip()
    if not username:
        raise PlatformServiceError("Save credentials before installing the startup service.")
    password_loader(username)
    command = service_command()
    app_dir().mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        return windows_platform.install_startup(
            command,
            application_working_directory(),
            app_dir(),
            run_fn=run_fn,
        )
    if sys.platform == "darwin":
        return macos_platform.install_startup(command, run_fn=run_fn)
    return linux_platform.install_startup(command, run_fn=run_fn)


def startup_is_installed() -> bool:
    if sys.platform == "win32":
        return windows_platform.startup_is_installed()
    if sys.platform == "darwin":
        return macos_platform.startup_is_installed()
    return linux_platform.startup_is_installed()


def initial_setup_complete(
    config: dict[str, Any],
    startup_installed: bool | None = None,
    *,
    require_startup: bool = False,
    password_loader=get_password,
) -> bool:
    """Return whether initial account/credential setup is complete.

    Startup registration is intentionally decoupled from account setup unless
    ``require_startup=True`` is explicitly requested by a legacy caller.
    """
    try:
        normalized = validate_config(config, require_username=True)
    except ValueError:
        return False
    if require_startup and not (startup_is_installed() if startup_installed is None else startup_installed):
        return False
    try:
        password_loader(str(normalized["username"]))
    except (OSError, RuntimeError, KeyringError):
        return False
    return True


def uninstall_startup(*, run_fn=subprocess.run) -> str:
    if sys.platform == "win32":
        return windows_platform.uninstall_startup(run_fn=run_fn)
    if sys.platform == "darwin":
        return macos_platform.uninstall_startup(run_fn=run_fn)
    return linux_platform.uninstall_startup(run_fn=run_fn)
