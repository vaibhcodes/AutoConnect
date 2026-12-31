#!/usr/bin/env python3
"""AutoConnect backward-compatible launcher and module compatibility facade.

All core implementation now lives under the ``autoconnect`` package.
"""

from __future__ import annotations

import random
import subprocess
import sys
from pathlib import Path
from typing import Any

from autoconnect import cli as _cli
from autoconnect import config as _config
from autoconnect import connectivity as _connectivity
from autoconnect import constants as _constants
from autoconnect import credentials as _credentials
from autoconnect import exceptions as _exceptions
from autoconnect import logging_config as _logging_config
from autoconnect import monitor as _monitor
from autoconnect import platform_services as _platform
from autoconnect import portal as _portal
from autoconnect import state as _state
from autoconnect import updater as _updater
from autoconnect.cli import main, print_status, run_agent, run_doctor, run_packaging_self_test
from autoconnect.config import AppConfig, validate_config
from autoconnect.config import portal_authority as _portal_authority
from autoconnect.connectivity import (
    _fallback_active_interfaces,
    _looks_wired,
    _mac_wireless_interfaces,
    _NoRedirect,
    active_interfaces,
    internet_available,
    portal_port_open,
    wired_interfaces,
)
from autoconnect.constants import (
    APP_DISPLAY_NAME,
    APP_NAME,
    APP_VERSION,
    CONFIG_PATH,
    DEFAULT_CONFIG,
    GITHUB_API_VERSION,
    INTERNET_PROBES,
    KEYRING_SERVICE,
    LOCK_PATH,
    LOG_PATH,
    MAX_UPDATE_SIZE,
    RELEASES_API_URL,
    STATUS_PATH,
    UI_STATE_PATH,
    WAKE_PATH,
    WINDOWS_NO_WINDOW,
    app_dir,
    resource_path,
    utc_now,
)
from autoconnect.credentials import (
    KeyringError,
    NoKeyringError,
    credential_backend_ready,
    delete_credentials,
    ensure_dependencies,
    get_password,
    keyring,
    psutil,
    redact_secrets,
    save_settings_transaction,
    store_credentials,
)
from autoconnect.exceptions import (
    AutoConnectError,
    ConfigurationError,
    CredentialError,
    PlatformServiceError,
    PortalError,
    SingleInstanceError,
    UpdateError,
)
from autoconnect.logging_config import build_logger
from autoconnect.portal import PortalClient
from autoconnect.state import (
    AgentSnapshot,
    AgentState,
    describe_snapshot,
    is_snapshot_stale,
    read_status,
    snapshot_process_running,
)
from autoconnect.ui.application import show_setup_ui
from autoconnect.ui.tray import build_tray_image as _tray_image
from autoconnect.ui.tray import run_tray
from autoconnect.updater import UpdateInfo, _update_asset_name, _version_tuple, check_for_update

__all__ = [
    "APP_DISPLAY_NAME",
    "APP_NAME",
    "APP_VERSION",
    "AppConfig",
    "AgentMonitor",
    "AgentSnapshot",
    "AgentState",
    "AutoConnectError",
    "CONFIG_PATH",
    "ConfigurationError",
    "CredentialError",
    "DEFAULT_CONFIG",
    "GITHUB_API_VERSION",
    "INTERNET_PROBES",
    "KEYRING_SERVICE",
    "LOCK_PATH",
    "LOG_PATH",
    "MAX_UPDATE_SIZE",
    "PlatformServiceError",
    "PortalClient",
    "PortalError",
    "RELEASES_API_URL",
    "STATUS_PATH",
    "SingleInstance",
    "SingleInstanceError",
    "UI_STATE_PATH",
    "UpdateError",
    "UpdateInfo",
    "WAKE_PATH",
    "WINDOWS_NO_WINDOW",
    "active_interfaces",
    "app_dir",
    "build_logger",
    "check_for_update",
    "credential_backend_ready",
    "delete_credentials",
    "describe_snapshot",
    "download_update",
    "ensure_dependencies",
    "get_password",
    "initial_setup_complete",
    "install_downloaded_update",
    "install_startup",
    "internet_available",
    "is_snapshot_stale",
    "load_config",
    "load_ui_state",
    "main",
    "open_log_location",
    "portal_port_open",
    "print_status",
    "read_status",
    "redact_secrets",
    "request_external_check",
    "resource_path",
    "run_agent",
    "run_doctor",
    "run_packaging_self_test",
    "run_tray",
    "save_config",
    "save_settings_transaction",
    "save_ui_state",
    "show_setup_ui",
    "snapshot_process_running",
    "spawn_setup_window",
    "startup_is_installed",
    "store_credentials",
    "uninstall_startup",
    "utc_now",
    "validate_config",
    "wired_interfaces",
    "write_status",
]


def load_config() -> dict[str, Any]:
    return _config.load_config(CONFIG_PATH)


def save_config(config: dict[str, Any]) -> None:
    _config.save_config(config, target_path=CONFIG_PATH, base_dir=app_dir())


def write_status(status: dict[str, Any]) -> None:
    _state.write_status(status, target_path=STATUS_PATH, base_dir=app_dir())


def load_ui_state() -> dict[str, Any]:
    return _state.load_ui_state(UI_STATE_PATH)


def save_ui_state(state: dict[str, Any]) -> None:
    _state.save_ui_state(state, target_path=UI_STATE_PATH, base_dir=app_dir())


def request_external_check() -> None:
    _state.request_external_check(target_path=WAKE_PATH, base_dir=app_dir())


def download_update(update: UpdateInfo, *, opener=None) -> Path:
    return _updater.download_update(update, opener=opener, target_dir=app_dir() / "updates")


def install_downloaded_update(installer: Path) -> None:
    return _updater.install_downloaded_update(installer, allowed_dir=app_dir() / "updates")


def _application_command(*arguments: str) -> list[str]:
    return _platform.application_command(*arguments, script_path=Path(__file__).resolve())


def _application_working_directory() -> Path:
    return _platform.application_working_directory(script_path=Path(__file__).resolve())


def _service_command() -> list[str]:
    return _platform.service_command(script_path=Path(__file__).resolve())


def spawn_setup_window(pane: str | None = None, *, check_updates: bool = False) -> None:
    return _platform.spawn_setup_window(pane, check_updates=check_updates)


def open_log_location() -> None:
    return _platform.open_log_location()


def startup_is_installed() -> bool:
    return _platform.startup_is_installed()


def initial_setup_complete(config: dict[str, Any], startup_installed: bool | None = None) -> bool:
    return _platform.initial_setup_complete(
        config,
        startup_installed=startup_installed,
        require_startup=True,
        password_loader=get_password,
    )


def install_startup() -> str:
    return _platform.install_startup(
        config_loader=load_config,
        password_loader=get_password,
        run_fn=subprocess.run,
    )


def uninstall_startup() -> str:
    return _platform.uninstall_startup(run_fn=subprocess.run)


class SingleInstance(_platform.SingleInstance):
    """Compatibility wrapper honoring patched ``wifi_agent.LOCK_PATH``."""

    def __init__(self) -> None:
        super().__init__(target_lock_path=LOCK_PATH)


class AgentMonitor(_monitor.AgentMonitor):
    """Compatibility wrapper injecting patchable module-level functions."""

    def __init__(self, logger=None, status_callback=None):
        services = _monitor.MonitorServices(
            load_config=lambda: load_config(),
            get_password=lambda username: get_password(username),
            wired_interfaces=lambda iface: wired_interfaces(iface),
            portal_port_open=lambda host, port: portal_port_open(host, port),
            internet_available=lambda: internet_available(),
            write_status=lambda payload: write_status(payload),
            client_factory=lambda cfg, pw: PortalClient(cfg, pw),
            uniform=lambda a, b: random.uniform(a, b),
        )
        super().__init__(logger=logger, status_callback=status_callback, services=services)


if __name__ == "__main__":
    raise SystemExit(main())
