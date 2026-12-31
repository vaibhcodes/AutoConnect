"""Structured diagnostics bundle, bounded EOF log tailing, filtering, and guidance."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from typing import Any

from autoconnect.constants import APP_VERSION, config_path, log_path, utc_now
from autoconnect.redaction import redact_sensitive

_LOG_LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})(?:,\d+)?\s*\|\s*(?P<level>[A-Z]+)\s*\|\s*(?P<msg>.+)$"
)
_TAIL_READ_BYTES = 128 * 1024


@dataclass(frozen=True)
class LogEntry:
    timestamp: str
    severity: str
    category: str
    message: str


@dataclass(frozen=True)
class TroubleshootingItem:
    issue: str
    guidance: str


@dataclass(frozen=True)
class DiagnosticsBundle:
    system_health: dict[str, str]
    connection_health: dict[str, str]
    log_entries: tuple[LogEntry, ...]
    troubleshooting: tuple[TroubleshootingItem, ...]
    generated_at: str


def tail_log_lines(path: Path, max_lines: int = 80, *, max_bytes: int = _TAIL_READ_BYTES) -> list[str]:
    """Read up to ``max_lines`` trailing lines by seeking from EOF (bounded memory)."""
    if max_lines <= 0 or not path.exists():
        return []
    try:
        file_size = path.stat().st_size
        read_size = min(file_size, max(4096, max_bytes))
        with path.open("rb") as handle:
            if file_size > read_size:
                handle.seek(file_size - read_size)
                data = handle.read(read_size)
                # Drop partial first line when seeking into the middle of the file.
                newline = data.find(b"\n")
                if newline != -1:
                    data = data[newline + 1 :]
            else:
                data = handle.read(read_size)
        lines = data.decode("utf-8", errors="replace").splitlines()
        return lines[-max_lines:]
    except OSError:
        return []


def _categorize_message(message: str) -> str:
    lower = message.casefold()
    if "portal" in lower or "login" in lower or "keep-alive" in lower:
        return "Portal"
    if "ethernet" in lower or "interface" in lower or "internet" in lower:
        return "Network"
    if "config" in lower or "credential" in lower or "vault" in lower:
        return "Config"
    if "update" in lower:
        return "Update"
    if "pause" in lower or "resum" in lower or "monitor" in lower:
        return "Agent"
    return "System"


def parse_log_entries(lines: list[str]) -> list[LogEntry]:
    """Parse and redact raw log lines into structured :class:`LogEntry` items."""
    entries: list[LogEntry] = []
    for raw in lines:
        sanitized = redact_sensitive(raw.strip())
        if not sanitized:
            continue
        match = _LOG_LINE_RE.match(sanitized)
        if match:
            msg = match.group("msg")
            entries.append(
                LogEntry(
                    timestamp=match.group("ts"),
                    severity=match.group("level").upper(),
                    category=_categorize_message(msg),
                    message=msg,
                )
            )
        else:
            entries.append(
                LogEntry(
                    timestamp="",
                    severity="INFO",
                    category="System",
                    message=sanitized,
                )
            )
    return entries


def filter_log_entries(
    entries: list[LogEntry] | tuple[LogEntry, ...],
    *,
    query: str = "",
    severity: str = "ALL",
) -> list[LogEntry]:
    """Filter structured log entries by text query and minimum/exact severity."""
    wanted_severity = severity.strip().upper()
    needle = query.strip().casefold()
    result: list[LogEntry] = []
    for entry in entries:
        if wanted_severity not in {"", "ALL"} and entry.severity.upper() != wanted_severity:
            continue
        if needle:
            haystack = f"{entry.timestamp} {entry.severity} {entry.category} {entry.message}".casefold()
            if needle not in haystack:
                continue
        result.append(entry)
    return result


def build_troubleshooting_items(
    snapshot: dict[str, Any] | None,
    *,
    startup_installed: bool,
    vault_status: str = "unknown",
    config_valid: bool = True,
    running: bool = False,
) -> list[TroubleshootingItem]:
    """Return contextual corrective guidance based on current diagnostics signals."""
    items: list[TroubleshootingItem] = []
    data = snapshot if isinstance(snapshot, dict) else {}
    message = str(data.get("message") or "").casefold()

    if not running:
        items.append(TroubleshootingItem("Monitoring process unavailable", "Use Start / repair agent on Overview or run 'install'."))
    if not startup_installed:
        items.append(TroubleshootingItem("Startup registration disabled", "Enable 'Start at login' in Preferences to launch automatically."))
    if not config_valid or "username is required" in message or "no saved password" in message:
        items.append(TroubleshootingItem("Missing or invalid credentials", "Open Connection settings, re-enter your credentials, and save."))
    if "locked" in vault_status.casefold() or "unavailable" in vault_status.casefold() or "vault" in message:
        items.append(TroubleshootingItem("Credential vault locked or unavailable", "Unlock Windows Credential Manager, macOS Keychain, or Linux Secret Service."))
    if data.get("ethernet_connected") is False:
        items.append(TroubleshootingItem("Ethernet disconnected", "Check your Ethernet cable or choose an explicit adapter in Connection."))
    if data.get("portal_port_open") is False:
        items.append(TroubleshootingItem("Configured portal unreachable", "Verify portal hostname, port, and HTTPS settings in Connection."))
    if "ssl" in message or "certificate" in message:
        items.append(TroubleshootingItem("Certificate trust error", "Provide your administrator's PEM CA bundle under Connection → Certificate trust."))
    if "update" in message and "fail" in message:
        items.append(TroubleshootingItem("Update check or download failed", "Verify internet access and retry from Preferences → Check for updates."))

    if not items:
        items.append(TroubleshootingItem("No issues detected", "All checked signals look healthy."))
    return items


def build_diagnostics_bundle(
    snapshot: dict[str, Any] | None,
    *,
    startup_installed: bool,
    running: bool = False,
    vault_status: str = "unknown",
    config_valid: bool = True,
    adapter_status: str = "unknown",
    cfg_path: Path | None = None,
    lg_path: Path | None = None,
    log_lines: int = 120,
) -> DiagnosticsBundle:
    """Build the complete sanitized 4-section diagnostics bundle."""
    data = snapshot if isinstance(snapshot, dict) else {}
    resolved_log = lg_path or log_path()
    raw_lines = tail_log_lines(resolved_log, max_lines=log_lines)
    entries = parse_log_entries(raw_lines)

    system_health = {
        "Application version": APP_VERSION,
        "Operating system": f"{sys.platform} (Python {sys.version.split()[0]})",
        "Agent status": "Running" if running else "Stopped",
        "Startup registration": "Enabled" if startup_installed else "Disabled",
        "Credential vault": redact_sensitive(vault_status),
        "Configuration": "Valid" if config_valid else "Needs repair",
        "Network adapters": redact_sensitive(adapter_status),
        "Last heartbeat": str(data.get("heartbeat_at") or "Never"),
    }

    retry_s = int(data.get("retry_in_seconds") or 0) if data else 0
    connection_health = {
        "Ethernet status": "Connected" if data.get("ethernet_connected") is True else "Disconnected" if data.get("ethernet_connected") is False else "Not checked",
        "Portal reachability": "Reachable" if data.get("portal_port_open") is True else "Unreachable" if data.get("portal_port_open") is False else "Not checked",
        "Session state": str(data.get("state") or data.get("phase") or "Unknown"),
        "Internet check": "Available" if data.get("internet_available") is True else "Unavailable" if data.get("internet_available") is False else "Not checked",
        "Last successful check": str(data.get("last_check_at") or "Never"),
        "Retry schedule": f"Retry in {retry_s}s" if retry_s > 0 else "No retry pending",
    }

    troubleshooting = build_troubleshooting_items(
        data,
        startup_installed=startup_installed,
        vault_status=vault_status,
        config_valid=config_valid,
        running=running,
    )

    return DiagnosticsBundle(
        system_health=system_health,
        connection_health=connection_health,
        log_entries=tuple(entries),
        troubleshooting=tuple(troubleshooting),
        generated_at=utc_now(),
    )


def format_diagnostics(
    snapshot: dict[str, Any] | None,
    *,
    startup_installed: bool,
    cfg_path: Path | None = None,
    lg_path: Path | None = None,
    log_lines: int = 80,
) -> str:
    """Format a sanitized human-readable ``AutoConnect Diagnostics`` report."""
    resolved_config = cfg_path or config_path()
    resolved_log = lg_path or log_path()
    sections = [
        "AutoConnect Diagnostics",
        "=" * 72,
        f"Generated: {utc_now()}",
        f"Version: {APP_VERSION}",
        f"Platform: {sys.platform}",
        f"Python: {sys.version.split()[0]}",
        f"Startup installed: {startup_installed}",
        f"Configuration: {redact_sensitive(str(resolved_config))}",
        f"Log: {redact_sensitive(str(resolved_log))}",
        "",
        "STATUS SNAPSHOT",
        "-" * 72,
        redact_sensitive(json.dumps(snapshot or {"message": "No status recorded"}, indent=2)),
        "",
        "RECENT LOGS",
        "-" * 72,
    ]
    lines = tail_log_lines(resolved_log, max_lines=log_lines)
    if lines:
        sections.extend(redact_sensitive(line.rstrip("\r\n")) for line in lines)
    else:
        sections.append("No log file has been created yet.")
    return "\n".join(sections)
