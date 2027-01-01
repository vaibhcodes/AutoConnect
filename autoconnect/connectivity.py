"""Network interface detection, portal reachability, and internet probes."""

from __future__ import annotations

import socket
import ssl
import sys
from functools import lru_cache
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from autoconnect.constants import APP_NAME, INTERNET_PROBES
from autoconnect.credentials import ensure_dependencies
from autoconnect.platform_services import linux as linux_platform
from autoconnect.platform_services import macos as macos_platform
from autoconnect.platform_services import windows as windows_platform

try:
    import psutil
except ImportError:
    psutil = None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def _fallback_active_interfaces() -> list[str]:
    """Best-effort fallback for restricted machines where psutil/netlink is blocked."""
    if sys.platform.startswith("linux"):
        return linux_platform.fallback_active_interfaces()
    if sys.platform == "darwin":
        return macos_platform.fallback_active_interfaces()
    if sys.platform == "win32":
        return windows_platform.fallback_active_interfaces()
    return []


def active_interfaces() -> list[str]:
    """Return active, non-loopback interfaces that currently own an IPv4 address."""
    ensure_dependencies("psutil")
    try:
        stats = psutil.net_if_stats()
        address_map = psutil.net_if_addrs()
    except (OSError, PermissionError):
        return _fallback_active_interfaces()
    result: list[str] = []
    for name, addresses in address_map.items():
        if not stats.get(name) or not stats[name].isup:
            continue
        if any(a.family == socket.AF_INET and not a.address.startswith("127.") for a in addresses):
            result.append(name)
    return sorted(result, key=str.casefold)


@lru_cache(maxsize=1)
def _mac_wireless_interfaces() -> frozenset[str]:
    if sys.platform != "darwin":
        return frozenset()
    return macos_platform.wireless_interfaces()


_EXCLUDED_INTERFACE_TERMS = (
    "wi-fi", "wifi", "wlan", "wireless", "airport", "loopback", "bluetooth",
    "docker", "veth", "vethernet", "virbr", "vmnet", "vmware", "virtualbox",
    "hyper-v", "virtual", "tailscale", "zerotier", "wireguard", "wintun",
    "npcap", "hamachi", "radmin", "vpn", "teredo", "isatap", "utun", "tun", "tap",
    "pseudo-interface",
)

_PRIORITY_ETHERNET_TERMS = (
    "ethernet", "lan", "gbe", "asix", "realtek", "thunderbolt", "usb", "local area connection",
)


def _wired_sort_key(name: str) -> tuple[int, str]:
    lower = name.casefold()
    prioritized = 0 if any(term in lower for term in _PRIORITY_ETHERNET_TERMS) else 1
    return (prioritized, lower)


def _looks_wired(name: str) -> bool:
    lower = name.casefold()
    if any(word in lower for word in _EXCLUDED_INTERFACE_TERMS):
        return False
    if sys.platform == "darwin" and name in _mac_wireless_interfaces():
        return False
    if sys.platform.startswith("linux"):
        interface_path = Path("/sys/class/net") / name
        if (interface_path / "wireless").exists():
            return False
        if (interface_path / "device").exists():
            return True
        return lower.startswith(("eth", "en", "eno", "ens", "enp", "enx", "bond"))
    return True


def wired_interfaces(configured: str = "auto") -> list[str]:
    """Return active Ethernet ports, scanning all laptop ports when ``configured == 'auto'``."""
    active = active_interfaces()
    if configured and configured != "auto":
        return [configured] if configured in active else []
    detected = [name for name in active if _looks_wired(name)]
    return sorted(detected, key=_wired_sort_key)


def detect_all_ethernet_ports() -> list[str]:
    """Scan all active physical Ethernet ports (built-in, USB-C, Thunderbolt docks)."""
    return wired_interfaces("auto")


def portal_port_open(host: str, port: int, timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def internet_available(timeout: float = 5.0, *, opener=None) -> bool:
    """Return True if a known public connectivity probe succeeds without redirects."""
    probe_opener = opener or build_opener(_NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
    for url, expected_status, expected_body in INTERNET_PROBES:
        try:
            request = Request(url, headers={"User-Agent": f"{APP_NAME}/1.0"})
            with probe_opener.open(request, timeout=timeout) as response:
                body = response.read(256)
                if response.status == expected_status and (
                    expected_body is None or expected_body in body
                ):
                    return True
        except (HTTPError, URLError, OSError, TimeoutError, ssl.SSLError):
            continue
    return False
