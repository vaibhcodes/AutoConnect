"""Command-line interface and command dispatchers for AutoConnect."""

from __future__ import annotations

import argparse
import json
import signal
import subprocess
import sys
from typing import Any

from autoconnect.config import load_config, portal_authority, validate_config
from autoconnect.connectivity import active_interfaces
from autoconnect.constants import APP_DISPLAY_NAME, APP_VERSION, KEYRING_SERVICE, config_path, log_path
from autoconnect.credentials import (
    KeyringError,
    credential_backend_ready,
    ensure_dependencies,
    keyring,
    psutil,
)
from autoconnect.monitor import AgentMonitor
from autoconnect.platform_services import (
    SingleInstance,
    install_startup,
    open_log_location,
    startup_is_installed,
    uninstall_startup,
)
from autoconnect.state import describe_snapshot, read_status, request_external_check, snapshot_process_running
from autoconnect.ui.application import show_setup_ui
from autoconnect.ui.tray import run_tray


def run_agent(once: bool = False) -> int:
    ensure_dependencies()
    monitor = AgentMonitor()
    with SingleInstance():
        previous_handlers: dict[int, Any] = {}

        def stop_handler(signum, frame) -> None:
            monitor.stop()

        for signal_name in ("SIGINT", "SIGTERM"):
            signal_value = getattr(signal, signal_name, None)
            if signal_value is not None:
                previous_handlers[signal_value] = signal.getsignal(signal_value)
                signal.signal(signal_value, stop_handler)
        try:
            return monitor.run(once=once)
        finally:
            for signal_value, handler in previous_handlers.items():
                signal.signal(signal_value, handler)


def print_status(*, json_output: bool = False, log_lines: int = 10) -> int:
    snapshot = read_status()
    running = snapshot_process_running(snapshot)
    presentation = describe_snapshot(snapshot, running=running)
    if json_output:
        payload = snapshot or {"state": "STOPPED", "phase": "unknown", "message": "No status has been recorded"}
        payload = {
            **payload,
            "effective_state": presentation["state"],
            "stale": presentation["stale"],
            "process_running": running,
            "startup_installed": startup_is_installed(),
        }
        print(json.dumps(payload, indent=2))
    elif snapshot:
        print(f"Running:  {'yes' if running else 'no (status may be stale)'}")
        print(f"Startup:  {'installed' if startup_is_installed() else 'not installed'}")
        print(f"State:    {presentation['state']} ({presentation['phase']})")
        print(f"Message:  {presentation['title']}")
        print(f"Checked:  {snapshot.get('last_check_at') or 'never'}")
        print(f"Ethernet: {'connected' if snapshot.get('ethernet_connected') else 'disconnected'}")
        port = snapshot.get("portal_port_open")
        authenticated = snapshot.get("portal_authenticated")
        print(f"Portal:   {'connected' if authenticated is True else 'not connected' if authenticated is False else 'not checked'}")
        print(f"Port:     {'reachable' if port is True else 'unreachable' if port is False else 'not checked'}")
        online = snapshot.get("internet_available")
        print(f"Internet: {'available' if online is True else 'unavailable' if online is False else 'not checked'}")
    else:
        print("No agent status has been recorded yet.")

    current_log = log_path()
    if not json_output and log_lines > 0 and current_log.exists():
        print("\nRecent log entries:")
        lines = current_log.read_text(encoding="utf-8", errors="replace").splitlines()
        print("\n".join(lines[-log_lines:]))
    return 0 if snapshot else 1


def run_doctor() -> int:
    report: dict[str, Any] = {
        "python": sys.version.split()[0],
        "platform": sys.platform,
        "configuration_path": str(config_path()),
        "log_path": str(log_path()),
        "dependencies": {"keyring": keyring is not None, "psutil": psutil is not None},
        "startup_installed": startup_is_installed(),
    }
    healthy = bool(keyring is not None and psutil is not None)
    try:
        config = validate_config(load_config(), require_username=True)
        report["configuration"] = "valid"
        report["portal"] = f"{config['portal_scheme']}://{portal_authority(str(config['portal_host']), int(config['portal_port']))}"
        report["selected_interface"] = config["network_interface"]
        if keyring is not None:
            ready, backend = credential_backend_ready()
            report["credential_vault"] = backend if ready else f"unavailable: {backend}"
            healthy = healthy and ready
            if ready:
                report["credential_saved"] = bool(keyring.get_password(KEYRING_SERVICE, str(config["username"])))
                healthy = healthy and report["credential_saved"]
        else:
            healthy = False
    except (OSError, RuntimeError, ValueError, KeyringError) as exc:
        report["configuration"] = f"invalid: {exc}"
        healthy = False
    try:
        report["active_interfaces"] = active_interfaces() if psutil is not None else []
    except Exception as exc:
        report["active_interfaces_error"] = str(exc)
        healthy = False
    report["last_status"] = read_status()
    report["healthy"] = healthy
    print(json.dumps(report, indent=2))
    return 0 if healthy else 1


def run_packaging_self_test() -> int:
    """Exercise GUI/runtime imports without opening a window."""
    import importlib
    import tkinter

    import keyring as _keyring  # Surface exact ImportError if bundling missed a dependency.
    import pystray
    from PIL import Image

    if _keyring is None:
        raise RuntimeError("keyring failed to import.")
    ensure_dependencies()
    if sys.platform == "win32":
        importlib.import_module("keyring.backends.Windows")
    elif sys.platform == "darwin":
        importlib.import_module("keyring.backends.macOS")

    interpreter = tkinter.Tcl()
    if not interpreter.eval("info patch"):
        raise RuntimeError("The bundled Tcl/Tk runtime did not initialize.")
    if Image.new("RGBA", (1, 1)).size != (1, 1) or not getattr(pystray, "Icon", None):
        raise RuntimeError("The bundled tray-image runtime did not initialize.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AutoConnect: cross-platform Sophos/Cyberoam captive-portal automation.")
    parser.add_argument("--version", action="version", version=f"{APP_DISPLAY_NAME} {APP_VERSION}")
    subparsers = parser.add_subparsers(dest="command")
    setup_parser = subparsers.add_parser("setup", help="open the credential/settings window")
    setup_parser.add_argument(
        "--pane",
        choices=("overview", "general", "settings", "connection", "diagnostics", "preferences"),
        help="open a specific settings pane",
    )
    setup_parser.add_argument("--check-updates", action="store_true", help=argparse.SUPPRESS)
    setup_parser.add_argument("--preview", action="store_true", help="open UI preview mode with local mock fixtures")
    run_parser = subparsers.add_parser("run", help="run the background monitor")
    run_parser.add_argument("--once", action="store_true", help="perform one status/login cycle")
    subparsers.add_parser("tray", help="run the macOS menu-bar or Windows notification-area manager")
    subparsers.add_parser("check", help="ask a running agent to check immediately")
    subparsers.add_parser("install", help="install and start the per-user startup service")
    subparsers.add_parser("uninstall", help="remove the startup service (keep settings)")
    status_parser = subparsers.add_parser("status", help="show current state and recent logs")
    status_parser.add_argument("--json", action="store_true", help="print machine-readable status")
    status_parser.add_argument("--logs", type=int, default=10, help="number of recent log lines")
    subparsers.add_parser("doctor", help="validate configuration, vault, startup, and interfaces")
    subparsers.add_parser("open-logs", help="open the agent log location")
    subparsers.add_parser("self-test", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    try:
        if args.command in (None, "setup"):
            return show_setup_ui(
                getattr(args, "pane", None),
                check_updates_on_open=getattr(args, "check_updates", False),
                preview_mode=getattr(args, "preview", False),
            )
        if args.command == "run":
            return run_agent(args.once)
        if args.command == "tray":
            return run_tray()
        if args.command == "check":
            request_external_check()
            print("Immediate check requested. Use 'status' to view the result.")
            return 0
        if args.command == "install":
            print(install_startup())
            return 0
        if args.command == "uninstall":
            print(uninstall_startup())
            return 0
        if args.command == "status":
            return print_status(json_output=args.json, log_lines=max(0, args.logs))
        if args.command == "doctor":
            return run_doctor()
        if args.command == "open-logs":
            open_log_location()
            return 0
        if args.command == "self-test":
            return run_packaging_self_test()
    except (OSError, RuntimeError, ValueError, KeyringError, subprocess.CalledProcessError) as exc:
        detail = exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else str(exc)
        if sys.stderr is not None:
            print(f"Error: {detail}", file=sys.stderr)
        elif getattr(sys, "frozen", False) and sys.platform in {"win32", "darwin"}:
            try:
                from tkinter import messagebox

                messagebox.showerror(APP_DISPLAY_NAME, detail)
            except Exception:
                pass
        return 2
    return 0
