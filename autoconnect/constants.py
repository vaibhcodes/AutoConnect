"""Centralized application constants, version metadata, and path helpers."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Persisted identifiers are intentionally preserved for backward compatibility
# with existing WiFi Agent installations, credentials, and startup tasks.
APP_NAME = "WiFiAgent"
APP_DISPLAY_NAME = "AutoConnect"
APP_VERSION = "1.1.1"

if getattr(sys, "frozen", False):
    try:
        from wifi_agent_build import BUILD_VERSION

        APP_VERSION = BUILD_VERSION
    except ImportError:
        pass

KEYRING_SERVICE = "WiFi Agent"
RELEASES_API_URL = "https://api.github.com/repos/vaibhcodes/AutoConnect/releases/latest"
GITHUB_API_VERSION = "2026-03-10"
MAX_UPDATE_SIZE = 250 * 1024 * 1024
WINDOWS_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SPEED_TEST_URL = "https://speed.cloudflare.com/__down?bytes=10000000"
SPEED_TEST_MAX_BYTES = 10_000_000
SPEED_TEST_TIMEOUT_SECONDS = 15.0

CONFIG_SCHEMA_VERSION = 2

DEFAULT_CONFIG: dict[str, Any] = {
    "schema_version": CONFIG_SCHEMA_VERSION,
    "username": "",
    "portal_scheme": "https",
    "portal_host": "192.168.1.2",
    "portal_port": 8090,
    "check_interval_seconds": 45,
    "login_backoff_max_seconds": 600,
    "network_interface": "auto",
    "allow_self_signed_portal": False,
    "portal_ca_bundle": "",
    "config_revision": 0,
}

INTERNET_PROBES = (
    ("https://connectivitycheck.gstatic.com/generate_204", 204, None),
    ("http://www.msftconnecttest.com/connecttest.txt", 200, b"Microsoft Connect Test"),
    ("https://captive.apple.com/hotspot-detect.html", 200, b"Success"),
)


def app_dir() -> Path:
    """Return the per-user application data directory (``WiFiAgent``)."""
    if sys.platform == "win32":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / APP_NAME


def resource_path(*parts: str) -> Path:
    """Resolve a bundled or source resource path relative to the app root."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base.joinpath(*parts)


def config_path() -> Path:
    return app_dir() / "config.json"


def log_path() -> Path:
    return app_dir() / "agent.log"


def status_path() -> Path:
    return app_dir() / "status.json"


def lock_path() -> Path:
    return app_dir() / "agent.lock"


def wake_path() -> Path:
    return app_dir() / "check.request"


def ui_state_path() -> Path:
    return app_dir() / "ui-state.json"


def updates_dir() -> Path:
    return app_dir() / "updates"


def utc_now() -> str:
    """Return the current local ISO-8601 timestamp with timezone offset."""
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


CONFIG_PATH = config_path()
LOG_PATH = log_path()
STATUS_PATH = status_path()
LOCK_PATH = lock_path()
WAKE_PATH = wake_path()
UI_STATE_PATH = ui_state_path()
