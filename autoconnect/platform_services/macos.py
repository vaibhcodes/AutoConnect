"""macOS-specific LaunchAgent, wireless port detection, and fallback interface services."""

from __future__ import annotations

import os
from pathlib import Path
import plistlib
import subprocess

from autoconnect.constants import log_path


def launch_agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / "com.local.wifi-agent.plist"


def fallback_active_interfaces() -> list[str]:
    try:
        names = subprocess.run(
            ["ifconfig", "-l"], check=True, capture_output=True, text=True, timeout=5
        ).stdout.split()
        active = []
        for name in names:
            detail = subprocess.run(
                ["ifconfig", name], check=True, capture_output=True, text=True, timeout=5
            ).stdout
            if "status: active" in detail and " inet " in detail:
                active.append(name)
        return sorted(active, key=str.casefold)
    except (OSError, subprocess.SubprocessError):
        return []


def wireless_interfaces() -> frozenset[str]:
    try:
        output = subprocess.run(
            ["networksetup", "-listallhardwareports"],
            check=True,
            capture_output=True,
            text=True,
            timeout=8,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return frozenset()
    wireless: set[str] = set()
    hardware_port = ""
    for line in output.splitlines():
        if line.startswith("Hardware Port:"):
            hardware_port = line.partition(":")[2].strip().casefold()
        elif line.startswith("Device:") and any(word in hardware_port for word in ("wi-fi", "airport", "wireless")):
            wireless.add(line.partition(":")[2].strip())
    return frozenset(wireless)


def install_startup(
    command: list[str],
    *,
    target: Path | None = None,
    std_log_path: Path | None = None,
    run_fn=subprocess.run,
) -> str:
    plist_target = target or launch_agent_path()
    plist_target.parent.mkdir(parents=True, exist_ok=True)
    resolved_log = std_log_path or log_path()
    payload = {
        "Label": "com.local.wifi-agent",
        "ProgramArguments": command,
        "RunAtLoad": True,
        "KeepAlive": {"SuccessfulExit": False},
        "StandardOutPath": str(resolved_log),
        "StandardErrorPath": str(resolved_log),
    }
    with plist_target.open("wb") as handle:
        plistlib.dump(payload, handle)
    domain = f"gui/{os.getuid()}"
    run_fn(["launchctl", "bootout", domain, str(plist_target)], capture_output=True)
    run_fn(["launchctl", "bootstrap", domain, str(plist_target)], check=True, capture_output=True, text=True)
    if not plist_target.exists():
        raise RuntimeError(f"macOS LaunchAgent file was not found after installation: {plist_target}")
    return f"macOS LaunchAgent installed at {plist_target} and started."


def startup_is_installed() -> bool:
    return launch_agent_path().exists()


def uninstall_startup(*, target: Path | None = None, run_fn=subprocess.run) -> str:
    plist_target = target or launch_agent_path()
    run_fn(["launchctl", "bootout", f"gui/{os.getuid()}", str(plist_target)], capture_output=True)
    if plist_target.exists():
        plist_target.unlink()
    return "macOS LaunchAgent removed. Saved settings were kept."
