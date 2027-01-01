"""Pure, GUI-independent presentation model for the Overview dashboard."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from autoconnect.credentials import redact_secrets
from autoconnect.diagnostics import tail_log_lines
from autoconnect.state import AgentState, is_snapshot_stale

_LOG_LINE_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})(?:,\d+)?\s*\|\s*(?P<level>[A-Z]+)\s*\|\s*(?P<msg>.+)$"
)


@dataclass(frozen=True)
class HealthRowModel:
    icon: str
    label: str
    state_text: str
    explanation: str
    tone: str  # "success" | "warning" | "danger" | "idle"
    action_key: str | None = None
    action_label: str | None = None


@dataclass(frozen=True)
class ActivityEvent:
    relative_time: str
    full_timestamp: str
    message: str


@dataclass(frozen=True)
class OverviewViewModel:
    header_subtitle: str
    primary_title: str
    primary_explanation: str
    primary_tone: str  # "success" | "warning" | "danger" | "idle"
    primary_icon: str
    adapter_display: str
    adapter_full: str
    last_check_display: str
    primary_action_key: str
    primary_action_label: str
    health_rows: tuple[HealthRowModel, HealthRowModel, HealthRowModel]
    agent_status_text: str
    monitoring_mode_text: str
    startup_status_text: str
    last_auth_display: str
    schedule_display: str
    visible_actions: tuple[str, ...]


def truncate_adapter_name(name: str, *, max_length: int = 28) -> str:
    cleaned = name.strip()
    if len(cleaned) <= max_length:
        return cleaned
    return cleaned[: max_length - 1].rstrip() + "…"


def format_relative_time(timestamp: str | None, *, now: datetime | None = None) -> str:
    if not timestamp:
        return "Never"
    try:
        parsed = datetime.fromisoformat(timestamp.replace(",", ".").replace(" ", "T"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        reference = now or datetime.now(timezone.utc)
        seconds = max(0, int((reference - parsed).total_seconds()))
    except ValueError:
        return timestamp
    if seconds < 10:
        return "Just now"
    if seconds < 60:
        return f"{seconds}s ago"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours}h ago"
    days = hours // 24
    return f"{days}d ago"


def _humanize_log_message(message: str) -> str | None:
    lower = message.casefold()
    if "agent monitor started" in lower:
        return "Background monitoring started."
    if "agent monitor stopped" in lower:
        return "Background monitoring stopped."
    if "configuration loaded" in lower:
        return "Configuration updated."
    if "portal login accepted" in lower:
        return "Portal session confirmed."
    if "internet became available" in lower:
        return "Internet check completed."
    if "login failed" in lower:
        return "Portal login attempt failed."
    if "portal session check was not acknowledged" in lower:
        return "Portal session check inconclusive."
    if "system resume detected" in lower:
        return "System resumed; re-checking connection."
    if "configuration/credential problem" in lower:
        return "Configuration or credentials require attention."
    if "ethernet=connected" in lower:
        return "Ethernet connected."
    if "ethernet=disconnected" in lower:
        return "Ethernet disconnected."
    if "monitoring paused" in lower:
        return "Monitoring paused."
    if "monitoring resumed" in lower:
        return "Monitoring resumed."
    if "unexpected monitor-cycle error" in lower:
        return "Unexpected monitoring error occurred."
    return None


def parse_recent_activity(
    log_path: Path,
    *,
    limit: int = 5,
    now: datetime | None = None,
) -> list[ActivityEvent]:
    """Extract up to ``limit`` deduplicated, sanitized meaningful events from ``agent.log``."""
    raw_lines = tail_log_lines(log_path, max_lines=120)
    events: list[ActivityEvent] = []
    last_message = ""
    for raw in reversed(raw_lines):
        sanitized = redact_secrets(raw.strip())
        match = _LOG_LINE_RE.match(sanitized)
        if not match:
            continue
        friendly = _humanize_log_message(match.group("msg"))
        if not friendly or friendly == last_message:
            continue
        last_message = friendly
        full_ts = match.group("ts")
        events.append(
            ActivityEvent(
                relative_time=format_relative_time(full_ts, now=now),
                full_timestamp=full_ts,
                message=friendly,
            )
        )
        if len(events) >= limit:
            break
    return events


def build_overview_model(
    snapshot: dict[str, Any] | None,
    *,
    running: bool,
    startup_installed: bool,
    setup_required: bool = False,
    loading: bool = False,
    now: datetime | None = None,
) -> OverviewViewModel:
    """Build the complete Overview dashboard model without any technical PIDs."""
    startup_text = "Enabled at login" if startup_installed else "Disabled"

    if loading:
        return OverviewViewModel(
            header_subtitle="Checking current connection and agent status…",
            primary_title="Checking connection",
            primary_explanation="Gathering current network and portal status.",
            primary_tone="idle",
            primary_icon="connection",
            adapter_display="Detecting…",
            adapter_full="Detecting active network adapter…",
            last_check_display="Checking…",
            primary_action_key="refresh",
            primary_action_label="Refresh",
            health_rows=(
                HealthRowModel("connection", "Ethernet connection", "Checking", "Inspecting active adapters.", "idle"),
                HealthRowModel("connection", "Portal session", "Checking", "Checking portal status.", "idle"),
                HealthRowModel("connection", "Internet access", "Checking", "Evaluating connectivity.", "idle"),
            ),
            agent_status_text="Checking…",
            monitoring_mode_text="—",
            startup_status_text=startup_text,
            last_auth_display="—",
            schedule_display="—",
            visible_actions=("settings",),
        )

    if setup_required:
        return OverviewViewModel(
            header_subtitle="Complete initial setup to begin automatic portal sign-in.",
            primary_title="Connection requires attention",
            primary_explanation="Add your portal username, password, and HTTPS settings to get started.",
            primary_tone="danger",
            primary_icon="connection",
            adapter_display="Not configured",
            adapter_full="No adapter selected yet",
            last_check_display="Never",
            primary_action_key="settings",
            primary_action_label="Save ID & Password",
            health_rows=(
                HealthRowModel("connection", "Ethernet connection", "Not checked", "Waiting for setup completion.", "idle"),
                HealthRowModel("connection", "Portal session", "Setup required", "Enter portal credentials.", "danger", "settings", "Configure"),
                HealthRowModel("connection", "Internet access", "Not checked", "Will be verified after setup.", "idle"),
            ),
            agent_status_text="Agent stopped",
            monitoring_mode_text="Paused until configured",
            startup_status_text=startup_text,
            last_auth_display="Never",
            schedule_display="Not scheduled",
            visible_actions=("install", "settings"),
        )

    data = snapshot if isinstance(snapshot, dict) else {}
    stale = is_snapshot_stale(data, now=now) if data else True
    raw_state = str(data.get("state") or "").upper()
    raw_phase = str(data.get("phase") or "").lower()
    paused = bool(data.get("paused")) or raw_state == AgentState.PAUSED.value or raw_phase == "paused"
    interfaces = [str(i) for i in (data.get("interfaces") or []) if str(i).strip()]
    configured_iface = str(data.get("configured_interface") or "auto")
    adapter_full = ", ".join(interfaces) if interfaces else (configured_iface if configured_iface != "auto" else "Automatic Ethernet")
    adapter_display = truncate_adapter_name(adapter_full)
    last_check_display = format_relative_time(data.get("last_check_at"), now=now)
    last_auth_display = format_relative_time(data.get("last_login_at"), now=now)
    retry_seconds = int(data.get("retry_in_seconds") or 0)
    relogin_interval = int(data.get("relogin_interval_seconds") if data.get("relogin_interval_seconds") is not None else 300)
    if running and retry_seconds > 0:
        schedule_display = f"Retry in {retry_seconds}s"
    elif running and not paused and relogin_interval > 0:
        mins = relogin_interval // 60
        schedule_display = f"Re-login: {mins}m" if (relogin_interval % 60 == 0 and mins >= 1) else f"Re-login: {relogin_interval}s"
    elif running and not paused:
        schedule_display = "Re-login: Off"
    else:
        schedule_display = "Not scheduled"

    # Never report green connected state if the agent is stopped or snapshot is missing.
    if not running or not data or raw_state == AgentState.STOPPED.value or raw_phase == "stopped":
        return OverviewViewModel(
            header_subtitle="Background monitoring is currently stopped.",
            primary_title="Agent stopped",
            primary_explanation="Start or repair the background agent to resume automatic monitoring.",
            primary_tone="idle",
            primary_icon="overview",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="install",
            primary_action_label="Start or repair agent",
            health_rows=(
                HealthRowModel("connection", "Ethernet connection", "Unknown", "Agent is not running.", "idle"),
                HealthRowModel("connection", "Portal session", "Unknown", "Last recorded status is inactive.", "idle"),
                HealthRowModel("connection", "Internet access", "Unknown", "Start agent to verify access.", "idle"),
            ),
            agent_status_text="Agent stopped",
            monitoring_mode_text="Disabled",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display="Not scheduled",
            visible_actions=("install", "settings"),
        )

    eth_up = bool(data.get("ethernet_connected"))
    port_open = data.get("portal_port_open")
    portal_auth = data.get("portal_authenticated")
    internet = data.get("internet_available")

    eth_row = HealthRowModel(
        "connection",
        "Ethernet connection",
        "Connected" if eth_up else "Disconnected",
        f"Active on {adapter_display}" if eth_up else "Connect an Ethernet cable or select an adapter.",
        "success" if eth_up else "warning",
        None if eth_up else "settings",
        None if eth_up else "Settings",
    )
    portal_row = HealthRowModel(
        "connection",
        "Portal session",
        "Active" if portal_auth is True else "Reachable" if port_open is True else "Unreachable" if port_open is False else "Not checked",
        (
            "Authorized portal session confirmed."
            if portal_auth is True
            else "Portal responds; login may be required."
            if port_open is True
            else "Configured portal could not be reached."
            if port_open is False
            else "Waiting for Ethernet link."
        ),
        "success" if portal_auth is True else "warning" if port_open in (True, False) else "idle",
        "settings" if port_open is False else None,
        "Settings" if port_open is False else None,
    )
    internet_row = HealthRowModel(
        "connection",
        "Internet access",
        "Available" if internet is True else "Inconclusive" if (internet is False and portal_auth is True) else "Unavailable" if internet is False else "Not checked",
        (
            "External connectivity verified."
            if internet is True
            else "Portal session is active; public probes did not confirm."
            if (internet is False and portal_auth is True)
            else "No external connectivity detected."
            if internet is False
            else "Will be checked once Ethernet is ready."
        ),
        "success" if internet is True else "warning" if internet is False else "idle",
        None,
        None,
    )

    if paused:
        return OverviewViewModel(
            header_subtitle="Automatic checks are paused.",
            primary_title="Monitoring paused",
            primary_explanation="Resume monitoring to continue automatic portal checks.",
            primary_tone="warning",
            primary_icon="preferences",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="resume",
            primary_action_label="Resume monitoring",
            health_rows=(eth_row, portal_row, internet_row),
            agent_status_text="Agent running",
            monitoring_mode_text="Paused",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display="Paused",
            visible_actions=("resume", "settings"),
        )

    if stale:
        return OverviewViewModel(
            header_subtitle="Agent heartbeat is older than expected.",
            primary_title="Connection requires attention",
            primary_explanation="The last status update is stale. Request a check or repair the agent.",
            primary_tone="warning",
            primary_icon="diagnostics",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="check",
            primary_action_label="Check now",
            health_rows=(eth_row, portal_row, internet_row),
            agent_status_text="Agent running (stale)",
            monitoring_mode_text="Enabled",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display=schedule_display,
            visible_actions=("check", "install", "settings"),
        )

    if raw_state in {AgentState.CONFIGURATION_REQUIRED.value} or raw_phase == "needs-setup":
        return OverviewViewModel(
            header_subtitle="Credentials or portal settings need attention.",
            primary_title="Connection requires attention",
            primary_explanation=str(data.get("message") or "Review your username, password, and portal settings."),
            primary_tone="danger",
            primary_icon="connection",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="settings",
            primary_action_label="Save ID & Password",
            health_rows=(eth_row, portal_row, internet_row),
            agent_status_text="Agent running",
            monitoring_mode_text="Enabled",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display="Waiting for settings",
            visible_actions=("settings", "pause"),
        )

    if raw_state == AgentState.ERROR.value or raw_phase == "error":
        return OverviewViewModel(
            header_subtitle="An unexpected monitoring error occurred.",
            primary_title="Connection requires attention",
            primary_explanation="Check Diagnostics for sanitized details, or retry now.",
            primary_tone="danger",
            primary_icon="diagnostics",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="check",
            primary_action_label="Check now",
            health_rows=(eth_row, portal_row, internet_row),
            agent_status_text="Agent running",
            monitoring_mode_text="Enabled",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display=schedule_display,
            visible_actions=("check", "pause", "settings"),
        )

    if raw_state == AgentState.WAITING_FOR_ETHERNET.value or not eth_up:
        return OverviewViewModel(
            header_subtitle="Waiting for an active Ethernet connection.",
            primary_title="Waiting for Ethernet",
            primary_explanation="Plug in an Ethernet cable or choose a specific adapter in Connection.",
            primary_tone="warning",
            primary_icon="connection",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="settings",
            primary_action_label="Open Settings",
            health_rows=(eth_row, portal_row, internet_row),
            agent_status_text="Agent running",
            monitoring_mode_text="Enabled",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display=schedule_display,
            visible_actions=("check", "pause", "settings"),
        )

    if raw_state == AgentState.PORTAL_UNREACHABLE.value or port_open is False:
        return OverviewViewModel(
            header_subtitle="Ethernet is connected, but the portal is unreachable.",
            primary_title="Connection requires attention",
            primary_explanation="Confirm the portal host, port, and HTTPS settings in Connection.",
            primary_tone="warning",
            primary_icon="connection",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="settings",
            primary_action_label="Open Settings",
            health_rows=(eth_row, portal_row, internet_row),
            agent_status_text="Agent running",
            monitoring_mode_text="Enabled",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display=schedule_display,
            visible_actions=("check", "pause", "settings"),
        )

    if raw_state in {AgentState.INTERNET_AVAILABLE.value} or (eth_up and internet is True):
        return OverviewViewModel(
            header_subtitle="Everything looks healthy. AutoConnect is monitoring in the background.",
            primary_title="Connected",
            primary_explanation="Your portal session is active and internet access is verified.",
            primary_tone="success",
            primary_icon="connection",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="check",
            primary_action_label="Check now",
            health_rows=(eth_row, portal_row, internet_row),
            agent_status_text="Agent running",
            monitoring_mode_text="Enabled",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display=schedule_display,
            visible_actions=("check", "pause", "settings"),
        )

    if raw_state in {AgentState.SESSION_ACTIVE.value, AgentState.INTERNET_INCONCLUSIVE.value} or portal_auth is True:
        return OverviewViewModel(
            header_subtitle="Portal session is authenticated; external probe is inconclusive.",
            primary_title="Portal session active",
            primary_explanation="Your portal login succeeded, though external connectivity probes did not confirm.",
            primary_tone="warning",
            primary_icon="connection",
            adapter_display=adapter_display,
            adapter_full=adapter_full,
            last_check_display=last_check_display,
            primary_action_key="check",
            primary_action_label="Check now",
            health_rows=(eth_row, portal_row, internet_row),
            agent_status_text="Agent running",
            monitoring_mode_text="Enabled",
            startup_status_text=startup_text,
            last_auth_display=last_auth_display,
            schedule_display=schedule_display,
            visible_actions=("check", "pause", "settings"),
        )

    return OverviewViewModel(
        header_subtitle=str(data.get("message") or "Checking connection status…"),
        primary_title="Connection requires attention" if raw_state == AgentState.RETRY_WAIT.value else "Checking connection",
        primary_explanation=str(data.get("message") or "Waiting before the next login attempt."),
        primary_tone="warning" if raw_state == AgentState.RETRY_WAIT.value else "idle",
        primary_icon="connection",
        adapter_display=adapter_display,
        adapter_full=adapter_full,
        last_check_display=last_check_display,
        primary_action_key="check",
        primary_action_label="Check now",
        health_rows=(eth_row, portal_row, internet_row),
        agent_status_text="Agent running",
        monitoring_mode_text="Enabled",
        startup_status_text=startup_text,
        last_auth_display=last_auth_display,
        schedule_display=schedule_display,
        visible_actions=("check", "pause", "settings"),
    )
