"""Linux-specific systemd user unit, file locking, and sysfs interface fallback services."""

from __future__ import annotations

from pathlib import Path
import subprocess


def service_unit_path() -> Path:
    return Path.home() / ".config" / "systemd" / "user" / "wifi-agent.service"


def systemd_quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def fallback_active_interfaces() -> list[str]:
    result = []
    for interface_path in Path("/sys/class/net").glob("*"):
        try:
            if interface_path.name == "lo":
                continue
            state = (interface_path / "operstate").read_text(encoding="ascii").strip()
            carrier_path = interface_path / "carrier"
            carrier = carrier_path.read_text(encoding="ascii").strip() if carrier_path.exists() else "1"
            if state == "up" and carrier == "1":
                result.append(interface_path.name)
        except OSError:
            continue
    return sorted(result, key=str.casefold)


def install_startup(
    command: list[str],
    *,
    target: Path | None = None,
    run_fn=subprocess.run,
) -> str:
    unit_target = target or service_unit_path()
    unit_target.parent.mkdir(parents=True, exist_ok=True)
    quoted_command = " ".join(systemd_quote(part) for part in command)
    unit_target.write_text(
        "[Unit]\n"
        "Description=AutoConnect captive-portal automation\n"
        "After=network-online.target\n\n"
        "[Service]\n"
        f"ExecStart={quoted_command}\n"
        "Restart=on-failure\n"
        "RestartSec=10\n\n"
        "[Install]\n"
        "WantedBy=default.target\n",
        encoding="utf-8",
    )
    run_fn(["systemctl", "--user", "daemon-reload"], check=True, capture_output=True, text=True)
    run_fn(["systemctl", "--user", "enable", unit_target.name], check=True, capture_output=True, text=True)
    run_fn(["systemctl", "--user", "restart", unit_target.name], check=True, capture_output=True, text=True)
    if not unit_target.exists():
        raise RuntimeError(f"Linux systemd unit was not found after installation: {unit_target}")
    return f"Linux systemd user service installed at {unit_target} and started."


def startup_is_installed() -> bool:
    return service_unit_path().exists()


def uninstall_startup(*, target: Path | None = None, run_fn=subprocess.run) -> str:
    unit_target = target or service_unit_path()
    run_fn(["systemctl", "--user", "disable", "--now", unit_target.name], capture_output=True)
    if unit_target.exists():
        unit_target.unlink()
    run_fn(["systemctl", "--user", "daemon-reload"], capture_output=True)
    return "Linux systemd user service removed. Saved settings were kept."
