"""Windows-specific startup task, mutex, DPI, and interface fallback services."""

from __future__ import annotations

import getpass
import os
import subprocess
from html import escape as xml_escape
from pathlib import Path
from typing import Any

from autoconnect.constants import APP_NAME, WINDOWS_NO_WINDOW
from autoconnect.exceptions import PlatformServiceError, SingleInstanceError


def acquire_mutex(name: str = "Local\\WiFiAgent.Monitor") -> tuple[Any, Any]:
    """Acquire a Windows named mutex for single-instance enforcement."""
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL
    handle = kernel32.CreateMutexW(None, False, name)
    if not handle:
        raise SingleInstanceError("Could not create the Windows single-instance mutex.")
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(handle)
        raise SingleInstanceError("AutoConnect is already running.")
    return kernel32, handle


def release_mutex(kernel32: Any, handle: Any) -> None:
    if handle is not None and kernel32 is not None:
        kernel32.CloseHandle(handle)


def enable_dpi_awareness() -> int:
    """Enable the best available Windows DPI awareness level before creating Tk windows.

    Returns ``2`` for Per-Monitor v2/v1, ``1`` for System Aware, or ``0`` if unavailable.
    """
    try:
        import ctypes

        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        user32 = getattr(ctypes, "windll", None)
        if user32 is not None and hasattr(user32, "user32"):
            set_ctx = getattr(user32.user32, "SetProcessDpiAwarenessContext", None)
            if set_ctx is not None and set_ctx(ctypes.c_void_p(-4)):
                return 2
        shcore = getattr(getattr(ctypes, "windll", None), "shcore", None)
        if shcore is not None:
            for level in (2, 1):
                try:
                    if shcore.SetProcessDpiAwareness(level) == 0:
                        return level
                except OSError:
                    continue
    except (AttributeError, OSError, ValueError):
        pass
    return 0


def scale_px(value: int | float, scale: float = 1.0) -> int:
    """Scale a pixel dimension cleanly for 100%–200% DPI factors."""
    factor = max(0.75, min(3.0, float(scale)))
    return max(1, round(float(value) * factor))


def fallback_active_interfaces() -> list[str]:
    command = (
        "Get-NetIPConfiguration | Where-Object { $_.IPv4Address -and "
        "$_.NetAdapter.Status -eq 'Up' } | Select-Object -ExpandProperty InterfaceAlias"
    )
    try:
        output = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            check=True,
            capture_output=True,
            text=True,
            timeout=8,
            creationflags=WINDOWS_NO_WINDOW,
        ).stdout
        return sorted((line.strip() for line in output.splitlines() if line.strip()), key=str.casefold)
    except (OSError, subprocess.SubprocessError):
        return []


def install_startup(
    command: list[str],
    working_directory: Path,
    task_dir: Path,
    *,
    run_fn=subprocess.run,
) -> str:
    account = getpass.getuser()
    domain = os.environ.get("USERDOMAIN", "").strip()
    if domain and "\\" not in account:
        account = f"{domain}\\{account}"
    task_xml = task_dir / "startup-task.xml"
    arguments = subprocess.list2cmdline(command[1:])
    xml = f'''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Sophos/Cyberoam Ethernet auto-login</Description></RegistrationInfo>
  <Triggers><LogonTrigger><Enabled>true</Enabled><Delay>PT5S</Delay><UserId>{xml_escape(account)}</UserId></LogonTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>{xml_escape(account)}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <RestartOnFailure><Interval>PT1M</Interval><Count>999</Count></RestartOnFailure>
  </Settings>
  <Actions Context="Author"><Exec>
    <Command>{xml_escape(command[0])}</Command>
    <Arguments>{xml_escape(arguments)}</Arguments>
    <WorkingDirectory>{xml_escape(str(working_directory))}</WorkingDirectory>
  </Exec></Actions>
</Task>
'''
    task_dir.mkdir(parents=True, exist_ok=True)
    task_xml.write_text(xml, encoding="utf-16")
    try:
        run_fn(
            ["schtasks", "/Create", "/TN", APP_NAME, "/XML", str(task_xml), "/F"],
            check=True,
            capture_output=True,
            text=True,
            creationflags=WINDOWS_NO_WINDOW,
        )
    finally:
        task_xml.unlink(missing_ok=True)
    run_fn(
        ["schtasks", "/End", "/TN", APP_NAME],
        capture_output=True,
        text=True,
        creationflags=WINDOWS_NO_WINDOW,
    )
    run_fn(
        ["schtasks", "/Run", "/TN", APP_NAME],
        check=True,
        capture_output=True,
        text=True,
        creationflags=WINDOWS_NO_WINDOW,
    )
    if not startup_is_installed(run_fn=run_fn):
        raise PlatformServiceError(f"Windows startup task '{APP_NAME}' could not be verified after installation.")
    return f"Windows startup task '{APP_NAME}' installed and started."


def startup_is_installed(*, run_fn=subprocess.run) -> bool:
    return (
        run_fn(
            ["schtasks", "/Query", "/TN", APP_NAME],
            capture_output=True,
            text=True,
            creationflags=WINDOWS_NO_WINDOW,
        ).returncode
        == 0
    )


def uninstall_startup(*, run_fn=subprocess.run) -> str:
    run_fn(
        ["schtasks", "/End", "/TN", APP_NAME],
        capture_output=True,
        text=True,
        creationflags=WINDOWS_NO_WINDOW,
    )
    result = run_fn(
        ["schtasks", "/Delete", "/TN", APP_NAME, "/F"],
        capture_output=True,
        text=True,
        creationflags=WINDOWS_NO_WINDOW,
    )
    if startup_is_installed(run_fn=run_fn):
        raise PlatformServiceError(
            result.stderr.strip() or result.stdout.strip() or "Could not verify removal of the startup task."
        )
    return f"Windows startup task '{APP_NAME}' removed. Saved settings were kept."
