"""Typed configuration model, strict validation, migration, backup, and persistence."""

from __future__ import annotations

import ipaddress
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from autoconnect.constants import CONFIG_SCHEMA_VERSION, DEFAULT_CONFIG, app_dir, config_path
from autoconnect.exceptions import ConfigurationError
from autoconnect.state import atomic_write_text

_TRUE_STRINGS = frozenset({"true", "1", "yes", "on"})
_FALSE_STRINGS = frozenset({"false", "0", "no", "off"})


@dataclass(frozen=True)
class AppConfig:
    """Immutable, validated configuration snapshot."""

    schema_version: int = CONFIG_SCHEMA_VERSION
    username: str = ""
    portal_scheme: str = "https"
    portal_host: str = "192.168.1.2"
    portal_port: int = 8090
    check_interval_seconds: int = 45
    relogin_interval_seconds: int = 300
    login_backoff_max_seconds: int = 600
    network_interface: str = "auto"
    allow_self_signed_portal: bool = False
    portal_ca_bundle: str = ""
    config_revision: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def portal_base_url(self) -> str:
        return f"{self.portal_scheme}://{portal_authority(self.portal_host, self.portal_port)}"


def portal_authority(host: str, port: int) -> str:
    """Format host:port, bracketing IPv6 literal addresses."""
    try:
        address = ipaddress.ip_address(host)
        rendered_host = f"[{host}]" if address.version == 6 else host
    except ValueError:
        rendered_host = host
    return f"{rendered_host}:{port}"


def parse_bool(value: Any, *, field_name: str) -> bool:
    """Strictly parse a boolean configuration value."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in _TRUE_STRINGS:
            return True
        if normalized in _FALSE_STRINGS:
            return False
    raise ConfigurationError(f"{field_name} must be a boolean value (true/false).")


def migrate_config(raw: dict[str, Any]) -> dict[str, Any]:
    """Migrate legacy configuration dictionaries without silently dropping user choices."""
    migrated = DEFAULT_CONFIG.copy()
    for key, value in raw.items():
        if key in DEFAULT_CONFIG:
            migrated[key] = value
    try:
        saved_version = int(raw.get("schema_version", 1) or 1)
    except (TypeError, ValueError):
        saved_version = 1
    if saved_version < 2:
        # Preserve an existing user's explicit legacy TLS preference; new configs default to False.
        if "allow_self_signed_portal" in raw:
            migrated["allow_self_signed_portal"] = raw["allow_self_signed_portal"]
        migrated["schema_version"] = CONFIG_SCHEMA_VERSION
    return migrated


def validate_ca_bundle(path_text: str) -> str:
    """Validate an optional custom CA bundle path."""
    cleaned = path_text.strip()
    if not cleaned:
        return ""
    if any(ord(char) < 32 for char in cleaned):
        raise ConfigurationError("CA bundle path contains unsupported characters.")
    candidate = Path(cleaned).expanduser()
    if not candidate.exists() or not candidate.is_file():
        raise ConfigurationError(f"CA bundle file was not found: {cleaned}")
    try:
        content = candidate.read_bytes()
    except OSError as exc:
        raise ConfigurationError(f"CA bundle file cannot be read: {exc}") from exc
    if b"BEGIN CERTIFICATE" not in content:
        raise ConfigurationError("CA bundle file does not appear to contain a PEM certificate.")
    return str(candidate.resolve())


def validate_config(
    candidate: dict[str, Any],
    *,
    require_username: bool = False,
    strict_ca_path: bool = True,
) -> dict[str, Any]:
    """Return a normalized configuration dict or raise a user-facing ConfigurationError."""
    if not isinstance(candidate, dict):
        raise ConfigurationError("Configuration must be a JSON object.")
    config = migrate_config(candidate)
    username = str(config.get("username", "")).strip()
    if require_username and not username:
        raise ConfigurationError("Portal username is required.")
    if len(username) > 256 or any(ord(char) < 32 for char in username):
        raise ConfigurationError("Portal username contains unsupported characters.")

    scheme = str(config.get("portal_scheme", "https")).strip().casefold()
    if scheme not in {"http", "https"}:
        raise ConfigurationError("Portal protocol must be HTTP or HTTPS.")
    host = str(config.get("portal_host", "")).strip().rstrip(".")
    if not host or len(host) > 253 or any(char.isspace() for char in host) or "/" in host or "://" in host:
        raise ConfigurationError("Enter only a valid portal hostname or IP address, without a URL path.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        if not re.fullmatch(
            r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",
            host,
        ):
            raise ConfigurationError("Portal hostname is not valid.")

    try:
        port = int(config.get("portal_port", 0))
        interval = int(config.get("check_interval_seconds", 0))
        relogin_interval = int(config.get("relogin_interval_seconds", 300))
        max_backoff = int(config.get("login_backoff_max_seconds", 0))
        revision = int(config.get("config_revision", 0) or 0)
        schema_version = int(config.get("schema_version", CONFIG_SCHEMA_VERSION) or CONFIG_SCHEMA_VERSION)
    except (TypeError, ValueError) as exc:
        raise ConfigurationError("Port, interval, re-login interval, and retry limit must be whole numbers.") from exc
    if not 1 <= port <= 65535:
        raise ConfigurationError("Portal port must be between 1 and 65535.")
    if not 15 <= interval <= 3600:
        raise ConfigurationError("Check interval must be between 15 and 3600 seconds.")
    if relogin_interval != 0 and not 60 <= relogin_interval <= 3600:
        raise ConfigurationError("Auto re-login interval must be 0 (off) or between 60 and 3600 seconds.")
    if not 30 <= max_backoff <= 3600:
        raise ConfigurationError("Maximum login retry delay must be between 30 and 3600 seconds.")
    interface = str(config.get("network_interface", "auto")).strip() or "auto"
    if len(interface) > 256 or any(ord(char) < 32 for char in interface):
        raise ConfigurationError("Network interface name is not valid.")

    allow_self_signed = parse_bool(
        config.get("allow_self_signed_portal", False),
        field_name="allow_self_signed_portal",
    )
    raw_ca = str(config.get("portal_ca_bundle", "") or "")
    ca_bundle = validate_ca_bundle(raw_ca) if (raw_ca.strip() and strict_ca_path) else raw_ca.strip()

    return {
        "schema_version": schema_version,
        "username": username,
        "portal_scheme": scheme,
        "portal_host": host,
        "portal_port": port,
        "check_interval_seconds": interval,
        "relogin_interval_seconds": relogin_interval,
        "login_backoff_max_seconds": max_backoff,
        "network_interface": interface,
        "allow_self_signed_portal": allow_self_signed,
        "portal_ca_bundle": ca_bundle,
        "config_revision": revision,
    }


def backup_path_for(target: Path) -> Path:
    return target.with_suffix(target.suffix + ".bak")


def load_typed_config(
    target_path: Path | None = None,
    *,
    require_username: bool = False,
) -> AppConfig:
    """Load and return a typed, immutable :class:`AppConfig`."""
    data = validate_config(load_config(target_path), require_username=require_username)
    return AppConfig(**data)


def load_config(target_path: Path | None = None) -> dict[str, Any]:
    path = target_path or config_path()
    config = DEFAULT_CONFIG.copy()
    if path.exists():
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ConfigurationError(f"Cannot read {path}: {exc}") from exc
        if not isinstance(saved, dict):
            raise ConfigurationError(f"Cannot read {path}: expected a JSON object.")
        config = migrate_config(saved)
    return validate_config(config)


def recover_config_from_backup(target_path: Path | None = None) -> dict[str, Any] | None:
    """Load and validate the backup configuration if present and valid."""
    path = target_path or config_path()
    bak = backup_path_for(path)
    if not bak.exists():
        return None
    try:
        saved = json.loads(bak.read_text(encoding="utf-8"))
        if not isinstance(saved, dict):
            return None
        return validate_config(saved)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError, ConfigurationError):
        return None


def save_config(
    config: dict[str, Any] | AppConfig,
    *,
    target_path: Path | None = None,
    base_dir: Path | None = None,
    expected_revision: int | None = None,
) -> dict[str, Any]:
    raw = config.to_dict() if isinstance(config, AppConfig) else config
    normalized = validate_config(raw)
    path = target_path or config_path()
    directory = base_dir or (path.parent if target_path is not None else app_dir())

    if path.exists():
        try:
            existing_raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            existing_raw = None
        if isinstance(existing_raw, dict):
            if expected_revision is not None:
                try:
                    current_rev = int(existing_raw.get("config_revision", 0) or 0)
                except (TypeError, ValueError):
                    current_rev = 0
                if current_rev != expected_revision:
                    raise ConfigurationError(
                        "Configuration was modified by another window or process. "
                        "Reload settings before saving again."
                    )
            # Save a backup of the previous valid configuration before overwriting.
            try:
                validate_config(existing_raw)
                atomic_write_text(
                    backup_path_for(path),
                    json.dumps(existing_raw, indent=2) + "\n",
                    base_dir=directory,
                )
            except (OSError, ConfigurationError):
                pass

    normalized["config_revision"] = time.time_ns()
    atomic_write_text(
        path,
        json.dumps(normalized, indent=2) + "\n",
        base_dir=directory,
    )
    return normalized
