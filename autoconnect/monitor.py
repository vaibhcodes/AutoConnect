"""Resilient background monitoring loop with explicit state machine and DI."""

from __future__ import annotations

import json
import logging
import os
import random
import sys
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

from autoconnect.config import load_config, validate_config
from autoconnect.connectivity import internet_available, portal_port_open, wired_interfaces
from autoconnect.constants import DEFAULT_CONFIG, utc_now, wake_path
from autoconnect.credentials import get_password
from autoconnect.logging_config import build_logger
from autoconnect.portal import PortalClient
from autoconnect.state import (
    DEFAULT_STALE_AFTER_SECONDS,
    STATE_TO_PHASE,
    AgentSnapshot,
    AgentState,
    control_path,
    current_process_create_time,
    write_status,
)


@dataclass(frozen=True)
class MonitorServices:
    """Injectable collaborators for :class:`AgentMonitor`."""

    load_config: Callable[[], dict[str, Any]] = load_config
    get_password: Callable[[str], str] = get_password
    wired_interfaces: Callable[[str], list[str]] = wired_interfaces
    portal_port_open: Callable[[str, int], bool] = portal_port_open
    internet_available: Callable[[], bool] = internet_available
    write_status: Callable[[dict[str, Any]], None] = write_status
    client_factory: Callable[[dict[str, Any], str], PortalClient] = PortalClient
    monotonic: Callable[[], float] = time.monotonic
    wall_time: Callable[[], float] = time.time
    uniform: Callable[[float, float], float] = random.uniform
    default_route_interface: Callable[[], str | None] | None = None


class AgentMonitor:
    """Resilient monitoring loop shared by console and tray modes."""

    def __init__(
        self,
        logger: logging.Logger | None = None,
        status_callback: Callable[[AgentSnapshot], None] | None = None,
        services: MonitorServices | None = None,
    ):
        self.logger = logger or build_logger(console=sys.stderr is not None and sys.stderr.isatty())
        self.status_callback = status_callback
        self.services = services or MonitorServices()
        self.stop_event = threading.Event()
        self.wake_event = threading.Event()
        self.pause_event = threading.Event()
        now_iso = utc_now()
        self.snapshot = AgentSnapshot(
            state=AgentState.STARTING.value,
            phase=STATE_TO_PHASE[AgentState.STARTING],
            message="Agent is starting",
            process_id=os.getpid(),
            process_created_at=current_process_create_time(),
            started_at=now_iso,
            heartbeat_at=now_iso,
            stale_after_seconds=DEFAULT_STALE_AFTER_SECONDS,
        )
        self._snapshot_lock = threading.Lock()
        self._client: PortalClient | None = None
        self._config: dict[str, Any] | None = None
        self._config_signature = ""
        self._last_logged_state: tuple[Any, ...] | None = None
        self._login_failures = 0
        self._next_login_at = 0.0
        self._last_login_mono: float | None = None
        self._keepalive_failures = 0
        self._cycle_generation = 0
        self._last_written_key: tuple[Any, ...] | None = None
        self._last_written_mono: float = -1e9

    def current_snapshot(self) -> AgentSnapshot:
        with self._snapshot_lock:
            return self.snapshot

    def _publish(
        self,
        *,
        expected_generation: int | None = None,
        force_write: bool = False,
        **changes: Any,
    ) -> bool:
        with self._snapshot_lock:
            if expected_generation is not None and expected_generation != self._cycle_generation:
                self.logger.debug("Discarding obsolete monitor cycle result (gen=%s)", expected_generation)
                return False
            if "state" in changes and isinstance(changes["state"], AgentState):
                changes.setdefault("phase", STATE_TO_PHASE[changes["state"]])
            changes.setdefault("heartbeat_at", utc_now())
            self.snapshot = self.snapshot.with_changes(**changes)
            snap = self.snapshot
            payload = snap.to_dict()
            semantic_key = (
                snap.state,
                snap.phase,
                snap.message,
                snap.ethernet_connected,
                snap.interfaces,
                snap.portal_port_open,
                snap.portal_authenticated,
                snap.internet_available,
                snap.paused,
                snap.consecutive_login_failures,
                snap.retry_in_seconds,
                snap.relogin_interval_seconds,
                snap.stopped_at,
                snap.last_login_at,
            )
            now_mono = self.services.monotonic()
            interval = int((self._config or DEFAULT_CONFIG).get("check_interval_seconds", 45))
            heartbeat_window = max(15.0, interval / 2.0)
            should_write = (
                force_write
                or semantic_key != self._last_written_key
                or (now_mono - self._last_written_mono) >= heartbeat_window
            )
            if should_write:
                self._last_written_key = semantic_key
                self._last_written_mono = now_mono
        if should_write:
            try:
                self.services.write_status(payload)
            except OSError as exc:
                self.logger.debug("Could not write status file: %s", exc)
        if self.status_callback:
            try:
                self.status_callback(self.current_snapshot())
            except Exception as exc:
                self.logger.debug("Status callback failed: %s", exc)
        return True

    def stop(self) -> None:
        with self._snapshot_lock:
            self._cycle_generation += 1
        self.stop_event.set()
        self.wake_event.set()
        self._publish(
            state=AgentState.STOPPING,
            message="Agent is stopping",
            retry_in_seconds=0,
        )

    def request_check(self) -> None:
        self.wake_event.set()

    def set_paused(self, paused: bool) -> None:
        with self._snapshot_lock:
            self._cycle_generation += 1
        if paused:
            self.pause_event.set()
            self._publish(
                paused=True,
                state=AgentState.PAUSED,
                message="Monitoring paused",
                retry_in_seconds=0,
            )
        else:
            self.pause_event.clear()
            self._publish(
                paused=False,
                state=AgentState.CHECKING,
                message="Monitoring resumed",
            )
        self.wake_event.set()

    def _stale_threshold(self, config: dict[str, Any] | None) -> int:
        interval = int((config or DEFAULT_CONFIG).get("check_interval_seconds", 45))
        return max(DEFAULT_STALE_AFTER_SECONDS, interval * 3)

    def _load_client(self) -> tuple[dict[str, Any], PortalClient]:
        config = validate_config(self.services.load_config(), require_username=True)
        signature = json.dumps(config, sort_keys=True, separators=(",", ":"))
        if signature != self._config_signature or self._client is None:
            password = self.services.get_password(str(config["username"]))
            self._client = self.services.client_factory(config, password)
            self._config = config
            self._config_signature = signature
            self._reset_login_backoff()
            self.logger.info(
                "Configuration loaded; portal=%s interface=%s",
                self._client.base_url,
                config["network_interface"],
            )
        return config, self._client

    def _schedule_login_retry(self, config: dict[str, Any]) -> int:
        self._login_failures += 1
        base = max(30, int(config["check_interval_seconds"]))
        ceiling = int(config["login_backoff_max_seconds"])
        delay = min(ceiling, base * (2 ** min(self._login_failures - 1, 8)))
        delay = min(ceiling, max(30, int(delay * self.services.uniform(0.9, 1.1))))
        self._next_login_at = self.services.monotonic() + delay
        return delay

    def _reset_login_backoff(self) -> None:
        self._login_failures = 0
        self._next_login_at = 0.0

    def _check_route_mismatch(self, configured: str, active_wired: list[str]) -> bool:
        if not active_wired or self.services.default_route_interface is None:
            return False
        try:
            route_iface = self.services.default_route_interface()
        except Exception:
            return False
        if not route_iface:
            return False
        if configured != "auto":
            return route_iface.casefold() != configured.casefold()
        return all(route_iface.casefold() != iface.casefold() for iface in active_wired)

    def _cycle_cancelled(self, generation: int) -> bool:
        with self._snapshot_lock:
            return (
                generation != self._cycle_generation
                or self.pause_event.is_set()
                or self.stop_event.is_set()
            )

    def check_once(self) -> bool:
        with self._snapshot_lock:
            generation = self._cycle_generation

        if self.stop_event.is_set():
            return False

        if self.pause_event.is_set():
            self._publish(
                state=AgentState.PAUSED,
                message="Monitoring paused",
                paused=True,
                retry_in_seconds=0,
            )
            return False

        try:
            config, client = self._load_client()
        except (OSError, RuntimeError, ValueError) as exc:
            message = str(exc)
            if message != self.snapshot.message:
                self.logger.warning("Configuration/credential problem: %s", message)
            self._publish(
                expected_generation=generation,
                state=AgentState.CONFIGURATION_REQUIRED,
                message=message,
                ethernet_connected=False,
                interfaces=(),
                route_interface_mismatch=False,
                portal_port_open=None,
                portal_authenticated=None,
                internet_available=None,
                retry_in_seconds=0,
                last_check_at=utc_now(),
            )
            return False

        configured_iface = str(config["network_interface"])
        stale_after = self._stale_threshold(config)
        interfaces = self.services.wired_interfaces(configured_iface)
        ethernet = bool(interfaces)
        route_mismatch = self._check_route_mismatch(configured_iface, interfaces)
        port_open = self.services.portal_port_open(client.host, client.port) if ethernet else None
        online = self.services.internet_available() if ethernet else None
        portal_authenticated: bool | None = None
        keepalive_message = ""
        if ethernet and port_open:
            portal_authenticated, keepalive_message = client.keep_alive()

        if self._cycle_cancelled(generation):
            self.logger.debug("Cycle cancelled before state evaluation (gen=%s)", generation)
            return False

        state_tuple = (tuple(interfaces), port_open, portal_authenticated, online, route_mismatch)
        if state_tuple != self._last_logged_state:
            self.logger.info(
                "Status: ethernet=%s (%s), portal-port=%s, portal-session=%s, internet=%s, route-mismatch=%s",
                "connected" if ethernet else "disconnected",
                ", ".join(interfaces) if interfaces else "none",
                "open" if port_open is True else "closed/unreachable" if port_open is False else "not checked",
                "authenticated" if portal_authenticated is True else "not authenticated" if portal_authenticated is False else "not checked",
                "available" if online is True else "unavailable" if online is False else "not checked",
                "yes" if route_mismatch else "no",
            )
            self._last_logged_state = state_tuple

        now_mono = self.services.monotonic()
        relogin_interval = int(config.get("relogin_interval_seconds", 300) or 0)
        relogin_due = (
            relogin_interval > 0
            and self._last_login_mono is not None
            and (now_mono - self._last_login_mono) >= relogin_interval
            and now_mono >= self._next_login_at
        )
        retry_in = max(0, int(self._next_login_at - now_mono)) if self._next_login_at > 0 else 0
        new_state = AgentState.CHECKING
        message = "Checking connection status"
        login_timestamp_update: dict[str, Any] = {}

        if ethernet and port_open and relogin_due:
            self.logger.debug(
                "Silent scheduled portal re-login interval reached (%ss); refreshing session",
                relogin_interval,
            )
            ok, login_message = client.login()
            if self._cycle_cancelled(generation):
                return False
            if ok:
                self._last_login_mono = self.services.monotonic()
                self._reset_login_backoff()
                self._keepalive_failures = 0
                retry_in = 0
                portal_authenticated = True
                login_timestamp_update["last_login_at"] = utc_now()
                self.logger.debug("Silent scheduled portal re-login accepted: %s", login_message)
                new_state = AgentState.INTERNET_AVAILABLE if online else AgentState.INTERNET_INCONCLUSIVE
                message = (
                    "Portal session connected; internet available"
                    if online
                    else "Portal session connected; internet check is inconclusive"
                )
            else:
                delay = self._schedule_login_retry(config)
                retry_in = delay
                if online:
                    new_state = AgentState.INTERNET_AVAILABLE
                    message = f"Internet available (re-login failed; retrying in {delay}s)"
                else:
                    portal_authenticated = False
                    new_state = AgentState.RETRY_WAIT
                    message = f"Scheduled re-login failed; retrying in {delay}s"
                self.logger.warning("%s: %s", message, login_message)

        elif ethernet and port_open and portal_authenticated:
            self._reset_login_backoff()
            self._keepalive_failures = 0
            retry_in = 0
            if self._last_login_mono is None:
                self._last_login_mono = now_mono
            if online:
                new_state = AgentState.INTERNET_AVAILABLE
                message = "Portal session connected; internet available"
            else:
                new_state = AgentState.INTERNET_INCONCLUSIVE
                message = "Portal session connected; internet check is inconclusive"

        elif ethernet and port_open and online:
            self._reset_login_backoff()
            self._keepalive_failures += 1
            retry_in = 0
            if self._last_login_mono is None:
                self._last_login_mono = now_mono
            new_state = AgentState.INTERNET_AVAILABLE
            message = "Internet available"
            if self._keepalive_failures == 1 or self._keepalive_failures % 5 == 0:
                self.logger.warning("Portal session check was not acknowledged: %s", keepalive_message)

        elif ethernet and port_open:
            if now_mono >= self._next_login_at:
                self.logger.info("Ethernet and portal are reachable; attempting portal login")
                self._publish(
                    expected_generation=generation,
                    state=AgentState.AUTHENTICATION_REQUIRED,
                    message="Portal authentication required; attempting login",
                    ethernet_connected=ethernet,
                    interfaces=tuple(interfaces),
                    configured_interface=configured_iface,
                    route_interface_mismatch=route_mismatch,
                    portal_port_open=port_open,
                    portal_authenticated=False,
                    internet_available=online,
                    retry_in_seconds=0,
                    relogin_interval_seconds=relogin_interval,
                    last_check_at=utc_now(),
                )
                ok, login_message = client.login()
                if self._cycle_cancelled(generation):
                    return False
                if ok:
                    self.logger.info("Portal login accepted: %s", login_message)
                    portal_authenticated = True
                    self._last_login_mono = self.services.monotonic()
                    login_timestamp_update["last_login_at"] = utc_now()
                    self._publish(
                        expected_generation=generation,
                        state=AgentState.SESSION_ACTIVE,
                        message="Portal session authenticated; verifying internet access",
                        last_login_at=login_timestamp_update["last_login_at"],
                    )
                    if not self.stop_event.wait(3) and not self._cycle_cancelled(generation):
                        online = self.services.internet_available()
                    self._reset_login_backoff()
                    retry_in = 0
                    if online:
                        new_state = AgentState.INTERNET_AVAILABLE
                        message = "Portal session connected; internet available"
                        self.logger.info("Internet became available after portal login")
                    else:
                        new_state = AgentState.INTERNET_INCONCLUSIVE
                        message = "Portal session connected; internet check is inconclusive"
                        self.logger.info("Portal session is authenticated; public connectivity probes remain unavailable")
                else:
                    portal_authenticated = False
                    delay = self._schedule_login_retry(config)
                    retry_in = delay
                    new_state = AgentState.RETRY_WAIT
                    message = f"Login failed; retrying in {delay}s"
                    self.logger.warning("%s: %s", message, login_message)
            else:
                new_state = AgentState.RETRY_WAIT
                message = f"Waiting {retry_in}s before the next login attempt"
        elif ethernet and not port_open:
            self._reset_login_backoff()
            self._last_login_mono = None
            retry_in = 0
            new_state = AgentState.PORTAL_UNREACHABLE
            message = "Ethernet connected; portal port is unreachable"
        else:
            self._reset_login_backoff()
            self._last_login_mono = None
            retry_in = 0
            new_state = AgentState.WAITING_FOR_ETHERNET
            message = "Waiting for the selected Ethernet interface"

        if route_mismatch:
            message = f"{message} (default route uses a different interface)"

        next_relogin_in = (
            max(0, int(relogin_interval - (self.services.monotonic() - self._last_login_mono)))
            if (relogin_interval > 0 and self._last_login_mono is not None and ethernet and port_open)
            else 0
        )

        published = self._publish(
            expected_generation=generation,
            state=new_state,
            message=message,
            ethernet_connected=ethernet,
            interfaces=tuple(interfaces),
            configured_interface=configured_iface,
            route_interface_mismatch=route_mismatch,
            portal_port_open=port_open,
            portal_authenticated=portal_authenticated,
            internet_available=online,
            paused=False,
            last_check_at=utc_now(),
            stale_after_seconds=stale_after,
            consecutive_login_failures=self._login_failures,
            retry_in_seconds=retry_in,
            relogin_interval_seconds=relogin_interval,
            next_relogin_in_seconds=next_relogin_in,
            **login_timestamp_update,
        )
        return published and bool(online or portal_authenticated)

    def _emit_heartbeat(self) -> None:
        self._publish(heartbeat_at=utc_now(), force_write=True)

    def run(self, once: bool = False) -> int:
        self.logger.info("Agent monitor started")
        current_wake_path = wake_path()
        last_wall = self.services.wall_time()
        last_mono = self.services.monotonic()
        try:
            while not self.stop_event.is_set():
                try:
                    online = self.check_once()
                except Exception:
                    self.logger.exception("Unexpected monitor-cycle error; the agent will continue")
                    self._publish(
                        state=AgentState.ERROR,
                        message="Unexpected monitoring error; see logs",
                        last_check_at=utc_now(),
                    )
                    online = False
                if once:
                    return 0 if online else 1
                interval = int((self._config or DEFAULT_CONFIG)["check_interval_seconds"])
                deadline = self.services.monotonic() + interval
                next_heartbeat = self.services.monotonic() + max(15, interval // 2)
                while not self.stop_event.is_set():
                    now_mono = self.services.monotonic()
                    now_wall = self.services.wall_time()
                    wall_delta = now_wall - last_wall
                    mono_delta = now_mono - last_mono
                    last_wall = now_wall
                    last_mono = now_mono
                    # Detect system sleep/resume when wall clock jumps far past monotonic elapsed time.
                    if wall_delta - mono_delta > max(30.0, interval * 1.5):
                        self.logger.info("System resume detected (gap=%.1fs); scheduling immediate re-login check", wall_delta - mono_delta)
                        self._last_login_mono = None
                        break
                    if now_mono >= next_heartbeat:
                        self._emit_heartbeat()
                        next_heartbeat = now_mono + max(15, interval // 2)
                    remaining = deadline - now_mono
                    if remaining <= 0 or self.wake_event.wait(min(1.0, remaining)):
                        self.wake_event.clear()
                        break
                    if current_wake_path.exists():
                        try:
                            current_wake_path.unlink()
                        except OSError:
                            pass
                        current_control_path = control_path()
                        if current_control_path.exists():
                            try:
                                command = current_control_path.read_text(encoding="ascii").strip().casefold()
                                current_control_path.unlink(missing_ok=True)
                                if command == "pause":
                                    self.set_paused(True)
                                elif command == "resume":
                                    self.set_paused(False)
                            except OSError:
                                pass
                        break
        finally:
            self._publish(
                state=AgentState.STOPPED,
                message="Agent is not running",
                paused=False,
                retry_in_seconds=0,
                stopped_at=utc_now(),
            )
            self.logger.info("Agent monitor stopped")
        return 0
